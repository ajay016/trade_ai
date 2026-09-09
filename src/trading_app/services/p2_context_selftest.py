"""Invented pre-signal measurements and saved source-invalidation check."""

from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.p2.shadow.context import build_context, summarize
from trading_app.p2.shadow.synthetic import message, quote
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal, atomic_json


def run_selftest(root):
    with TemporaryDirectory() as temp:
        path = Path(temp) / "journal.jsonl"
        journal = Journal(path, {CHAT: PROVIDER})
        journal.commit([message(), message(2, 1, "TP1 HIT", 1)])
        parse_journal(journal, PROVIDER)
        lifecycle = build_lifecycle(journal, PROVIDER)
        quotes = [quote(-4, 2999, 3001), quote(-3, 3003, 3005), quote(-2, 3001, 3003),
                  quote(-1, 3005, 3007), quote(0, 9000, 9002)]
        result = build_context(journal, lifecycle, quotes, 5, synthetic=True)
        row = next(iter(result["records"].values()))
        metrics = row["context"]["metrics"]
        if row["context"]["quote_count"] != 4 or Decimal(metrics["mid_change"]) != 6 or \
                metrics["confirmed_local_high_count"] != 1 or metrics["confirmed_local_low_count"] != 1:
            raise ValueError("P2_CONTEXT_SELFTEST_FAILED")
        journal.save_lifecycle(lifecycle | {"market_context": result})
        saved = Journal(path, {}, maintenance=True)
        if saved.lifecycle["market_context"] != result or \
                build_context(saved, lifecycle, quotes, 5, synthetic=True) != result:
            raise ValueError("P2_CONTEXT_SELFTEST_FAILED")
        saved.redact([next(iter(result["records"]))])
        if Journal(path, {}, maintenance=True).lifecycle is not None:
            raise ValueError("P2_CONTEXT_SELFTEST_FAILED")
        report = summarize(result) | {"status": "P2_CONTEXT_SYNTHETIC_OK", "invented_metrics": metrics,
                                      "saved_rebuild_identical": True, "privacy_invalidation_verified": True}
    atomic_json(root / "data/p2/reports/context_selftest.json", report)
    return report


def main():
    print(json.dumps(run_selftest(Path.cwd().resolve()), indent=2))


if __name__ == "__main__":
    main()
