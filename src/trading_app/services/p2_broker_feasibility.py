"""Read-only broker calculations for explicit hypothetical TP1/TP2 allocations."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path

from trading_app.config import load_settings
from trading_app.p2.config import local_path
from trading_app.p2.shadow.broker_feasibility import VERSION, FeasibilitySource, assess, probe, request
from trading_app.p2.storage.journal import WriterLock, atomic_json, encode


def verify(path):
    if not path.exists() or path.stat().st_size > 100000:
        raise ValueError("P2_FEASIBILITY_REPORT_INVALID")
    saved = json.loads(path.read_text(encoding="utf-8"))
    r = saved["report"]
    a = r["assessment"]
    if (saved["sha256"] != hashlib.sha256(encode(r)).hexdigest() or r["version"] != VERSION or
            a != assess(r["request"], r["specification"], r["measurements"], a["account_mode"], a["configured_pricing_type"])):
        raise ValueError("P2_FEASIBILITY_REPORT_INVALID")
    return r


def run(root, command, values=None, *, terminal_path=None, expected_server=None, source=None):
    if not (root/"pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    path = local_path(root, "data/p2/broker_feasibility/latest.json")
    local_path(root, "data/p2/broker_feasibility/latest.json.tmp")
    with WriterLock(local_path(root, ".secrets/p2/quotes.lock")):
        if command == "probe":
            if source is None:
                settings = load_settings(root/".env")
                if terminal_path:
                    settings = replace(settings, mt5_terminal_path=Path(terminal_path))
                if expected_server:
                    settings = replace(settings, broker_server=expected_server)
                source = FeasibilitySource(settings)
            r = probe(source, values)
            atomic_json(path, {"report": r, "sha256": hashlib.sha256(encode(r)).hexdigest()})
        elif command != "check":
            raise ValueError("P2_FEASIBILITY_COMMAND_INVALID")
        r = verify(path)
    return {"status": "P2_FEASIBILITY_SAVED" if command == "probe" else "P2_FEASIBILITY_VERIFIED",
            "observed_at": r["observed_at"], "assessment": r["assessment"],
            "measurements": r["measurements"], "saved_report_verified": True,
            "report": "data/p2/broker_feasibility/latest.json"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("probe")
    p.add_argument("--side", choices=("BUY", "SELL"), required=True)
    for field in ("entry", "sl", "tp1", "tp2", "lots"):
        p.add_argument("--"+field, required=True)
    p.add_argument("--risk-budget-usd")
    p.add_argument("--terminal-path")
    p.add_argument("--expected-server")
    commands.add_parser("check")
    args = parser.parse_args(argv)
    try:
        if args.command == "probe":
            values = request(args.side, args.entry, args.sl, args.tp1, args.tp2, args.lots, args.risk_budget_usd)
            result = run(Path.cwd(), "probe", values, terminal_path=args.terminal_path, expected_server=args.expected_server)
        else:
            result = run(Path.cwd(), "check")
        print(json.dumps(result, indent=2))
        return 0
    except Exception as exc:
        # Restrict diagnostics to known codes; broker exceptions may carry secrets.
        code = str(exc).split(":", 1)[0]
        known = {"P2_ALREADY_RUNNING", "P2_MT5_CONNECTION_FAILED", "P2_MT5_IDENTITY_MISMATCH",
                 "P2_MT5_IDENTITY_CHANGED", "P2_MT5_DISCONNECTED", "P2_CAPTURE_CONFIG_INVALID",
                 "P2_FEASIBILITY_NUMBER_INVALID", "P2_FEASIBILITY_GEOMETRY_INVALID",
                 "P2_FEASIBILITY_CALCULATION_UNAVAILABLE", "P2_FEASIBILITY_CALCULATION_INCONSISTENT",
                 "P2_FEASIBILITY_REPORT_INVALID"}
        print(code if code in known else "P2_FEASIBILITY_FAILED_PRIVATE_DETAILS_SUPPRESSED")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
