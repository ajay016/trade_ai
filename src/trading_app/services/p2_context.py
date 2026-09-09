"""Offline context analysis of a verified capture and retained P2 signals."""

import argparse
import json
from pathlib import Path
import re

from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.shadow.context import build_context, summarize
from trading_app.p2.shadow.inputs import Quote
from trading_app.p2.shadow.quote_capture import materialize
from trading_app.p2.signals.lifecycle import build_lifecycle, verify_saved_lifecycle
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.services.p2_capture import selected_run


def run(root, provider, run_id, lookback_seconds):
    if not (root / "pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    if type(lookback_seconds) is not int or not 1 <= lookback_seconds <= 86400:
        raise ValueError("P2_CONTEXT_LOOKBACK_INVALID")
    path = local_path(root, "data/p2/raw/journal.jsonl")
    if not path.is_file():
        raise ValueError("P2_NO_RECORDED_DATA")
    # Same lock order as paired recording. Capture verification and source replay
    # see a stable snapshot, never an in-progress file or a concurrent privacy edit.
    with WriterLock(local_path(root, ".secrets/p2/quotes.lock")), \
            WriterLock(local_path(root, ".secrets/p2/process.lock")):
        directory = selected_run(root, run_id)
        capture = materialize(directory)
        if not capture["quotes_exported"]:
            raise ValueError("P2_CONTEXT_CAPTURE_NOT_READY")
        quotes = [Quote(**json.loads(line)) for line in (directory / "quotes.jsonl").read_text().splitlines()]
        journal = Journal(path, {}, maintenance=True)
        expired = journal.expire(load_retention_days(root))
        parsed = parse_journal(journal, provider)
        lifecycle = build_lifecycle(journal, provider)
        result = build_context(journal, lifecycle, quotes, lookback_seconds)
        result["capture_digest"] = capture["capture_digest"]
        result["capture_run_id"] = directory.name
        # Private signal-linked context lives in the existing source-invalidated
        # cache, so deletion/retention also scrubs derived levels and claim links.
        # Retain a verified existing replay only when its base lifecycle is equal.
        old = journal.lifecycle or {}
        same_base = all(old.get(k) == v for k, v in lifecycle.items())
        extra = {"shadow_replay": old["shadow_replay"]} if same_base and "shadow_replay" in old else {}
        written = journal.save_lifecycle(lifecycle | extra | {"market_context": result})
        saved = Journal(path, {}, maintenance=True)
        verification = verify_saved_lifecycle(saved)
        rebuilt = build_context(saved, lifecycle, quotes, lookback_seconds) | {
            "capture_digest": capture["capture_digest"], "capture_run_id": directory.name}
        if saved.lifecycle.get("market_context") != result or rebuilt != result:
            raise ValueError("P2_CONTEXT_SAVED_VERIFICATION_FAILED")
        report = summarize(result) | {"capture_run_id": directory.name, "snapshot_written": written,
                                      "expired_messages": expired, "parse_results_written": parsed["results_written"],
                                      "saved_verification": verification, "saved_context_verified": True,
                                      "generated_at": utcnow().isoformat()}
        output = local_path(root, "data/p2/reports/context_summary.json")
        atomic_json(output, report)
        if json.loads(output.read_text()) != report:
            raise ValueError("P2_CONTEXT_SAVED_VERIFICATION_FAILED")
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="P2 pre-signal context; offline and descriptive only")
    parser.add_argument("--provider", required=True, choices=sorted(PROFILES))
    parser.add_argument("--run-id", default="latest")
    parser.add_argument("--lookback-seconds", type=int, required=True,
                        help="Explicit descriptive window, 1..86400; not an order timeout")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run(Path.cwd().resolve(), args.provider, args.run_id, args.lookback_seconds), indent=2))
        return 0
    except Exception as error:
        code = str(error).partition(":")[0]
        if not re.fullmatch(r"P2_[A-Z0-9_]{1,70}", code):
            code = "P2_CONTEXT_LOCAL_FAILURE"
        print(f"{code}: see docs/p2_context.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
