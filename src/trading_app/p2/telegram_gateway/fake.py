"""Finite in-memory source for offline development; no credentials or network."""

from collections.abc import Iterable

from trading_app.p2.schemas import MessageObservation


class FakeTelegramSource:
    def __init__(self, observations: Iterable[MessageObservation]) -> None:
        self._pending = tuple(observations)

    def poll(self) -> tuple[MessageObservation, ...]:
        """Deliver the supplied batch once, preserving its arrival order."""
        batch, self._pending = self._pending, ()
        return batch
