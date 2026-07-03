"""Deterministic fake macro gateway for offline tests."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Mapping, Sequence

from trading_app.macro_data.schemas import AvailabilityBasis, MacroObservation


class FakeMacroGateway:
    def __init__(self, values: Mapping[str, Sequence[tuple[date, float]]]) -> None:
        self._values = values

    def fetch_series(
        self,
        series_id: str,
        *,
        start_date: date,
        end_date: date,
        retrieved_at: datetime,
    ) -> Sequence[MacroObservation]:
        retrieved_at = retrieved_at.astimezone(UTC)
        return [
            MacroObservation(
                series_id=series_id,
                observation_date=observation_date,
                value=value,
                retrieved_at=retrieved_at,
                available_at=retrieved_at,
                availability_basis=AvailabilityBasis.RETRIEVAL_TIME_CONSERVATIVE,
                revision_identity=f"FAKE_AT_{retrieved_at.isoformat()}",
                source_url=f"fake://{series_id}",
            )
            for observation_date, value in self._values.get(series_id, ())
            if start_date <= observation_date <= end_date
        ]
