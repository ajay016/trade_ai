from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import TestCase

from tests.fixtures import OBSERVED_AT, xauusd_specification
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.simulator.engine import simulate_trade
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import (
    ExitReason,
    SimulationCosts,
    SimulationStatus,
    TradePlan,
    TradeSide,
)


class SimulatorEngineTests(TestCase):
    def test_long_uses_ask_entry_bid_target_and_broker_tick_value(self) -> None:
        dataset = _dataset(
            _tick("100.00", "100.10", 0),
            _tick("100.30", "100.40", 1),
        )
        plan = _plan(side=TradeSide.LONG, stop="0.20", target="0.20")

        result = simulate_trade(
            dataset,
            plan,
            SimulationCosts(commission_per_lot_per_side=Decimal("3.5")),
        )

        self.assertEqual(result.status, SimulationStatus.COMPLETED)
        self.assertEqual(result.exit_reason, ExitReason.TARGET)
        self.assertEqual(result.entry_price, Decimal("100.10"))
        self.assertEqual(result.exit_price, Decimal("100.30"))
        self.assertEqual(result.gross_pnl, Decimal("0.20"))
        self.assertEqual(result.commission, Decimal("0.070"))
        self.assertEqual(result.net_pnl, Decimal("0.130"))

    def test_short_gap_through_stop_uses_current_ask(self) -> None:
        dataset = _dataset(
            _tick("100.00", "100.10", 0),
            _tick("100.20", "100.30", 1),
        )

        result = simulate_trade(
            dataset,
            _plan(side=TradeSide.SHORT, stop="0.20", target="0.50"),
        )

        self.assertEqual(result.exit_reason, ExitReason.STOP)
        self.assertEqual(result.entry_price, Decimal("100.00"))
        self.assertEqual(result.exit_price, Decimal("100.30"))
        self.assertEqual(result.gross_pnl, Decimal("-0.30"))

    def test_latency_waits_for_first_eligible_quote(self) -> None:
        dataset = _dataset(
            _tick("100.00", "100.10", 0),
            _tick("100.10", "100.20", 1),
            _tick("100.20", "100.30", 2),
        )
        plan = TradePlan(
            simulation_id="latency-test",
            source_run_id="fixture-run",
            signal_time=OBSERVED_AT,
            side=TradeSide.LONG,
            volume=Decimal("0.01"),
            stop_distance=Decimal("1.00"),
            target_distance=Decimal("1.00"),
            latency_ms=1500,
        )

        result = simulate_trade(dataset, plan)

        self.assertEqual(result.entry_time, OBSERVED_AT + timedelta(seconds=2))
        self.assertEqual(result.actual_entry_latency_ms, 2000)

    def test_open_position_is_censored_across_untrusted_quote_gap(self) -> None:
        dataset = _dataset(
            _tick("100.00", "100.10", 0),
            _tick("101.00", "101.10", 10),
        )

        result = simulate_trade(
            dataset,
            _plan(side=TradeSide.LONG, stop="2.00", target="2.00"),
            SimulationCosts(max_quote_gap_seconds=Decimal("5")),
        )

        self.assertEqual(result.status, SimulationStatus.CENSORED)
        self.assertEqual(result.exit_reason, ExitReason.DATA_GAP)
        self.assertIsNone(result.net_pnl)
        self.assertEqual(result.observed_gap_seconds, Decimal("10.0"))

    def test_rejects_volume_not_aligned_to_broker_step(self) -> None:
        dataset = _dataset(_tick("100.00", "100.10", 0))
        plan = TradePlan(
            simulation_id="bad-volume",
            source_run_id="fixture-run",
            signal_time=OBSERVED_AT,
            side=TradeSide.LONG,
            volume=Decimal("0.015"),
            stop_distance=Decimal("1.00"),
            target_distance=Decimal("1.00"),
        )

        with self.assertRaisesRegex(ValueError, "volume_step"):
            simulate_trade(dataset, plan)


def _plan(*, side: TradeSide, stop: str, target: str) -> TradePlan:
    return TradePlan(
        simulation_id="fixture-simulation",
        source_run_id="fixture-run",
        signal_time=OBSERVED_AT,
        side=side,
        volume=Decimal("0.01"),
        stop_distance=Decimal(stop),
        target_distance=Decimal(target),
    )


def _dataset(*ticks: HistoricalMarketTick) -> ReplayDataset:
    return ReplayDataset(
        source_run_id="fixture-run",
        broker_name="Fake Broker",
        broker_server="Fake-Demo",
        ticks=ticks,
        specification=xauusd_specification(),
        manifest_path=Path("fixture-manifest.json"),
    )


def _tick(bid: str, ask: str, offset_seconds: int) -> HistoricalMarketTick:
    event_time = OBSERVED_AT + timedelta(seconds=offset_seconds)
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        event_time=event_time,
        retrieved_at=OBSERVED_AT + timedelta(hours=1),
        bid=Decimal(bid),
        ask=Decimal(ask),
    )
