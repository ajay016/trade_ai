"""Run, persist, reopen and reconcile an invented two-target replay."""

import json
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.p2.config import local_path
from trading_app.p2.shadow.replay import replay, summarize
from trading_app.p2.shadow.synthetic import assumptions, message, two_target_quotes
from trading_app.p2.signals.lifecycle import build_lifecycle, verify_saved_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal, atomic_json


def run_selftest(root):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "journal.jsonl"
        journal = Journal(path, {CHAT: PROVIDER})
        journal.commit([message(), message(2, 1.5, "TP1 HIT", 1)])
        parse_journal(journal, PROVIDER)
        lifecycle = build_lifecycle(journal, PROVIDER)
        result = replay(journal, lifecycle, two_target_quotes(), assumptions(), synthetic=True)
        journal.save_lifecycle(lifecycle | {"shadow_replay": result})
        saved = Journal(path, {}, maintenance=True)
        verify_saved_lifecycle(saved)
        state = next(iter(saved.lifecycle["shadow_replay"]["signals"].values()))
        expected = [Decimal("8.73"), Decimal("18.73")]
        if state["state"] != "SHADOW_CLOSED" or [Decimal(leg["net_usd"]) for leg in state["legs"]] != expected:
            raise ValueError("P2_SHADOW_SELFTEST_ACCOUNTING_FAILED")
        if result != saved.lifecycle["shadow_replay"]:
            raise ValueError("P2_SHADOW_SELFTEST_PERSISTENCE_FAILED")
        repeat = saved.save_lifecycle(lifecycle | {"shadow_replay": result})
        saved.purge_provider(PROVIDER)
        purged = Journal(path, {}, maintenance=True)
        if purged.rows or purged.lifecycle or repeat:
            raise ValueError("P2_SHADOW_SELFTEST_PRIVACY_OR_REPEAT_FAILED")
        report = summarize(result) | {"status": "P2_SHADOW_SYNTHETIC_OK", "invented_result": result,
                                     "hand_calculated_net_usd": "27.46", "repeat_written": repeat,
                                     "purge_invalidated_replay": True}
    destination = local_path(root, "data/p2/reports/shadow_selftest.json")
    atomic_json(destination, report)
    if json.loads(destination.read_text(encoding="utf-8")) != report:
        raise ValueError("P2_SHADOW_SELFTEST_PERSISTENCE_FAILED")
    return report


def main():
    report = run_selftest(Path.cwd().resolve())
    print(json.dumps({k: v for k, v in report.items() if k != "invented_result"}, indent=2))


if __name__ == "__main__":
    main()
