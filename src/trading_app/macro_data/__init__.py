"""Provider-neutral point-in-time macro-data interfaces."""

from trading_app.macro_data.asof import AsOfResult, resolve_as_of
from trading_app.macro_data.fake import FakeMacroGateway
from trading_app.macro_data.fred import FredCsvGateway
from trading_app.macro_data.fred_api import FredApiError, FredVintageGateway
from trading_app.macro_data.interface import MacroDataGateway
from trading_app.macro_data.schemas import (
    APPROVED_FRED_SERIES,
    AvailabilityBasis,
    MacroObservation,
    MacroSeriesDefinition,
)

__all__ = [
    "APPROVED_FRED_SERIES",
    "AsOfResult",
    "AvailabilityBasis",
    "FakeMacroGateway",
    "FredCsvGateway",
    "FredApiError",
    "FredVintageGateway",
    "MacroDataGateway",
    "MacroObservation",
    "MacroSeriesDefinition",
    "resolve_as_of",
]
