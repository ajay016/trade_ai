"""Deterministic schedule-only event regimes for XAUUSD risk context."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Iterable, Mapping

from trading_app.event_data.schemas import MacroRelease, MacroReleaseState


class EventRegime(StrEnum):
    """Mutually exclusive event-risk state at one decision timestamp."""

    NORMAL = "NORMAL"
    PRE_EVENT_LOCKOUT = "PRE_EVENT_LOCKOUT"
    EVENT_WINDOW = "EVENT_WINDOW"
    POST_EVENT_STABILIZATION = "POST_EVENT_STABILIZATION"


_REGIME_PRIORITY = {
    EventRegime.NORMAL: 0,
    EventRegime.POST_EVENT_STABILIZATION: 1,
    EventRegime.PRE_EVENT_LOCKOUT: 2,
    EventRegime.EVENT_WINDOW: 3,
}


@dataclass(frozen=True, slots=True)
class EventImpactPolicy:
    """Reviewed fixed safety window for one official event family."""

    event_family: str
    pre_event_seconds: int
    event_window_seconds: int
    post_event_seconds: int

    def __post_init__(self) -> None:
        if not self.event_family:
            raise ValueError("event policy family is required")
        values = (
            self.pre_event_seconds,
            self.event_window_seconds,
            self.post_event_seconds,
        )
        if any(value <= 0 for value in values):
            raise ValueError("event policy windows must be positive")
        if any(value > 24 * 60 * 60 for value in values):
            raise ValueError("event policy windows cannot exceed one day")

    def to_dict(self) -> dict[str, object]:
        return {
            "event_family": self.event_family,
            "pre_event_seconds": self.pre_event_seconds,
            "event_window_seconds": self.event_window_seconds,
            "post_event_seconds": self.post_event_seconds,
        }


@dataclass(frozen=True, slots=True)
class ScheduledEventWindow:
    """One active schedule row expanded into deterministic UTC boundaries."""

    event_id: str
    event_family: str
    source_id: str
    scheduled_at: datetime
    schedule_observed_at: datetime
    pre_event_starts_at: datetime
    event_window_ends_at: datetime
    post_event_ends_at: datetime
    tentative_time: bool

    def __post_init__(self) -> None:
        for name, value in (
            ("scheduled_at", self.scheduled_at),
            ("schedule_observed_at", self.schedule_observed_at),
            ("pre_event_starts_at", self.pre_event_starts_at),
            ("event_window_ends_at", self.event_window_ends_at),
            ("post_event_ends_at", self.post_event_ends_at),
        ):
            _require_aware(value, name)
        if not (
            self.pre_event_starts_at
            < self.scheduled_at
            < self.event_window_ends_at
            < self.post_event_ends_at
        ):
            raise ValueError("event window boundaries are not chronological")

    def regime_at(self, value: datetime) -> EventRegime:
        """Classify one timestamp using half-open, non-overlapping intervals."""

        _require_aware(value, "classification timestamp")
        observed = value.astimezone(UTC)
        if self.pre_event_starts_at <= observed < self.scheduled_at:
            return EventRegime.PRE_EVENT_LOCKOUT
        if self.scheduled_at <= observed < self.event_window_ends_at:
            return EventRegime.EVENT_WINDOW
        if self.event_window_ends_at <= observed < self.post_event_ends_at:
            return EventRegime.POST_EVENT_STABILIZATION
        return EventRegime.NORMAL

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": self.event_id,
            "event_family": self.event_family,
            "source_id": self.source_id,
            "scheduled_at": self.scheduled_at.astimezone(UTC).isoformat(),
            "schedule_observed_at": (
                self.schedule_observed_at.astimezone(UTC).isoformat()
            ),
            "pre_event_starts_at": (
                self.pre_event_starts_at.astimezone(UTC).isoformat()
            ),
            "event_window_ends_at": (
                self.event_window_ends_at.astimezone(UTC).isoformat()
            ),
            "post_event_ends_at": (
                self.post_event_ends_at.astimezone(UTC).isoformat()
            ),
            "tentative_time": self.tentative_time,
        }


@dataclass(frozen=True, slots=True)
class EventWindowMatch:
    """One event whose non-normal window contains the requested timestamp."""

    window: ScheduledEventWindow
    regime: EventRegime

    def to_dict(self) -> dict[str, object]:
        return {
            **self.window.to_dict(),
            "regime": self.regime.value,
            "blocks_new_entries": True,
        }


@dataclass(frozen=True, slots=True)
class EventRegimeContext:
    """Deterministic result consumed later by an independent risk service."""

    classified_at: datetime
    regime: EventRegime
    active_events: tuple[EventWindowMatch, ...]
    next_event: ScheduledEventWindow | None

    @property
    def blocks_new_entries(self) -> bool:
        return self.regime is not EventRegime.NORMAL

    def to_dict(self) -> dict[str, object]:
        return {
            "classified_at": self.classified_at.astimezone(UTC).isoformat(),
            "regime": self.regime.value,
            "blocks_new_entries": self.blocks_new_entries,
            "active_events": [item.to_dict() for item in self.active_events],
            "next_event": (
                self.next_event.to_dict()
                if self.next_event is not None
                else None
            ),
            "direction_prediction": None,
            "long_probability": None,
            "short_probability": None,
        }


def default_xauusd_event_policies() -> dict[str, EventImpactPolicy]:
    """Return explicit conservative v1 windows; none are model-fitted."""

    ordinary_release = {
        "pre_event_seconds": 15 * 60,
        "event_window_seconds": 5 * 60,
        "post_event_seconds": 30 * 60,
    }
    return {
        family: EventImpactPolicy(event_family=family, **ordinary_release)
        for family in ("CPI", "PPI", "EMPLOYMENT_SITUATION")
    } | {
        "FOMC_STATEMENT": EventImpactPolicy(
            event_family="FOMC_STATEMENT",
            pre_event_seconds=30 * 60,
            event_window_seconds=15 * 60,
            post_event_seconds=60 * 60,
        )
    }


def build_scheduled_event_windows(
    releases: Iterable[MacroRelease],
    *,
    policies: Mapping[str, EventImpactPolicy] | None = None,
) -> tuple[ScheduledEventWindow, ...]:
    """Expand active schedule rows without inspecting price or outcomes."""

    selected_policies = dict(policies or default_xauusd_event_policies())
    windows: list[ScheduledEventWindow] = []
    seen: set[str] = set()
    for release in releases:
        if release.event_id in seen:
            raise ValueError(f"duplicate effective event ID: {release.event_id}")
        seen.add(release.event_id)
        if release.state is MacroReleaseState.CANCELLED:
            continue
        if release.state is not MacroReleaseState.SCHEDULED:
            raise ValueError("event regime accepts schedule rows only")
        try:
            policy = selected_policies[release.event_family]
        except KeyError as error:
            raise ValueError(
                f"no event policy for family {release.event_family!r}"
            ) from error
        if policy.event_family != release.event_family:
            raise ValueError("event policy key and family do not match")
        scheduled_at = release.scheduled_at.astimezone(UTC)
        windows.append(
            ScheduledEventWindow(
                event_id=release.event_id,
                event_family=release.event_family,
                source_id=release.source_id,
                scheduled_at=scheduled_at,
                schedule_observed_at=release.schedule_observed_at.astimezone(
                    UTC
                ),
                pre_event_starts_at=scheduled_at
                - timedelta(seconds=policy.pre_event_seconds),
                event_window_ends_at=scheduled_at
                + timedelta(seconds=policy.event_window_seconds),
                post_event_ends_at=scheduled_at
                + timedelta(
                    seconds=(
                        policy.event_window_seconds
                        + policy.post_event_seconds
                    )
                ),
                tentative_time=(
                    release.unit == "TENTATIVE_STANDARD_1400_ET"
                ),
            )
        )
    return tuple(
        sorted(windows, key=lambda item: (item.scheduled_at, item.event_id))
    )


def classify_event_regime(
    value: datetime,
    windows: Iterable[ScheduledEventWindow],
) -> EventRegimeContext:
    """Resolve overlapping event windows with the most restrictive state."""

    _require_aware(value, "classification timestamp")
    classified_at = value.astimezone(UTC)
    all_windows = tuple(windows)
    matches = tuple(
        EventWindowMatch(window=window, regime=regime)
        for window in all_windows
        if (regime := window.regime_at(classified_at))
        is not EventRegime.NORMAL
    )
    # EVENT beats PRE, which beats POST. We retain every overlapping event so
    # the risk explanation never hides a secondary release.
    active = tuple(
        sorted(
            matches,
            key=lambda item: (
                -_REGIME_PRIORITY[item.regime],
                item.window.scheduled_at,
                item.window.event_id,
            ),
        )
    )
    regime = (
        max(
            (item.regime for item in active),
            key=_REGIME_PRIORITY.__getitem__,
        )
        if active
        else EventRegime.NORMAL
    )
    next_event = min(
        (
            window
            for window in all_windows
            if window.pre_event_starts_at > classified_at
        ),
        key=lambda item: (item.pre_event_starts_at, item.event_id),
        default=None,
    )
    return EventRegimeContext(
        classified_at=classified_at,
        regime=regime,
        active_events=active,
        next_event=next_event,
    )


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
