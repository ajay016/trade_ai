"""Tests for the monotonic, reject-only scheduled-event proposal gate."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest import TestCase

from trading_app.event_data.regimes import (
    EventRegime,
    EventRegimeContext,
    EventWindowMatch,
    ScheduledEventWindow,
    classify_event_regime,
)
from trading_app.risk.event_proposal_gate import (
    EntryProposal,
    EntryProposalAction,
    EventGatedProposal,
    apply_event_entry_gate,
)
from trading_app.services.event_proposal_gate_selftest import (
    run_event_proposal_gate_selftest,
)


class EventProposalGateTests(TestCase):
    def test_normal_preserves_long_and_short_without_creating_direction(self) -> None:
        at = datetime(2026, 7, 29, 17, 20, tzinfo=UTC)
        context = classify_event_regime(at, (_window(),))

        for action in (EntryProposalAction.LONG, EntryProposalAction.SHORT):
            with self.subTest(action=action):
                result = apply_event_entry_gate(
                    _proposal(action, at),
                    context=context,
                )
                self.assertEqual(result.original_action, action)
                self.assertEqual(result.final_action, action)
                self.assertEqual(
                    result.decision_code,
                    "EVENT_GATE_PASSED_NORMAL",
                )
                self.assertFalse(result.event_blocked)
                self.assertEqual(result.active_event_ids, ())

    def test_each_non_normal_state_rejects_both_directions(self) -> None:
        times = (
            datetime(2026, 7, 29, 17, 45, tzinfo=UTC),
            datetime(2026, 7, 29, 18, 5, tzinfo=UTC),
            datetime(2026, 7, 29, 18, 30, tzinfo=UTC),
        )
        expected = (
            EventRegime.PRE_EVENT_LOCKOUT,
            EventRegime.EVENT_WINDOW,
            EventRegime.POST_EVENT_STABILIZATION,
        )

        for at, regime in zip(times, expected, strict=True):
            for action in (
                EntryProposalAction.LONG,
                EntryProposalAction.SHORT,
            ):
                with self.subTest(at=at, action=action):
                    result = apply_event_entry_gate(
                        _proposal(action, at),
                        context=classify_event_regime(at, (_window(),)),
                    )
                    self.assertEqual(result.event_regime, regime)
                    self.assertEqual(
                        result.final_action,
                        EntryProposalAction.NO_TRADE,
                    )
                    self.assertEqual(
                        result.decision_code,
                        "NO_TRADE_EVENT_LOCKOUT",
                    )
                    self.assertTrue(result.event_blocked)
                    self.assertIn(
                        "FED:FOMC:20260729:STATEMENT",
                        result.active_event_ids,
                    )

    def test_no_trade_never_becomes_directional_in_any_state(self) -> None:
        times = (
            datetime(2026, 7, 29, 17, 20, tzinfo=UTC),
            datetime(2026, 7, 29, 17, 45, tzinfo=UTC),
            datetime(2026, 7, 29, 18, 5, tzinfo=UTC),
            datetime(2026, 7, 29, 18, 30, tzinfo=UTC),
        )

        for at in times:
            with self.subTest(at=at):
                result = apply_event_entry_gate(
                    _proposal(EntryProposalAction.NO_TRADE, at),
                    context=classify_event_regime(at, (_window(),)),
                )
                self.assertEqual(
                    result.final_action,
                    EntryProposalAction.NO_TRADE,
                )
                self.assertEqual(
                    result.decision_code,
                    "PROPOSAL_ALREADY_NO_TRADE",
                )

    def test_preserves_every_overlapping_event_and_reason(self) -> None:
        at = datetime(2026, 7, 29, 18, 5, tzinfo=UTC)
        first = _window()
        second = ScheduledEventWindow(
            event_id="BLS:CPI-OVERLAP",
            event_family="CPI",
            source_id="BLS_OFFICIAL",
            scheduled_at=datetime(2026, 7, 29, 18, 10, tzinfo=UTC),
            schedule_observed_at=datetime(2026, 7, 20, tzinfo=UTC),
            pre_event_starts_at=datetime(
                2026, 7, 29, 17, 55, tzinfo=UTC
            ),
            event_window_ends_at=datetime(
                2026, 7, 29, 18, 15, tzinfo=UTC
            ),
            post_event_ends_at=datetime(
                2026, 7, 29, 18, 45, tzinfo=UTC
            ),
            tentative_time=False,
        )

        result = apply_event_entry_gate(
            _proposal(EntryProposalAction.LONG, at),
            context=classify_event_regime(at, (first, second)),
        )

        self.assertEqual(
            result.active_event_ids,
            ("BLS:CPI-OVERLAP", "FED:FOMC:20260729:STATEMENT"),
        )
        self.assertIn("SOURCE_MODEL_REASON", result.reason_codes)
        self.assertIn("EVENT_REGIME_EVENT_WINDOW", result.reason_codes)
        self.assertIn("EVENT_ID_BLS:CPI-OVERLAP", result.reason_codes)

    def test_timestamp_mismatch_fails_closed(self) -> None:
        at = datetime(2026, 7, 29, 17, 45, tzinfo=UTC)

        with self.assertRaisesRegex(ValueError, "same timestamp"):
            apply_event_entry_gate(
                _proposal(
                    EntryProposalAction.LONG,
                    at + timedelta(seconds=1),
                ),
                context=classify_event_regime(at, (_window(),)),
            )

    def test_result_contract_rejects_escalation_and_reversal(self) -> None:
        at = datetime(2026, 7, 29, 17, 20, tzinfo=UTC)

        with self.assertRaisesRegex(ValueError, "escalate"):
            EventGatedProposal(
                proposal_id="invalid-escalation",
                proposal_time=at,
                source="SYNTHETIC",
                original_action=EntryProposalAction.NO_TRADE,
                final_action=EntryProposalAction.LONG,
                decision_code="INVALID",
                event_regime=EventRegime.NORMAL,
                event_blocked=False,
                active_event_ids=(),
                reason_codes=(),
            )
        with self.assertRaisesRegex(ValueError, "reverse"):
            EventGatedProposal(
                proposal_id="invalid-reversal",
                proposal_time=at,
                source="SYNTHETIC",
                original_action=EntryProposalAction.LONG,
                final_action=EntryProposalAction.SHORT,
                decision_code="INVALID",
                event_regime=EventRegime.NORMAL,
                event_blocked=False,
                active_event_ids=(),
                reason_codes=(),
            )

    def test_inconsistent_context_fails_closed(self) -> None:
        at = datetime(2026, 7, 29, 18, 5, tzinfo=UTC)
        window = _window()
        inconsistent = EventRegimeContext(
            classified_at=at,
            regime=EventRegime.EVENT_WINDOW,
            active_events=(
                EventWindowMatch(
                    window=window,
                    regime=EventRegime.EVENT_WINDOW,
                ),
            ),
            next_event=None,
        )
        # Simulate a corrupted context implementation overriding the property
        # is impossible with this frozen type; removing the active event is the
        # representable inconsistency that the gate can independently detect.
        inconsistent_empty = EventRegimeContext(
            classified_at=at,
            regime=inconsistent.regime,
            active_events=(),
            next_event=None,
        )

        with self.assertRaisesRegex(ValueError, "inconsistent"):
            apply_event_entry_gate(
                _proposal(EntryProposalAction.LONG, at),
                context=inconsistent_empty,
            )

    def test_selftest_proves_no_escalation_reversal_mt5_or_orders(self) -> None:
        report = run_event_proposal_gate_selftest()

        self.assertEqual(report["scenario_count"], 7)
        self.assertEqual(
            report["directional_preserved_in_normal_count"],
            2,
        )
        self.assertEqual(report["directional_rejected_by_event_count"], 3)
        self.assertEqual(report["no_trade_escalated_count"], 0)
        self.assertEqual(report["direction_reversal_count"], 0)
        self.assertFalse(report["real_schedule_opened"])
        self.assertFalse(report["price_data_opened"])
        self.assertFalse(report["outcomes_opened"])
        self.assertFalse(report["ml_training_performed"])
        self.assertFalse(report["mt5_connected"])
        self.assertFalse(report["orders_enabled"])


def _proposal(
    action: EntryProposalAction,
    at: datetime,
) -> EntryProposal:
    return EntryProposal(
        proposal_id=f"proposal-{action.value.lower()}-{at:%H%M%S}",
        proposal_time=at,
        action=action,
        source="SYNTHETIC_RESEARCH_PROPOSAL",
        reason_codes=("SOURCE_MODEL_REASON",),
    )


def _window() -> ScheduledEventWindow:
    event_at = datetime(2026, 7, 29, 18, tzinfo=UTC)
    return ScheduledEventWindow(
        event_id="FED:FOMC:20260729:STATEMENT",
        event_family="FOMC_STATEMENT",
        source_id="FEDERAL_RESERVE_OFFICIAL",
        scheduled_at=event_at,
        schedule_observed_at=datetime(2026, 7, 19, 8, tzinfo=UTC),
        pre_event_starts_at=event_at - timedelta(minutes=30),
        event_window_ends_at=event_at + timedelta(minutes=15),
        post_event_ends_at=event_at + timedelta(minutes=75),
        tentative_time=True,
    )
