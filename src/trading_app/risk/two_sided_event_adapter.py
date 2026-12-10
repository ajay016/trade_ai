"""Typed bridge from two-sided research decisions to the event risk gate."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from trading_app.event_data.regimes import EventRegimeContext
from trading_app.research.two_sided_decision import TwoSidedDecision
from trading_app.risk.event_proposal_gate import (
    EntryProposal,
    EntryProposalAction,
    EventGatedProposal,
    apply_event_entry_gate,
)


@dataclass(frozen=True, slots=True)
class TwoSidedEventGateAudit:
    """Immutable before/after evidence with the original scores preserved."""

    original_decision: dict[str, object]
    proposal: EntryProposal
    gated_proposal: EventGatedProposal

    def to_dict(self) -> dict[str, object]:
        return {
            "original_decision": self.original_decision,
            "entry_proposal": {
                "proposal_id": self.proposal.proposal_id,
                "proposal_time": self.proposal.proposal_time.astimezone(
                    UTC
                ).isoformat(),
                "action": self.proposal.action.value,
                "source": self.proposal.source,
                "reason_codes": list(self.proposal.reason_codes),
            },
            "event_gated_proposal": self.gated_proposal.to_dict(),
            "original_decision_preserved": True,
            "scores_probabilities_utility_changed": False,
            "direction_created": False,
            "direction_reversed": False,
            "orders_enabled": False,
        }


def adapt_two_sided_decision(
    decision: TwoSidedDecision,
    *,
    proposal_id: str,
    proposal_time: datetime,
    context: EventRegimeContext,
) -> TwoSidedEventGateAudit:
    """Copy decision intent into the reject-only gate without recomputing it."""

    try:
        action = EntryProposalAction(decision.action)
    except ValueError as error:
        raise ValueError(
            "two-sided decision action must be LONG, SHORT, or NO_TRADE"
        ) from error
    _validate_decision_shape(decision, action)

    # Snapshot first. The adapter is deliberately prohibited from recalculating
    # either side's probability, utility, eligibility, or reason codes.
    original = decision.json()
    proposal = EntryProposal(
        proposal_id=proposal_id,
        proposal_time=proposal_time,
        action=action,
        source="TWO_SIDED_RESEARCH_DECISION",
        reason_codes=(f"SOURCE_{decision.decision_code}",),
    )
    gated = apply_event_entry_gate(proposal, context=context)
    if decision.json() != original:
        raise RuntimeError("two-sided decision changed while applying event gate")
    return TwoSidedEventGateAudit(
        original_decision=original,
        proposal=proposal,
        gated_proposal=gated,
    )


def _validate_decision_shape(
    decision: TwoSidedDecision,
    action: EntryProposalAction,
) -> None:
    """Fail closed when an upstream decision contradicts its selected side."""

    if action is EntryProposalAction.NO_TRADE:
        if (
            decision.selected_side is not None
            or decision.selected_net_utility_ticks is not None
        ):
            raise ValueError("NO_TRADE decision cannot carry a selected side")
        return
    if decision.selected_side != action.value:
        raise ValueError("directional decision and selected side do not match")
    if decision.selected_net_utility_ticks is None:
        raise ValueError("directional decision requires selected net utility")
