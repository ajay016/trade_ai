"""Typed BLS value contracts and a strict release-summary adapter."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from trading_app.event_data.bls import BlsScheduleError, bls_eastern_to_utc
from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    PayloadRetention,
    RawEventMessage,
)

_MAX_RELEASE_BYTES = 5 * 1024 * 1024
_SERIES_ID = re.compile(r"^[A-Z0-9]{4,24}$")
_NUMBER = r"\d+(?:\.\d+)?"
_MOVEMENT = (
    r"(?P<verb>increased|decreased|rose|fell|advanced|declined|"
    r"was unchanged)"
)
_MONTHS = {
    name: index
    for index, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        start=1,
    )
}

BLS_RELEASE_URLS = {
    "CPI": "https://www.bls.gov/news.release/cpi.nr0.htm",
    "PPI": "https://www.bls.gov/news.release/ppi.nr0.htm",
    "EMPLOYMENT_SITUATION": (
        "https://www.bls.gov/news.release/empsit.nr0.htm"
    ),
}

Transport = Callable[[str, float], bytes]
Clock = Callable[[], datetime]


class SeasonalAdjustment(StrEnum):
    """Adjustment identity of one frozen BLS measurement."""

    SEASONALLY_ADJUSTED = "SEASONALLY_ADJUSTED"
    NOT_SEASONALLY_ADJUSTED = "NOT_SEASONALLY_ADJUSTED"


class BlsReleaseVersionKind(StrEnum):
    """Whether an observation is the first release or a later revision."""

    FIRST_RELEASE_SNAPSHOT = "FIRST_RELEASE_SNAPSHOT"
    REVISION_SNAPSHOT = "REVISION_SNAPSHOT"


@dataclass(frozen=True, slots=True)
class BlsMeasurementDefinition:
    """Exact meaning and revision rule for one collected BLS number."""

    measurement_id: str
    event_family: str
    title: str
    series_id: str
    unit: str
    seasonal_adjustment: SeasonalAdjustment
    value_definition: str
    revision_policy: str

    def __post_init__(self) -> None:
        if self.event_family not in BLS_RELEASE_URLS:
            raise ValueError("unsupported BLS measurement family")
        if not self.measurement_id or not self.title or not self.value_definition:
            raise ValueError("BLS measurement identity is incomplete")
        if not _SERIES_ID.fullmatch(self.series_id):
            raise ValueError("invalid BLS measurement series ID")
        if not self.unit or not self.revision_policy:
            raise ValueError("BLS measurement unit and revision policy are required")

    def to_dict(self) -> dict[str, str]:
        return {
            "measurement_id": self.measurement_id,
            "event_family": self.event_family,
            "title": self.title,
            "series_id": self.series_id,
            "unit": self.unit,
            "seasonal_adjustment": self.seasonal_adjustment.value,
            "value_definition": self.value_definition,
            "revision_policy": self.revision_policy,
        }


@dataclass(frozen=True, slots=True)
class BlsReleaseParseResult:
    """Normalized values and provenance extracted from one summary page."""

    releases: tuple[MacroRelease, ...]
    event_family: str
    period: str
    source_published_at: datetime
    publication_to_receive_lag_seconds: float
    contract_count: int

    def quality_dict(self) -> dict[str, object]:
        return {
            "event_family": self.event_family,
            "period": self.period,
            "source_published_at": self.source_published_at.isoformat(),
            "publication_to_receive_lag_seconds": (
                self.publication_to_receive_lag_seconds
            ),
            "contract_count": self.contract_count,
            "parsed_measurement_count": len(self.releases),
            "all_contract_measurements_present": (
                self.contract_count == len(self.releases)
            ),
        }


def bls_xauusd_measurement_contracts() -> tuple[BlsMeasurementDefinition, ...]:
    """Return the frozen 12-measurement BLS contract for XAUUSD research."""

    first_release = (
        "STORE_FIRST_RELEASE_IMMUTABLY; LATER_CHANGES_REQUIRE_A_SEPARATE_"
        "REVISION_SNAPSHOT_AND_MUST_NOT_OVERWRITE_THE_FIRST_RELEASE"
    )
    definitions = (
        BlsMeasurementDefinition(
            "CPI_ALL_ITEMS_MOM_SA",
            "CPI",
            "CPI-U all items, one-month percent change",
            "CUSR0000SA0",
            "PERCENT",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_PREVIOUS_MONTH",
            first_release,
        ),
        BlsMeasurementDefinition(
            "CPI_ALL_ITEMS_YOY_NSA",
            "CPI",
            "CPI-U all items, twelve-month percent change",
            "CUUR0000SA0",
            "PERCENT",
            SeasonalAdjustment.NOT_SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_YEAR_AGO",
            first_release,
        ),
        BlsMeasurementDefinition(
            "CPI_CORE_MOM_SA",
            "CPI",
            "CPI-U less food and energy, one-month percent change",
            "CUSR0000SA0L1E",
            "PERCENT",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_PREVIOUS_MONTH",
            first_release,
        ),
        BlsMeasurementDefinition(
            "CPI_CORE_YOY_NSA",
            "CPI",
            "CPI-U less food and energy, twelve-month percent change",
            "CUUR0000SA0L1E",
            "PERCENT",
            SeasonalAdjustment.NOT_SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_YEAR_AGO",
            first_release,
        ),
        BlsMeasurementDefinition(
            "PPI_FINAL_DEMAND_MOM_SA",
            "PPI",
            "PPI final demand, one-month percent change",
            "WPSFD4",
            "PERCENT",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_PREVIOUS_MONTH",
            first_release,
        ),
        BlsMeasurementDefinition(
            "PPI_FINAL_DEMAND_YOY_NSA",
            "PPI",
            "PPI final demand, twelve-month percent change",
            "WPUFD4",
            "PERCENT",
            SeasonalAdjustment.NOT_SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_YEAR_AGO",
            first_release,
        ),
        BlsMeasurementDefinition(
            "PPI_CORE_MOM_SA",
            "PPI",
            (
                "PPI final demand less foods, energy, and trade services, "
                "one-month percent change"
            ),
            "WPSFD49116",
            "PERCENT",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_PREVIOUS_MONTH",
            first_release,
        ),
        BlsMeasurementDefinition(
            "PPI_CORE_YOY_NSA",
            "PPI",
            (
                "PPI final demand less foods, energy, and trade services, "
                "twelve-month percent change"
            ),
            "WPUFD49116",
            "PERCENT",
            SeasonalAdjustment.NOT_SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_YEAR_AGO",
            first_release,
        ),
        BlsMeasurementDefinition(
            "PAYROLLS_CHANGE_SA",
            "EMPLOYMENT_SITUATION",
            "Total nonfarm payroll employment monthly change",
            "CES0000000001",
            "THOUSAND_PERSONS",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "LEVEL_CHANGE_FROM_PREVIOUS_MONTH",
            first_release,
        ),
        BlsMeasurementDefinition(
            "UNEMPLOYMENT_RATE_SA",
            "EMPLOYMENT_SITUATION",
            "Civilian unemployment rate",
            "LNS14000000",
            "PERCENT",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "MONTHLY_LEVEL",
            first_release,
        ),
        BlsMeasurementDefinition(
            "AVERAGE_HOURLY_EARNINGS_MOM_SA",
            "EMPLOYMENT_SITUATION",
            (
                "Average hourly earnings, all private employees, "
                "one-month percent change"
            ),
            "CES0500000003",
            "PERCENT",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_PREVIOUS_MONTH",
            first_release,
        ),
        BlsMeasurementDefinition(
            "AVERAGE_HOURLY_EARNINGS_YOY_SA",
            "EMPLOYMENT_SITUATION",
            (
                "Average hourly earnings, all private employees, "
                "twelve-month percent change"
            ),
            "CES0500000003",
            "PERCENT",
            SeasonalAdjustment.SEASONALLY_ADJUSTED,
            "PERCENT_CHANGE_FROM_YEAR_AGO",
            first_release,
        ),
    )
    ids = [item.measurement_id for item in definitions]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate BLS measurement ID")
    return definitions


def bls_measurement_contract_sha256() -> str:
    """Hash the canonical contract so artifacts can bind to its exact meaning."""

    payload = json.dumps(
        [item.to_dict() for item in bls_xauusd_measurement_contracts()],
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class BlsReleaseGateway:
    """Read one official BLS summary page and stamp receipt before parsing."""

    def __init__(
        self,
        *,
        event_family: str,
        transport: Transport | None = None,
        clock: Clock | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        if event_family not in BLS_RELEASE_URLS:
            raise ValueError("unsupported BLS release family")
        if timeout_seconds <= 0:
            raise ValueError("BLS release timeout must be positive")
        self._event_family = event_family
        self._source_url = BLS_RELEASE_URLS[event_family]
        self._transport = transport or _download
        self._clock = clock or (lambda: datetime.now(UTC))
        self._timeout_seconds = timeout_seconds

    def collect(self) -> tuple[RawEventMessage, ...]:
        try:
            payload = self._transport(
                self._source_url,
                self._timeout_seconds,
            )
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            raise BlsScheduleError(
                f"BLS release download failed: {type(error).__name__}"
            ) from error
        if not payload or len(payload) > _MAX_RELEASE_BYTES:
            raise BlsScheduleError("BLS release payload size is unsafe")
        received_at = self._clock()
        if received_at.tzinfo is None or received_at.utcoffset() is None:
            raise BlsScheduleError(
                "BLS release collector clock must be timezone-aware"
            )
        digest = hashlib.sha256(payload).hexdigest()
        message_id = (
            f"bls-{self._event_family.lower()}-"
            f"{received_at.astimezone(UTC):%Y%m%dT%H%M%S%fZ}-"
            f"{digest[:16]}"
        )
        return (
            RawEventMessage(
                provider="BLS",
                source_id="BLS_OFFICIAL",
                source_message_id=message_id,
                source_url=self._source_url,
                content_type="text/html",
                payload=payload,
                system_received_at=received_at,
                retention=PayloadRetention.METADATA_ONLY,
            ),
        )


class BlsReleaseSummaryAdapter:
    """Parse all contract values from an official-shaped summary atomically."""

    def __init__(self, *, first_release_max_lag_seconds: float = 300.0) -> None:
        if first_release_max_lag_seconds <= 0:
            raise ValueError("first-release maximum lag must be positive")
        self._first_release_max_lag_seconds = first_release_max_lag_seconds

    def parse_many(
        self,
        message: RawEventMessage,
        *,
        schedule: MacroRelease,
        processed_at: datetime,
    ) -> Sequence[MacroRelease]:
        return self.parse_with_quality(
            message,
            schedule=schedule,
            processed_at=processed_at,
        ).releases

    def parse_with_quality(
        self,
        message: RawEventMessage,
        *,
        schedule: MacroRelease,
        processed_at: datetime,
    ) -> BlsReleaseParseResult:
        _validate_schedule_binding(message, schedule)
        try:
            decoded = message.payload.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise BlsScheduleError("BLS release is not UTF-8") from error
        parser = _VisibleTextParser()
        parser.feed(decoded)
        text = " ".join(parser.parts)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            raise BlsScheduleError("BLS release has no visible text")

        source_published_at = _publication_time(text)
        if source_published_at != schedule.scheduled_at.astimezone(UTC):
            raise BlsScheduleError(
                "BLS release publication time does not match frozen schedule"
            )
        lag_seconds = (
            message.system_received_at.astimezone(UTC) - source_published_at
        ).total_seconds()
        if lag_seconds < 0 or lag_seconds > self._first_release_max_lag_seconds:
            raise BlsScheduleError(
                "BLS page was not received inside the first-release window"
            )
        period = _release_period(schedule.event_family, text)
        values = _extract_values(schedule.event_family, text)
        contracts = tuple(
            item
            for item in bls_xauusd_measurement_contracts()
            if item.event_family == schedule.event_family
        )
        expected = {item.measurement_id for item in contracts}
        if set(values) != expected:
            missing = sorted(expected - set(values))
            extra = sorted(set(values) - expected)
            raise BlsScheduleError(
                f"BLS release contract mismatch missing={missing} extra={extra}"
            )

        releases = tuple(
            _measurement_release(
                message=message,
                schedule=schedule,
                processed_at=processed_at,
                source_published_at=source_published_at,
                period=period,
                definition=definition,
                actual=values[definition.measurement_id],
            )
            for definition in contracts
        )
        return BlsReleaseParseResult(
            releases=releases,
            event_family=schedule.event_family,
            period=period,
            source_published_at=source_published_at,
            publication_to_receive_lag_seconds=lag_seconds,
            contract_count=len(contracts),
        )


def _measurement_release(
    *,
    message: RawEventMessage,
    schedule: MacroRelease,
    processed_at: datetime,
    source_published_at: datetime,
    period: str,
    definition: BlsMeasurementDefinition,
    actual: float,
) -> MacroRelease:
    version = BlsReleaseVersionKind.FIRST_RELEASE_SNAPSHOT
    identity = json.dumps(
        {
            "parent_event_id": schedule.event_id,
            "measurement_id": definition.measurement_id,
            "actual": actual,
            "payload_sha256": message.payload_sha256,
            "release_version_kind": version.value,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    revision_id = "release-" + hashlib.sha256(identity).hexdigest()[:24]
    return MacroRelease(
        event_id=f"{schedule.event_id}:{definition.measurement_id}",
        provider=message.provider,
        source_id=message.source_id,
        source_message_id=message.source_message_id,
        event_name=definition.title,
        event_family=definition.event_family,
        country="US",
        unit=definition.unit,
        period=period,
        state=MacroReleaseState.RELEASED,
        scheduled_at=schedule.scheduled_at,
        schedule_observed_at=schedule.schedule_observed_at,
        source_published_at=source_published_at,
        system_received_at=message.system_received_at,
        processed_at=processed_at,
        actual_first_release=actual,
        consensus_as_known=None,
        consensus_provider=None,
        consensus_observed_at=None,
        previous_as_known=None,
        revised_previous=None,
        official_change_from_previous=None,
        consensus_surprise_normalized=None,
        source_url=message.source_url,
        source_payload_sha256=message.payload_sha256,
        revision_id=revision_id,
        parent_event_id=schedule.event_id,
        measurement_id=definition.measurement_id,
        series_id=definition.series_id,
        seasonal_adjustment=definition.seasonal_adjustment.value,
        value_definition=definition.value_definition,
        release_version_kind=version.value,
    )


def _validate_schedule_binding(
    message: RawEventMessage,
    schedule: MacroRelease,
) -> None:
    if message.source_id != "BLS_OFFICIAL":
        raise BlsScheduleError("BLS release adapter received the wrong source")
    if schedule.source_id != "BLS_OFFICIAL":
        raise BlsScheduleError("release schedule is not from BLS")
    if schedule.state is not MacroReleaseState.SCHEDULED:
        raise BlsScheduleError("release requires an active scheduled event")
    expected_url = BLS_RELEASE_URLS.get(schedule.event_family)
    if expected_url is None or message.source_url != expected_url:
        raise BlsScheduleError("BLS release URL does not match event family")


def _publication_time(text: str) -> datetime:
    match = re.search(
        r"embargoed until\s+(?P<hour>\d{1,2}):(?P<minute>\d{2})\s+"
        r"(?P<ampm>a\.m\.|p\.m\.)\s+\(ET\)\s+"
        r"[A-Za-z]+,\s+(?P<month>[A-Za-z]+)\s+(?P<day>\d{1,2}),\s+"
        r"(?P<year>20\d{2})",
        text,
        re.IGNORECASE,
    )
    if match is None:
        raise BlsScheduleError("BLS release publication timestamp is missing")
    month_name = match.group("month").title()
    if month_name not in _MONTHS:
        raise BlsScheduleError("BLS release publication month is invalid")
    hour = int(match.group("hour"))
    if match.group("ampm").lower().startswith("p") and hour != 12:
        hour += 12
    if match.group("ampm").lower().startswith("a") and hour == 12:
        hour = 0
    local = datetime(
        int(match.group("year")),
        _MONTHS[month_name],
        int(match.group("day")),
        hour,
        int(match.group("minute")),
    )
    return bls_eastern_to_utc(local)


def _release_period(event_family: str, text: str) -> str:
    title = {
        "CPI": "CONSUMER PRICE INDEX",
        "PPI": "PRODUCER PRICE INDEXES",
        "EMPLOYMENT_SITUATION": "THE EMPLOYMENT SITUATION",
    }[event_family]
    match = re.search(
        rf"{re.escape(title)}\s*-\s*([A-Za-z]+)\s+(20\d{{2}})",
        text,
        re.IGNORECASE,
    )
    if match is None:
        raise BlsScheduleError("BLS release period header is missing")
    month_name = match.group(1).title()
    if month_name not in _MONTHS:
        raise BlsScheduleError("BLS release period month is invalid")
    return f"{match.group(2)}-{_MONTHS[month_name]:02d}"


def _extract_values(event_family: str, text: str) -> dict[str, float]:
    if event_family == "CPI":
        return {
            "CPI_ALL_ITEMS_MOM_SA": _motion(
                text,
                rf"CPI-U\)\s+{_MOVEMENT}"
                rf"(?:\s+(?P<value>{_NUMBER})\s+percent)?\s+"
                r"on a seasonally adjusted basis",
            ),
            "CPI_ALL_ITEMS_YOY_NSA": _motion(
                text,
                rf"(?:Over the last 12 months,\s+the all items index|"
                rf"The all items index)\s+{_MOVEMENT}(?:\s+by)?\s+"
                rf"(?P<value>{_NUMBER})\s+percent\s+(?:before seasonal "
                r"adjustment|for the 12 months)",
            ),
            "CPI_CORE_MOM_SA": _motion(
                text,
                rf"index for all items less food and energy\s+{_MOVEMENT}"
                rf"(?:\s+(?P<value>{_NUMBER})\s+percent)?\s+in",
            ),
            "CPI_CORE_YOY_NSA": _motion(
                text,
                rf"all items less food and energy index\s+{_MOVEMENT}"
                rf"(?:\s+by)?\s+(?P<value>{_NUMBER})\s+percent\s+"
                r"(?:over the year|for the 12 months)",
            ),
        }
    if event_family == "PPI":
        return {
            "PPI_FINAL_DEMAND_MOM_SA": _motion(
                text,
                rf"Producer Price Index for final demand\s+{_MOVEMENT}"
                rf"(?:\s+by)?\s+(?P<value>{_NUMBER})\s+percent\s+in",
            ),
            "PPI_FINAL_DEMAND_YOY_NSA": _motion(
                text,
                rf"unadjusted basis,\s+the index for final demand\s+"
                rf"{_MOVEMENT}(?:\s+by)?\s+(?P<value>{_NUMBER})\s+"
                r"percent\s+for the 12 months",
            ),
            "PPI_CORE_MOM_SA": _motion(
                text,
                r"index for final demand less foods, energy, and trade "
                rf"services\s+{_MOVEMENT}(?:\s+by)?\s+"
                rf"(?P<value>{_NUMBER})\s+percent\s+in",
            ),
            "PPI_CORE_YOY_NSA": _motion(
                text,
                r"For the 12 months ended in [A-Za-z]+,\s+"
                r"(?:prices for|the index for) final demand less foods, "
                rf"energy, and trade services\s+{_MOVEMENT}(?:\s+by)?\s+"
                rf"(?P<value>{_NUMBER})\s+percent",
            ),
        }
    if event_family == "EMPLOYMENT_SITUATION":
        payroll = _required_match(
            text,
            r"total nonfarm payroll employment\s+\("
            r"(?P<value>[+-][\d,]+)\)",
            "total nonfarm payroll change",
        )
        unemployment = _required_match(
            text,
            r"unemployment rate(?:\s+\(|,\s+at\s+)"
            rf"(?P<value>{_NUMBER})\s+percent\)?",
            "unemployment rate",
        )
        return {
            "PAYROLLS_CHANGE_SA": float(
                payroll.group("value").replace(",", "")
            )
            / 1000.0,
            "UNEMPLOYMENT_RATE_SA": float(unemployment.group("value")),
            "AVERAGE_HOURLY_EARNINGS_MOM_SA": _motion(
                text,
                r"average hourly earnings for all employees on private "
                rf"nonfarm payrolls\s+{_MOVEMENT}\s+by\s+.*?,\s+or\s+"
                rf"(?P<value>{_NUMBER})\s+percent",
            ),
            "AVERAGE_HOURLY_EARNINGS_YOY_SA": _motion(
                text,
                r"Over the year,\s+average hourly earnings(?:\s+have)?\s+"
                rf"{_MOVEMENT}(?:\s+by)?\s+(?P<value>{_NUMBER})\s+percent",
            ),
        }
    raise BlsScheduleError("unsupported BLS release family")


def _motion(text: str, pattern: str) -> float:
    match = _required_match(text, pattern, "contract measurement")
    verb = match.group("verb").lower()
    raw = match.groupdict().get("value")
    if verb == "was unchanged":
        if raw is not None and float(raw) != 0:
            raise BlsScheduleError("unchanged BLS value is not zero")
        return 0.0
    if raw is None:
        raise BlsScheduleError("BLS movement is missing its numeric value")
    value = float(raw)
    if verb in {"decreased", "fell", "declined"}:
        return -value
    return value


def _required_match(
    text: str,
    pattern: str,
    label: str,
) -> re.Match[str]:
    match = re.search(pattern, text, re.IGNORECASE)
    if match is None:
        raise BlsScheduleError(f"BLS release is missing {label}")
    return match


class _VisibleTextParser(HTMLParser):
    """Extract visible text while excluding executable/style content."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag.lower() in {"script", "style"}:
            self._hidden_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style"} and self._hidden_depth:
            self._hidden_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth and data.strip():
            self.parts.append(data.strip())


def _download(url: str, timeout_seconds: float) -> bytes:
    request = Request(
        url,
        headers={
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
            "User-Agent": "trade-ai-research/0.1 read-only-release-collector",
        },
        method="GET",
    )
    with urlopen(request, timeout=timeout_seconds) as response:
        return response.read(_MAX_RELEASE_BYTES + 1)
