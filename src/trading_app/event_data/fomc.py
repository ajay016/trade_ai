"""Read-only Federal Reserve FOMC schedule and statement-metadata adapters."""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from trading_app.event_data.bls import bls_eastern_to_utc
from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    PayloadRetention,
    RawEventMessage,
)

FOMC_CALENDAR_URL = (
    "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
)
FOMC_MONETARY_POLICY_RSS_URL = (
    "https://www.federalreserve.gov/feeds/press_monetary.xml"
)
FOMC_SOURCE_ID = "FEDERAL_RESERVE_OFFICIAL"
FOMC_STATEMENT_TITLE = "Federal Reserve issues FOMC statement"

_MAX_PAYLOAD_BYTES = 5 * 1024 * 1024
_STATEMENT_PATH = re.compile(
    r"^/newsevents/pressreleases/monetary(?P<date>20\d{6})a\.htm$",
    re.IGNORECASE,
)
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
_MONTH_ALIASES = {
    **_MONTHS,
    **{name[:3]: number for name, number in _MONTHS.items()},
}

Transport = Callable[[str, float], bytes]
Clock = Callable[[], datetime]


class FomcEventError(ValueError):
    """Raised when official FOMC metadata cannot be normalized safely."""


@dataclass(frozen=True, slots=True)
class FomcCalendarParseResult:
    """Normalized meetings plus source-specific schedule quality."""

    releases: tuple[MacroRelease, ...]
    meeting_count: int
    sep_meeting_count: int
    notation_vote_count: int
    statement_link_count: int
    statement_links: dict[str, str]

    def quality_dict(self) -> dict[str, object]:
        return {
            "meeting_count": self.meeting_count,
            "sep_meeting_count": self.sep_meeting_count,
            "notation_vote_count": self.notation_vote_count,
            "statement_link_count": self.statement_link_count,
            "statement_links": dict(sorted(self.statement_links.items())),
            "future_statement_time_policy": (
                "TENTATIVE_STANDARD_1400_US_EASTERN_NOT_CONFIRMED_BY_CALENDAR"
            ),
            "timezone_policy": "US_EASTERN_WALL_TIME_CONVERTED_TO_UTC",
        }


@dataclass(frozen=True, slots=True)
class FomcRssParseResult:
    """Selected FOMC statement metadata from one monetary-policy RSS view."""

    releases: tuple[MacroRelease, ...]
    total_item_count: int
    statement_item_count: int
    ignored_item_count: int
    earliest_statement_at: datetime | None
    latest_statement_at: datetime | None

    def quality_dict(self) -> dict[str, object]:
        return {
            "total_item_count": self.total_item_count,
            "statement_item_count": self.statement_item_count,
            "ignored_item_count": self.ignored_item_count,
            "earliest_statement_at": (
                self.earliest_statement_at.isoformat()
                if self.earliest_statement_at is not None
                else None
            ),
            "latest_statement_at": (
                self.latest_statement_at.isoformat()
                if self.latest_statement_at is not None
                else None
            ),
            "statement_text_extracted": False,
            "direction_or_sentiment_inferred": False,
        }


class FomcCalendarGateway:
    """Download the official calendar and own its trusted local arrival."""

    def __init__(
        self,
        *,
        transport: Transport | None = None,
        clock: Clock | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._transport = transport or _download
        self._clock = clock or (lambda: datetime.now(UTC))
        self._timeout_seconds = _positive_timeout(timeout_seconds)

    def collect(self) -> tuple[RawEventMessage, ...]:
        return (
            _collect_message(
                provider="Federal Reserve Board",
                source_url=FOMC_CALENDAR_URL,
                content_type="text/html",
                message_prefix="fed-fomc-calendar",
                transport=self._transport,
                clock=self._clock,
                timeout_seconds=self._timeout_seconds,
            ),
        )


class FomcMonetaryPolicyRssGateway:
    """Download official monetary-policy RSS and stamp local arrival."""

    def __init__(
        self,
        *,
        transport: Transport | None = None,
        clock: Clock | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._transport = transport or _download
        self._clock = clock or (lambda: datetime.now(UTC))
        self._timeout_seconds = _positive_timeout(timeout_seconds)

    def collect(self) -> tuple[RawEventMessage, ...]:
        return (
            _collect_message(
                provider="Federal Reserve Board",
                source_url=FOMC_MONETARY_POLICY_RSS_URL,
                content_type="application/rss+xml",
                message_prefix="fed-monetary-policy-rss",
                transport=self._transport,
                clock=self._clock,
                timeout_seconds=self._timeout_seconds,
            ),
        )


class FomcCalendarAdapter:
    """Normalize regular FOMC meetings without claiming an official future time."""

    def parse_many(
        self,
        message: RawEventMessage,
        *,
        processed_at: datetime,
    ) -> Sequence[MacroRelease]:
        return self.parse_with_quality(
            message,
            processed_at=processed_at,
        ).releases

    def parse_with_quality(
        self,
        message: RawEventMessage,
        *,
        processed_at: datetime,
    ) -> FomcCalendarParseResult:
        _validate_message(message, expected_url=FOMC_CALENDAR_URL)
        _require_aware(processed_at, "processed_at")
        if processed_at < message.system_received_at:
            raise FomcEventError("FOMC calendar cannot be processed before receipt")
        text = _decode(message.payload, "FOMC calendar")
        parser = _FomcCalendarHtmlParser()
        parser.feed(text)
        entries = parser.entries
        if not entries:
            raise FomcEventError("FOMC calendar contains no regular meetings")

        releases_by_id: dict[str, MacroRelease] = {}
        statement_links: dict[str, str] = {}
        sep_count = 0
        for entry in entries:
            start_date, end_date = _meeting_dates(
                year=entry.year,
                month_text=entry.month_text,
                date_text=entry.date_text,
            )
            # The calendar gives meeting dates but not an explicit future
            # statement timestamp. The standard 2 p.m. Eastern time is retained
            # as a visibly tentative lockout assumption, never as source fact.
            scheduled_at = bls_eastern_to_utc(
                datetime(
                    end_date.year,
                    end_date.month,
                    end_date.day,
                    14,
                    0,
                )
            )
            event_id = f"FED:FOMC:{end_date:%Y%m%d}:STATEMENT"
            statement_url = (
                urljoin(FOMC_CALENDAR_URL, entry.statement_href)
                if entry.statement_href is not None
                else None
            )
            identity = (
                f"{event_id}|{start_date.isoformat()}|{end_date.isoformat()}|"
                f"{scheduled_at.isoformat()}|{entry.has_sep}|{statement_url}"
            ).encode("utf-8")
            release = MacroRelease(
                event_id=event_id,
                provider=message.provider,
                source_id=message.source_id,
                source_message_id=message.source_message_id,
                event_name="Federal Open Market Committee policy statement",
                event_family="FOMC_STATEMENT",
                country="US",
                unit="TENTATIVE_STANDARD_1400_ET",
                period=(
                    f"MEETING_{start_date.isoformat()}_{end_date.isoformat()}"
                ),
                state=MacroReleaseState.SCHEDULED,
                scheduled_at=scheduled_at,
                schedule_observed_at=message.system_received_at,
                source_published_at=None,
                system_received_at=message.system_received_at,
                processed_at=processed_at,
                actual_first_release=None,
                consensus_as_known=None,
                consensus_provider=None,
                consensus_observed_at=None,
                previous_as_known=None,
                revised_previous=None,
                official_change_from_previous=None,
                consensus_surprise_normalized=None,
                source_url=FOMC_CALENDAR_URL,
                source_payload_sha256=message.payload_sha256,
                revision_id=(
                    "fomc-schedule-"
                    + hashlib.sha256(identity).hexdigest()[:24]
                ),
            )
            previous = releases_by_id.get(event_id)
            if previous is not None and previous.to_dict() != release.to_dict():
                raise FomcEventError(
                    f"conflicting duplicate FOMC meeting: {event_id}"
                )
            releases_by_id[event_id] = release
            if statement_url is not None:
                statement_links[event_id] = statement_url
            if entry.has_sep:
                sep_count += 1

        releases = tuple(
            sorted(
                releases_by_id.values(),
                key=lambda item: (item.scheduled_at, item.event_id),
            )
        )
        return FomcCalendarParseResult(
            releases=releases,
            meeting_count=len(releases),
            sep_meeting_count=sep_count,
            notation_vote_count=parser.notation_vote_count,
            statement_link_count=len(statement_links),
            statement_links=statement_links,
        )


class FomcStatementRssAdapter:
    """Normalize only official FOMC statement publication metadata."""

    def parse_many(
        self,
        message: RawEventMessage,
        *,
        processed_at: datetime,
    ) -> Sequence[MacroRelease]:
        return self.parse_with_quality(
            message,
            processed_at=processed_at,
        ).releases

    def parse_with_quality(
        self,
        message: RawEventMessage,
        *,
        processed_at: datetime,
    ) -> FomcRssParseResult:
        _validate_message(
            message,
            expected_url=FOMC_MONETARY_POLICY_RSS_URL,
        )
        _require_aware(processed_at, "processed_at")
        if processed_at < message.system_received_at:
            raise FomcEventError("FOMC RSS cannot be processed before receipt")
        try:
            root = ET.fromstring(message.payload)
        except ET.ParseError as error:
            raise FomcEventError("Federal Reserve RSS is malformed XML") from error
        channel = root.find("channel")
        if channel is None:
            raise FomcEventError("Federal Reserve RSS channel is missing")
        channel_title = _xml_text(channel.find("title"))
        if channel_title != "FRB: Press Release - Monetary Policy":
            raise FomcEventError("unexpected Federal Reserve RSS channel")

        items = channel.findall("item")
        selected: dict[str, MacroRelease] = {}
        for item in items:
            title = _xml_text(item.find("title"))
            if title != FOMC_STATEMENT_TITLE:
                continue
            link = _xml_text(item.find("link"))
            guid = _xml_text(item.find("guid"))
            category = _xml_text(item.find("category"))
            published_text = _xml_text(item.find("pubDate"))
            if link != guid:
                raise FomcEventError("FOMC RSS link and GUID do not match")
            if category != "Monetary Policy":
                raise FomcEventError("FOMC RSS statement has wrong category")
            statement_date = _statement_date_from_url(link)
            try:
                published_at = parsedate_to_datetime(published_text)
            except (TypeError, ValueError) as error:
                raise FomcEventError(
                    "FOMC RSS publication timestamp is invalid"
                ) from error
            _require_aware(published_at, "FOMC RSS publication timestamp")
            published_at = published_at.astimezone(UTC)
            if published_at.date() != statement_date:
                raise FomcEventError(
                    "FOMC RSS date does not match statement URL"
                )
            if published_at > message.system_received_at.astimezone(UTC):
                raise FomcEventError(
                    "FOMC RSS publication cannot follow local receipt"
                )
            event_id = f"FED:FOMC:{statement_date:%Y%m%d}:STATEMENT"
            identity = (
                f"{event_id}|{published_at.isoformat()}|{link}|"
                f"{message.payload_sha256}"
            ).encode("utf-8")
            release = MacroRelease(
                event_id=event_id,
                provider=message.provider,
                source_id=message.source_id,
                source_message_id=message.source_message_id,
                event_name=FOMC_STATEMENT_TITLE,
                event_family="FOMC_STATEMENT",
                country="US",
                unit="STATEMENT_METADATA_ONLY",
                period=f"MEETING_END_{statement_date.isoformat()}",
                state=MacroReleaseState.RELEASED,
                scheduled_at=published_at,
                schedule_observed_at=message.system_received_at,
                source_published_at=published_at,
                system_received_at=message.system_received_at,
                processed_at=processed_at,
                actual_first_release=None,
                consensus_as_known=None,
                consensus_provider=None,
                consensus_observed_at=None,
                previous_as_known=None,
                revised_previous=None,
                official_change_from_previous=None,
                consensus_surprise_normalized=None,
                source_url=link,
                source_payload_sha256=message.payload_sha256,
                revision_id=(
                    "fomc-rss-" + hashlib.sha256(identity).hexdigest()[:24]
                ),
            )
            if event_id in selected:
                raise FomcEventError(
                    f"duplicate FOMC statement in RSS: {event_id}"
                )
            selected[event_id] = release

        releases = tuple(
            sorted(
                selected.values(),
                key=lambda item: (item.source_published_at, item.event_id),
            )
        )
        timestamps = [
            item.source_published_at
            for item in releases
            if item.source_published_at is not None
        ]
        return FomcRssParseResult(
            releases=releases,
            total_item_count=len(items),
            statement_item_count=len(releases),
            ignored_item_count=len(items) - len(releases),
            earliest_statement_at=min(timestamps) if timestamps else None,
            latest_statement_at=max(timestamps) if timestamps else None,
        )


@dataclass(slots=True)
class _CalendarEntry:
    year: int
    month_text: str = ""
    date_text: str = ""
    statement_href: str | None = None

    @property
    def has_sep(self) -> bool:
        return "*" in self.date_text


class _FomcCalendarHtmlParser(HTMLParser):
    """Extract the stable meeting row classes while ignoring page navigation."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.current_year: int | None = None
        self.entries: list[_CalendarEntry] = []
        self.notation_vote_count = 0
        self._heading_parts: list[str] | None = None
        self._meeting: _CalendarEntry | None = None
        self._meeting_depth = 0
        self._capture_field: str | None = None
        self._capture_depth: int | None = None

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        values = {name: value or "" for name, value in attrs}
        classes = set(values.get("class", "").split())
        if tag == "h4":
            self._heading_parts = []
        if tag != "div":
            if (
                tag == "a"
                and self._meeting is not None
                and _STATEMENT_PATH.fullmatch(
                    urlparse(values.get("href", "")).path
                )
            ):
                self._meeting.statement_href = values["href"]
            return

        if self._meeting is not None:
            self._meeting_depth += 1
        elif "fomc-meeting" in classes:
            if self.current_year is None:
                raise FomcEventError("FOMC meeting row has no year heading")
            self._meeting = _CalendarEntry(year=self.current_year)
            self._meeting_depth = 1

        if self._meeting is not None:
            if "fomc-meeting__month" in classes:
                self._capture_field = "month_text"
                self._capture_depth = self._meeting_depth
            elif "fomc-meeting__date" in classes:
                self._capture_field = "date_text"
                self._capture_depth = self._meeting_depth

    def handle_endtag(self, tag: str) -> None:
        if tag == "h4" and self._heading_parts is not None:
            heading = " ".join(self._heading_parts)
            match = re.search(r"\b(20\d{2})\s+FOMC\s+Meetings\b", heading)
            if match:
                self.current_year = int(match.group(1))
            self._heading_parts = None
        if tag != "div" or self._meeting is None:
            return
        if self._capture_depth == self._meeting_depth:
            self._capture_field = None
            self._capture_depth = None
        self._meeting_depth -= 1
        if self._meeting_depth == 0:
            entry = self._meeting
            self._meeting = None
            if "notation vote" in entry.date_text.lower():
                self.notation_vote_count += 1
            elif entry.month_text.strip() and entry.date_text.strip():
                self.entries.append(entry)

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if not text:
            return
        if self._heading_parts is not None:
            self._heading_parts.append(text)
        if self._meeting is not None and self._capture_field is not None:
            current = getattr(self._meeting, self._capture_field)
            setattr(
                self._meeting,
                self._capture_field,
                f"{current} {text}".strip(),
            )


def _meeting_dates(
    *,
    year: int,
    month_text: str,
    date_text: str,
) -> tuple[date, date]:
    month_parts = [
        item.strip()
        for item in re.split(r"/", month_text)
        if item.strip()
    ]
    if not month_parts or len(month_parts) > 2:
        raise FomcEventError(f"unsupported FOMC month field: {month_text!r}")
    try:
        start_month = _MONTH_ALIASES[month_parts[0]]
        end_month = _MONTH_ALIASES[month_parts[-1]]
    except KeyError as error:
        raise FomcEventError(
            f"unsupported FOMC month name: {month_text!r}"
        ) from error
    cleaned = date_text.replace("–", "-").replace("—", "-").replace("*", "")
    match = re.fullmatch(r"\s*(\d{1,2})(?:\s*-\s*(\d{1,2}))?\s*", cleaned)
    if match is None:
        raise FomcEventError(f"unsupported FOMC date field: {date_text!r}")
    start_day = int(match.group(1))
    end_day = int(match.group(2) or match.group(1))
    end_year = year + int(end_month < start_month)
    try:
        return (
            date(year, start_month, start_day),
            date(end_year, end_month, end_day),
        )
    except ValueError as error:
        raise FomcEventError("invalid FOMC meeting date") from error


def _statement_date_from_url(url: str) -> date:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc.lower() != "www.federalreserve.gov":
        raise FomcEventError("FOMC statement URL is not official HTTPS")
    match = _STATEMENT_PATH.fullmatch(parsed.path)
    if match is None:
        raise FomcEventError("FOMC statement URL path is invalid")
    return datetime.strptime(match.group("date"), "%Y%m%d").date()


def _collect_message(
    *,
    provider: str,
    source_url: str,
    content_type: str,
    message_prefix: str,
    transport: Transport,
    clock: Clock,
    timeout_seconds: float,
) -> RawEventMessage:
    try:
        payload = transport(source_url, timeout_seconds)
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise FomcEventError(
            f"Federal Reserve download failed: {type(error).__name__}"
        ) from error
    if not payload or len(payload) > _MAX_PAYLOAD_BYTES:
        raise FomcEventError("Federal Reserve payload size is unsafe")
    received_at = clock()
    _require_aware(received_at, "Federal Reserve collector clock")
    digest = hashlib.sha256(payload).hexdigest()
    return RawEventMessage(
        provider=provider,
        source_id=FOMC_SOURCE_ID,
        source_message_id=(
            f"{message_prefix}-"
            f"{received_at.astimezone(UTC):%Y%m%dT%H%M%S%fZ}-"
            f"{digest[:16]}"
        ),
        source_url=source_url,
        content_type=content_type,
        payload=payload,
        system_received_at=received_at,
        retention=PayloadRetention.METADATA_ONLY,
    )


def _validate_message(
    message: RawEventMessage,
    *,
    expected_url: str,
) -> None:
    if message.source_id != FOMC_SOURCE_ID:
        raise FomcEventError("FOMC adapter received the wrong source")
    if message.source_url != expected_url:
        raise FomcEventError("FOMC adapter received the wrong official URL")


def _decode(payload: bytes, name: str) -> str:
    try:
        return payload.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise FomcEventError(f"{name} is not UTF-8") from error


def _xml_text(element: ET.Element | None) -> str:
    if element is None or element.text is None:
        return ""
    return " ".join(element.text.split())


def _positive_timeout(value: float) -> float:
    if value <= 0:
        raise ValueError("Federal Reserve timeout must be positive")
    return value


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise FomcEventError(f"{name} must be timezone-aware")


def _download(url: str, timeout_seconds: float) -> bytes:
    request = Request(
        url,
        headers={"User-Agent": "trade-ai-read-only-event-collector/1.0"},
    )
    with urlopen(request, timeout=timeout_seconds) as response:
        return response.read(_MAX_PAYLOAD_BYTES + 1)
