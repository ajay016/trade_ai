"""Local P2 replay CLI: optional explicit quote/scenario files; no connections."""

import argparse
import json
from pathlib import Path

from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.shadow.inputs import load_inputs
from trading_app.p2.shadow.replay import replay, summarize
from trading_app.p2.signals.lifecycle import build_lifecycle, verify_saved_lifecycle
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow


def market_path(root, value):
    path = local_path(root, value)
    if not path.resolve().is_relative_to((root / "data/p2/market").resolve()):
        raise ValueError("P2_REPLAY_INPUT_OUTSIDE_MARKET_DIRECTORY")
    return path


def run(root, provider, quotes_file=None, assumptions_file=None):
    if not (root / "pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    path = local_path(root, "data/p2/raw/journal.jsonl")
    if not path.is_file():
        raise ValueError("P2_NO_RECORDED_DATA")
    if bool(quotes_file) != bool(assumptions_file):
        raise ValueError("P2_REPLAY_QUOTES_AND_ASSUMPTIONS_TOGETHER")
    quotes, assumptions = (load_inputs(market_path(root, quotes_file), market_path(root, assumptions_file))
                           if quotes_file else ([], None))
    with WriterLock(local_path(root, ".secrets/p2/process.lock")):
        journal = Journal(path, {}, maintenance=True)
        expired = journal.expire(load_retention_days(root))
        parsed = parse_journal(journal, provider)
        lifecycle = build_lifecycle(journal, provider)
        result = replay(journal, lifecycle, quotes, assumptions)
        # Keep private derived prices within the existing privacy-invalidated
        # projection. No detached per-message/P&L export survives a source purge.
        written = journal.save_lifecycle(lifecycle | {"shadow_replay": result})
        saved = Journal(path, {}, maintenance=True)
        verification = verify_saved_lifecycle(saved)
        stored = saved.lifecycle.get("shadow_replay")
        if stored != result or replay(saved, lifecycle, quotes, assumptions) != stored:
            raise ValueError("P2_REPLAY_SAVED_VERIFICATION_FAILED")
        report = summarize(stored) | {"snapshot_written": written, "expired_messages": expired,
                                     "parse_results_written": parsed["results_written"],
                                     "saved_verification": verification,
                                     "saved_replay_verified": True, "generated_at": utcnow().isoformat(),
                                     "price_input_status": "SUPPLIED" if quotes_file else "NOT_SUPPLIED"}
        report_path = local_path(root, "data/p2/reports/shadow_replay_summary.json")
        atomic_json(report_path, report)
        if json.loads(report_path.read_text(encoding="utf-8")) != report:
            raise ValueError("P2_REPLAY_SAVED_VERIFICATION_FAILED")
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline P2 bid/ask replay; stop the recorder first")
    parser.add_argument("--provider", required=True, choices=sorted(PROFILES))
    parser.add_argument("--quotes", help="Normalized JSONL under data/p2/market; omit for eligibility audit")
    parser.add_argument("--assumptions", help="Explicit scenario JSON under data/p2/market; required with quotes")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run(Path.cwd().resolve(), args.provider, args.quotes, args.assumptions), indent=2))
        return 0
    except Exception as error:
        code = str(error).partition(":")[0]
        # Only literal internal error tokens can reach routine output.
        import re
        if not re.fullmatch(r"P2_[A-Z_]{1,70}", code):
            code = "P2_SHADOW_LOCAL_FAILURE"
        print(f"{code}: see docs/p2_shadow_replay.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
