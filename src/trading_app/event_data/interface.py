"""Read-only boundaries for provider event messages and normalized releases."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, Sequence

from trading_app.event_data.schemas import MacroRelease, RawEventMessage


class EventDataGateway(Protocol):
    """Collect provider messages without exposing any write or trading method."""

    def collect(self) -> Sequence[RawEventMessage]:
        """Return messages already stamped with local UTC arrival."""


class MacroReleaseAdapter(Protocol):
    """Normalize one already-received provider message."""

    def parse(
        self,
        message: RawEventMessage,
        *,
        processed_at: datetime,
    ) -> MacroRelease:
        """Parse without changing the envelope's trusted arrival timestamp."""


class MacroScheduleAdapter(Protocol):
    """Normalize many schedule entries from one received calendar message."""

    def parse_many(
        self,
        message: RawEventMessage,
        *,
        processed_at: datetime,
    ) -> Sequence[MacroRelease]:
        """Parse schedules while preserving the envelope's trusted arrival."""
