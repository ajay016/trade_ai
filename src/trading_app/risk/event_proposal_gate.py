"""Reject-only scheduled-event gate for entry proposals."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from trading_app.event_data.regimes import EventRegime, EventRegimeContext


class EntryProposalAction(StrEnum):
    """Only actions that can reach the future new-entry risk boundary."""

    LONG = "LONG"
    SHORT = "SHORT"
    NO_TRADE = "NO_TRADE"


@dataclass(frozen=True, slots=True)
class EntryProposal:
    """Model/research intent with no order or position authority."""

    proposal_id: str
    proposal_time: datetime
    action: EntryProposalAction
    source: str
    reason_codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_aware(self.proposal_time, "proposal_time")
        if not self.proposal_id.strip() or not self.source.strip():
            raise ValueError("proposal identity and source are required")
        if any(not value.strip() for value in self.reason_codes):
            raise ValueError("proposal reason codes cannot be empty")


@dataclass(frozen=True, slots=True)
class EventGatedProposal:
    """Auditable result that can preserve or reduce, never escalate, intent."""

    proposal_id: str
    proposal_time: datetime
    source: str
    original_action: EntryProposalAction
    final_action: EntryProposalAction
    decision_code: str
    event_regime: EventRegime
    event_blocked: bool
    active_event_ids: tuple[str, ...]
    reason_codes: tuple[str, ...]

    def __post_init__(self) -> None:
        _require_aware(self.proposal_time, "proposal_time")
        if not self.proposal_id.strip() or not self.source.strip():
            raise ValueError("gated proposal identity and source are required")
        if not self.decision_code.strip():
            raise ValueError("event gate decision code is required")
        if self.original_action is EntryProposalAction.NO_TRADE:
            if self.final_action is not EntryProposalAction.NO_TRADE:
                raise ValueError("event gate cannot escalate NO_TRADE")
        elif self.final_action not in {
            self.original_action,
            EntryProposalAction.NO_TRADE,
        }:
            raise ValueError("event gate cannot reverse proposal direction")
        if self.event_regime is EventRegime.NORMAL:
            if self.event_blocked:
                raise ValueError("NORMAL event context cannot block an entry")
            if self.active_event_ids:
                raise ValueError("NORMAL event context cannot have active events")
        else:
            if not self.event_blocked or not self.active_event_ids:
                raise ValueError(
                    "non-normal event context must identify its blocking events"
                )
            if self.final_action is not EntryProposalAction.NO_TRADE:
                raise ValueError("event-risk context must reject entry intent")

    def to_dict(self) -> dict[str, object]:
        return {
            "proposal_id": self.proposal_id,
            "proposal_time": self.proposal_time.astimezone(UTC).isoformat(),
            "source": self.source,
            "original_action": self.original_action.value,
            "final_action": self.final_action.value,
            "decision_code": self.decision_code,
            "event_regime": self.event_regime.value,
            "event_blocked": self.event_blocked,
            "active_event_ids": list(self.active_event_ids),
            "reason_codes": list(self.reason_codes),
            "direction_created": False,
            "direction_reversed": False,
            "position_managed": False,
            "orders_enabled": False,
        }


def apply_event_entry_gate(
    proposal: EntryProposal,
    *,
    context: EventRegimeContext,
) -> EventGatedProposal:
    """Preserve intent in NORMAL; reject directional intent otherwise."""

    proposal_time = proposal.proposal_time.astimezone(UTC)
    context_time = context.classified_at.astimezone(UTC)
    if proposal_time != context_time:
        raise ValueError(
            "proposal and event context must describe the same timestamp"
        )
    active_event_ids = tuple(
        sorted({item.window.event_id for item in context.active_events})
    )
    reasons = list(proposal.reason_codes)

    if context.regime is EventRegime.NORMAL:
        if context.blocks_new_entries or active_event_ids:
            raise ValueError("NORMAL event context is internally inconsistent")
        if proposal.action is EntryProposalAction.NO_TRADE:
            decision_code = "PROPOSAL_ALREADY_NO_TRADE"
        else:
            decision_code = "EVENT_GATE_PASSED_NORMAL"
        final_action = proposal.action
        blocked = False
    else:
        if not context.blocks_new_entries or not active_event_ids:
            raise ValueError("event-risk context is internally inconsistent")
        # This gate is monotonic: it may remove directional intent but may
        # never create intent or replace LONG with SHORT (or vice versa).
        final_action = EntryProposalAction.NO_TRADE
        blocked = True
        if proposal.action is EntryProposalAction.NO_TRADE:
            decision_code = "PROPOSAL_ALREADY_NO_TRADE"
        else:
            decision_code = "NO_TRADE_EVENT_LOCKOUT"
        reasons.append(f"EVENT_REGIME_{context.regime.value}")
        reasons.extend(f"EVENT_ID_{event_id}" for event_id in active_event_ids)

    return EventGatedProposal(
        proposal_id=proposal.proposal_id,
        proposal_time=proposal_time,
        source=proposal.source,
        original_action=proposal.action,
        final_action=final_action,
        decision_code=decision_code,
        event_regime=context.regime,
        event_blocked=blocked,
        active_event_ids=active_event_ids,
        reason_codes=tuple(dict.fromkeys(reasons)),
    )


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
