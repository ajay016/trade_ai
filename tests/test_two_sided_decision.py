"""Tests for independent side scoring and deterministic direction arbitration."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.two_sided_decisions import (
    write_two_sided_decision_selftest,
)
from trading_app.research.two_sided_decision import (
    ArbitrationConfig,
    SideForecast,
    arbitrate_two_sided,
    score_side,
)


class TwoSidedDecisionTests(TestCase):
    def test_scores_long_and_short_independently_after_costs(self) -> None:
        long = score_side(_forecast("LONG", 14, 4, 2, ".70"), config=_config())
        short = score_side(_forecast("SHORT", 1, 4, 2, ".30"), config=_config())
        self.assertEqual(long.net_utility_ticks, Decimal("8"))
        self.assertTrue(long.eligible)
        self.assertEqual(short.net_utility_ticks, Decimal("-5"))
        self.assertFalse(short.eligible)

    def test_selects_clear_long_and_clear_short(self) -> None:
        long = arbitrate_two_sided(
            _forecast("LONG", 14, 4, 2, ".70"),
            _forecast("SHORT", 1, 4, 2, ".30"), config=_config(),
        )
        short = arbitrate_two_sided(
            _forecast("LONG", 0, 4, 2, ".25"),
            _forecast("SHORT", 15, 4, 2, ".72"), config=_config(),
        )
        self.assertEqual((long.action, long.decision_code), ("LONG", "OPEN_LONG"))
        self.assertEqual((short.action, short.decision_code), ("SHORT", "OPEN_SHORT"))

    def test_costs_and_conflict_produce_no_trade(self) -> None:
        cost = arbitrate_two_sided(
            _forecast("LONG", 4, 3, 2, ".52"),
            _forecast("SHORT", 3, 3, 2, ".49"), config=_config(),
        )
        conflict = arbitrate_two_sided(
            _forecast("LONG", 14, 4, 2, ".68"),
            _forecast("SHORT", 13, 4, 2, ".66"), config=_config(),
        )
        self.assertEqual(cost.decision_code, "NO_TRADE_COST_OR_UNCERTAINTY")
        self.assertEqual(conflict.decision_code, "NO_TRADE_CONFLICT")

    def test_quality_or_evidence_blocks_both_sides(self) -> None:
        quality = arbitrate_two_sided(
            _forecast("LONG", 16, 4, 2, ".75", quality="DEGRADED"),
            _forecast("SHORT", 0, 4, 2, ".25"), config=_config(),
        )
        evidence = arbitrate_two_sided(
            _forecast("LONG", 18, 4, 2, ".80", evidence=12),
            _forecast("SHORT", 0, 4, 2, ".25"), config=_config(),
        )
        self.assertEqual(quality.decision_code, "NO_TRADE_QUALITY")
        self.assertEqual(evidence.decision_code, "NO_TRADE_EVIDENCE")

    def test_d1_h4_h1_alignment_is_not_an_arbiter_input(self) -> None:
        decision = arbitrate_two_sided(
            _forecast("LONG", 0, 4, 2, ".25"),
            _forecast("SHORT", 15, 4, 2, ".72"), config=_config(),
        )
        self.assertEqual(decision.action, "SHORT")
        self.assertNotIn("trend", decision.json())

    def test_invalid_side_and_unsafe_configuration_fail_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "LONG or SHORT"):
            _forecast("UP", 1, 1, 1, ".5")
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            ArbitrationConfig(Decimal("-1"), Decimal(".5"), Decimal("1"), 10)

    def test_storage_is_synthetic_only_and_immutable(self) -> None:
        flags = {
            "development_outcomes_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "real_shadow_activated": False,
            "pnl_calculated": False,
            "orders_enabled": False,
        }
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_two_sided_decision_selftest(
                output_root=root, run_id="two-sided-01",
                request={"input_role": "SYNTHETIC_SIDE_FORECASTS_ONLY", **flags},
                report=flags, decisions=[],
            )
            self.assertTrue(manifest.is_file())
            with self.assertRaises(FileExistsError):
                write_two_sided_decision_selftest(
                    output_root=root, run_id="two-sided-01",
                    request={"input_role": "SYNTHETIC_SIDE_FORECASTS_ONLY", **flags},
                    report=flags, decisions=[],
                )


def _config() -> ArbitrationConfig:
    return ArbitrationConfig(Decimal("2"), Decimal(".55"), Decimal("3"), 50)


def _forecast(
    side: str, gross: int, cost: int, uncertainty: int, probability: str,
    *, evidence: int = 100, quality: str = "OK",
) -> SideForecast:
    return SideForecast(
        side=side,
        expected_gross_ticks=Decimal(gross),
        estimated_round_trip_cost_ticks=Decimal(cost),
        uncertainty_penalty_ticks=Decimal(uncertainty),
        probability_positive_after_cost=Decimal(probability),
        evidence_rows=evidence,
        quality_state=quality,
    )
