"""Tests for the two-sided decision to reject-only event-gate bridge."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.two_sided_event_gate_audits import (
    load_two_sided_event_gate_audit,
)
from trading_app.event_data.regimes import (
    ScheduledEventWindow,
    classify_event_regime,
)
from trading_app.research.two_sided_decision import (
    ArbitrationConfig,
    SideForecast,
    TwoSidedDecision,
    arbitrate_two_sided,
)
from trading_app.risk.two_sided_event_adapter import adapt_two_sided_decision
from trading_app.services.two_sided_event_gate_selftest import (
    run_two_sided_event_gate_selftest,
)


class TwoSidedEventGateAdapterTests(TestCase):
    def test_normal_context_preserves_both_directions_and_scores(self) -> None:
        at = datetime(2026, 7, 29, 17, 20, tzinfo=UTC)
        for action in ("LONG", "SHORT"):
            with self.subTest(action=action):
                decision = _decision(action)
                before = decision.json()
                audit = adapt_two_sided_decision(
                    decision,
                    proposal_id=f"normal-{action.lower()}",
                    proposal_time=at,
                    context=classify_event_regime(at, (_window(),)),
                )
                self.assertEqual(audit.original_decision, before)
                self.assertEqual(decision.json(), before)
                self.assertEqual(audit.gated_proposal.final_action.value, action)
                self.assertFalse(
                    audit.to_dict()["scores_probabilities_utility_changed"]
                )

    def test_event_context_rejects_both_directions_without_rewriting_model(self) -> None:
        at = datetime(2026, 7, 29, 18, 5, tzinfo=UTC)
        for action in ("LONG", "SHORT"):
            with self.subTest(action=action):
                decision = _decision(action)
                before = decision.json()
                audit = adapt_two_sided_decision(
                    decision,
                    proposal_id=f"event-{action.lower()}",
                    proposal_time=at,
                    context=classify_event_regime(at, (_window(),)),
                )
                self.assertEqual(audit.original_decision, before)
                self.assertEqual(
                    audit.gated_proposal.final_action.value,
                    "NO_TRADE",
                )
                self.assertEqual(
                    audit.gated_proposal.decision_code,
                    "NO_TRADE_EVENT_LOCKOUT",
                )

    def test_original_no_trade_cannot_be_promoted(self) -> None:
        for at in (
            datetime(2026, 7, 29, 17, 20, tzinfo=UTC),
            datetime(2026, 7, 29, 18, 5, tzinfo=UTC),
        ):
            audit = adapt_two_sided_decision(
                _decision("NO_TRADE"),
                proposal_id=f"no-trade-{at:%H%M}",
                proposal_time=at,
                context=classify_event_regime(at, (_window(),)),
            )
            self.assertEqual(audit.gated_proposal.final_action.value, "NO_TRADE")

    def test_internally_inconsistent_decision_fails_closed(self) -> None:
        valid = _decision("LONG")
        invalid = TwoSidedDecision(
            action="LONG",
            decision_code=valid.decision_code,
            selected_side="SHORT",
            selected_net_utility_ticks=valid.selected_net_utility_ticks,
            utility_margin_ticks=valid.utility_margin_ticks,
            long_score=valid.long_score,
            short_score=valid.short_score,
        )
        at = datetime(2026, 7, 29, 17, 20, tzinfo=UTC)
        with self.assertRaisesRegex(ValueError, "do not match"):
            adapt_two_sided_decision(
                invalid,
                proposal_id="invalid",
                proposal_time=at,
                context=classify_event_regime(at, (_window(),)),
            )

    def test_selftest_writes_hash_verified_immutable_audit(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = run_two_sided_event_gate_selftest(
                output_root=root,
                run_id="adapter-01",
            )
            loaded = load_two_sided_event_gate_audit(manifest)
            report = loaded["report"]
            self.assertEqual(report["scenario_count"], 6)
            self.assertEqual(report["normal_direction_preserved_count"], 2)
            self.assertEqual(report["event_direction_rejected_count"], 2)
            self.assertEqual(report["original_decision_changed_count"], 0)
            self.assertEqual(report["no_trade_escalated_count"], 0)
            self.assertEqual(report["direction_reversed_count"], 0)
            self.assertFalse(report["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_two_sided_event_gate_selftest(
                    output_root=root,
                    run_id="adapter-01",
                )

    def test_loader_detects_audit_tampering(self) -> None:
        with TemporaryDirectory() as name:
            manifest = run_two_sided_event_gate_selftest(
                output_root=Path(name),
                run_id="adapter-tamper",
            )
            report_path = manifest.parent / "report.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["orders_enabled"] = True
            report_path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_two_sided_event_gate_audit(manifest)


def _decision(action: str):
    config = ArbitrationConfig(Decimal("2"), Decimal(".55"), Decimal("3"), 50)
    if action == "LONG":
        long, short = _forecast("LONG", 14, ".70"), _forecast("SHORT", 1, ".30")
    elif action == "SHORT":
        long, short = _forecast("LONG", 0, ".25"), _forecast("SHORT", 15, ".72")
    else:
        long, short = _forecast("LONG", 4, ".52"), _forecast("SHORT", 3, ".49")
    return arbitrate_two_sided(long, short, config=config)


def _forecast(side: str, gross: int, probability: str) -> SideForecast:
    return SideForecast(
        side=side,
        expected_gross_ticks=Decimal(gross),
        estimated_round_trip_cost_ticks=Decimal("4"),
        uncertainty_penalty_ticks=Decimal("2"),
        probability_positive_after_cost=Decimal(probability),
        evidence_rows=100,
        quality_state="OK",
    )


def _window() -> ScheduledEventWindow:
    event_at = datetime(2026, 7, 29, 18, tzinfo=UTC)
    return ScheduledEventWindow(
        event_id="FED:FOMC:20260729:STATEMENT",
        event_family="FOMC_STATEMENT",
        source_id="SYNTHETIC_FEDERAL_RESERVE",
        scheduled_at=event_at,
        schedule_observed_at=datetime(2026, 7, 19, 8, tzinfo=UTC),
        pre_event_starts_at=event_at - timedelta(minutes=30),
        event_window_ends_at=event_at + timedelta(minutes=15),
        post_event_ends_at=event_at + timedelta(minutes=75),
        tentative_time=True,
    )
