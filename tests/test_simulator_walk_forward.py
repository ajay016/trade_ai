from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest import TestCase

from tests.fixtures import OBSERVED_AT
from tests.test_simulator_batch import _completed_result
from trading_app.simulator.baselines import BaselineName
from trading_app.simulator.batch import summarize_batch_results
from trading_app.simulator.multi_run import (
    MultiRunBaselineEvaluation,
    MultiRunBaselineReport,
    RunBaselineEvaluation,
)
from trading_app.simulator.walk_forward import (
    WalkForwardConfig,
    build_walk_forward_report,
)


class SimulatorWalkForwardTests(TestCase):
    def test_selects_using_training_only_with_no_trade_fallback(self) -> None:
        source = _losing_training_report()

        report = build_walk_forward_report(
            source,
            WalkForwardConfig(
                minimum_training_runs=3,
                validation_runs=1,
                test_runs=1,
                selection_cost_multiplier=Decimal("2"),
            ),
        )

        fold = report.folds[0]
        self.assertEqual(fold.selected_baseline, BaselineName.NO_TRADE)
        self.assertEqual(fold.training_run_ids, source.source_run_ids[:3])
        self.assertEqual(fold.validation_run_ids, source.source_run_ids[3:4])
        self.assertEqual(fold.test_run_ids, source.source_run_ids[4:5])
        self.assertEqual(fold.test_summary.total_net_pnl, Decimal("0"))

    def test_requires_enough_runs_for_declared_fold(self) -> None:
        source = _losing_training_report()
        shortened = MultiRunBaselineReport(
            research_id=source.research_id,
            broker_name=source.broker_name,
            broker_server=source.broker_server,
            broker_symbol=source.broker_symbol,
            source_run_ids=source.source_run_ids[:4],
            evaluations=tuple(
                MultiRunBaselineEvaluation(
                    baseline=evaluation.baseline,
                    generated_plan_count=evaluation.generated_plan_count,
                    runs=evaluation.runs[:4],
                    aggregate_scenarios=evaluation.aggregate_scenarios,
                )
                for evaluation in source.evaluations
            ),
        )

        with self.assertRaisesRegex(ValueError, "at least 5 runs"):
            build_walk_forward_report(
                shortened,
                WalkForwardConfig(3, 1, 1, Decimal("2")),
            )


def _losing_training_report() -> MultiRunBaselineReport:
    run_ids = tuple(f"run-{index}" for index in range(1, 6))
    evaluations = []
    for baseline in BaselineName:
        runs = []
        all_results = []
        for index, run_id in enumerate(run_ids):
            if baseline == BaselineName.NO_TRADE:
                results = ()
            else:
                pnl = Decimal("-1")
                if index == 4 and baseline == BaselineName.BREAKOUT:
                    pnl = Decimal("100")
                results = (_completed_result(f"{baseline.value}-{run_id}", pnl),)
            all_results.extend(results)
            start = datetime(2026, 6, 20 + index, 9, 0, tzinfo=UTC)
            runs.append(
                RunBaselineEvaluation(
                    source_run_id=run_id,
                    requested_start=start,
                    requested_end=start + timedelta(hours=1),
                    generated_plan_count=len(results),
                    scenarios=(
                        summarize_batch_results(results, cost_multiplier=Decimal("2")),
                    ),
                )
            )
        evaluations.append(
            MultiRunBaselineEvaluation(
                baseline=baseline,
                generated_plan_count=len(all_results),
                runs=tuple(runs),
                aggregate_scenarios=(
                    summarize_batch_results(all_results, cost_multiplier=Decimal("2")),
                ),
            )
        )
    return MultiRunBaselineReport(
        research_id="source-report",
        broker_name="Fake Broker",
        broker_server="Fake-Demo",
        broker_symbol="XAUUSD",
        source_run_ids=run_ids,
        evaluations=tuple(evaluations),
    )
