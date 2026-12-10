"""Synthetic-only position lifecycle for testing shadow safety plumbing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from typing import Any, Mapping, Sequence

from trading_app.research.multitimeframe_candidate_evaluator import (
    is_scheduled_closure_gap,
)
from trading_app.research.shadow_candidate import ShadowDecision


@dataclass(frozen=True, slots=True)
class SyntheticQuote:
    """A deliberately fake bid/ask quote that cannot be confused with MT5 input."""

    event_time: datetime
    bid: Decimal
    ask: Decimal

    def __post_init__(self) -> None:
        if self.event_time.tzinfo is None or self.event_time.utcoffset() is None:
            raise ValueError("synthetic quote time must be timezone-aware")
        if self.bid <= 0 or self.ask < self.bid:
            raise ValueError("synthetic quote prices are invalid")


@dataclass(frozen=True, slots=True)
class ShadowPositionEvent:
    sequence: int
    event_time: datetime
    state_before: str
    state_after: str
    event_type: str
    reason: str
    bid: Decimal | None
    ask: Decimal | None
    entry_price: Decimal | None
    stop_price: Decimal | None
    previous_event_hash: str | None
    event_hash: str

    def json(self) -> dict[str, object]:
        value = asdict(self)
        value["event_time"] = self.event_time.isoformat()
        for name in ("bid", "ask", "entry_price", "stop_price"):
            item = value[name]
            value[name] = str(item) if item is not None else None
        return value


@dataclass(frozen=True, slots=True)
class ShadowPositionRun:
    final_state: str
    final_reason: str
    events: tuple[ShadowPositionEvent, ...]


def run_synthetic_position_lifecycle(
    *,
    decision: ShadowDecision,
    features: Mapping[str, Any],
    protocol: Mapping[str, Any],
    quotes: Sequence[SyntheticQuote],
    point: Decimal,
    tick_size: Decimal,
    input_role: str,
    preserve_open_at_end: bool = False,
) -> ShadowPositionRun:
    """Apply frozen entry/stop/hold rules to fake quotes and emit a hash chain."""

    if input_role != "SYNTHETIC_TICKS_ONLY":
        raise ValueError("position self-test accepts synthetic ticks only")
    if decision.intended_action != "LONG" or decision.delivery_state != "SHADOW_SIGNAL_ALLOWED":
        raise ValueError("position lifecycle requires a delivered synthetic LONG")
    if point <= 0 or tick_size <= 0:
        raise ValueError("point and tick size must be positive")
    if not quotes or any(type(value) is not SyntheticQuote for value in quotes):
        raise ValueError("position lifecycle requires explicit SyntheticQuote values")
    if any(quotes[index].event_time <= quotes[index - 1].event_time for index in range(1, len(quotes))):
        raise ValueError("synthetic quotes must be strictly chronological")

    candidate = protocol["candidate"]
    entry_rule = candidate["entry_rule"]
    execution = protocol["execution_assumptions"]
    gap_policy = execution["gap_policy"]
    latency = timedelta(milliseconds=int(entry_rule["latency_milliseconds"]))
    eligible_time = decision.checkpoint_time + latency
    entry_freshness = Decimal(str(gap_policy["entry_quote_freshness_seconds"]))
    maximum_gap = Decimal(str(gap_policy["in_position_max_unobserved_seconds"]))
    maximum_hold = timedelta(
        minutes=int(candidate["exit_rule_for_first_evaluation"]["maximum_holding_minutes"])
    )
    slippage = Decimal(str(execution["slippage_points_per_side"])) * point
    events: list[ShadowPositionEvent] = []
    _append_event(
        events,
        event_time=decision.checkpoint_time,
        state_before="IDLE",
        state_after="PENDING_ENTRY",
        event_type="SIGNAL_ACCEPTED",
        reason="SYNTHETIC_LONG_DELIVERED",
    )

    entry_quote = next((value for value in quotes if value.event_time >= eligible_time), None)
    if entry_quote is None:
        return _finish(
            events, "CENSORED", "NO_QUOTE_AFTER_LATENCY", quotes[-1].event_time
        )
    entry_delay = Decimal(str((entry_quote.event_time - eligible_time).total_seconds()))
    if entry_delay > entry_freshness:
        return _finish(
            events,
            "CENSORED",
            "STALE_ENTRY_QUOTE",
            entry_quote.event_time,
            quote=entry_quote,
        )
    spread_points = (entry_quote.ask - entry_quote.bid) / point
    if spread_points > Decimal(str(entry_rule["maximum_spread_points"])):
        return _finish(
            events,
            "BLOCKED",
            "ENTRY_SPREAD_LIMIT",
            entry_quote.event_time,
            quote=entry_quote,
        )

    entry_price = _ceil(entry_quote.ask + slippage, tick_size)
    spread_ticks = (entry_quote.ask - entry_quote.bid) / tick_size
    stop = candidate["protective_stop"]
    structure_ticks = Decimal(str(features["h1_distance_from_low_ticks"])) + Decimal(
        str(stop["stop_cost_buffer_multiplier"])
    ) * (spread_ticks + slippage / tick_size)
    noise_ticks = Decimal(str(stop["stop_noise_multiplier"])) * Decimal(
        str(features["h1_avg_m1_range_ticks"])
    )
    stop_price = _floor(entry_price - max(structure_ticks, noise_ticks) * tick_size, tick_size)
    _append_event(
        events,
        event_time=entry_quote.event_time,
        state_before="PENDING_ENTRY",
        state_after="OPEN",
        event_type="ENTRY_FILLED",
        reason="FIRST_ELIGIBLE_ASK_AFTER_LATENCY",
        quote=entry_quote,
        entry_price=entry_price,
        stop_price=stop_price,
    )

    deadline = entry_quote.event_time + maximum_hold
    previous = entry_quote
    for quote in quotes[quotes.index(entry_quote) + 1 :]:
        gap_seconds = Decimal(str((quote.event_time - previous.event_time).total_seconds()))
        if quote.bid <= stop_price:
            # A visible stop breach is executable evidence. It takes precedence
            # over uncertainty and records adverse gap-through at the first bid.
            reason = "PROTECTIVE_STOP_GAP" if gap_seconds > maximum_gap else "PROTECTIVE_STOP"
            return _finish(
                events,
                "CLOSED",
                reason,
                quote.event_time,
                quote=quote,
                entry_price=entry_price,
                stop_price=stop_price,
            )
        if gap_seconds > maximum_gap:
            reason = (
                "SCHEDULED_MARKET_CLOSURE"
                if is_scheduled_closure_gap(previous.event_time, quote.event_time)
                else "UNTRUSTED_IN_POSITION_GAP"
            )
            return _finish(
                events,
                "CENSORED",
                reason,
                quote.event_time,
                quote=quote,
                entry_price=entry_price,
                stop_price=stop_price,
            )
        if quote.event_time >= deadline:
            return _finish(
                events,
                "CLOSED",
                "MAXIMUM_HOLD",
                quote.event_time,
                quote=quote,
                entry_price=entry_price,
                stop_price=stop_price,
            )
        previous = quote
    if preserve_open_at_end:
        # Recovery tests need a durable OPEN checkpoint. Production-facing
        # callers keep the default and therefore fail closed at end-of-data.
        verify_event_hash_chain(events)
        return ShadowPositionRun("OPEN", "CHECKPOINT_SAVED", tuple(events))
    return _finish(
        events,
        "CENSORED",
        "END_OF_SYNTHETIC_DATA",
        quotes[-1].event_time,
        quote=quotes[-1],
        entry_price=entry_price,
        stop_price=stop_price,
    )


def append_synthetic_terminal_event(
    run: ShadowPositionRun,
    *,
    event_time: datetime,
    final_state: str,
    reason: str,
    input_role: str,
) -> ShadowPositionRun:
    """Finish one recovered fake OPEN position without any order operation."""

    if input_role != "SYNTHETIC_TICKS_ONLY":
        raise ValueError("recovery transition accepts synthetic ticks only")
    if run.final_state != "OPEN" or not run.events:
        raise ValueError("only a recovered OPEN synthetic position may continue")
    if final_state not in {"CLOSED", "CENSORED"}:
        raise ValueError("recovery transition must close or censor the position")
    if event_time <= run.events[-1].event_time:
        raise ValueError("recovery event must be after the saved checkpoint")
    events = list(run.events)
    last = events[-1]
    _append_event(
        events,
        event_time=event_time,
        state_before="OPEN",
        state_after=final_state,
        event_type="RECOVERY_TERMINATION",
        reason=reason,
        entry_price=last.entry_price,
        stop_price=last.stop_price,
    )
    verify_event_hash_chain(events)
    return ShadowPositionRun(final_state, reason, tuple(events))


def verify_event_hash_chain(events: Sequence[ShadowPositionEvent]) -> None:
    """Reject reordered or edited ledger events."""

    previous_hash: str | None = None
    for sequence, event in enumerate(events, start=1):
        if event.sequence != sequence or event.previous_event_hash != previous_hash:
            raise ValueError("shadow position event chain order is invalid")
        expected = _event_hash(
            sequence=event.sequence,
            event_time=event.event_time,
            state_before=event.state_before,
            state_after=event.state_after,
            event_type=event.event_type,
            reason=event.reason,
            bid=event.bid,
            ask=event.ask,
            entry_price=event.entry_price,
            stop_price=event.stop_price,
            previous_event_hash=event.previous_event_hash,
        )
        if event.event_hash != expected:
            raise ValueError("shadow position event hash mismatch")
        previous_hash = event.event_hash


def _finish(
    events: list[ShadowPositionEvent],
    final_state: str,
    reason: str,
    event_time: datetime,
    *,
    quote: SyntheticQuote | None = None,
    entry_price: Decimal | None = None,
    stop_price: Decimal | None = None,
) -> ShadowPositionRun:
    _append_event(
        events,
        event_time=event_time,
        state_before=events[-1].state_after,
        state_after=final_state,
        event_type="POSITION_TERMINATED",
        reason=reason,
        quote=quote,
        entry_price=entry_price,
        stop_price=stop_price,
    )
    verify_event_hash_chain(events)
    return ShadowPositionRun(final_state, reason, tuple(events))


def _append_event(
    events: list[ShadowPositionEvent],
    *,
    event_time: datetime,
    state_before: str,
    state_after: str,
    event_type: str,
    reason: str,
    quote: SyntheticQuote | None = None,
    entry_price: Decimal | None = None,
    stop_price: Decimal | None = None,
) -> None:
    allowed = {
        "IDLE": {"PENDING_ENTRY"},
        "PENDING_ENTRY": {"OPEN", "BLOCKED", "CENSORED"},
        "OPEN": {"CLOSED", "CENSORED"},
    }
    if state_after not in allowed.get(state_before, set()):
        raise ValueError(f"invalid shadow transition {state_before}->{state_after}")
    sequence = len(events) + 1
    previous_hash = events[-1].event_hash if events else None
    bid = quote.bid if quote else None
    ask = quote.ask if quote else None
    digest = _event_hash(
        sequence=sequence,
        event_time=event_time,
        state_before=state_before,
        state_after=state_after,
        event_type=event_type,
        reason=reason,
        bid=bid,
        ask=ask,
        entry_price=entry_price,
        stop_price=stop_price,
        previous_event_hash=previous_hash,
    )
    events.append(
        ShadowPositionEvent(
            sequence, event_time, state_before, state_after, event_type, reason,
            bid, ask, entry_price, stop_price, previous_hash, digest,
        )
    )


def _event_hash(**values: object) -> str:
    normalized = {
        key: (
            value.isoformat()
            if isinstance(value, datetime)
            else str(value)
            if isinstance(value, Decimal)
            else value
        )
        for key, value in values.items()
    }
    return hashlib.sha256(
        json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _ceil(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_CEILING) * step


def _floor(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_FLOOR) * step
