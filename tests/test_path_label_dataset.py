"""Tests for leakage-safe bar path labels and immutable storage."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings
from trading_app.data_storage.bar_history import (
    prepare_dataset_request,
    summarize_bar_chunk,
    write_bar_chunk,
)
from trading_app.research.path_labels import (
    LabelCostAssumptions,
    M1BarSeries,
    generate_horizon_path_labels,
)
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.services.path_label_dataset import build_path_label_dataset

START = datetime(2025, 6, 23, 8, 0, tzinfo=UTC)


class PathLabelTests(TestCase):
    def test_uses_only_future_window_and_executable_side_costs(self) -> None:
        rows = [
            _bar(0, "100", "101", "99", "100"),
            _bar(1, "100", "105", "99", "104"),
            _bar(2, "104", "108", "102", "107"),
            _bar(3, "500", "600", "400", "550"),
        ]
        series = M1BarSeries.from_bars(
            rows,
            tick_size=Decimal("1"),
            point=Decimal("1"),
        )
        costs = LabelCostAssumptions(
            point=Decimal("1"),
            tick_size=Decimal("1"),
            tick_value_per_lot=Decimal("1"),
            slippage_points_per_side=Decimal("1"),
            commission_per_lot_per_side=Decimal("0"),
        )

        first = next(generate_horizon_path_labels(series, horizon_minutes=2, costs=costs))

        self.assertEqual(first["checkpoint_time"], "2025-06-23T08:01:00+00:00")
        self.assertEqual(first["censor_reason"], "COMPLETE")
        self.assertEqual(first["best_action"], "GOOD_LONG")
        self.assertEqual(first["long"]["net_price_ticks"], "3")
        self.assertEqual(first["long"]["mfe_ticks"], "5")
        self.assertEqual(first["long"]["mae_ticks"], "4")
        self.assertEqual(first["short"]["net_price_ticks"], "-11")

    def test_future_change_after_horizon_cannot_change_label(self) -> None:
        original = [_bar(index) for index in range(5)]
        changed = list(original)
        changed[4] = _bar(4, "900", "1000", "800", "950")
        costs = _costs()

        first = next(
            generate_horizon_path_labels(
                M1BarSeries.from_bars(original, tick_size=Decimal("0.01"), point=Decimal("0.01")),
                horizon_minutes=2,
                costs=costs,
            )
        )
        second = next(
            generate_horizon_path_labels(
                M1BarSeries.from_bars(changed, tick_size=Decimal("0.01"), point=Decimal("0.01")),
                horizon_minutes=2,
                costs=costs,
            )
        )

        self.assertEqual(first, second)

    def test_weekend_gap_is_censored(self) -> None:
        friday = datetime(2025, 6, 20, 20, 58, tzinfo=UTC)
        rows = [
            _bar_at(friday),
            _bar_at(friday + timedelta(minutes=1)),
            _bar_at(friday + timedelta(days=2, hours=1, minutes=2)),
            _bar_at(friday + timedelta(days=2, hours=1, minutes=3)),
        ]
        series = M1BarSeries.from_bars(
            rows,
            tick_size=Decimal("0.01"),
            point=Decimal("0.01"),
        )

        first = next(
            generate_horizon_path_labels(series, horizon_minutes=1440, costs=_costs())
        )

        self.assertEqual(first["censor_reason"], "MARKET_CLOSED")
        self.assertEqual(first["best_action"], "DATA_INVALID")

    def test_known_daily_rollover_is_recorded_but_not_treated_as_corruption(self) -> None:
        broker_midnight = datetime(2025, 6, 22, 21, 0, tzinfo=UTC)
        rows = []
        for day in range(2):
            rows.extend(
                _bar_at(broker_midnight + timedelta(days=day, minutes=minute))
                for minute in range(60, 1440)
            )
        series = M1BarSeries.from_bars(
            rows,
            tick_size=Decimal("0.01"),
            point=Decimal("0.01"),
        )

        first = next(
            generate_horizon_path_labels(series, horizon_minutes=1440, costs=_costs())
        )

        self.assertEqual(first["censor_reason"], "COMPLETE")
        self.assertEqual(first["scheduled_rollover_count"], 1)


class PathLabelDatasetServiceTests(TestCase):
    def test_writes_compressed_immutable_dataset_without_training(self) -> None:
        with TemporaryDirectory() as name:
            data_dir = Path(name)
            settings = Settings(
                broker_name="ICMarkets",
                broker_server="ICMarkets-Demo",
                data_dir=data_dir,
                mt5_history_time_offset_hours=3,
                mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
                broker_pricing_type=BrokerPricingType.STANDARD,
            )
            source = _write_source(data_dir, [_bar(index) for index in range(10)])

            manifest_path = build_path_label_dataset(
                settings,
                source_dataset=source,
                dataset_id="label-test-01",
                horizons=(2, 5),
                commission_per_lot_per_side=Decimal("0"),
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            labels_path = manifest_path.parent / manifest["files"]["2"]["path"]
            with gzip.open(labels_path, "rt", encoding="utf-8") as handle:
                labels = [json.loads(line) for line in handle]

            self.assertEqual(manifest["source_m1_bar_count"], 10)
            self.assertEqual(len(labels), 9)
            self.assertFalse(request["orders_enabled"])
            self.assertFalse(request["ml_training_performed"])
            self.assertIn("BAR_BASED_SPREAD_AND_PATH_APPROXIMATION", request["label_limitations"])
            with self.assertRaises(FileExistsError):
                build_path_label_dataset(
                    settings,
                    source_dataset=source,
                    dataset_id="label-test-01",
                    horizons=(2, 5),
                    commission_per_lot_per_side=Decimal("0"),
                )


def _costs() -> LabelCostAssumptions:
    return LabelCostAssumptions(
        point=Decimal("0.01"),
        tick_size=Decimal("0.01"),
        tick_value_per_lot=Decimal("1"),
    )


def _bar(
    offset: int,
    open_price: str = "2330.10",
    high: str = "2331.00",
    low: str = "2329.80",
    close: str = "2330.50",
) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        timeframe="M1",
        start_time=START + timedelta(minutes=offset),
        retrieved_at=START + timedelta(days=1),
        open=Decimal(open_price),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
        tick_volume=100,
        spread_points=2,
        real_volume=Decimal("0"),
    )


def _bar_at(value: datetime) -> MarketBar:
    row = _bar(0)
    return MarketBar(
        canonical_symbol=row.canonical_symbol,
        broker_symbol=row.broker_symbol,
        timeframe=row.timeframe,
        start_time=value,
        retrieved_at=value + timedelta(days=3),
        open=row.open,
        high=row.high,
        low=row.low,
        close=row.close,
        tick_volume=row.tick_volume,
        spread_points=row.spread_points,
        real_volume=row.real_volume,
    )


def _write_source(data_dir: Path, bars: list[MarketBar]) -> Path:
    dataset_id = "label-source"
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
        chunk_id="label-chunk-01",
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
