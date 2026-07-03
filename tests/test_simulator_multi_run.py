import json
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from tests.test_mt5_history_backfill import _gateway_for_dates
from tests.test_mt5_history_recorder import _settings
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick, MarketBar
from trading_app.services.mt5_history_backfill import run_history_backfill
from trading_app.simulator.baselines import BaselineConfig, BaselineName
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import SimulationCosts
from trading_app.simulator.multi_run import (
    discover_replay_datasets,
    evaluate_multi_run_baselines,
)


class SimulatorMultiRunTests(TestCase):
    def test_discovers_matching_complete_runs_chronologically(self) -> None:
        with TemporaryDirectory() as directory:
            run_history_backfill(
                _settings(directory),
                start_date=date(2026, 6, 22),
                end_date=date(2026, 6, 23),
                session_start=time(8, 0),
                session_end=time(8, 2),
                run_prefix="selected-prefix",
                gateway=_gateway_for_dates(date(2026, 6, 22), date(2026, 6, 23)),
            )

            datasets = discover_replay_datasets(
                Path(directory) / "raw" / "mt5" / "xauusd" / "history",
                run_prefix="selected-prefix",
            )

        self.assertEqual(len(datasets), 2)
        self.assertLess(datasets[0].requested_start, datasets[1].requested_start)
        self.assertEqual({dataset.missing_bar_estimate for dataset in datasets}, {0})

    def test_rejects_run_with_manifested_missing_bars(self) -> None:
        with TemporaryDirectory() as directory:
            summary = run_history_backfill(
                _settings(directory),
                start_date=date(2026, 6, 22),
                end_date=date(2026, 6, 22),
                session_start=time(8, 0),
                session_end=time(8, 2),
                run_prefix="incomplete-prefix",
                gateway=_gateway_for_dates(date(2026, 6, 22)),
            )
            manifest_path = summary.windows[0].manifest_path
            assert manifest_path is not None
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["quality"]["missing_bar_estimate"] = 1
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "contain missing bars"):
                discover_replay_datasets(
                    Path(directory) / "raw" / "mt5" / "xauusd" / "history",
                    run_prefix="incomplete-prefix",
                )

    def test_aggregates_fixed_baselines_across_ordered_days(self) -> None:
        later = _dataset(date(2026, 6, 23))
        earlier = _dataset(date(2026, 6, 22))

        report = evaluate_multi_run_baselines(
            [later, earlier],
            research_id="multi-run-test",
            config=BaselineConfig(
                lookback_bars=5,
                decision_interval_minutes=1,
                volume=Decimal("0.01"),
                stop_distance=Decimal("0.20"),
                target_distance=Decimal("0.20"),
                latency_ms=0,
            ),
            base_costs=SimulationCosts(max_quote_gap_seconds=Decimal("5")),
            cost_multipliers=(Decimal("1"), Decimal("2")),
        )

        trend = next(
            evaluation
            for evaluation in report.evaluations
            if evaluation.baseline == BaselineName.TREND
        )
        no_trade = next(
            evaluation
            for evaluation in report.evaluations
            if evaluation.baseline == BaselineName.NO_TRADE
        )
        self.assertEqual(report.source_run_ids, (earlier.source_run_id, later.source_run_id))
        self.assertEqual(len(trend.runs), 2)
        self.assertEqual(trend.generated_plan_count, 2)
        self.assertEqual(trend.aggregate_scenarios[0].completed, 2)
        self.assertEqual(no_trade.aggregate_scenarios[0].total_plans, 0)


def _dataset(session_date: date) -> ReplayDataset:
    start = datetime.combine(session_date, time(9, 0), tzinfo=UTC)
    bars = tuple(_bar(start, minute) for minute in range(6))
    signal_time = start + timedelta(minutes=6)
    ticks = (
        _tick(signal_time, "100.00", "100.10"),
        _tick(signal_time + timedelta(seconds=1), "100.30", "100.40"),
    )
    return ReplayDataset(
        source_run_id=f"run-{session_date.isoformat()}",
        broker_name="Fake Broker",
        broker_server="Fake-Demo",
        ticks=ticks,
        specification=xauusd_specification(),
        manifest_path=Path(f"{session_date}-manifest.json"),
        bars=bars,
        requested_start=start,
        requested_end=start + timedelta(hours=1),
        missing_bar_estimate=0,
    )


def _bar(start: datetime, minute: int) -> MarketBar:
    close = Decimal("100.00") + Decimal(minute) * Decimal("0.10")
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        timeframe="M1",
        start_time=start + timedelta(minutes=minute),
        retrieved_at=start + timedelta(hours=2),
        open=close,
        high=close + Decimal("0.05"),
        low=close - Decimal("0.05"),
        close=close,
        tick_volume=100,
        spread_points=10,
        real_volume=Decimal("0"),
    )


def _tick(event_time: datetime, bid: str, ask: str) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        event_time=event_time,
        retrieved_at=event_time + timedelta(hours=1),
        bid=Decimal(bid),
        ask=Decimal(ask),
    )
