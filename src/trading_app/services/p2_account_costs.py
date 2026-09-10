"""Collect/check sanitized cost evidence from the existing ICMarkets demo terminal."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path

from trading_app.config import load_settings
from trading_app.p2.config import local_path
from trading_app.p2.shadow.account_costs import CostSource, VERSION, collect, summarize
from trading_app.p2.storage.journal import WriterLock, atomic_json, encode


def verify(path):
    if not path.exists() or path.stat().st_size > 15_000_000:
        raise ValueError("P2_COST_SNAPSHOT_MISSING_OR_INVALID")
    saved = json.loads(path.read_text(encoding="utf-8"))
    report = saved["report"]
    if (saved["sha256"] != hashlib.sha256(encode(report)).hexdigest() or
            report["version"] != VERSION or report["summary"] != summarize(report["rows"]) or
            report["orders_enabled"] is not False or report["execution_eligible"] is not False):
        raise ValueError("P2_COST_SNAPSHOT_MISSING_OR_INVALID")
    return report


def run(root, command, days=7, *, source=None, terminal_path=None, expected_server=None):
    if not (root / "pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    path = local_path(root, "data/p2/account_costs/latest.json")
    local_path(root, "data/p2/account_costs/latest.json.tmp")
    with WriterLock(local_path(root, ".secrets/p2/quotes.lock")):
        if command == "collect":
            if source is None:
                settings = load_settings(root / ".env")
                # Match the existing P2 capture/history overrides without editing
                # the shared P1 broker configuration or accepting any server.
                if terminal_path:
                    settings = replace(settings, mt5_terminal_path=Path(terminal_path))
                if expected_server:
                    settings = replace(settings, broker_server=expected_server)
                source = CostSource(settings)
            report = collect(source, days)
            atomic_json(path, {"report": report, "sha256": hashlib.sha256(encode(report)).hexdigest()})
        elif command != "check":
            raise ValueError("P2_COST_COMMAND_INVALID")
        report = verify(path)
    return {"status": "P2_COST_EVIDENCE_OK" if command == "collect" else "P2_COST_EVIDENCE_VALID",
            "requested_from": report["requested_from"], "requested_to": report["requested_to"],
            "collected_at": report["collected_at"], "pages": len(report["pages"]),
            "summary": report["summary"], "excluded": report["excluded"],
            "saved_report_verified": True, "orders_enabled": False,
            "ml_training_performed": False, "report": "data/p2/account_costs/latest.json"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("collect", "check"))
    parser.add_argument("--days", type=int, choices=range(1, 32), default=7)
    parser.add_argument("--terminal-path")
    parser.add_argument("--expected-server")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run(Path.cwd(), args.command, args.days,
                             terminal_path=args.terminal_path, expected_server=args.expected_server), indent=2))
        return 0
    except Exception as exc:
        # Never print vendor exception text, account objects or local credentials.
        code = str(exc).split(":", 1)[0]
        allowed = {"P2_MT5_CONNECTION_FAILED", "P2_MT5_IDENTITY_MISMATCH", "P2_MT5_IDENTITY_CHANGED",
                   "P2_MT5_DISCONNECTED", "P2_COST_HISTORY_UNAVAILABLE", "P2_COST_ROW_LIMIT_EXCEEDED",
                   "P2_COST_DEAL_CHANGED", "P2_COST_INVALID_DEAL", "P2_ALREADY_RUNNING",
                   "P2_COST_SNAPSHOT_MISSING_OR_INVALID", "P2_CAPTURE_CONFIG_INVALID"}
        print(code if code in allowed else "P2_COST_FAILED_PRIVATE_DETAILS_SUPPRESSED")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
