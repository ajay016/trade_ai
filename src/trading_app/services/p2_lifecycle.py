"""Offline causal provider-instruction replay; uses no broker or network client."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.signals.lifecycle import build_lifecycle, summarize, verify_saved_lifecycle
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow


def run(root, provider, as_of=None):
    if not (root / "pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    path = local_path(root, "data/p2/raw/journal.jsonl")
    if not path.is_file():
        raise ValueError("P2_NO_RECORDED_DATA")
    if as_of is not None and as_of.utcoffset() is None:
        raise ValueError("P2_AS_OF_REQUIRES_TIMEZONE")
    with WriterLock(local_path(root, ".secrets/p2/process.lock")):
        journal = Journal(path, {}, maintenance=True)
        expired = journal.expire(load_retention_days(root))
        parse_report = parse_journal(journal, provider)
        snapshot = build_lifecycle(journal, provider, as_of)
        written = journal.save_lifecycle(snapshot)
        # Reopen durable bytes while still holding the writer lock, so success
        # verifies persisted output rather than only the in-memory calculation.
        verification = verify_saved_lifecycle(Journal(path, {}, maintenance=True))
        report = summarize(snapshot) | {"snapshot_written": written, "expired_messages": expired,
                                      "saved_verification": verification,
                                      "parse_results_written": parse_report["results_written"],
                                      "generated_at": utcnow().isoformat()}
        atomic_json(local_path(root, "data/p2/reports/lifecycle_summary.json"), report)
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline P2 lifecycle; stop the recorder first")
    parser.add_argument("--provider", required=True, choices=sorted(PROFILES))
    parser.add_argument("--as-of", help="Optional ISO timestamp with timezone; default last saved receipt")
    args = parser.parse_args(argv)
    try:
        try:
            cutoff = datetime.fromisoformat(args.as_of) if args.as_of else None
        except ValueError:
            raise ValueError("P2_AS_OF_INVALID") from None
        print(json.dumps(run(Path.cwd().resolve(), args.provider, cutoff), indent=2))
        return 0
    except Exception as error:
        code = str(error).partition(":")[0]
        known = {"P2_RUN_FROM_REPOSITORY_ROOT", "P2_NO_RECORDED_DATA", "P2_ALREADY_RUNNING",
                 "P2_PROVIDER_BLOCKED", "P2_UNKNOWN_PROVIDER", "P2_RETENTION_DAYS_INVALID",
                 "P2_AS_OF_INVALID", "P2_AS_OF_REQUIRES_TIMEZONE", "P2_PARSE_REQUIRED",
                 "P2_LIFECYCLE_SOURCE_MISMATCH", "P2_JOURNAL_CORRUPT",
                 "P2_LIFECYCLE_VERIFICATION_FAILED",
                 "P2_PATH_OUTSIDE_REPOSITORY", "P2_LINKED_RUNTIME_PATH"}
        print(f"{code if code in known else 'P2_LIFECYCLE_LOCAL_FAILURE'}: see docs/p2_lifecycle.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
