"""Read-only MT5 gateway boundaries."""

from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import (
    MT5DemoAccountRequiredError,
    MT5GatewayError,
    MT5HistoryUnavailableError,
    MT5ReadOnlyGateway,
    MT5StaleTickError,
    MT5SymbolMissingError,
    MT5UnavailableError,
)

__all__ = [
    "FakeMT5Gateway",
    "MT5DemoAccountRequiredError",
    "MT5GatewayError",
    "MT5HistoryUnavailableError",
    "MT5MarketDataGateway",
    "MT5ReadOnlyGateway",
    "MT5StaleTickError",
    "MT5SymbolMissingError",
    "MT5UnavailableError",
]
