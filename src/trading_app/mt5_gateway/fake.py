"""Deterministic fake MT5 responses for tests and local development."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable, Mapping
from datetime import datetime

from trading_app.schemas import HistoricalMarketTick, MarketBar, MarketTick, SymbolSpecification


class FakeMT5Gateway:
    """In-memory, read-only gateway with no credentials or order methods."""

    def __init__(
        self,
        specifications: Mapping[str, SymbolSpecification],
        ticks: Mapping[str, Iterable[MarketTick]],
        historical_ticks: Mapping[str, Iterable[HistoricalMarketTick]] | None = None,
        bars: Mapping[tuple[str, str], Iterable[MarketBar]] | None = None,
    ) -> None:
        self._specifications = dict(specifications)
        self._ticks = {symbol: deque(values) for symbol, values in ticks.items()}
        self._historical_ticks = {
            symbol: list(values) for symbol, values in (historical_ticks or {}).items()
        }
        self._bars = {key: list(values) for key, values in (bars or {}).items()}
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

    def get_ticks_range(
        self,
        broker_symbol: str,
        start: datetime,
        end: datetime,
    ) -> list[HistoricalMarketTick]:
        self.calls[("get_ticks_range", broker_symbol)] += 1
        values = self._historical_ticks.get(broker_symbol)
        if values is None:
            raise LookupError(f"no fake MT5 tick history for: {broker_symbol}")
        return [value for value in values if start <= value.event_time < end]

    def get_bars_range(
        self,
        broker_symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[MarketBar]:
        self.calls[("get_bars_range", f"{broker_symbol}:{timeframe}")] += 1
        values = self._bars.get((broker_symbol, timeframe))
        if values is None:
            raise LookupError(f"no fake MT5 {timeframe} bar history for: {broker_symbol}")
        return [value for value in values if start <= value.start_time < end]
