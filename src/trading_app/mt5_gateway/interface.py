"""Read-only MT5 market-data interface for safe early development."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from trading_app.schemas import (
    BarHistoryAvailability,
    BrokerSymbolMetadata,
    HistoricalMarketTick,
    MT5DemoIdentity,
    MarketBar,
    MarketTick,
    SymbolSpecification,
)


class MT5MarketDataGateway(Protocol):
    """Minimum broker-data contract.

    Order checking and order submission are intentionally absent.
    """

    def get_demo_identity(self) -> MT5DemoIdentity:
        """Return non-secret identity fields for the connected demo terminal."""

    def list_symbol_metadata(self) -> list[BrokerSymbolMetadata]:
        """Return the broker symbol catalog without quotes or orders."""

    def probe_bar_availability(
        self, broker_symbol: str, timeframe: str, maximum_bars: int
    ) -> BarHistoryAvailability:
        """Return capped history counts and boundaries without persisting OHLC."""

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
