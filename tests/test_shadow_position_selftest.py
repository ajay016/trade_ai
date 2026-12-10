"""Tests for the fake-only shadow position state machine and ledger."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.shadow_position_ledgers import (
    write_shadow_position_selftest,
)
from trading_app.research.shadow_candidate import ShadowDecision
from trading_app.research.shadow_position_state import (
    SyntheticQuote,
    run_synthetic_position_lifecycle,
    verify_event_hash_chain,
)


class ShadowPositionSelftestTests(TestCase):
    def test_maximum_hold_closes_and_hash_chain_verifies(self) -> None:
        quotes = [
            _quote(0.25 + 30 * index, "3301.00", "3301.02")
            for index in range(481)
        ]
        quotes[0] = _quote(0.25, "3300.00", "3300.02")
        run = _run(quotes)
        self.assertEqual(run.final_state, "CLOSED")
        self.assertEqual(run.final_reason, "MAXIMUM_HOLD")
        self.assertEqual([value.state_after for value in run.events], ["PENDING_ENTRY", "OPEN", "CLOSED"])
        verify_event_hash_chain(run.events)

    def test_visible_gap_through_stop_closes_before_gap_censor(self) -> None:
        run = _run([_quote(0.25, "3300.00", "3300.02"), _quote(31, "3299.70", "3299.72")])
        self.assertEqual(run.final_state, "CLOSED")
        self.assertEqual(run.final_reason, "PROTECTIVE_STOP_GAP")

    def test_hash_chain_rejects_an_edited_event(self) -> None:
        run = _run([_quote(0.25, "3300.00", "3300.02"), _quote(1, "3299.80", "3299.82")])
        changed = list(run.events)
        changed[-1] = replace(changed[-1], reason="EDITED_AFTER_WRITE")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verify_event_hash_chain(changed)

    def test_hidden_path_gap_is_censored(self) -> None:
        run = _run([_quote(0.25, "3300.00", "3300.02"), _quote(31, "3300.10", "3300.12")])
        self.assertEqual(run.final_state, "CENSORED")
        self.assertEqual(run.final_reason, "UNTRUSTED_IN_POSITION_GAP")

    def test_stale_entry_is_censored_and_wide_spread_is_blocked(self) -> None:
        stale = _run([_quote(6, "3300.00", "3300.02")])
        wide = _run([_quote(0.25, "3300.00", "3300.10")])
        self.assertEqual((stale.final_state, stale.final_reason), ("CENSORED", "STALE_ENTRY_QUOTE"))
        self.assertEqual((wide.final_state, wide.final_reason), ("BLOCKED", "ENTRY_SPREAD_LIMIT"))

    def test_real_or_undelivered_input_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "synthetic ticks"):
            _run([_quote(0.25, "3300.00", "3300.02")], input_role="REAL_TICKS")
        blocked = _decision(delivery_state="BLOCKED_READINESS_GATE")
        with self.assertRaisesRegex(ValueError, "delivered"):
            run_synthetic_position_lifecycle(
                decision=blocked, features=_features(), protocol=_protocol(),
                quotes=[_quote(0.25, "3300.00", "3300.02")], point=Decimal("0.01"),
                tick_size=Decimal("0.01"), input_role="SYNTHETIC_TICKS_ONLY",
            )

    def test_storage_is_synthetic_only_and_immutable(self) -> None:
        flags = {
            "real_context_files_opened": False, "real_ticks_opened": False,
            "real_shadow_activated": False, "future_outcomes_opened": False,
            "pnl_calculated": False, "orders_enabled": False,
        }
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_shadow_position_selftest(
                output_root=root, run_id="position-01",
                request={"input_role": "SYNTHETIC_TICKS_ONLY", **flags},
                report=flags, events=[],
            )
            self.assertTrue(manifest.is_file())
            with self.assertRaises(FileExistsError):
                write_shadow_position_selftest(
                    output_root=root, run_id="position-01",
                    request={"input_role": "SYNTHETIC_TICKS_ONLY", **flags},
                    report=flags, events=[],
                )
            with self.assertRaisesRegex(ValueError, "synthetic ticks"):
                write_shadow_position_selftest(
                    output_root=root, run_id="position-real",
                    request={"input_role": "REAL_TICKS", **flags},
                    report=flags, events=[],
                )


def _run(quotes: list[SyntheticQuote], *, input_role: str = "SYNTHETIC_TICKS_ONLY"):
    return run_synthetic_position_lifecycle(
        decision=_decision(), features=_features(), protocol=_protocol(), quotes=quotes,
        point=Decimal("0.01"), tick_size=Decimal("0.01"), input_role=input_role,
    )


def _decision(*, delivery_state: str = "SHADOW_SIGNAL_ALLOWED") -> ShadowDecision:
    return ShadowDecision(
        checkpoint_time=datetime(2026, 1, 5, 12, tzinfo=UTC), intended_action="LONG",
        eligibility_reasons=(), safe_windows=100, minimum_windows=100,
        readiness_gate_passed=True, protocol_shadow_allowed=True,
        delivery_state=delivery_state,
    )


def _quote(seconds: float, bid: str, ask: str) -> SyntheticQuote:
    return SyntheticQuote(
        datetime(2026, 1, 5, 12, tzinfo=UTC) + timedelta(seconds=seconds),
        Decimal(bid), Decimal(ask),
    )


def _features() -> dict[str, object]:
    return {"h1_distance_from_low_ticks": 10, "h1_avg_m1_range_ticks": 4}


def _protocol() -> dict[str, object]:
    return {
        "candidate": {
            "entry_rule": {"latency_milliseconds": 250, "maximum_spread_points": 6},
            "protective_stop": {"stop_noise_multiplier": 3, "stop_cost_buffer_multiplier": 2},
            "exit_rule_for_first_evaluation": {"maximum_holding_minutes": 240},
        },
        "execution_assumptions": {
            "slippage_points_per_side": 1,
            "gap_policy": {"entry_quote_freshness_seconds": 5, "in_position_max_unobserved_seconds": 30},
        },
    }
