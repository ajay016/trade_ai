"""Invented chronological replay, persisted inspection and dependency-removal smoke."""

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.p2.config import local_path
from trading_app.p2.signals.lifecycle import build_lifecycle, summarize
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER, observation
from trading_app.p2.storage.journal import Journal, atomic_json, utcnow


def run_selftest():
    root = observation()
    update = replace(root, message_id=2, reply_to_message_id=1,
                     published_at=root.published_at + timedelta(seconds=1),
                     observed_at=root.observed_at + timedelta(seconds=1),
                     text="TP 1 & 2 are BOTH hit\n\n+ 60 pips profit secured as we used double lotsize\n\nMove your SL back to entry.")
    close = replace(update, message_id=3, reply_to_message_id=2,
                    published_at=update.published_at + timedelta(seconds=1),
                    observed_at=update.observed_at + timedelta(seconds=1), text="CLOSE TRADE")
    orphan = replace(close, message_id=4, reply_to_message_id=999, text="CANCEL")
    with TemporaryDirectory(prefix="p2_lifecycle_synthetic_") as temporary:
        path = Path(temporary) / "journal.jsonl"
        journal = Journal(path, {CHAT: PROVIDER})
        journal.commit([root, update, close, orphan])
        parse_journal(journal, PROVIDER)
        snapshot = build_lifecycle(journal, PROVIDER)
        assert journal.save_lifecycle(snapshot)
        reopened = Journal(path, {CHAT: PROVIDER})
        state = next(iter(reopened.lifecycle["signals"].values()))
        assert state["state"] == "PROVIDER_CLOSE_REQUESTED" and state["claimed_targets"] == [1, 2]
        assert state["requested_stop_loss"] is None
        assert not reopened.save_lifecycle(build_lifecycle(reopened, PROVIDER))
        reopened.purge_provider(PROVIDER)
        assert reopened.lifecycle is None and not reopened.rows
        assert '"signal_key"' not in path.read_text()
    return {"status": "P2_LIFECYCLE_SYNTHETIC_OK", "synthetic_only": True,
            "summary": summarize(snapshot), "saved_synthetic_snapshot": snapshot,
            "durable_replay_verified": True, "repeat_snapshot_written": False,
            "purge_invalidated_projection": True}


def main():
    report = run_selftest() | {"generated_at": utcnow().isoformat()}
    atomic_json(local_path(Path.cwd().resolve(), "data/p2/reports/lifecycle_selftest.json"), report)
    print(json.dumps({k: v for k, v in report.items() if k != "saved_synthetic_snapshot"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
