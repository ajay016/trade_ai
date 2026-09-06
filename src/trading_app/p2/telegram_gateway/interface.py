"""Small batch boundary for an eventual asynchronous Telegram adapter."""

from typing import Protocol

from trading_app.p2.schemas import MessageObservation


class TelegramObservationSource(Protocol):
    """Supply already received observations without messaging or order methods.

    An empty batch is not proof of a healthy connection. The real recorder
    will need explicit connection health and durable restart checkpoints.
    """

    def poll(self) -> tuple[MessageObservation, ...]: ...
