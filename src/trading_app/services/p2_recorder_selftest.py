"""Measure the local recorder with synthetic messages; no .env, sessions or network."""

import asyncio
import json
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.p2.recorder import Recorder
from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from trading_app.p2.storage.journal import Journal
from trading_app.p2.telegram_gateway.fake_recorder import FakeRecorderSource
from trading_app.p2.telegram_gateway.recorder_source import HistoryPage, RetryableSourceError


async def run_selftest():
    started = time.perf_counter()
    now = datetime.now(UTC)
    chat = -1000000000042
    providers = {chat: "synthetic_gold"}
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    base = MessageObservation(
        transport="synthetic", chat_id=chat, message_id=42, kind=MessageEventKind.NEW,
        capture_mode=CaptureMode.BACKFILL, observed_at=now,
        published_at=now - timedelta(days=10), text="SYNTHETIC GOLD entry 3000 SL 2990 TP 3020")
    with TemporaryDirectory(prefix="p2-offline-") as temp:
        root = Path(temp)
        journal = Journal(root / "journal.jsonl", providers)
        source = FakeRecorderSource(
            {(chat, 0): HistoryPage((base,), 42, False)},
            batches=[(replace(base, capture_mode=CaptureMode.LIVE),
                      replace(base, kind=MessageEventKind.EDIT, edited_at=now, text="SYNTHETIC SL 2995"),
                      replace(base, chat_id=chat - 1))],
            failures=[RetryableSourceError("RATE_LIMITED", 3)],
        )
        recorder = Recorder(source, journal, root / "status.json", 7, sleep=sleep)
        await recorder.run(history_pages=1, history_only=True)
        before = len(journal.rows)
        replay = Journal(root / "journal.jsonl", providers)
        if before != 2 or len(replay.rows) != 2 or recorder.duplicates != 1 or recorder.filtered != 1:
            raise RuntimeError("P2_OFFLINE_RECORDER_SELFTEST_FAILED")
        replay.commit([replace(base, kind=MessageEventKind.DELETE, text=None)])
        if replay.rows or "SYNTHETIC" in replay.path.read_text():
            raise RuntimeError("P2_OFFLINE_PRIVACY_SELFTEST_FAILED")
        # Small measured persistence workload, explicitly not a Telegram throughput claim.
        bench = Journal(root / "benchmark.jsonl", providers)
        bench_start = time.perf_counter()
        for page in range(10):
            bench.commit([replace(base, message_id=1000 + page * 100 + i) for i in range(100)])
        bench_seconds = time.perf_counter() - bench_start
        if len(Journal(bench.path, providers).rows) != 1000:
            raise RuntimeError("P2_OFFLINE_DURABILITY_SELFTEST_FAILED")
        result = {"status": "P2_RECORDER_OFFLINE_OK", "revisions_before_delete": before,
                  "retained_after_delete": len(replay.rows), "duplicate_deliveries": recorder.duplicates,
                  "filtered_deliveries": recorder.filtered, "fake_reconnects": recorder.reconnects,
                  "fake_wait_seconds": sum(waits) - 1,
                  "synthetic_benchmark_revisions": 1000, "synthetic_benchmark_commits": 10,
                  "synthetic_write_seconds": round(bench_seconds, 4),
                  "synthetic_journal_bytes": bench.path.stat().st_size,
                  "elapsed_seconds": round(time.perf_counter() - started, 4),
                  "telegram_connected": False, "mt5_connected": False,
                  "orders_enabled": False, "ml_training_performed": False}
    return result


def main():
    print(json.dumps(asyncio.run(run_selftest()), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
