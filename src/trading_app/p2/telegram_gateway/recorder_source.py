"""Asynchronous receive-only boundary used by the durable recorder."""

from typing import Protocol
from dataclasses import dataclass
from trading_app.p2.schemas import MessageObservation


class RetryableSourceError(Exception):
    def __init__(self, code="DISCONNECTED", retry_after=1):
        super().__init__(code)
        self.code, self.retry_after = code, retry_after


class SourceError(Exception):
    """Static safe error code only; never raw RPC text or payloads."""


@dataclass(frozen=True)
class HistoryPage:
    events: tuple[MessageObservation, ...]
    next_before: int
    exhausted: bool


class RecorderSource(Protocol):
    async def connect(self) -> None: ...
    async def close(self) -> None: ...
    async def history(self, chat: int, before: int, limit: int) -> HistoryPage: ...
    async def verify(self, chat: int, ids: list[int]) -> tuple[tuple[MessageObservation, ...], list[int]]: ...
    async def poll(self, timeout: float) -> tuple[MessageObservation, ...]: ...
    async def health(self) -> None: ...
