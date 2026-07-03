"""Tests for sampled read-only MT5 tick-history availability measurement."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.services.mt5_tick_history_probe import probe_tick_history


class _SampleGateway:
    def __init__(self, available_from: datetime) -> None:
        self.available_from = available_from
        self.calls = 0

    def get_symbol_specification(self, _symbol: str):
        return xauusd_specification()

    def get_ticks_range(self, symbol: str, start: datetime, end: datetime):
        self.calls += 1
        if start < self.available_from:
            return []
        return [
            HistoricalMarketTick(
                canonical_symbol=CanonicalSymbol.XAUUSD,
                broker_symbol=symbol,
                event_time=start + timedelta(seconds=index * 10),
                retrieved_at=end + timedelta(hours=1),
                bid=Decimal("2300.00") + Decimal(index) / 100,
                ask=Decimal("2300.15") + Decimal(index) / 100,
                flags=6,
            )
            for index in range(5)
        ]

    def get_latest_tick(self, _symbol: str):
        raise AssertionError("probe must not request latest ticks")

    def get_bars_range(self, *_args):
        raise AssertionError("probe must not request bars")


class TickHistoryProbeTests(TestCase):
    def test_samples_chunks_writes_metrics_and_never_bulk_downloads(self) -> None:
        with TemporaryDirectory() as name:
            settings = _settings(Path(name))
            gateway = _SampleGateway(datetime(2025, 2, 1, tzinfo=UTC))

            report_path = probe_tick_history(
                settings,
                start_date=date(2025, 1, 1),
                end_date=date(2025, 2, 28),
                probe_id="tick-probe-01",
                chunk_days=31,
                samples_per_chunk=3,
                sample_minutes=15,
                gateway=gateway,
                clock=lambda: datetime(2025, 3, 2, tzinfo=UTC),
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))

            self.assertEqual(report["summary"]["chunks"], 2)
            self.assertEqual(report["summary"]["available_chunks"], 1)
            self.assertEqual(report["summary"]["unavailable_chunks"], 1)
            self.assertEqual(report["summary"]["failed_chunks"], 0)
            self.assertEqual(report["summary"]["total_sampled_ticks"], 15)
            self.assertFalse(report["summary"]["bulk_collection_performed"])
            self.assertFalse(report["summary"]["orders_enabled"])
            self.assertEqual(report["broker_pricing_type"], "STANDARD")
            self.assertEqual(gateway.calls, 6)
            self.assertEqual(len(report["content_sha256"]), 64)
            with self.assertRaises(FileExistsError):
                probe_tick_history(
                    settings,
                    start_date=date(2025, 1, 1),
                    end_date=date(2025, 2, 28),
                    probe_id="tick-probe-01",
                    gateway=gateway,
                    clock=lambda: datetime(2025, 3, 2, tzinfo=UTC),
                )

    def test_rejects_raw_pricing_to_prevent_account_mixing(self) -> None:
        settings = _settings(Path("data"), pricing=BrokerPricingType.RAW_SPREAD)
        with self.assertRaisesRegex(ValueError, "ICMarkets Standard"):
            probe_tick_history(
                settings,
                start_date=date(2025, 1, 1),
                end_date=date(2025, 1, 2),
                probe_id="wrong-pricing",
                gateway=_SampleGateway(datetime(2025, 1, 1, tzinfo=UTC)),
                clock=lambda: datetime(2025, 2, 1, tzinfo=UTC),
            )


def _settings(
    data_dir: Path,
    *,
    pricing: BrokerPricingType = BrokerPricingType.STANDARD,
) -> Settings:
    return Settings(
        broker_name="ICMarkets",
        broker_server="ICMarkets-Demo",
        broker_symbol="XAUUSD",
        broker_pricing_type=pricing,
        data_dir=data_dir,
        mt5_history_time_offset_hours=3,
        mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
    )
