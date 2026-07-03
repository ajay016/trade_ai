"""Read-only interface for external macro-data providers."""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol, Sequence

from trading_app.macro_data.schemas import MacroObservation


class MacroDataGateway(Protocol):
    """Minimal provider boundary; it deliberately exposes no write operation."""

    def fetch_series(
        self,
        series_id: str,
        *,
        start_date: date,
        end_date: date,
        retrieved_at: datetime,
    ) -> Sequence[MacroObservation]: ...
