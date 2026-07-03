from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import TestCase

from tests.fixtures import OBSERVED_AT, xauusd_specification
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.simulator.baselines import (
    BaselineConfig,
    BaselineName,
    generate_baseline_plans,
)
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import TradeSide


class SimulatorBaselineTests(TestCase):
    def test_trend_signal_occurs_only_after_current_bar_closes(self) -> None:
        dataset = _dataset(
            _bar(0, "100.0", "100.2", "99.8"),
            _bar(1, "100.1", "100.3", "99.9"),
            _bar(2, "100.2", "100.4", "100.0"),
            _bar(3, "100.8", "101.0", "100.1"),
        )

        plans = generate_baseline_plans(dataset, BaselineName.TREND, _config(3))

        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0].side, TradeSide.LONG)
        self.assertEqual(plans[0].signal_time, OBSERVED_AT + timedelta(minutes=4))

    def test_breakout_and_mean_reversion_take_opposite_sides(self) -> None:
        dataset = _dataset(
            _bar(0, "100.0", "100.2", "99.8"),
            _bar(1, "100.1", "100.3", "99.9"),
            _bar(2, "100.2", "100.4", "100.0"),
            _bar(3, "101.0", "101.2", "100.5"),
        )

        breakout = generate_baseline_plans(dataset, BaselineName.BREAKOUT, _config(3))
        mean_reversion = generate_baseline_plans(
            dataset,
            BaselineName.MEAN_REVERSION,
            _config(3),
        )

        self.assertEqual(breakout[0].side, TradeSide.LONG)
        self.assertEqual(mean_reversion[0].side, TradeSide.SHORT)

    def test_window_crossing_missing_m1_bar_is_skipped(self) -> None:
        dataset = _dataset(
            _bar(0, "100", "101", "99"),
            _bar(1, "100", "101", "99"),
            _bar(3, "102", "103", "101"),
            _bar(4, "103", "104", "102"),
        )

        plans = generate_baseline_plans(dataset, BaselineName.TREND, _config(2))

        self.assertEqual(plans, [])

    def test_no_trade_baseline_always_generates_zero_plans(self) -> None:
        dataset = _dataset(_bar(0, "100", "101", "99"))
        self.assertEqual(
            generate_baseline_plans(dataset, BaselineName.NO_TRADE, _config(2)),
            [],
        )

    def test_signal_at_dataset_end_is_not_generated(self) -> None:
        dataset = _dataset(
            _bar(0, "100.0", "100.2", "99.8"),
            _bar(1, "100.1", "100.3", "99.9"),
            _bar(2, "100.2", "100.4", "100.0"),
            _bar(3, "100.8", "101.0", "100.1"),
        )
        dataset = ReplayDataset(
            source_run_id=dataset.source_run_id,
            broker_name=dataset.broker_name,
            broker_server=dataset.broker_server,
            ticks=dataset.ticks,
            specification=dataset.specification,
            manifest_path=dataset.manifest_path,
            bars=dataset.bars,
            requested_end=OBSERVED_AT + timedelta(minutes=4),
        )

        plans = generate_baseline_plans(dataset, BaselineName.TREND, _config(3))

        self.assertEqual(plans, [])


def _config(lookback: int) -> BaselineConfig:
    return BaselineConfig(
        lookback_bars=lookback,
        decision_interval_minutes=1,
        volume=Decimal("0.01"),
        stop_distance=Decimal("1.00"),
        target_distance=Decimal("2.00"),
        latency_ms=250,
    )


def _dataset(*bars: MarketBar) -> ReplayDataset:
    return ReplayDataset(
        source_run_id="baseline-source",
        broker_name="Fake Broker",
        broker_server="Fake-Demo",
        ticks=(),
        specification=xauusd_specification(),
        manifest_path=Path("manifest.json"),
        bars=bars,
    )


def _bar(minute: int, close: str, high: str, low: str) -> MarketBar:
    close_value = Decimal(close)
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        timeframe="M1",
        start_time=OBSERVED_AT + timedelta(minutes=minute),
        retrieved_at=OBSERVED_AT + timedelta(hours=1),
        open=close_value,
        high=Decimal(high),
        low=Decimal(low),
        close=close_value,
        tick_volume=100,
        spread_points=10,
        real_volume=Decimal("0"),
    )
