from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import (
    xauusd_historical_tick,
    xauusd_m1_bar,
    xauusd_specification,
)
from tests.test_research_protocol import _write_walk_report
from tests.test_simulator_multi_run import _bar, _dataset, _tick
from trading_app.config import load_settings
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.research.holdout import (
    evaluate_prospective_holdout,
    run_protocol_holdout_collection,
)
from trading_app.research.protocol import build_prospective_protocol

PREFIX = "icmarkets-xauusd-holdout-0900utc"


class ResearchHoldoutTests(TestCase):
    def test_collects_locked_session_and_repeated_run_is_skipped(self) -> None:
        with TemporaryDirectory() as directory:
            protocol = _protocol(directory)
            arguments = {
                "start_date": date(2026, 6, 30),
                "end_date": date(2026, 6, 30),
                "clock": lambda: datetime(2026, 7, 1, 12, 0, tzinfo=UTC),
            }
            first = run_protocol_holdout_collection(
                _settings(directory),
                protocol,
                gateway=_gateway(date(2026, 6, 30)),
                **arguments,
            )
            repeated = run_protocol_holdout_collection(
                _settings(directory),
                protocol,
                gateway=_gateway(date(2026, 6, 30)),
                **arguments,
            )

        self.assertEqual(first.written, 1)
        self.assertTrue(first.windows[0].run_id.startswith(PREFIX))
        self.assertEqual(repeated.skipped_existing, 1)

    def test_rejects_development_or_unfinished_dates(self) -> None:
        with TemporaryDirectory() as directory:
            protocol = _protocol(directory)
            with self.assertRaisesRegex(ValueError, "after the protocol lock"):
                run_protocol_holdout_collection(
                    _settings(directory),
                    protocol,
                    start_date=date(2026, 6, 26),
                    end_date=date(2026, 6, 26),
                    gateway=_gateway(date(2026, 6, 26)),
                )
            with self.assertRaisesRegex(ValueError, "after the protocol lock"):
                run_protocol_holdout_collection(
                    _settings(directory),
                    protocol,
                    start_date=date(2026, 6, 29),
                    end_date=date(2026, 6, 29),
                    gateway=_gateway(date(2026, 6, 29)),
                )
            with self.assertRaisesRegex(ValueError, "has not completed"):
                run_protocol_holdout_collection(
                    _settings(directory),
                    protocol,
                    start_date=date(2026, 6, 30),
                    end_date=date(2026, 6, 30),
                    gateway=_gateway(date(2026, 6, 30)),
                    clock=lambda: datetime(2026, 6, 30, 9, 30, tzinfo=UTC),
                )

    def test_rejects_local_broker_settings_that_do_not_match_lock(self) -> None:
        with TemporaryDirectory() as directory:
            protocol = _protocol(directory)
            wrong = load_settings(
                env_file=None,
                environ={
                    "TRADE_AI_DATA_DIR": directory,
                    "TRADE_AI_BROKER_NAME": "Exness",
                    "TRADE_AI_BROKER_SERVER": "Exness-Demo",
                    "TRADE_AI_BROKER_SYMBOL": "XAUUSDm",
                },
            )
            with self.assertRaisesRegex(ValueError, "do not match"):
                run_protocol_holdout_collection(
                    wrong,
                    protocol,
                    start_date=date(2026, 6, 30),
                    end_date=date(2026, 6, 30),
                    gateway=_gateway(date(2026, 6, 30)),
                    clock=lambda: datetime(2026, 7, 1, 12, 0, tzinfo=UTC),
                )

    def test_refuses_evaluation_before_five_unseen_runs_exist(self) -> None:
        with TemporaryDirectory() as directory:
            protocol = _protocol(directory)
            datasets = [_holdout_dataset(date(2026, 6, day)) for day in (27, 28, 29, 30)]

            with self.assertRaisesRegex(ValueError, "at least 5 runs"):
                evaluate_prospective_holdout(
                    protocol,
                    datasets,
                    evaluation_id="too-early",
                )

    def test_evaluates_only_frozen_rule_at_frozen_stressed_cost(self) -> None:
        with TemporaryDirectory() as directory:
            protocol = _protocol(directory)
            datasets = [
                _holdout_dataset(session_date)
                for session_date in (
                    date(2026, 6, 30),
                    date(2026, 7, 1),
                    date(2026, 7, 2),
                    date(2026, 7, 3),
                    date(2026, 7, 6),
                )
            ]

            report = evaluate_prospective_holdout(
                protocol,
                datasets,
                evaluation_id="holdout-01",
            )

        self.assertEqual(report.selected_baseline.value, "MEAN_REVERSION")
        self.assertEqual(report.cost_multiplier, Decimal("2"))
        self.assertEqual(len(report.run_evaluations), 5)
        self.assertEqual(report.aggregate_summary.total_plans, 5)

    def test_rejects_a_different_session_window(self) -> None:
        with TemporaryDirectory() as directory:
            protocol = _protocol(directory)
            datasets = [
                replace(
                    _holdout_dataset(date(2026, 6, 30) + timedelta(days=index)),
                    requested_start=datetime(
                        2026, 6, 30, 8, 0, tzinfo=UTC
                    )
                    + timedelta(days=index),
                )
                for index in range(5)
            ]

            with self.assertRaisesRegex(ValueError, "locked UTC session"):
                evaluate_prospective_holdout(
                    protocol,
                    datasets,
                    evaluation_id="wrong-session",
                )


def _protocol(directory: str):
    source = Path(directory) / "walk.json"
    _write_walk_report(source)
    return build_prospective_protocol(
        source,
        protocol_id="protocol-01",
        holdout_run_prefix=PREFIX,
        minimum_holdout_runs=5,
        created_at=datetime(2026, 6, 30, 6, 0, tzinfo=UTC),
    )


def _settings(directory: str):
    return load_settings(
        env_file=None,
        environ={
            "TRADE_AI_DATA_DIR": directory,
            "TRADE_AI_BROKER_NAME": "ICMarkets",
            "TRADE_AI_BROKER_SERVER": "ICMarkets-Demo",
            "TRADE_AI_BROKER_SYMBOL": "XAUUSD",
        },
    )


def _gateway(session_date: date) -> FakeMT5Gateway:
    start = datetime.combine(session_date, time(9, 0), tzinfo=UTC)
    ticks = tuple(
        replace(
            xauusd_historical_tick(offset_seconds=seconds),
            event_time=start + timedelta(seconds=seconds),
            retrieved_at=start + timedelta(hours=2),
        )
        for seconds in (0, 30, 60)
    )
    bars = tuple(
        replace(
            xauusd_m1_bar(minute),
            start_time=start + timedelta(minutes=minute),
            retrieved_at=start + timedelta(hours=2),
        )
        for minute in (0, 1)
    )
    return FakeMT5Gateway(
        specifications={"XAUUSD": xauusd_specification()},
        ticks={"XAUUSD": []},
        historical_ticks={"XAUUSD": ticks},
        bars={("XAUUSD", "M1"): bars},
    )


def _holdout_dataset(session_date: date):
    source = _dataset(session_date)
    start = datetime.combine(session_date, time(9, 0), tzinfo=UTC)
    signal_time = start + timedelta(minutes=10)
    return replace(
        source,
        source_run_id=f"{PREFIX}-{session_date:%Y%m%d}-0900-1000",
        broker_name="ICMarkets",
        broker_server="ICMarkets-Demo",
        bars=tuple(_bar(start, minute) for minute in range(10)),
        ticks=(
            _tick(signal_time, "100.00", "100.10"),
            _tick(signal_time + timedelta(seconds=1), "100.30", "100.40"),
        ),
    )
