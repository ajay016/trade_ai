"""Invented paired-capture storage checks; no MT5 or Telegram connection."""

from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from trading_app.p2.shadow.quote_capture import capture, materialize
from trading_app.p2.shadow.synthetic import NOW
from trading_app.p2.storage.journal import atomic_json


class FakeClock:
    def __init__(self):
        self.seconds = 0.0

    def now(self):
        return NOW + timedelta(seconds=self.seconds)

    def sleep(self, seconds):
        self.seconds += seconds


class FakeQuoteSource:
    synthetic = True

    def __init__(self, clock):
        self.clock, self.closed, self.calls = clock, False, 0

    def initialize(self):
        self.closed = False

    def close(self):
        self.closed = True

    def specification(self):
        return {"observed_at": self.clock.now().isoformat(), "broker": "ICMarkets", "symbol": "XAUUSD",
                "contract_size": "100", "volume_min": "0.01", "volume_max": "100", "volume_step": "0.01",
                "stops_distance": "0.1", "freeze_distance": "0.1", "trade_enabled": True,
                "commission_per_lot_per_side": None}

    def poll(self):
        self.calls += 1
        # First two polls deliberately see the same source quote with later receipt.
        source = NOW + timedelta(seconds=max(0, self.calls - 2))
        return {"received_at": self.clock.now().isoformat(), "event_at": source.isoformat(),
                "raw_time_msc": int(source.timestamp() * 1000), "raw_time_seconds": int(source.timestamp()),
                "bid": "3000", "ask": "3001", "quality": "OK"}


def run_selftest(root):
    clock = FakeClock()
    source = FakeQuoteSource(clock)
    with TemporaryDirectory() as temp:
        market = Path(temp)
        result = capture(source, market, seconds=4, interval=1, stop=Event(), clock=clock.now,
                         monotonic=lambda: clock.seconds, sleep=clock.sleep)
        directory = market / result["run_id"]
        saved = materialize(directory)
        template = json.loads((directory / "replay_assumptions.template.json").read_text())
        if (saved != result or saved["samples"] != 4 or saved["distinct_quotes"] != 3 or
                saved["duplicate_snapshots"] != 1 or template["commission_per_lot_per_side"] is not None or
                not source.closed):
            raise ValueError("P2_CAPTURE_SELFTEST_FAILED")
        report = {"status": "P2_CAPTURE_SYNTHETIC_OK", "samples": 4, "distinct_quotes": 3,
                  "duplicate_snapshots": 1, "saved_rebuild_identical": True,
                  "invented_quote_export": [json.loads(line) for line in (directory / "quotes.jsonl").read_text().splitlines()],
                  "commission_invented": False, "orders_enabled": False}
    atomic_json(root / "data/p2/reports/capture_selftest.json", report)
    return report


def main():
    report = run_selftest(Path.cwd().resolve())
    print(json.dumps({k: v for k, v in report.items() if k != "invented_quote_export"}, indent=2))


if __name__ == "__main__":
    main()
