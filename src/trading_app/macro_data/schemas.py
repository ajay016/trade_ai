"""Typed schemas for point-in-time external macro observations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum


class AvailabilityBasis(StrEnum):
    """Evidence used to decide when a value may enter research features."""

    RETRIEVAL_TIME_CONSERVATIVE = "RETRIEVAL_TIME_CONSERVATIVE"
    SOURCE_PUBLICATION_TIME = "SOURCE_PUBLICATION_TIME"
    FRED_REALTIME_DATE_NEXT_DAY = "FRED_REALTIME_DATE_NEXT_DAY"


@dataclass(frozen=True, slots=True)
class MacroSeriesDefinition:
    """Stable identity and source metadata for one approved external series."""

    series_id: str
    title: str
    source_organization: str
    release_name: str
    frequency: str
    units: str


@dataclass(frozen=True, slots=True)
class MacroObservation:
    """One value plus the evidence needed for a leakage-safe as-of join."""

    series_id: str
    observation_date: date
    value: float
    retrieved_at: datetime
    available_at: datetime
    availability_basis: AvailabilityBasis
    revision_identity: str
    source_url: str
    vintage_date: date | None = None
    vintage_end_date: date | None = None

    def __post_init__(self) -> None:
        if not self.series_id:
            raise ValueError("macro series ID is required")
        if not math.isfinite(self.value):
            raise ValueError("macro value must be finite")
        if self.retrieved_at.tzinfo is None or self.available_at.tzinfo is None:
            raise ValueError("macro timestamps must be timezone-aware")
        if self.available_at.astimezone(UTC) > self.retrieved_at.astimezone(UTC):
            raise ValueError("macro availability cannot be after retrieval")
        if not self.revision_identity:
            raise ValueError("macro revision identity is required")
        if (
            self.vintage_date is not None
            and self.vintage_end_date is not None
            and self.vintage_end_date < self.vintage_date
        ):
            raise ValueError("macro vintage end date cannot precede its start date")

    def to_dict(self) -> dict[str, object]:
        return {
            "series_id": self.series_id,
            "observation_date": self.observation_date.isoformat(),
            "value": self.value,
            "retrieved_at": self.retrieved_at.astimezone(UTC).isoformat(),
            "available_at": self.available_at.astimezone(UTC).isoformat(),
            "availability_basis": self.availability_basis.value,
            "revision_identity": self.revision_identity,
            "source_url": self.source_url,
            "vintage_date": self.vintage_date.isoformat() if self.vintage_date else None,
            "vintage_end_date": (
                self.vintage_end_date.isoformat() if self.vintage_end_date else None
            ),
        }

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> MacroObservation:
        vintage = value.get("vintage_date")
        vintage_end = value.get("vintage_end_date")
        return cls(
            series_id=str(value["series_id"]),
            observation_date=date.fromisoformat(str(value["observation_date"])),
            value=float(value["value"]),
            retrieved_at=datetime.fromisoformat(str(value["retrieved_at"])),
            available_at=datetime.fromisoformat(str(value["available_at"])),
            availability_basis=AvailabilityBasis(str(value["availability_basis"])),
            revision_identity=str(value["revision_identity"]),
            source_url=str(value["source_url"]),
            vintage_date=date.fromisoformat(str(vintage)) if vintage else None,
            vintage_end_date=(
                date.fromisoformat(str(vintage_end)) if vintage_end else None
            ),
        )


# These slow daily variables describe the dollar/rate regime. MT5 remains the
# source of executable XAUUSD prices and spreads.
APPROVED_FRED_SERIES: dict[str, MacroSeriesDefinition] = {
    "DTWEXBGS": MacroSeriesDefinition(
        series_id="DTWEXBGS",
        title="Nominal Broad U.S. Dollar Index",
        source_organization="Board of Governors of the Federal Reserve System (US)",
        release_name="H.10 Foreign Exchange Rates",
        frequency="DAILY",
        units="INDEX_JAN_2006_100",
    ),
    "DGS2": MacroSeriesDefinition(
        series_id="DGS2",
        title="Market Yield on U.S. Treasury Securities at 2-Year Constant Maturity",
        source_organization="Board of Governors of the Federal Reserve System (US)",
        release_name="H.15 Selected Interest Rates",
        frequency="DAILY",
        units="PERCENT",
    ),
    "DGS10": MacroSeriesDefinition(
        series_id="DGS10",
        title="Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity",
        source_organization="Board of Governors of the Federal Reserve System (US)",
        release_name="H.15 Selected Interest Rates",
        frequency="DAILY",
        units="PERCENT",
    ),
    "DFII10": MacroSeriesDefinition(
        series_id="DFII10",
        title="Market Yield on 10-Year U.S. Treasury Inflation-Indexed Security",
        source_organization="Board of Governors of the Federal Reserve System (US)",
        release_name="H.15 Selected Interest Rates",
        frequency="DAILY",
        units="PERCENT",
    ),
}
