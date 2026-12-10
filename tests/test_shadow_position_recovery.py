"""Synthetic-only recovery, replay, and idempotency tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.shadow_position_recoveries import (
    write_shadow_recovery_selftest,
)
from trading_app.research.shadow_candidate import ShadowDecision
from trading_app.research.shadow_position_recovery import (
    apply_recovery_transition,
    load_shadow_position_events,
    recover_synthetic_position,
)
from trading_app.research.shadow_position_state import (
    SyntheticQuote,
    run_synthetic_position_lifecycle,
)


class ShadowPositionRecoveryTests(TestCase):
    def test_round_trip_recovers_open_checkpoint(self) -> None:
        partial = _partial_open()
        rows = json.loads(json.dumps([value.json() for value in partial.events]))
        loaded = load_shadow_position_events(rows)
        recovered = recover_synthetic_position(
            position_id="position-01", events=loaded,
            input_role="SYNTHETIC_TICKS_ONLY",
        )
        self.assertEqual(recovered.run.final_state, "OPEN")
        self.assertEqual(recovered.run.events[-1].event_hash, partial.events[-1].event_hash)

    def test_duplicate_transition_is_ignored_exactly_once(self) -> None:
        recovered = _recovered_open()
        first, applied = _apply(recovered, key="close-01")
        replay, duplicate = _apply(first, key="close-01")
        self.assertEqual(applied.disposition, "APPLIED_ONCE")
        self.assertEqual(duplicate.disposition, "DUPLICATE_IGNORED")
        self.assertEqual(first.run.events, replay.run.events)

    def test_terminal_position_cannot_be_reopened_or_changed(self) -> None:
        closed, _ = _apply(_recovered_open(), key="close-01")
        unchanged, action = _apply(closed, key="late-02", final_state="CLOSED")
        self.assertEqual(action.disposition, "TERMINAL_STATE_IGNORED")
        self.assertEqual(unchanged, closed)

    def test_real_input_and_tampered_ledger_are_rejected(self) -> None:
        partial = _partial_open()
        with self.assertRaisesRegex(ValueError, "synthetic ticks"):
            recover_synthetic_position(
                position_id="position-01", events=partial.events,
                input_role="REAL_TICKS",
            )
        rows = [value.json() for value in partial.events]
        rows[-1]["reason"] = "TAMPERED"
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            load_shadow_position_events(rows)

    def test_storage_is_fake_only_and_immutable(self) -> None:
        flags = {
            "real_context_files_opened": False, "real_ticks_opened": False,
            "broker_state_queried": False, "real_shadow_activated": False,
            "future_outcomes_opened": False, "pnl_calculated": False,
            "orders_enabled": False,
        }
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_shadow_recovery_selftest(
                output_root=root, run_id="recovery-01",
                request={"input_role": "SYNTHETIC_TICKS_ONLY", **flags},
                report=flags, events=[], actions=[],
            )
            self.assertTrue(manifest.is_file())
            with self.assertRaises(FileExistsError):
                write_shadow_recovery_selftest(
                    output_root=root, run_id="recovery-01",
                    request={"input_role": "SYNTHETIC_TICKS_ONLY", **flags},
                    report=flags, events=[], actions=[],
                )


def _partial_open():
    return run_synthetic_position_lifecycle(
        decision=ShadowDecision(
            checkpoint_time=datetime(2026, 1, 5, 12, tzinfo=UTC),
            intended_action="LONG", eligibility_reasons=(), safe_windows=100,
            minimum_windows=100, readiness_gate_passed=True,
            protocol_shadow_allowed=True, delivery_state="SHADOW_SIGNAL_ALLOWED",
        ),
        features={"h1_distance_from_low_ticks": 10, "h1_avg_m1_range_ticks": 4},
        protocol=_protocol(),
        quotes=[SyntheticQuote(
            datetime(2026, 1, 5, 12, tzinfo=UTC) + timedelta(milliseconds=250),
            Decimal("3300.00"), Decimal("3300.02"),
        )],
        point=Decimal("0.01"), tick_size=Decimal("0.01"),
        input_role="SYNTHETIC_TICKS_ONLY", preserve_open_at_end=True,
    )


def _recovered_open():
    partial = _partial_open()
    return recover_synthetic_position(
        position_id="position-01", events=partial.events,
        input_role="SYNTHETIC_TICKS_ONLY",
    )


def _apply(recovered, *, key: str, final_state: str = "CENSORED"):
    return apply_recovery_transition(
        recovered, event_key=key,
        event_time=datetime(2026, 1, 5, 12, 0, 2, tzinfo=UTC),
        final_state=final_state, reason="RECOVERY_TEST",
        input_role="SYNTHETIC_TICKS_ONLY",
    )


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
