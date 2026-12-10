"""Read-only official historical schedule evidence collection and parsing."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
from typing import Callable, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_MAX_PAGE_BYTES = 5 * 1024 * 1024
_BLS_FAMILIES = {
    "Consumer Price Index": "CPI",
    "Producer Price Index": "PPI",
    "Employment Situation": "EMPLOYMENT_SITUATION",
}
_MONTHS = {
    name: number
    for number, name in enumerate(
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
_WEEKDAY = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"

Transport = Callable[[str, float], bytes]
Clock = Callable[[], datetime]


class HistoricalScheduleError(ValueError):
    """Official schedule evidence could not be trusted or normalized."""


@dataclass(frozen=True, slots=True)
class HistoricalSchedulePage:
    """Provider bytes plus the real local time at which they arrived."""

    source_id: str
    source_url: str
    payload: bytes
    retrieved_at: datetime

    @property
    def payload_sha256(self) -> str:
        return hashlib.sha256(self.payload).hexdigest()


@dataclass(frozen=True, slots=True)
class HistoricalScheduleEvent:
    """One scheduled event supported by a specific official page."""

    event_id: str
    source_id: str
    event_family: str
    event_name: str
    period: str
    scheduled_at: datetime
    evidence_effective_from: datetime
    source_url: str
    payload_sha256: str
    locally_retrieved_at: datetime

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": self.event_id,
            "source_id": self.source_id,
            "event_family": self.event_family,
            "event_name": self.event_name,
            "period": self.period,
            "scheduled_at": _utc(self.scheduled_at),
            "evidence_effective_from": _utc(self.evidence_effective_from),
            "source_url": self.source_url,
            "payload_sha256": self.payload_sha256,
            "locally_retrieved_at": _utc(self.locally_retrieved_at),
            "strict_asof_evidence": True,
        }


@dataclass(frozen=True, slots=True)
class BlsMonthlyEvidence:
    """Complete selected-family evidence from one official monthly calendar."""

    year: int
    month: int
    last_modified_date: date
    evidence_effective_from: datetime
    events: tuple[HistoricalScheduleEvent, ...]
    source_url: str
    payload_sha256: str
    locally_retrieved_at: datetime

    def to_dict(self) -> dict[str, object]:
        return {
            "source_id": "BLS_OFFICIAL",
            "year": self.year,
            "month": self.month,
            "last_modified_date": self.last_modified_date.isoformat(),
            "date_only_effective_policy": (
                "NEXT_LOCAL_MIDNIGHT_AFTER_VISIBLE_LAST_MODIFIED_DATE"
            ),
            "evidence_effective_from": _utc(self.evidence_effective_from),
            "selected_family_count": len(self.events),
            "selected_families": sorted(event.event_family for event in self.events),
            "source_url": self.source_url,
            "payload_sha256": self.payload_sha256,
            "locally_retrieved_at": _utc(self.locally_retrieved_at),
            "strict_month_coverage_candidate": True,
        }


@dataclass(frozen=True, slots=True)
class FomcAnnouncementEvidence:
    """Dated official announcement covering regular FOMC statement times."""

    official_published_at: datetime
    meetings: tuple[HistoricalScheduleEvent, ...]
    source_url: str
    payload_sha256: str
    locally_retrieved_at: datetime

    def to_dict(self) -> dict[str, object]:
        return {
            "source_id": "FEDERAL_RESERVE_OFFICIAL",
            "official_published_at": _utc(self.official_published_at),
            "meeting_count": len(self.meetings),
            "statement_time_policy": "14:00_AMERICA_NEW_YORK_SECOND_MEETING_DAY",
            "source_url": self.source_url,
            "payload_sha256": self.payload_sha256,
            "locally_retrieved_at": _utc(self.locally_retrieved_at),
            "strict_schedule_coverage_candidate": True,
        }


class HistoricalScheduleGateway:
    """Download one official HTML page and stamp arrival before parsing."""

    def __init__(
        self,
        *,
        transport: Transport | None = None,
        clock: Clock | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("historical schedule timeout must be positive")
        self._transport = transport or _download
        self._clock = clock or (lambda: datetime.now(UTC))
        self._timeout_seconds = timeout_seconds

    def collect(self, *, source_id: str, source_url: str) -> HistoricalSchedulePage:
        _official_url(source_id, source_url)
        try:
            payload = self._transport(source_url, self._timeout_seconds)
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            raise HistoricalScheduleError(
                f"historical schedule download failed: {type(error).__name__}"
            ) from error
        if not payload or len(payload) > _MAX_PAGE_BYTES:
            raise HistoricalScheduleError("historical schedule payload size is unsafe")
        received = self._clock()
        _require_aware(received, "historical schedule retrieval time")
        return HistoricalSchedulePage(
            source_id=source_id,
            source_url=source_url,
            payload=payload,
            retrieved_at=received.astimezone(UTC),
        )


class BlsHistoricalMonthlyAdapter:
    """Parse complete CPI/PPI/Employment evidence from one BLS month page."""

    def parse(
        self,
        page: HistoricalSchedulePage,
        *,
        expected_year: int,
        expected_month: int,
    ) -> BlsMonthlyEvidence:
        _official_url("BLS_OFFICIAL", page.source_url)
        if page.source_id != "BLS_OFFICIAL":
            raise HistoricalScheduleError("BLS history adapter received wrong source")
        expected_path = f"/schedule/{expected_year}/{expected_month:02d}_sched.htm"
        if urlparse(page.source_url).path.lower() != expected_path.lower():
            raise HistoricalScheduleError("BLS history URL does not match requested month")
        text = _decode(page.payload, "BLS historical calendar")
        parser = _BlsMonthParser()
        parser.feed(text)
        visible = " ".join(parser.visible_text.split())
        month_name = next(name for name, value in _MONTHS.items() if value == expected_month)
        if f"{month_name} {expected_year}" not in visible:
            raise HistoricalScheduleError("BLS page heading does not match requested month")
        modified_match = re.search(
            r"Last Modified Date:\s*([A-Z][a-z]+\s+\d{1,2},\s+20\d{2})",
            visible,
        )
        if modified_match is None:
            raise HistoricalScheduleError("BLS historical page lacks last-modified date")
        modified = datetime.strptime(modified_match.group(1), "%B %d, %Y").date()
        # The provider supplies a date but no time. Waiting until the next
        # local midnight is conservative: no checkpoint on that date is
        # allowed to assume the final page was already visible.
        effective_local = datetime.combine(modified + timedelta(days=1), time.min)
        effective = effective_local.replace(
            tzinfo=_eastern_zone(effective_local)
        ).astimezone(UTC)

        events: list[HistoricalScheduleEvent] = []
        for cell_id, records in parser.cells.items():
            match = re.fullmatch(r"d(?P<month>\d{2})(?P<day>\d{2})", cell_id)
            if match is None or int(match.group("month")) != expected_month:
                continue
            day = int(match.group("day"))
            for lines in records:
                if not lines or lines[0] not in _BLS_FAMILIES:
                    continue
                if len(lines) < 3:
                    raise HistoricalScheduleError("selected BLS calendar cell is incomplete")
                try:
                    wall_time = datetime.strptime(lines[-1], "%I:%M %p").time()
                except ValueError as error:
                    raise HistoricalScheduleError(
                        "selected BLS calendar time is invalid"
                    ) from error
                local_scheduled = datetime(
                    expected_year,
                    expected_month,
                    day,
                    wall_time.hour,
                    wall_time.minute,
                )
                scheduled = local_scheduled.replace(
                    tzinfo=_eastern_zone(local_scheduled)
                ).astimezone(UTC)
                family = _BLS_FAMILIES[lines[0]]
                events.append(
                    HistoricalScheduleEvent(
                        event_id=f"BLS:HIST:{family}:{scheduled:%Y%m%dT%H%MZ}",
                        source_id="BLS_OFFICIAL",
                        event_family=family,
                        event_name=lines[0],
                        period=lines[1],
                        scheduled_at=scheduled,
                        evidence_effective_from=effective,
                        source_url=page.source_url,
                        payload_sha256=page.payload_sha256,
                        locally_retrieved_at=page.retrieved_at,
                    )
                )
        families = [event.event_family for event in events]
        if sorted(families) != sorted(_BLS_FAMILIES.values()):
            raise HistoricalScheduleError(
                "BLS monthly page lacks exactly one selected-family schedule"
            )
        return BlsMonthlyEvidence(
            year=expected_year,
            month=expected_month,
            last_modified_date=modified,
            evidence_effective_from=effective,
            events=tuple(sorted(events, key=lambda item: item.scheduled_at)),
            source_url=page.source_url,
            payload_sha256=page.payload_sha256,
            locally_retrieved_at=page.retrieved_at,
        )


class FomcHistoricalAnnouncementAdapter:
    """Parse the dated official announcement of the 2026 meeting schedule."""

    def parse(
        self,
        page: HistoricalSchedulePage,
        *,
        expected_published_at: datetime,
    ) -> FomcAnnouncementEvidence:
        _official_url("FEDERAL_RESERVE_OFFICIAL", page.source_url)
        if page.source_id != "FEDERAL_RESERVE_OFFICIAL":
            raise HistoricalScheduleError("FOMC history adapter received wrong source")
        _require_aware(expected_published_at, "expected FOMC publication time")
        parser = _VisibleTextParser()
        parser.feed(_decode(page.payload, "FOMC schedule announcement"))
        visible = " ".join(parser.text.split())
        required_phrases = (
            "August 09, 2024",
            "For release at 1:30 p.m. EDT",
            "tentative meeting schedule for 2025 and 2026",
            "For 2026:",
            "policy statement at 2 p.m. Eastern Time",
        )
        if any(phrase not in visible for phrase in required_phrases):
            raise HistoricalScheduleError("FOMC announcement contract text is incomplete")
        published_local = datetime(2024, 8, 9, 13, 30)
        parsed_published = published_local.replace(
            tzinfo=_eastern_zone(published_local)
        ).astimezone(UTC)
        if parsed_published != expected_published_at.astimezone(UTC):
            raise HistoricalScheduleError("FOMC publication time changed from protocol")
        section = visible.split("For 2026:", 1)[1].split(
            "The Committee releases", 1
        )[0]
        meeting_pattern = re.compile(
            rf"{_WEEKDAY},?\s+({'|'.join(_MONTHS)})\s+(\d{{1,2}}),?\s+"
            rf"and\s+{_WEEKDAY},?\s+({'|'.join(_MONTHS)})\s+(\d{{1,2}})"
            rf"(?:,?\s+(20\d{{2}}))?"
        )
        meetings: list[HistoricalScheduleEvent] = []
        for (
            first_month,
            first_day,
            second_month,
            second_day,
            listed_year,
        ) in meeting_pattern.findall(section):
            # The Fed includes the first meeting of the following year at the
            # end of this section. It is not part of the frozen 2026 contract.
            if listed_year and listed_year != "2026":
                continue
            first = date(2026, _MONTHS[first_month], int(first_day))
            second = date(2026, _MONTHS[second_month], int(second_day))
            if second <= first or (second - first).days > 2:
                raise HistoricalScheduleError("FOMC meeting dates are not chronological")
            local_scheduled = datetime.combine(second, time(14, 0))
            scheduled = local_scheduled.replace(
                tzinfo=_eastern_zone(local_scheduled)
            ).astimezone(UTC)
            meetings.append(
                HistoricalScheduleEvent(
                    event_id=f"FED:FOMC:{second:%Y%m%d}:STATEMENT",
                    source_id="FEDERAL_RESERVE_OFFICIAL",
                    event_family="FOMC_STATEMENT",
                    event_name="FOMC policy statement",
                    period=f"MEETING_{first:%Y%m%d}_{second:%Y%m%d}",
                    scheduled_at=scheduled,
                    evidence_effective_from=parsed_published,
                    source_url=page.source_url,
                    payload_sha256=page.payload_sha256,
                    locally_retrieved_at=page.retrieved_at,
                )
            )
        if len(meetings) != 8 or len({item.event_id for item in meetings}) != 8:
            raise HistoricalScheduleError("FOMC announcement lacks eight unique 2026 meetings")
        return FomcAnnouncementEvidence(
            official_published_at=parsed_published,
            meetings=tuple(meetings),
            source_url=page.source_url,
            payload_sha256=page.payload_sha256,
            locally_retrieved_at=page.retrieved_at,
        )


class _BlsMonthParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.visible_text = ""
        self.cells: dict[str, list[list[str]]] = {}
        self._cell_id: str | None = None
        self._in_paragraph = False
        self._paragraph = ""

    def handle_starttag(
        self, tag: str, attrs: Sequence[tuple[str, str | None]]
    ) -> None:
        attributes = dict(attrs)
        if tag == "td":
            identifier = attributes.get("id")
            self._cell_id = identifier if identifier and identifier.startswith("d") else None
        elif tag == "p" and self._cell_id:
            self._in_paragraph = True
            self._paragraph = ""
        elif tag == "br" and self._in_paragraph:
            self._paragraph += "\n"

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self._in_paragraph and self._cell_id:
            lines = [" ".join(line.split()) for line in self._paragraph.splitlines()]
            lines = [line for line in lines if line]
            if lines and not (len(lines) == 1 and lines[0].isdigit()):
                self.cells.setdefault(self._cell_id, []).append(lines)
            self._in_paragraph = False
        elif tag == "td":
            self._cell_id = None

    def handle_data(self, data: str) -> None:
        self.visible_text += " " + data
        if self._in_paragraph:
            self._paragraph += data


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text = ""

    def handle_data(self, data: str) -> None:
        self.text += " " + data


def _official_url(source_id: str, url: str) -> None:
    parsed = urlparse(url)
    hosts = {
        "BLS_OFFICIAL": "www.bls.gov",
        "FEDERAL_RESERVE_OFFICIAL": "www.federalreserve.gov",
    }
    if parsed.scheme != "https" or parsed.netloc.lower() != hosts.get(source_id):
        raise HistoricalScheduleError("historical schedule URL is not official HTTPS")


def _download(url: str, timeout_seconds: float) -> bytes:
    request = Request(
        url,
        headers={
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
            "User-Agent": "trade-ai-research/0.1 read-only-calendar-collector",
        },
        method="GET",
    )
    with urlopen(request, timeout=timeout_seconds) as response:
        return response.read(_MAX_PAGE_BYTES + 1)


def _eastern_zone(local: datetime) -> timezone | ZoneInfo:
    """Resolve US Eastern even when Windows lacks the optional tzdata wheel."""

    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        year = local.year
        march_first = datetime(year, 3, 1)
        dst_start_day = 1 + (6 - march_first.weekday()) % 7 + 7
        november_first = datetime(year, 11, 1)
        dst_end_day = 1 + (6 - november_first.weekday()) % 7
        dst_start = datetime(year, 3, dst_start_day, 2)
        dst_end = datetime(year, 11, dst_end_day, 2)
        offset = -4 if dst_start <= local < dst_end else -5
        return timezone(timedelta(hours=offset))


def _decode(payload: bytes, name: str) -> str:
    try:
        return payload.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HistoricalScheduleError(f"{name} is not UTF-8") from error


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise HistoricalScheduleError(f"{name} must be timezone-aware")


def _utc(value: datetime) -> str:
    _require_aware(value, "stored historical schedule time")
    return value.astimezone(UTC).isoformat()
