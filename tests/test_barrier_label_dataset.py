"""Tests for first-barrier labels and immutable barrier-label storage."""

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
from trading_app.research.barrier_labels import (
    BarrierCandidate,
    BarrierOutcome,
    generate_barrier_label_rows,
)
from trading_app.research.path_labels import LabelCostAssumptions, M1BarSeries
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.services.barrier_label_dataset import build_barrier_label_dataset

START = datetime(2025, 6, 23, 8, 0, tzinfo=UTC)
CANDIDATE = BarrierCandidate(
    candidate_id="test_stop1_target1_h3",
    lookback_minutes=3,
    stop_range_multiplier=Decimal("1"),
    target_range_multiplier=Decimal("1"),
    max_horizon_minutes=3,
)


class BarrierLabelTests(TestCase):
    def test_long_target_and_short_stop_are_first_barrier_outcomes(self) -> None:
        rows = [
            _bar(0, high="101", low="99", close="100"),
            _bar(1, high="101", low="99", close="100"),
            _bar(2, high="101", low="99", close="100"),
            _bar(3, open_price="100", high="103", low="99", close="102"),
            _bar(4, open_price="102", high="102", low="102", close="102"),
            _bar(5, open_price="102", high="102", low="102", close="102"),
        ]

        label = list(
            generate_barrier_label_rows(
                _series(rows),
                costs=_costs(),
                candidates=(CANDIDATE,),
            )
        )[2]

        self.assertEqual(label["censor_reason"], "COMPLETE")
        self.assertEqual(label["stop_distance_ticks"], 2)
        self.assertEqual(label["target_distance_ticks"], 2)
        self.assertEqual(label["long"]["outcome"], BarrierOutcome.TARGET_FIRST.value)
        self.assertEqual(label["long"]["net_price_ticks"], "2")
        self.assertEqual(label["short"]["outcome"], BarrierOutcome.STOP_FIRST.value)
        self.assertEqual(label["short"]["net_price_ticks"], "-2")
        self.assertEqual(label["best_action"], "GOOD_LONG")

    def test_same_bar_stop_and_target_touch_is_ambiguous(self) -> None:
        rows = [
            _bar(0, high="101", low="99", close="100"),
            _bar(1, high="101", low="99", close="100"),
            _bar(2, high="101", low="99", close="100"),
            _bar(3, open_price="100", high="103", low="97", close="100"),
            _bar(4),
            _bar(5),
        ]

        label = list(
            generate_barrier_label_rows(
                _series(rows),
                costs=_costs(),
                candidates=(CANDIDATE,),
            )
        )[2]

        self.assertEqual(
            label["long"]["outcome"],
            BarrierOutcome.AMBIGUOUS_SAME_BAR.value,
        )
        self.assertIsNone(label["long"]["net_price_ticks"])

    def test_missing_past_window_is_censored(self) -> None:
        label = next(
            generate_barrier_label_rows(
                _series([_bar(0), _bar(1), _bar(2), _bar(3)]),
                costs=_costs(),
                candidates=(CANDIDATE,),
            )
        )

        self.assertEqual(label["censor_reason"], "PAST_WINDOW_MISSING")
        self.assertEqual(label["best_action"], "DATA_INVALID")


class BarrierLabelDatasetServiceTests(TestCase):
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
            source = _write_source(data_dir, [_bar(index) for index in range(8)])

            manifest_path = build_barrier_label_dataset(
                settings,
                source_dataset=source,
                dataset_id="barrier-test-01",
                candidates=(CANDIDATE,),
                slippage_points_per_side=Decimal("0"),
                commission_per_lot_per_side=Decimal("0"),
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            labels_path = manifest_path.parent / manifest["files"]["barrier_labels"]["path"]
            with gzip.open(labels_path, "rt", encoding="utf-8") as handle:
                labels = [json.loads(line) for line in handle]

            self.assertEqual(manifest["row_count"], 7)
            self.assertEqual(len(labels), 7)
            self.assertFalse(request["orders_enabled"])
            self.assertFalse(request["ml_training_performed"])
            self.assertIn("NO_TICK_ORDERING_INSIDE_M1", request["label_limitations"])
            with self.assertRaises(FileExistsError):
                build_barrier_label_dataset(
                    settings,
                    source_dataset=source,
                    dataset_id="barrier-test-01",
                    candidates=(CANDIDATE,),
                    commission_per_lot_per_side=Decimal("0"),
                )


def _series(rows: list[MarketBar]) -> M1BarSeries:
    return M1BarSeries.from_bars(
        rows,
        tick_size=Decimal("1"),
        point=Decimal("1"),
    )


def _costs() -> LabelCostAssumptions:
    return LabelCostAssumptions(
        point=Decimal("1"),
        tick_size=Decimal("1"),
        tick_value_per_lot=Decimal("1"),
        slippage_points_per_side=Decimal("0"),
        commission_per_lot_per_side=Decimal("0"),
    )


def _bar(
    offset: int,
    *,
    open_price: str = "100",
    high: str = "101",
    low: str = "99",
    close: str = "100",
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
        spread_points=0,
        real_volume=Decimal("0"),
    )


def _write_source(data_dir: Path, bars: list[MarketBar]) -> Path:
    dataset_id = "barrier-source"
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
        chunk_id="barrier-chunk-01",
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
