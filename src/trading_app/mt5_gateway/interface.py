"""Read-only MT5 market-data interface for safe early development."""

from __future__ import annotations

from typing import Protocol

from trading_app.schemas import MarketTick, SymbolSpecification


class MT5MarketDataGateway(Protocol):
    """Minimum broker-data contract.

    Order checking and order submission are intentionally absent.
    """

    def get_symbol_specification(self, broker_symbol: str) -> SymbolSpecification:
        """Return the latest observed broker rules for a symbol."""

    def get_latest_tick(self, broker_symbol: str) -> MarketTick:
        """Return the latest executable bid/ask quote for a symbol."""
