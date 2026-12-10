"""Synthetic-only tests for frozen candidate shadow decision plumbing."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.shadow_decisions import write_shadow_selftest
from trading_app.research.shadow_candidate import decide_shadow


class ShadowCandidateSelftestTests(TestCase):
    def test_eligible_long_is_blocked_below_readiness_gate(self) -> None:
        decision = decide_shadow(
            _context(), protocol=_protocol(), progress={"combined_safe_windows": 69}
        )
        self.assertEqual(decision.intended_action, "LONG")
        self.assertEqual(decision.delivery_state, "BLOCKED_READINESS_GATE")
        self.assertFalse(decision.readiness_gate_passed)

    def test_no_trade_records_exact_rejection_reasons(self) -> None:
        context = _context()
        context["features"]["h4_trend_direction"] = -1
        context["features"]["spread_points"] = 9
        decision = decide_shadow(
            context, protocol=_protocol(), progress={"combined_safe_windows": 69}
        )
        self.assertEqual(decision.intended_action, "NO_TRADE")
        self.assertEqual(decision.delivery_state, "NO_SIGNAL")
        self.assertIn("H4_TREND_DIRECTION_MISMATCH", decision.eligibility_reasons)
        self.assertIn("SPREAD_LIMIT", decision.eligibility_reasons)

    def test_protocol_gate_still_blocks_after_sample_gate(self) -> None:
        decision = decide_shadow(
            _context(), protocol=_protocol(), progress={"combined_safe_windows": 100}
        )
        self.assertTrue(decision.readiness_gate_passed)
        self.assertEqual(decision.delivery_state, "BLOCKED_PROTOCOL_GATE")

    def test_storage_rejects_real_context_and_is_immutable(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            flags = {
                "real_shadow_activated": False, "future_outcomes_opened": False,
                "pnl_calculated": False, "orders_enabled": False,
            }
            manifest = write_shadow_selftest(
                output_root=root, run_id="shadow-01",
                request={"input_role": "SYNTHETIC_CONTEXT_ONLY", **flags},
                report=flags, decisions=[],
            )
            self.assertTrue(manifest.is_file())
            with self.assertRaises(FileExistsError):
                write_shadow_selftest(
                    output_root=root, run_id="shadow-01",
                    request={"input_role": "SYNTHETIC_CONTEXT_ONLY", **flags},
                    report=flags, decisions=[],
                )
            with self.assertRaisesRegex(ValueError, "synthetic"):
                write_shadow_selftest(
                    output_root=root, run_id="real-01",
                    request={"input_role": "REAL_CONTEXT", **flags},
                    report=flags, decisions=[],
                )


def _protocol() -> dict[str, object]:
    return {
        "candidate": {
            "decision_interval_minutes": 15,
            "entry_rule": {
                "required_trend_directions": {
                    "h1_trend_direction": 1, "h4_trend_direction": 1,
                    "d1_trend_direction": 1,
                },
                "maximum_spread_points": 6,
            },
        },
        "one_time_acceptance_gate": {"minimum_independent_positions": 100},
        "shadow_mode_allowed": False,
    }


def _context() -> dict[str, object]:
    return {
        "checkpoint_time": datetime(2026, 7, 6, 12, tzinfo=UTC).isoformat(),
        "quality_state": "OK",
        "features": {
            "h1_trend_direction": 1, "h4_trend_direction": 1,
            "d1_trend_direction": 1, "spread_points": 2,
        },
    }
