"""Tests for resumable, compressed, read-only MT5 tick collection."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.services.mt5_tick_history_collect import collect_tick_history
from trading_app.services.mt5_tick_time_audit import _content_hash


class _Gateway:
    def __init__(self, rows: list[HistoricalMarketTick]) -> None:
        self.rows = rows
        self.range_calls = 0

    def get_symbol_specification(self, _symbol: str):
        return xauusd_specification()

    def get_ticks_range(self, _symbol: str, start: datetime, end: datetime):
        self.range_calls += 1
        return [row for row in self.rows if start <= row.event_time < end]

    def get_latest_tick(self, _symbol: str):
        raise AssertionError("historical collector must not request a latest tick")

    def get_bars_range(self, *_args):
        raise AssertionError("historical collector must not request bars")


class TickHistoryCollectionTests(TestCase):
    def test_writes_gzip_chunk_skips_weekend_and_resumes_after_hash_verification(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            settings = _settings(root)
            audit = _audit(root)
            start = datetime(2026, 7, 3, 12, tzinfo=UTC)  # Friday
            gateway = _Gateway([_tick(start), _tick(start + timedelta(seconds=1))])

            first = collect_tick_history(
                settings, start_date=date(2026, 7, 3), end_date=date(2026, 7, 5),
                dataset_id="ticks-01", timestamp_audit=audit, gateway=gateway,
            )
            self.assertEqual(first["summary"]["WRITTEN"], 1)
            self.assertEqual(first["summary"]["SKIPPED_WEEKEND"], 2)
            self.assertFalse(first["orders_enabled"])
            data = root / "raw/mt5/xauusd/tick_history/icmarkets-icmarkets-demo-xauusd/ticks-01/chunks/2026-07-03/ticks.jsonl.gz"
            with gzip.open(data, "rt", encoding="utf-8") as handle:
                self.assertEqual(len(handle.readlines()), 2)

            second = collect_tick_history(
                settings, start_date=date(2026, 7, 3), end_date=date(2026, 7, 5),
                dataset_id="ticks-01", timestamp_audit=audit, gateway=gateway,
            )
            self.assertEqual(second["summary"]["SKIPPED_EXISTING"], 1)
            self.assertEqual(gateway.range_calls, 1)

    def test_rejects_tampered_timestamp_audit(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            audit = _audit(root)
            payload = json.loads(audit.read_text(encoding="utf-8"))
            payload["broker_symbol"] = "XAUUSDm"
            audit.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                collect_tick_history(
                    _settings(root), start_date=date(2026, 7, 3), end_date=date(2026, 7, 3),
                    dataset_id="ticks-02", timestamp_audit=audit, gateway=_Gateway([]),
                )


def _settings(root: Path) -> Settings:
    return Settings(
        broker_name="ICMarkets", broker_server="ICMarkets-Demo", broker_symbol="XAUUSD",
        account_type="demo", broker_pricing_type=BrokerPricingType.STANDARD,
        data_dir=root, allow_real_mt5=True,
        mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
    )


def _audit(root: Path) -> Path:
    payload = {
        "source": "mt5_tick_timestamp_normalization_audit",
        "broker_name": "ICMarkets", "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD", "broker_pricing_type": "STANDARD",
        "summary": {"selected_tick_time_rule": "BROKER_SEASONAL_OFFSET", "safe_for_bulk_collection": True},
    }
    payload["content_sha256"] = _content_hash(payload)
    path = root / "audit.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _tick(event_time: datetime) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD, broker_symbol="XAUUSD",
        event_time=event_time, retrieved_at=event_time + timedelta(days=1),
        bid=Decimal("3300.00"), ask=Decimal("3300.10"), flags=6,
    )
