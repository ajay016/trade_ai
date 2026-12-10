"""Tests for the multi-timeframe context dataset builder."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from trading_app.config import HistoryOffsetMode, Settings
from trading_app.data_storage.bar_history import (
    prepare_dataset_request,
    summarize_bar_chunk,
    write_bar_chunk,
)
from trading_app.research.multitimeframe_context import (
    MultiTimeframeSeries,
    generate_multitimeframe_context_rows,
)
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.services.multitimeframe_context_dataset import (
    build_multitimeframe_context_dataset,
)

START = datetime(2025, 6, 23, 8, 0, tzinfo=UTC)


class MultiTimeframeContextRowTests(TestCase):
    def test_future_bar_change_cannot_change_past_context_row(self) -> None:
        original = [_bar(index, close=Decimal("2330.00") + Decimal(index) / 100) for index in range(8)]
        changed = list(original)
        changed[7] = _bar(7, close=Decimal("2400.00"), high=Decimal("2401.00"))

        original_rows = list(
            generate_multitimeframe_context_rows(
                _series(original),
                timeframes=("M5",),
            )
        )
        changed_rows = list(
            generate_multitimeframe_context_rows(
                _series(changed),
                timeframes=("M5",),
            )
        )

        self.assertEqual(original_rows[5], changed_rows[5])
        self.assertNotEqual(original_rows[7], changed_rows[7])

    def test_d1_context_is_degraded_until_full_contiguous_day_exists(self) -> None:
        rows = [_bar(index) for index in range(60)]
        context_rows = list(
            generate_multitimeframe_context_rows(
                _series(rows),
                timeframes=("M5", "D1"),
            )
        )

        final = context_rows[-1]

        self.assertEqual(final["quality_state"], "DEGRADED")
        self.assertIsNotNone(final["features"]["m5_return"])
        self.assertIsNone(final["features"]["d1_return"])
        self.assertEqual(
            final["missing_feature_reasons"],
            {"d1_contiguous_history_missing": 1},
        )

    def test_d1_context_uses_active_m1_bars_after_daily_window_exists(self) -> None:
        rows = [_bar(index) for index in range(1440)]
        context_rows = list(
            generate_multitimeframe_context_rows(
                _series(rows),
                timeframes=("M5", "D1"),
            )
        )

        final = context_rows[-1]

        self.assertEqual(final["quality_state"], "OK")
        self.assertIsNotNone(final["features"]["m5_return"])
        self.assertIsNotNone(final["features"]["d1_return"])


class MultiTimeframeContextServiceTests(TestCase):
    def test_writes_context_dataset_without_training_or_orders(self) -> None:
        with TemporaryDirectory() as name:
            data_dir = Path(name)
            settings = Settings(
                broker_name="ICMarkets",
                broker_server="ICMarkets-Demo",
                data_dir=data_dir,
                mt5_history_time_offset_hours=3,
                mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
            )
            source = _write_source(data_dir, [_bar(index) for index in range(90)])

            manifest_path = build_multitimeframe_context_dataset(
                settings,
                source_dataset=source,
                dataset_id="context-test-01",
                timeframes=("M5", "M15", "M30", "H1"),
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            features_path = manifest_path.parent / manifest["files"]["features"]["path"]
            with gzip.open(features_path, "rt", encoding="utf-8") as handle:
                first_row = json.loads(next(handle))

            self.assertEqual(manifest["source"], "xauusd_multitimeframe_context")
            self.assertEqual(manifest["row_count"], 90)
            self.assertIn("h1_efficiency_ratio", manifest["feature_names"])
            self.assertEqual(request["context_timeframes"], ["M5", "M15", "M30", "H1"])
            self.assertFalse(request["holdout_opened"])
            self.assertFalse(request["ml_training_performed"])
            self.assertFalse(request["orders_enabled"])
            self.assertEqual(first_row["source"], "xauusd_multitimeframe_context")
            with self.assertRaises(FileExistsError):
                build_multitimeframe_context_dataset(
                    settings,
                    source_dataset=source,
                    dataset_id="context-test-01",
                    timeframes=("M5",),
                )


def _series(rows: list[MarketBar]) -> MultiTimeframeSeries:
    return MultiTimeframeSeries.from_bars(
        rows,
        tick_size=Decimal("0.01"),
        point=Decimal("0.01"),
    )


def _bar(
    offset: int,
    *,
    open_price: Decimal = Decimal("2330.10"),
    high: Decimal = Decimal("2331.00"),
    low: Decimal = Decimal("2329.80"),
    close: Decimal = Decimal("2330.50"),
) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        timeframe="M1",
        start_time=START + timedelta(minutes=offset),
        retrieved_at=START + timedelta(days=1),
        open=open_price,
        high=high,
        low=low,
        close=close,
        tick_volume=100 + offset,
        spread_points=2,
        real_volume=Decimal("0"),
    )


def _write_source(data_dir: Path, bars: list[MarketBar]) -> Path:
    dataset_id = "context-source"
    request = {
        "source": "mt5_bar_history",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": "XAUUSD",
        "timeframe": "M1",
        "requested_start": START,
        "requested_end": START + timedelta(days=1),
        "chunk_days": 1,
        "history_time_offset_hours": 3,
        "history_time_offset_mode": "ICMARKETS_US_DST",
    }
    root = prepare_dataset_request(data_dir=data_dir, dataset_id=dataset_id, request=request)
    write_bar_chunk(
        dataset_root=root,
        dataset_id=dataset_id,
        chunk_id="context-chunk-01",
        broker_name="ICMarkets",
        broker_server="ICMarkets-Demo",
        account_type="demo",
        bars=bars,
        quality=summarize_bar_chunk(
            bars,
            requested_start=START,
            requested_end=START + timedelta(days=1),
        ),
        requested_start=START,
        requested_end=START + timedelta(days=1),
        history_time_offset_hours=3,
        history_time_offset_mode="ICMARKETS_US_DST",
        specification=xauusd_specification(),
    )
    return root
