"""Fake-tick tests for the frozen multi-timeframe candidate evaluator."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.multitimeframe_candidate_evaluations import (
    write_candidate_evaluation,
)
from trading_app.research.multitimeframe_candidate_evaluator import (
    CandidatePositionResult,
    build_evaluation_report,
    evaluate_candidate_ticks,
)
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick

START = datetime(2026, 1, 5, tzinfo=UTC)


class MultiTimeframeCandidateEvaluatorTests(TestCase):
    def test_latency_ask_entry_bid_max_hold_and_overlap(self) -> None:
        contexts = [_context(START), _context(START + timedelta(minutes=15))]
        ticks = [_tick("100.00", "100.02", START + timedelta(milliseconds=500))]
        for minute in range(1, 242):
            bid = Decimal("100.00") + Decimal(minute) / Decimal("1000")
            ticks.append(_tick(str(bid), str(bid + Decimal("0.02")), START + timedelta(minutes=minute)))
        results, counts = evaluate_candidate_ticks(
            protocol=_protocol(max_gap=70), contexts=contexts, ticks=ticks,
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"), max_quote_gap_seconds=Decimal("70"),
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].entry_time, START + timedelta(milliseconds=500))
        self.assertEqual(results[0].entry_price, Decimal("100.03"))
        self.assertEqual(results[0].exit_reason, "MAXIMUM_HOLD")
        self.assertEqual(counts["overlap_signals_ignored"], 1)

    def test_gap_through_stop_uses_current_bid_and_quote_gap_censors(self) -> None:
        stop_ticks = [
            _tick("100.00", "100.01", START + timedelta(seconds=1)),
            _tick("99.80", "99.82", START + timedelta(seconds=2)),
        ]
        stopped, _ = evaluate_candidate_ticks(
            protocol=_protocol(), contexts=[_context(START)], ticks=stop_ticks,
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"), max_quote_gap_seconds=Decimal("5"),
        )
        self.assertEqual(stopped[0].exit_reason, "PROTECTIVE_STOP")
        self.assertEqual(stopped[0].exit_price, Decimal("99.79"))

        gap_ticks = [
            _tick("100.00", "100.01", START + timedelta(seconds=1)),
            _tick("100.01", "100.02", START + timedelta(seconds=10)),
        ]
        censored, _ = evaluate_candidate_ticks(
            protocol=_protocol(), contexts=[_context(START)], ticks=gap_ticks,
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"), max_quote_gap_seconds=Decimal("5"),
        )
        self.assertEqual(censored[0].status, "CENSORED")
        self.assertEqual(censored[0].exit_reason, "UNTRUSTED_QUOTE_GAP")

        wide = [_tick("100.00", "100.10", START + timedelta(seconds=1))]
        no_fill, _ = evaluate_candidate_ticks(
            protocol=_protocol(), contexts=[_context(START)], ticks=wide,
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"), max_quote_gap_seconds=Decimal("5"),
        )
        self.assertEqual(no_fill[0].status, "NO_FILL")
        self.assertEqual(no_fill[0].exit_reason, "ENTRY_SPREAD_LIMIT")

    def test_frozen_gate_metrics_can_pass_without_training_or_orders(self) -> None:
        results = []
        for index in range(120):
            month = 1 + index // 40
            subtype = "ALL_ALIGNED_LONG" if index % 2 == 0 else "HIGHER_ALIGNED_LONG"
            results.append(CandidatePositionResult(
                signal_time=datetime(2026, month, 2, tzinfo=UTC), subtype=subtype,
                status="COMPLETED", exit_reason="MAXIMUM_HOLD",
                entry_time=datetime(2026, month, 2, tzinfo=UTC),
                exit_time=datetime(2026, month, 2, 4, tzinfo=UTC),
                base_net_ticks=Decimal("10"), stressed_net_ticks=Decimal("8"),
            ))
        report = build_evaluation_report(results, protocol=_protocol(), bootstrap_samples=200)
        self.assertTrue(report["gate_passed"])
        self.assertEqual(report["decision"], "ALLOW_SHADOW_ENGINEERING_ONLY")
        self.assertFalse(report["holdout_file_opened"])
        self.assertFalse(report["orders_enabled"])

    def test_execution_aware_entry_and_in_position_gap_rules(self) -> None:
        protocol = _protocol(execution_aware=True)
        stale, _ = evaluate_candidate_ticks(
            protocol=protocol,
            contexts=[_context(START)],
            ticks=[_tick("100.00", "100.01", START + timedelta(seconds=6))],
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"),
        )
        self.assertEqual(stale[0].exit_reason, "STALE_ENTRY_QUOTE")

        uncertain_ticks = [
            _tick("100.00", "100.01", START + timedelta(seconds=1)),
            _tick("100.01", "100.02", START + timedelta(seconds=40)),
        ]
        uncertain, _ = evaluate_candidate_ticks(
            protocol=protocol, contexts=[_context(START)], ticks=uncertain_ticks,
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"),
        )
        self.assertEqual(uncertain[0].exit_reason, "UNTRUSTED_IN_POSITION_GAP")

        stopped_ticks = [
            _tick("100.00", "100.01", START + timedelta(seconds=1)),
            _tick("99.70", "99.71", START + timedelta(seconds=40)),
        ]
        stopped, _ = evaluate_candidate_ticks(
            protocol=protocol, contexts=[_context(START)], ticks=stopped_ticks,
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"),
        )
        self.assertEqual(stopped[0].status, "COMPLETED")
        self.assertEqual(stopped[0].exit_reason, "PROTECTIVE_STOP_GAP")
        self.assertEqual(stopped[0].exit_price, Decimal("99.69"))

    def test_execution_aware_policy_separates_scheduled_rollover(self) -> None:
        signal = datetime(2026, 1, 5, 21, 59, 49, tzinfo=UTC)
        ticks = [
            _tick("100.00", "100.01", signal + timedelta(seconds=1)),
            _tick("100.01", "100.02", signal + timedelta(seconds=51)),
        ]
        results, _ = evaluate_candidate_ticks(
            protocol=_protocol(execution_aware=True),
            contexts=[_context(signal)], ticks=ticks,
            point=Decimal("0.01"), tick_size=Decimal("0.01"),
            tick_value_per_lot=Decimal("1"),
        )
        self.assertEqual(results[0].exit_reason, "SCHEDULED_MARKET_CLOSURE")

    def test_writes_immutable_synthetic_report(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_candidate_evaluation(
                output_root=root, evaluation_id="selftest-01",
                request={"input_role": "SYNTHETIC_TEST", "holdout_file_opened": False},
                report={"gate_passed": False, "orders_enabled": False},
                positions=[],
            )
            self.assertTrue(manifest.is_file())
            with self.assertRaisesRegex(ValueError, "synthetic"):
                write_candidate_evaluation(
                    output_root=root, evaluation_id="unsafe-01",
                    request={"input_role": "REAL_HOLDOUT"}, report={}, positions=[]
                )
            with self.assertRaises(FileExistsError):
                write_candidate_evaluation(
                    output_root=root, evaluation_id="selftest-01",
                    request={"input_role": "SYNTHETIC_TEST"}, report={}, positions=[]
                )


def _protocol(*, max_gap: int = 5, execution_aware: bool = False) -> dict[str, object]:
    protocol = {
        "candidate": {
            "entry_rule": {
                "required_trend_directions": {
                    "h1_trend_direction": 1, "h4_trend_direction": 1, "d1_trend_direction": 1,
                },
                "maximum_spread_points": 6,
                "latency_milliseconds": 250,
            },
            "protective_stop": {
                "stop_noise_multiplier": 3,
                "stop_cost_buffer_multiplier": 2,
            },
            "exit_rule_for_first_evaluation": {"maximum_holding_minutes": 240},
        },
        "execution_assumptions": {
            "slippage_points_per_side": 1,
            "commission_per_lot_per_side": 0,
            "stressed_cost_multiplier": 1.5,
            "max_quote_gap_seconds": max_gap,
        },
        "one_time_acceptance_gate": {
            "minimum_independent_positions": 100,
            "base_cost_profit_factor_minimum": 1.1,
            "stressed_cost_profit_factor_minimum": 1.0,
            "minimum_positive_calendar_months": 2,
            "maximum_single_month_profit_contribution_fraction": 0.5,
        },
    }
    if execution_aware:
        protocol["execution_assumptions"].pop("max_quote_gap_seconds")
        protocol["execution_assumptions"]["gap_policy"] = {
            "entry_quote_freshness_seconds": 5,
            "in_position_max_unobserved_seconds": 30,
        }
    return protocol


def _context(checkpoint: datetime) -> dict[str, object]:
    return {
        "checkpoint_time": checkpoint.isoformat(), "quality_state": "OK",
        "features": {
            "h1_trend_direction": 1, "h4_trend_direction": 1, "d1_trend_direction": 1,
            "m15_trend_direction": 1, "m30_trend_direction": 1,
            "spread_points": 2, "h1_distance_from_low_ticks": 5,
            "h1_avg_m1_range_ticks": 2,
        },
    }


def _tick(bid: str, ask: str, timestamp: datetime) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD, broker_symbol="XAUUSD",
        event_time=timestamp, retrieved_at=timestamp + timedelta(days=1),
        bid=Decimal(bid), ask=Decimal(ask),
    )
