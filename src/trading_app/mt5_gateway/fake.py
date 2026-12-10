"""Deterministic fake MT5 responses for tests and local development."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime

from trading_app.schemas import (
    AvailabilityState,
    BarHistoryAvailability,
    BrokerSymbolMetadata,
    HistoricalMarketTick,
    MT5DemoIdentity,
    MarketBar,
    MarketTick,
    SymbolSpecification,
)


class FakeMT5Gateway:
    """In-memory, read-only gateway with no credentials or order methods."""

    def __init__(
        self,
        specifications: Mapping[str, SymbolSpecification],
        ticks: Mapping[str, Iterable[MarketTick]],
        historical_ticks: Mapping[str, Iterable[HistoricalMarketTick]] | None = None,
        bars: Mapping[tuple[str, str], Iterable[MarketBar]] | None = None,
        symbol_metadata: Iterable[BrokerSymbolMetadata] | None = None,
        demo_identity: MT5DemoIdentity | None = None,
    ) -> None:
        self._specifications = dict(specifications)
        self._ticks = {symbol: deque(values) for symbol, values in ticks.items()}
        self._historical_ticks = {
            symbol: list(values) for symbol, values in (historical_ticks or {}).items()
        }
        self._bars = {key: list(values) for key, values in (bars or {}).items()}
        self._symbol_metadata = list(symbol_metadata or ())
        self._demo_identity = demo_identity
        self.calls: dict[tuple[str, str], int] = defaultdict(int)

    def get_demo_identity(self) -> MT5DemoIdentity:
        self.calls[("get_demo_identity", "-")] += 1
        if self._demo_identity is None:
            raise LookupError("no fake MT5 demo identity")
        return self._demo_identity

    def list_symbol_metadata(self) -> list[BrokerSymbolMetadata]:
        self.calls[("list_symbol_metadata", "-")] += 1
        return list(self._symbol_metadata)

    def probe_bar_availability(
        self, broker_symbol: str, timeframe: str, maximum_bars: int
    ) -> BarHistoryAvailability:
        self.calls[("probe_bar_availability", f"{broker_symbol}:{timeframe}")] += 1
        if maximum_bars <= 0:
            raise ValueError("maximum_bars must be positive")
        values = self._bars.get((broker_symbol, timeframe), [])[-maximum_bars:]
        if values:
            observed_at = values[-1].retrieved_at
        elif self._demo_identity:
            observed_at = self._demo_identity.observed_at
        else:
            observed_at = datetime.now(tz=UTC)
        return BarHistoryAvailability(
            observed_at=observed_at,
            broker_symbol=broker_symbol,
            timeframe=timeframe,
            state=AvailabilityState.AVAILABLE if values else AvailabilityState.UNAVAILABLE,
            bar_count=len(values),
            first_bar_time=values[0].start_time if values else None,
            last_bar_time=values[-1].start_time if values else None,
            requested_max_bars=maximum_bars,
            cap_reached=len(values) >= maximum_bars,
        )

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
