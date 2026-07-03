from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import TestCase

from tests.fixtures import OBSERVED_AT, xauusd_specification
from tests.test_simulator_engine import _tick
from trading_app.simulator.batch import simulate_batch, summarize_batch_results
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import (
    ExitReason,
    SimulationCosts,
    SimulationResult,
    SimulationStatus,
    TradePlan,
    TradeSide,
)


class SimulatorBatchTests(TestCase):
    def test_empty_no_trade_summary_has_zero_metrics(self) -> None:
        summary = summarize_batch_results((), cost_multiplier=Decimal("1"))

        self.assertEqual(summary.total_plans, 0)
        self.assertEqual(summary.total_net_pnl, Decimal("0"))
        self.assertIsNone(summary.expectancy)
        self.assertIsNone(summary.profit_factor)

    def test_calculates_expectancy_profit_factor_and_drawdown(self) -> None:
        results = tuple(
            _completed_result(f"result-{index}", pnl)
            for index, pnl in enumerate(
                (Decimal("2"), Decimal("-1"), Decimal("3"), Decimal("-4")),
                1,
            )
        )

        summary = summarize_batch_results(results, cost_multiplier=Decimal("1"))

        self.assertEqual(summary.wins, 2)
        self.assertEqual(summary.losses, 2)
        self.assertEqual(summary.total_net_pnl, Decimal("0"))
        self.assertEqual(summary.expectancy, Decimal("0"))
        self.assertEqual(summary.profit_factor, Decimal("1"))
        self.assertEqual(summary.max_drawdown, Decimal("4"))

    def test_replays_every_plan_under_each_cost_multiplier(self) -> None:
        dataset = ReplayDataset(
            source_run_id="batch-source",
            broker_name="Fake Broker",
            broker_server="Fake-Demo",
            ticks=(
                _tick("100.00", "100.10", 0),
                _tick("100.30", "100.40", 1),
            ),
            specification=xauusd_specification(),
            manifest_path=Path("manifest.json"),
        )
        plan = TradePlan(
            simulation_id="batch-plan-1",
            source_run_id="batch-source",
            signal_time=OBSERVED_AT,
            side=TradeSide.LONG,
            volume=Decimal("0.01"),
            stop_distance=Decimal("0.20"),
            target_distance=Decimal("0.20"),
        )

        report = simulate_batch(
            dataset,
            [plan],
            batch_id="batch-1",
            base_costs=SimulationCosts(
                slippage_points=Decimal("1"),
                commission_per_lot_per_side=Decimal("1"),
            ),
            cost_multipliers=(Decimal("1"), Decimal("2")),
        )

        self.assertEqual(len(report.scenarios), 2)
        self.assertEqual(report.scenarios[0].completed, 1)
        self.assertLess(
            report.scenarios[1].total_net_pnl,
            report.scenarios[0].total_net_pnl,
        )


def _completed_result(simulation_id: str, pnl: Decimal) -> SimulationResult:
    return SimulationResult(
        simulation_id=simulation_id,
        source_run_id="source",
        status=SimulationStatus.COMPLETED,
        exit_reason=ExitReason.TARGET if pnl > 0 else ExitReason.STOP,
        side=TradeSide.LONG,
        signal_time=OBSERVED_AT,
        volume=Decimal("0.01"),
        ticks_processed=2,
        entry_time=OBSERVED_AT,
        exit_time=OBSERVED_AT + timedelta(seconds=1),
        entry_price=Decimal("100"),
        exit_price=Decimal("100"),
        gross_pnl=pnl,
        commission=Decimal("0"),
        net_pnl=pnl,
        mfe_price=max(Decimal("0"), pnl),
        mae_price=min(Decimal("0"), pnl),
    )
