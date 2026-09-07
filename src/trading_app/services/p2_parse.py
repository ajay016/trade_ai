"""Local deterministic parsing of already-recorded data; no network imports."""

import argparse
import json
from pathlib import Path

from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow


def run(root, provider):
    if not (root / "pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    raw_path = local_path(root, "data/p2/raw/journal.jsonl")
    if not raw_path.is_file():
        raise ValueError("P2_NO_RECORDED_DATA")
    days = load_retention_days(root)
    with WriterLock(local_path(root, ".secrets/p2/process.lock")):
        journal = Journal(raw_path, {}, maintenance=True)
        expired = journal.expire(days)
        report = parse_journal(journal, provider)
        report.update({"generated_at": utcnow().isoformat(), "expired_messages": expired,
                       "report_scope": "AGGREGATE_SNAPSHOT_AT_GENERATED_AT"})
        # Only aggregate counters are exported; derived instructions remain
        # attached to the raw row and inherit its deletion/retention lifecycle.
        atomic_json(local_path(root, "data/p2/reports/parser_summary.json"), report)
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline P2 parser; stop recording first")
    parser.add_argument("--provider", required=True, choices=sorted(PROFILES))
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run(Path.cwd().resolve(), args.provider), indent=2))
        return 0
    except Exception as exc:
        candidate = str(exc).partition(":")[0]
        known = {"P2_RUN_FROM_REPOSITORY_ROOT", "P2_NO_RECORDED_DATA", "P2_ALREADY_RUNNING",
                 "P2_UNKNOWN_PROVIDER", "P2_PROVIDER_BLOCKED", "P2_RETENTION_DAYS_INVALID",
                 "P2_JOURNAL_CORRUPT", "P2_PATH_OUTSIDE_REPOSITORY", "P2_LINKED_RUNTIME_PATH",
                 "P2_PARSE_SOURCE_MISMATCH"}
        code = candidate if candidate in known else "P2_PARSE_LOCAL_FAILURE"
        print(f"{code}: see docs/p2_parser.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
