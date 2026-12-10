"""Typed contracts for zero-paid, point-in-time economic-event information."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any, Mapping
from urllib.parse import urlparse


class FieldAvailability(StrEnum):
    """How safely a field can be produced for historical research."""

    HISTORICAL_RECONSTRUCTABLE = "HISTORICAL_RECONSTRUCTABLE"
    PARTIAL_HISTORICAL_RECONSTRUCTABLE = (
        "PARTIAL_HISTORICAL_RECONSTRUCTABLE"
    )
    PROSPECTIVE_COLLECTION_REQUIRED = "PROSPECTIVE_COLLECTION_REQUIRED"
    BLOCKED_ZERO_PAID = "BLOCKED_ZERO_PAID"


class MacroReleaseState(StrEnum):
    """Lifecycle state of one versioned official release event."""

    SCHEDULED = "SCHEDULED"
    RELEASED = "RELEASED"
    REVISED = "REVISED"
    CANCELLED = "CANCELLED"


class PayloadRetention(StrEnum):
    """Whether provider terms allow storing the raw payload itself."""

    FULL_PAYLOAD_ALLOWED = "FULL_PAYLOAD_ALLOWED"
    METADATA_ONLY = "METADATA_ONLY"


_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True, slots=True)
class EventSourceDefinition:
    """Reviewed capability record for one authoritative public source."""

    source_id: str
    owner: str
    event_families: tuple[str, ...]
    schedule_url: str
    release_url: str
    schedule_transport: str
    release_transport: str
    authentication: str
    free_access: bool
    authoritative: bool
    historical_schedule_available: bool
    historical_first_release_available: bool
    exact_historical_publication_timestamp_available: bool
    prospective_polling_supported: bool
    consensus_available: bool
    revision_identity_supported: bool
    retention_rule: str
    reviewed_on: date

    def __post_init__(self) -> None:
        if not self.source_id or not self.owner or not self.event_families:
            raise ValueError("event source identity and families are required")
        for value in (self.schedule_url, self.release_url):
            parsed = urlparse(value)
            if parsed.scheme != "https" or not parsed.netloc:
                raise ValueError("event source URLs must be absolute HTTPS URLs")
        if not self.free_access or not self.authoritative:
            raise ValueError(
                "the initial event register accepts only free authoritative sources"
            )
        if self.consensus_available:
            raise ValueError(
                "official zero-paid source register must not claim consensus"
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "source_id": self.source_id,
            "owner": self.owner,
            "event_families": list(self.event_families),
            "schedule_url": self.schedule_url,
            "release_url": self.release_url,
            "schedule_transport": self.schedule_transport,
            "release_transport": self.release_transport,
            "authentication": self.authentication,
            "free_access": self.free_access,
            "authoritative": self.authoritative,
            "historical_schedule_available": self.historical_schedule_available,
            "historical_first_release_available": (
                self.historical_first_release_available
            ),
            "exact_historical_publication_timestamp_available": (
                self.exact_historical_publication_timestamp_available
            ),
            "prospective_polling_supported": self.prospective_polling_supported,
            "consensus_available": self.consensus_available,
            "revision_identity_supported": self.revision_identity_supported,
            "retention_rule": self.retention_rule,
            "reviewed_on": self.reviewed_on.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class EventFieldRequirement:
    """Point-in-time rule for one future normalized event field."""

    field_name: str
    availability: FieldAvailability
    source_ids: tuple[str, ...]
    leakage_rule: str
    purpose: str

    def __post_init__(self) -> None:
        if not self.field_name or not self.leakage_rule or not self.purpose:
            raise ValueError("event field contract is incomplete")
        if (
            self.availability is not FieldAvailability.BLOCKED_ZERO_PAID
            and not self.source_ids
        ):
            raise ValueError("available event fields require at least one source")

    def to_dict(self) -> dict[str, object]:
        return {
            "field_name": self.field_name,
            "availability": self.availability.value,
            "source_ids": list(self.source_ids),
            "leakage_rule": self.leakage_rule,
            "purpose": self.purpose,
        }


@dataclass(frozen=True, slots=True)
class RawEventMessage:
    """Provider payload stamped locally before any parsing occurs."""

    provider: str
    source_id: str
    source_message_id: str
    source_url: str
    content_type: str
    payload: bytes
    system_received_at: datetime
    retention: PayloadRetention

    def __post_init__(self) -> None:
        if not self.provider or not self.source_id or not self.source_message_id:
            raise ValueError("raw event source identity is required")
        parsed = urlparse(self.source_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("raw event source URL must be absolute HTTPS")
        if not self.content_type or not self.payload:
            raise ValueError("raw event content type and payload are required")
        _require_aware(self.system_received_at, "system_received_at")

    @property
    def payload_sha256(self) -> str:
        return hashlib.sha256(self.payload).hexdigest()

    def to_storage_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "provider": self.provider,
            "source_id": self.source_id,
            "source_message_id": self.source_message_id,
            "source_url": self.source_url,
            "content_type": self.content_type,
            "payload_sha256": self.payload_sha256,
            "payload_bytes": len(self.payload),
            "system_received_at": _utc(self.system_received_at),
            "retention": self.retention.value,
            "payload_stored": (
                self.retention is PayloadRetention.FULL_PAYLOAD_ALLOWED
            ),
        }
        if self.retention is PayloadRetention.FULL_PAYLOAD_ALLOWED:
            try:
                value["payload_text"] = self.payload.decode("utf-8")
            except UnicodeDecodeError as error:
                raise ValueError(
                    "full-retention event payload must be UTF-8"
                ) from error
        return value


@dataclass(frozen=True, slots=True)
class MacroRelease:
    """One normalized, versioned macro release known at a local arrival time."""

    event_id: str
    provider: str
    source_id: str
    source_message_id: str
    event_name: str
    event_family: str
    country: str
    unit: str
    period: str
    state: MacroReleaseState
    scheduled_at: datetime
    schedule_observed_at: datetime
    source_published_at: datetime | None
    system_received_at: datetime
    processed_at: datetime
    actual_first_release: float | None
    consensus_as_known: float | None
    consensus_provider: str | None
    consensus_observed_at: datetime | None
    previous_as_known: float | None
    revised_previous: float | None
    official_change_from_previous: float | None
    consensus_surprise_normalized: float | None
    source_url: str
    source_payload_sha256: str
    revision_id: str
    parent_event_id: str | None = None
    measurement_id: str | None = None
    series_id: str | None = None
    seasonal_adjustment: str | None = None
    value_definition: str | None = None
    release_version_kind: str | None = None

    def __post_init__(self) -> None:
        required = (
            self.event_id,
            self.provider,
            self.source_id,
            self.source_message_id,
            self.event_name,
            self.event_family,
            self.country,
            self.unit,
            self.period,
            self.revision_id,
        )
        if any(not value for value in required):
            raise ValueError("macro release identity is incomplete")
        for name, value in (
            ("scheduled_at", self.scheduled_at),
            ("schedule_observed_at", self.schedule_observed_at),
            ("system_received_at", self.system_received_at),
            ("processed_at", self.processed_at),
        ):
            _require_aware(value, name)
        if self.source_published_at is not None:
            _require_aware(self.source_published_at, "source_published_at")
        if self.consensus_observed_at is not None:
            _require_aware(self.consensus_observed_at, "consensus_observed_at")
        if self.schedule_observed_at > self.system_received_at:
            raise ValueError("schedule cannot be observed after local receipt")
        if self.system_received_at > self.processed_at:
            raise ValueError("event cannot be processed before local receipt")
        if (
            self.source_published_at is not None
            and self.source_published_at > self.system_received_at
        ):
            raise ValueError("provider publication cannot follow local receipt")
        if self.state in {MacroReleaseState.RELEASED, MacroReleaseState.REVISED}:
            if self.source_published_at is None:
                raise ValueError("released event needs provider publication time")
        numeric_values = (
            self.actual_first_release,
            self.consensus_as_known,
            self.previous_as_known,
            self.revised_previous,
            self.official_change_from_previous,
            self.consensus_surprise_normalized,
        )
        if any(value is not None and not math.isfinite(value) for value in numeric_values):
            raise ValueError("macro release numeric fields must be finite")
        consensus_parts = (
            self.consensus_as_known,
            self.consensus_provider,
            self.consensus_observed_at,
        )
        if any(value is not None for value in consensus_parts) and not all(
            value is not None for value in consensus_parts
        ):
            raise ValueError("consensus requires value, provider, and observed time")
        if (
            self.consensus_observed_at is not None
            and self.consensus_observed_at > self.scheduled_at
        ):
            raise ValueError("consensus must be observed no later than release time")
        if self.consensus_surprise_normalized is not None and (
            self.actual_first_release is None or self.consensus_as_known is None
        ):
            raise ValueError("consensus surprise requires actual and consensus")
        if self.official_change_from_previous is not None:
            if self.actual_first_release is None or self.previous_as_known is None:
                raise ValueError("official change requires actual and previous")
            expected = self.actual_first_release - self.previous_as_known
            if not math.isclose(
                self.official_change_from_previous,
                expected,
                rel_tol=1e-9,
                abs_tol=1e-12,
            ):
                raise ValueError("official change does not match actual minus previous")
        parsed = urlparse(self.source_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("macro release source URL must be absolute HTTPS")
        if not _SHA256.fullmatch(self.source_payload_sha256):
            raise ValueError("macro release payload hash is invalid")
        measurement_identity = (
            self.parent_event_id,
            self.measurement_id,
            self.series_id,
            self.seasonal_adjustment,
            self.value_definition,
            self.release_version_kind,
        )
        if any(value is not None for value in measurement_identity) and not all(
            value is not None and value != "" for value in measurement_identity
        ):
            raise ValueError(
                "measurement release metadata must be complete or absent"
            )
        if self.measurement_id is not None and self.actual_first_release is None:
            raise ValueError("measurement release requires an actual value")

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": self.event_id,
            "provider": self.provider,
            "source_id": self.source_id,
            "source_message_id": self.source_message_id,
            "event_name": self.event_name,
            "event_family": self.event_family,
            "country": self.country,
            "unit": self.unit,
            "period": self.period,
            "state": self.state.value,
            "scheduled_at": _utc(self.scheduled_at),
            "schedule_observed_at": _utc(self.schedule_observed_at),
            "source_published_at": (
                _utc(self.source_published_at)
                if self.source_published_at is not None
                else None
            ),
            "system_received_at": _utc(self.system_received_at),
            "processed_at": _utc(self.processed_at),
            "actual_first_release": self.actual_first_release,
            "consensus_as_known": self.consensus_as_known,
            "consensus_provider": self.consensus_provider,
            "consensus_observed_at": (
                _utc(self.consensus_observed_at)
                if self.consensus_observed_at is not None
                else None
            ),
            "previous_as_known": self.previous_as_known,
            "revised_previous": self.revised_previous,
            "official_change_from_previous": self.official_change_from_previous,
            "consensus_surprise_normalized": self.consensus_surprise_normalized,
            "source_url": self.source_url,
            "source_payload_sha256": self.source_payload_sha256,
            "revision_id": self.revision_id,
            "parent_event_id": self.parent_event_id,
            "measurement_id": self.measurement_id,
            "series_id": self.series_id,
            "seasonal_adjustment": self.seasonal_adjustment,
            "value_definition": self.value_definition,
            "release_version_kind": self.release_version_kind,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> MacroRelease:
        def optional_time(name: str) -> datetime | None:
            item = value.get(name)
            return datetime.fromisoformat(str(item)) if item is not None else None

        def optional_float(name: str) -> float | None:
            item = value.get(name)
            return float(item) if item is not None else None

        return cls(
            event_id=str(value["event_id"]),
            provider=str(value["provider"]),
            source_id=str(value["source_id"]),
            source_message_id=str(value["source_message_id"]),
            event_name=str(value["event_name"]),
            event_family=str(value["event_family"]),
            country=str(value["country"]),
            unit=str(value["unit"]),
            period=str(value["period"]),
            state=MacroReleaseState(str(value["state"])),
            scheduled_at=datetime.fromisoformat(str(value["scheduled_at"])),
            schedule_observed_at=datetime.fromisoformat(
                str(value["schedule_observed_at"])
            ),
            source_published_at=optional_time("source_published_at"),
            system_received_at=datetime.fromisoformat(
                str(value["system_received_at"])
            ),
            processed_at=datetime.fromisoformat(str(value["processed_at"])),
            actual_first_release=optional_float("actual_first_release"),
            consensus_as_known=optional_float("consensus_as_known"),
            consensus_provider=(
                str(value["consensus_provider"])
                if value.get("consensus_provider") is not None
                else None
            ),
            consensus_observed_at=optional_time("consensus_observed_at"),
            previous_as_known=optional_float("previous_as_known"),
            revised_previous=optional_float("revised_previous"),
            official_change_from_previous=optional_float(
                "official_change_from_previous"
            ),
            consensus_surprise_normalized=optional_float(
                "consensus_surprise_normalized"
            ),
            source_url=str(value["source_url"]),
            source_payload_sha256=str(value["source_payload_sha256"]),
            revision_id=str(value["revision_id"]),
            parent_event_id=(
                str(value["parent_event_id"])
                if value.get("parent_event_id") is not None
                else None
            ),
            measurement_id=(
                str(value["measurement_id"])
                if value.get("measurement_id") is not None
                else None
            ),
            series_id=(
                str(value["series_id"])
                if value.get("series_id") is not None
                else None
            ),
            seasonal_adjustment=(
                str(value["seasonal_adjustment"])
                if value.get("seasonal_adjustment") is not None
                else None
            ),
            value_definition=(
                str(value["value_definition"])
                if value.get("value_definition") is not None
                else None
            ),
            release_version_kind=(
                str(value["release_version_kind"])
                if value.get("release_version_kind") is not None
                else None
            ),
        )


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def xauusd_official_event_sources(
    reviewed_on: date,
) -> tuple[EventSourceDefinition, ...]:
    """Return the reviewed free/official source register for XAUUSD."""

    common_retention = (
        "STORE_IDENTIFIERS_TIMESTAMPS_HASHES_NUMERIC_FIELDS_AND_OFFICIAL_URL; "
        "REVIEW_BEFORE_RETAINING_FULL_TEXT"
    )
    return (
        EventSourceDefinition(
            source_id="BLS_OFFICIAL",
            owner="U.S. Bureau of Labor Statistics",
            event_families=("CPI", "PPI", "EMPLOYMENT_SITUATION"),
            schedule_url="https://www.bls.gov/schedule/news_release/",
            release_url="https://www.bls.gov/bls/news-release/home.htm",
            schedule_transport="HTML_AND_ICS",
            release_transport="HTML_RSS_ARCHIVE_AND_PUBLIC_DATA_API",
            authentication="NONE_FOR_CALENDAR_RELEASES_AND_API_V1",
            free_access=True,
            authoritative=True,
            historical_schedule_available=True,
            historical_first_release_available=True,
            exact_historical_publication_timestamp_available=False,
            prospective_polling_supported=True,
            consensus_available=False,
            revision_identity_supported=True,
            retention_rule=common_retention,
            reviewed_on=reviewed_on,
        ),
        EventSourceDefinition(
            source_id="BEA_OFFICIAL",
            owner="U.S. Bureau of Economic Analysis",
            event_families=("GDP", "PERSONAL_INCOME_AND_OUTLAYS_PCE", "TRADE"),
            schedule_url="https://www.bea.gov/news/schedule/",
            release_url="https://www.bea.gov/news/archive",
            schedule_transport="HTML",
            release_transport="HTML_ARCHIVE_AND_PUBLIC_DATA_API",
            authentication="NONE_FOR_SCHEDULE_AND_RELEASE_PAGES",
            free_access=True,
            authoritative=True,
            historical_schedule_available=True,
            historical_first_release_available=True,
            exact_historical_publication_timestamp_available=False,
            prospective_polling_supported=True,
            consensus_available=False,
            revision_identity_supported=True,
            retention_rule=common_retention,
            reviewed_on=reviewed_on,
        ),
        EventSourceDefinition(
            source_id="FEDERAL_RESERVE_OFFICIAL",
            owner="Board of Governors of the Federal Reserve System",
            event_families=("FOMC_STATEMENT", "FOMC_MINUTES", "FOMC_SEP"),
            schedule_url=(
                "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
            ),
            release_url="https://www.federalreserve.gov/feeds/feeds.htm",
            schedule_transport="HTML",
            release_transport="HTML_PDF_AND_RSS",
            authentication="NONE",
            free_access=True,
            authoritative=True,
            historical_schedule_available=True,
            historical_first_release_available=True,
            exact_historical_publication_timestamp_available=False,
            prospective_polling_supported=True,
            consensus_available=False,
            revision_identity_supported=True,
            retention_rule=common_retention,
            reviewed_on=reviewed_on,
        ),
        EventSourceDefinition(
            source_id="CENSUS_OFFICIAL",
            owner="U.S. Census Bureau",
            event_families=(
                "RETAIL_SALES",
                "DURABLE_GOODS",
                "HOUSING",
                "INTERNATIONAL_TRADE",
            ),
            schedule_url=(
                "https://www.census.gov/economic-indicators/"
                "calendar-listview.html"
            ),
            release_url="https://www.census.gov/economic-indicators/",
            schedule_transport="HTML_AND_ANNUAL_PDF",
            release_transport="HTML_FILES_AND_PUBLIC_DATA_API",
            authentication="NONE_FOR_SCHEDULE_AND_RELEASE_PAGES",
            free_access=True,
            authoritative=True,
            historical_schedule_available=True,
            historical_first_release_available=True,
            exact_historical_publication_timestamp_available=False,
            prospective_polling_supported=True,
            consensus_available=False,
            revision_identity_supported=True,
            retention_rule=common_retention,
            reviewed_on=reviewed_on,
        ),
        EventSourceDefinition(
            source_id="FRED_ALFRED_OFFICIAL",
            owner="Federal Reserve Bank of St. Louis",
            event_families=("DOLLAR_INDEX", "NOMINAL_YIELDS", "REAL_YIELDS"),
            schedule_url="https://fred.stlouisfed.org/releases",
            release_url=(
                "https://api.stlouisfed.org/fred/series/observations"
            ),
            schedule_transport="HTML_METADATA",
            release_transport="FRED_ALFRED_API_V1",
            authentication="FREE_API_KEY_FOR_VINTAGE_API",
            free_access=True,
            authoritative=True,
            historical_schedule_available=False,
            historical_first_release_available=True,
            exact_historical_publication_timestamp_available=False,
            prospective_polling_supported=True,
            consensus_available=False,
            revision_identity_supported=True,
            retention_rule=common_retention,
            reviewed_on=reviewed_on,
        ),
    )


def xauusd_event_field_contract() -> tuple[EventFieldRequirement, ...]:
    """Freeze what may and may not become an event feature."""

    agencies = (
        "BLS_OFFICIAL",
        "BEA_OFFICIAL",
        "FEDERAL_RESERVE_OFFICIAL",
        "CENSUS_OFFICIAL",
    )
    return (
        EventFieldRequirement(
            field_name="event_identity_and_period",
            availability=FieldAvailability.HISTORICAL_RECONSTRUCTABLE,
            source_ids=agencies,
            leakage_rule="USE_ONLY_THE_OFFICIAL_RELEASE_IDENTITY_AND_REFERENCE_PERIOD",
            purpose="DEDUPLICATION_AND_EVENT_TYPE",
        ),
        EventFieldRequirement(
            field_name="scheduled_at",
            availability=FieldAvailability.HISTORICAL_RECONSTRUCTABLE,
            source_ids=agencies,
            leakage_rule=(
                "STORE_EACH_SCHEDULE_VERSION_AT_COLLECTION_TIME; "
                "DO_NOT_BACKDATE_LATER_SCHEDULE_CHANGES"
            ),
            purpose="PRE_EVENT_LOCKOUT_AND_TIME_TO_EVENT",
        ),
        EventFieldRequirement(
            field_name="actual_first_release",
            availability=FieldAvailability.PARTIAL_HISTORICAL_RECONSTRUCTABLE,
            source_ids=agencies,
            leakage_rule=(
                "PARSE_RELEASE_SPECIFIC_ARCHIVES_AND_BIND_VALUE_TO_RELEASE_VERSION"
            ),
            purpose="OFFICIAL_RELEASE_REACTION_CONTEXT",
        ),
        EventFieldRequirement(
            field_name="previous_as_known",
            availability=FieldAvailability.PARTIAL_HISTORICAL_RECONSTRUCTABLE,
            source_ids=agencies,
            leakage_rule=(
                "USE_PRIOR_PRINTED_IN_THAT_RELEASE; NEVER SUBSTITUTE_LATEST_HISTORY"
            ),
            purpose="OFFICIAL_CHANGE_FROM_PREVIOUS",
        ),
        EventFieldRequirement(
            field_name="revised_previous",
            availability=FieldAvailability.PARTIAL_HISTORICAL_RECONSTRUCTABLE,
            source_ids=agencies,
            leakage_rule="KEEP_REVISION_SEPARATE_FROM_PREVIOUS_AS_KNOWN",
            purpose="REVISION_CONTEXT",
        ),
        EventFieldRequirement(
            field_name="source_published_at",
            availability=FieldAvailability.PROSPECTIVE_COLLECTION_REQUIRED,
            source_ids=agencies,
            leakage_rule=(
                "USE_PROVIDER_TIMESTAMP_WHEN_PRESENT_AND_STORE_RAW_PAYLOAD_HASH"
            ),
            purpose="PUBLICATION_CHRONOLOGY",
        ),
        EventFieldRequirement(
            field_name="system_received_at",
            availability=FieldAvailability.PROSPECTIVE_COLLECTION_REQUIRED,
            source_ids=agencies,
            leakage_rule="STAMP_LOCAL_UTC_ARRIVAL_BEFORE_PARSING",
            purpose="TRUE_POINT_IN_TIME_REPLAY_AND_LATENCY",
        ),
        EventFieldRequirement(
            field_name="consensus_as_known",
            availability=FieldAvailability.BLOCKED_ZERO_PAID,
            source_ids=(),
            leakage_rule=(
                "LEAVE_NULL_UNLESS_A_LAWFUL_PROVIDER_AND_PRE_RELEASE_TIMESTAMP_EXIST"
            ),
            purpose="CONSENSUS_SURPRISE",
        ),
        EventFieldRequirement(
            field_name="consensus_surprise_normalized",
            availability=FieldAvailability.BLOCKED_ZERO_PAID,
            source_ids=(),
            leakage_rule="DO_NOT_DERIVE_WITH_MISSING_OR_BACKFILLED_CONSENSUS",
            purpose="CONSENSUS_SURPRISE",
        ),
        EventFieldRequirement(
            field_name="official_change_from_previous",
            availability=FieldAvailability.PARTIAL_HISTORICAL_RECONSTRUCTABLE,
            source_ids=agencies,
            leakage_rule=(
                "DERIVE_ONLY_WHEN_ACTUAL_FIRST_RELEASE_AND_PREVIOUS_AS_KNOWN_EXIST"
            ),
            purpose="ZERO_PAID_RELEASE_CHANGE_FEATURE",
        ),
    )
