"""Deterministic fake MT5 responses for tests and local development."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable, Mapping

from trading_app.schemas import MarketTick, SymbolSpecification


class FakeMT5Gateway:
    """In-memory, read-only gateway with no credentials or order methods."""

    def __init__(
        self,
        specifications: Mapping[str, SymbolSpecification],
        ticks: Mapping[str, Iterable[MarketTick]],
    ) -> None:
        self._specifications = dict(specifications)
        self._ticks = {symbol: deque(values) for symbol, values in ticks.items()}
        self.calls: dict[tuple[str, str], int] = defaultdict(int)

    def get_symbol_specification(self, broker_symbol: str) -> SymbolSpecification:
        self.calls[("get_symbol_specification", broker_symbol)] += 1
        try:
            return self._specifications[broker_symbol]
        except KeyError as exc:
            raise LookupError(f"unknown fake MT5 symbol: {broker_symbol}") from exc

    def get_latest_tick(self, broker_symbol: str) -> MarketTick:
        self.calls[("get_latest_tick", broker_symbol)] += 1
        try:
            queue = self._ticks[broker_symbol]
        except KeyError as exc:
            raise LookupError(f"unknown fake MT5 symbol: {broker_symbol}") from exc
        if not queue:
            raise LookupError(f"no fake MT5 ticks remain for: {broker_symbol}")
        return queue.popleft()
