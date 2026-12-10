"""Recovery and idempotency rules for synthetic shadow position ledgers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Iterable, Mapping, Sequence

from trading_app.research.shadow_position_state import (
    ShadowPositionEvent,
    ShadowPositionRun,
    append_synthetic_terminal_event,
    verify_event_hash_chain,
)

_SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,191}$")


@dataclass(frozen=True, slots=True)
class RecoveredShadowPosition:
    position_id: str
    run: ShadowPositionRun
    processed_event_keys: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RecoveryAction:
    event_key: str
    disposition: str
    state_before: str
    state_after: str
    event_count_before: int
    event_count_after: int

    def json(self) -> dict[str, object]:
        return {
            "event_key": self.event_key,
            "disposition": self.disposition,
            "state_before": self.state_before,
            "state_after": self.state_after,
            "event_count_before": self.event_count_before,
            "event_count_after": self.event_count_after,
        }


def recover_synthetic_position(
    *,
    position_id: str,
    events: Sequence[ShadowPositionEvent],
    processed_event_keys: Iterable[str] = (),
    input_role: str,
) -> RecoveredShadowPosition:
    """Reconstruct state from a verified fake ledger after a process restart."""

    if input_role != "SYNTHETIC_TICKS_ONLY":
        raise ValueError("position recovery accepts synthetic ticks only")
    if not _SAFE_KEY.fullmatch(position_id):
        raise ValueError("position ID contains unsupported characters")
    if not events:
        raise ValueError("position recovery requires ledger events")
    verify_event_hash_chain(events)
    keys = tuple(processed_event_keys)
    if len(keys) != len(set(keys)) or any(not _SAFE_KEY.fullmatch(value) for value in keys):
        raise ValueError("processed recovery event keys are invalid or duplicated")
    state = events[-1].state_after
    reason = events[-1].reason if state in {"CLOSED", "CENSORED", "BLOCKED"} else "CHECKPOINT_RECOVERED"
    return RecoveredShadowPosition(
        position_id,
        ShadowPositionRun(state, reason, tuple(events)),
        keys,
    )


def apply_recovery_transition(
    recovered: RecoveredShadowPosition,
    *,
    event_key: str,
    event_time: datetime,
    final_state: str,
    reason: str,
    input_role: str,
) -> tuple[RecoveredShadowPosition, RecoveryAction]:
    """Apply one fake continuation once; replaying its key changes nothing."""

    if input_role != "SYNTHETIC_TICKS_ONLY":
        raise ValueError("recovery transition accepts synthetic ticks only")
    if not _SAFE_KEY.fullmatch(event_key):
        raise ValueError("recovery event key contains unsupported characters")
    before = recovered.run.final_state
    count = len(recovered.run.events)
    if event_key in recovered.processed_event_keys:
        return recovered, RecoveryAction(
            event_key, "DUPLICATE_IGNORED", before, before, count, count
        )
    if before in {"CLOSED", "CENSORED", "BLOCKED"}:
        return recovered, RecoveryAction(
            event_key, "TERMINAL_STATE_IGNORED", before, before, count, count
        )
    continued = append_synthetic_terminal_event(
        recovered.run,
        event_time=event_time,
        final_state=final_state,
        reason=reason,
        input_role=input_role,
    )
    updated = RecoveredShadowPosition(
        recovered.position_id,
        continued,
        (*recovered.processed_event_keys, event_key),
    )
    return updated, RecoveryAction(
        event_key,
        "APPLIED_ONCE",
        before,
        continued.final_state,
        count,
        len(continued.events),
    )


def load_shadow_position_events(
    rows: Iterable[Mapping[str, Any]],
) -> tuple[ShadowPositionEvent, ...]:
    """Deserialize a persisted synthetic ledger and verify its hash chain."""

    events = tuple(_event_from_json(value) for value in rows)
    verify_event_hash_chain(events)
    return events


def _event_from_json(value: Mapping[str, Any]) -> ShadowPositionEvent:
    def optional_decimal(name: str) -> Decimal | None:
        item = value.get(name)
        return Decimal(str(item)) if item is not None else None

    return ShadowPositionEvent(
        sequence=int(value["sequence"]),
        event_time=datetime.fromisoformat(str(value["event_time"])),
        state_before=str(value["state_before"]),
        state_after=str(value["state_after"]),
        event_type=str(value["event_type"]),
        reason=str(value["reason"]),
        bid=optional_decimal("bid"),
        ask=optional_decimal("ask"),
        entry_price=optional_decimal("entry_price"),
        stop_price=optional_decimal("stop_price"),
        previous_event_hash=(
            str(value["previous_event_hash"])
            if value.get("previous_event_hash") is not None
            else None
        ),
        event_hash=str(value["event_hash"]),
    )
