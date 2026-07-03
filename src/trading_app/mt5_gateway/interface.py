"""Read-only MT5 market-data interface for safe early development."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from trading_app.schemas import HistoricalMarketTick, MarketBar, MarketTick, SymbolSpecification


class MT5MarketDataGateway(Protocol):
    """Minimum broker-data contract.

    Order checking and order submission are intentionally absent.
    """

    def get_symbol_specification(self, broker_symbol: str) -> SymbolSpecification:
        """Return the latest observed broker rules for a symbol."""

    def get_latest_tick(self, broker_symbol: str) -> MarketTick:
        """Return the latest executable bid/ask quote for a symbol."""

    def get_ticks_range(
        self,
        broker_symbol: str,
        start: datetime,
        end: datetime,
    ) -> list[HistoricalMarketTick]:
        """Return broker ticks from a start-inclusive, end-exclusive range."""

    def get_bars_range(
        self,
        broker_symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[MarketBar]:
        """Return broker OHLC bars from a start-inclusive, end-exclusive range."""
