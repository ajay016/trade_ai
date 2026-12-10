"""Read-only collection and normalization of the official BLS ICS calendar."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    PayloadRetention,
    RawEventMessage,
)

BLS_ICS_URL = "https://www.bls.gov/schedule/news_release/bls.ics"
_MAX_CALENDAR_BYTES = 5 * 1024 * 1024
_EVENT_FAMILIES = {
    "consumer price index": "CPI",
    "producer price index": "PPI",
    "employment situation": "EMPLOYMENT_SITUATION",
}
_MONTH_PATTERN = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+(20\d{2})\b",
    re.IGNORECASE,
)
_QUARTER_PATTERN = re.compile(
    r"\b(First|Second|Third|Fourth)\s+Quarter\s+(20\d{2})\b",
    re.IGNORECASE,
)

Transport = Callable[[str, float], bytes]
Clock = Callable[[], datetime]


class BlsScheduleError(ValueError):
    """A BLS calendar response could not be trusted or normalized."""


@dataclass(frozen=True, slots=True)
class BlsScheduleParseResult:
    """Selected schedules plus parser quality counts."""

    releases: tuple[MacroRelease, ...]
    total_vevents: int
    ignored_vevents: int
    identical_duplicate_vevents: int

    def quality_dict(self) -> dict[str, int]:
        return {
            "total_vevents": self.total_vevents,
            "selected_vevents": len(self.releases),
            "ignored_vevents": self.ignored_vevents,
            "identical_duplicate_vevents": self.identical_duplicate_vevents,
        }


class BlsIcsGateway:
    """Fetch one official calendar and stamp receipt before parsing it."""

    def __init__(
        self,
        *,
        transport: Transport | None = None,
        clock: Clock | None = None,
        timeout_seconds: float = 30.0,
        source_url: str = BLS_ICS_URL,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("BLS timeout must be positive")
        self._transport = transport or _download
        self._clock = clock or (lambda: datetime.now(UTC))
        self._timeout_seconds = timeout_seconds
        self._source_url = source_url

    def collect(self) -> tuple[RawEventMessage, ...]:
        try:
            payload = self._transport(self._source_url, self._timeout_seconds)
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            raise BlsScheduleError(
                f"BLS calendar download failed: {type(error).__name__}"
            ) from error
        if not payload or len(payload) > _MAX_CALENDAR_BYTES:
            raise BlsScheduleError("BLS calendar payload size is unsafe")

        # The trusted arrival timestamp is created immediately after the bytes
        # arrive and before any provider-controlled field is decoded.
        received_at = self._clock()
        if received_at.tzinfo is None or received_at.utcoffset() is None:
            raise BlsScheduleError("BLS collector clock must be timezone-aware")
        digest = hashlib.sha256(payload).hexdigest()
        message_id = (
            f"bls-ics-{received_at.astimezone(UTC):%Y%m%dT%H%M%S%fZ}-"
            f"{digest[:16]}"
        )
        return (
            RawEventMessage(
                provider="BLS",
                source_id="BLS_OFFICIAL",
                source_message_id=message_id,
                source_url=self._source_url,
                content_type="text/calendar",
                payload=payload,
                system_received_at=received_at,
                # BLS calendar text is not needed after parsing; identifiers,
                # byte count and SHA-256 are sufficient for audit binding.
                retention=PayloadRetention.METADATA_ONLY,
            ),
        )


class BlsIcsScheduleAdapter:
    """Normalize only the three frozen XAUUSD-relevant BLS schedules."""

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
    ) -> BlsScheduleParseResult:
        if message.source_id != "BLS_OFFICIAL":
            raise BlsScheduleError("BLS adapter received the wrong source")
        if processed_at.tzinfo is None or processed_at.utcoffset() is None:
            raise BlsScheduleError("BLS processed_at must be timezone-aware")
        try:
            text = message.payload.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise BlsScheduleError("BLS calendar is not UTF-8") from error
        lines = _unfold_ics_lines(text)
        if "BEGIN:VCALENDAR" not in lines or "END:VCALENDAR" not in lines:
            raise BlsScheduleError("BLS response is not an ICS calendar")
        events = _event_blocks(lines)
        if not events:
            raise BlsScheduleError("BLS calendar contains no VEVENT records")

        selected: list[MacroRelease] = []
        seen: dict[str, tuple[str, str, str, str]] = {}
        ignored = 0
        duplicate_count = 0
        for event in events:
            summary = _text_value(event, "SUMMARY", required=False)
            family = _EVENT_FAMILIES.get(summary.casefold())
            if family is None:
                ignored += 1
                continue
            uid = _text_value(event, "UID")
            scheduled_at = _parse_bls_start(event)
            status = _text_value(event, "STATUS", required=False).upper()
            state = (
                MacroReleaseState.CANCELLED
                if status == "CANCELLED"
                else MacroReleaseState.SCHEDULED
            )
            sequence = _text_value(event, "SEQUENCE", required=False) or "0"
            last_modified = _text_value(
                event, "LAST-MODIFIED", required=False
            )
            canonical = (
                summary,
                scheduled_at.astimezone(UTC).isoformat(),
                state.value,
                sequence,
            )
            prior = seen.get(uid)
            if prior is not None:
                if prior == canonical:
                    duplicate_count += 1
                    continue
                # Conflicting versions in one response are ambiguous. A later
                # collection cycle may version a change, but one payload may not.
                raise BlsScheduleError(
                    f"BLS calendar has conflicting duplicate UID: {uid}"
                )
            seen[uid] = canonical
            revision_payload = json.dumps(
                {
                    "uid": uid,
                    "summary": summary,
                    "scheduled_at": canonical[1],
                    "state": state.value,
                    "sequence": sequence,
                    "last_modified": last_modified,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            revision_id = (
                "schedule-"
                + hashlib.sha256(revision_payload).hexdigest()[:24]
            )
            description = _text_value(
                event, "DESCRIPTION", required=False
            )
            selected.append(
                MacroRelease(
                    event_id=f"BLS:{uid}",
                    provider=message.provider,
                    source_id=message.source_id,
                    source_message_id=message.source_message_id,
                    event_name=summary,
                    event_family=family,
                    country="US",
                    unit="SCHEDULE_ONLY",
                    period=_extract_period(f"{summary} {description}"),
                    state=state,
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
                    source_url=message.source_url,
                    source_payload_sha256=message.payload_sha256,
                    revision_id=revision_id,
                )
            )
        if not selected:
            raise BlsScheduleError(
                "BLS calendar has no CPI, PPI, or Employment Situation schedules"
            )
        selected.sort(key=lambda item: (item.scheduled_at, item.event_id))
        return BlsScheduleParseResult(
            releases=tuple(selected),
            total_vevents=len(events),
            ignored_vevents=ignored,
            identical_duplicate_vevents=duplicate_count,
        )


def compare_bls_schedule_versions(
    current: Sequence[MacroRelease],
    previous: Sequence[MacroRelease] | None,
) -> dict[str, Any]:
    """Compare immutable observations without rewriting the older schedule."""

    current_by_id = {item.event_id: item for item in current}
    previous_by_id = {item.event_id: item for item in (previous or ())}
    details: dict[str, list[str]] = {
        "new": [],
        "unchanged": [],
        "rescheduled": [],
        "cancelled": [],
        "reactivated": [],
        "removed": [],
        "other_changed": [],
    }
    for event_id, item in current_by_id.items():
        prior = previous_by_id.get(event_id)
        if prior is None:
            details["new"].append(event_id)
        elif (
            item.state is MacroReleaseState.CANCELLED
            and prior.state is not MacroReleaseState.CANCELLED
        ):
            details["cancelled"].append(event_id)
        elif (
            prior.state is MacroReleaseState.CANCELLED
            and item.state is not MacroReleaseState.CANCELLED
        ):
            details["reactivated"].append(event_id)
        elif item.scheduled_at != prior.scheduled_at:
            details["rescheduled"].append(event_id)
        elif item.revision_id == prior.revision_id:
            details["unchanged"].append(event_id)
        else:
            details["other_changed"].append(event_id)
    details["removed"] = sorted(set(previous_by_id) - set(current_by_id))
    for values in details.values():
        values.sort()
    return {
        "previous_batch_supplied": previous is not None,
        "counts": {name: len(values) for name, values in details.items()},
        "event_ids": details,
    }


def bls_eastern_to_utc(local: datetime) -> datetime:
    """Convert a naive BLS Eastern wall-clock timestamp to UTC."""

    if local.tzinfo is not None:
        raise BlsScheduleError("BLS Eastern wall-clock time must be naive")
    return local.replace(tzinfo=_eastern_zone(local)).astimezone(UTC)


def _download(url: str, timeout_seconds: float) -> bytes:
    request = Request(
        url,
        headers={
            "Accept": "text/calendar,text/plain;q=0.9,*/*;q=0.1",
            "User-Agent": "trade-ai-research/0.1 read-only-calendar-collector",
        },
        method="GET",
    )
    with urlopen(request, timeout=timeout_seconds) as response:
        payload = response.read(_MAX_CALENDAR_BYTES + 1)
    return payload


def _unfold_ics_lines(text: str) -> list[str]:
    physical = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    logical: list[str] = []
    for line in physical:
        if line.startswith((" ", "\t")):
            if not logical:
                raise BlsScheduleError("BLS calendar starts with a folded line")
            logical[-1] += line[1:]
        elif line:
            logical.append(line)
    return logical


def _event_blocks(
    lines: Sequence[str],
) -> list[dict[str, list[tuple[dict[str, str], str]]]]:
    blocks: list[dict[str, list[tuple[dict[str, str], str]]]] = []
    current: dict[str, list[tuple[dict[str, str], str]]] | None = None
    for line in lines:
        if line == "BEGIN:VEVENT":
            if current is not None:
                raise BlsScheduleError("nested BLS VEVENT is invalid")
            current = {}
            continue
        if line == "END:VEVENT":
            if current is None:
                raise BlsScheduleError("BLS VEVENT ends without beginning")
            blocks.append(current)
            current = None
            continue
        if current is None:
            continue
        if ":" not in line:
            raise BlsScheduleError("BLS VEVENT property has no separator")
        declaration, value = line.split(":", 1)
        parts = declaration.split(";")
        name = parts[0].upper()
        params: dict[str, str] = {}
        for part in parts[1:]:
            if "=" in part:
                key, parameter_value = part.split("=", 1)
                params[key.upper()] = parameter_value.strip('"')
        current.setdefault(name, []).append((params, value))
    if current is not None:
        raise BlsScheduleError("BLS VEVENT is not closed")
    return blocks


def _text_value(
    event: Mapping[str, Sequence[tuple[Mapping[str, str], str]]],
    name: str,
    *,
    required: bool = True,
) -> str:
    values = event.get(name)
    if not values:
        if required:
            raise BlsScheduleError(f"selected BLS event is missing {name}")
        return ""
    if len(values) != 1:
        raise BlsScheduleError(f"selected BLS event repeats {name}")
    value = values[0][1]
    return (
        value.replace("\\n", "\n")
        .replace("\\N", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
        .strip()
    )


def _parse_bls_start(
    event: Mapping[str, Sequence[tuple[Mapping[str, str], str]]],
) -> datetime:
    values = event.get("DTSTART")
    if not values or len(values) != 1:
        raise BlsScheduleError(
            "selected BLS event needs exactly one DTSTART"
        )
    params, raw = values[0]
    value = raw.strip()
    if len(value.rstrip("Z")) != 15 or "T" not in value:
        raise BlsScheduleError(
            "selected BLS event DTSTART must include date and time"
        )
    try:
        local = datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    except ValueError as error:
        raise BlsScheduleError("selected BLS DTSTART is malformed") from error

    tzid = params.get("TZID")
    # BLS historically emitted VALUE=DATE plus an 08:30 value ending in Z even
    # though its published calendar explicitly defines all times as Eastern.
    # Handle that provider quirk before applying ordinary RFC-style UTC logic.
    if tzid:
        zone = _zone(tzid, local)
    elif params.get("VALUE", "").upper() == "DATE":
        zone = _eastern_zone(local)
    elif value.endswith("Z"):
        zone = UTC
    else:
        zone = _eastern_zone(local)
    return local.replace(tzinfo=zone).astimezone(UTC)


def _zone(tzid: str, local: datetime) -> timezone | ZoneInfo:
    normalized = {
        "US-EASTERN": "America/New_York",
        "EASTERN STANDARD TIME": "America/New_York",
    }.get(tzid.upper(), tzid)
    if normalized != "America/New_York":
        raise BlsScheduleError(f"unsupported BLS DTSTART timezone: {tzid}")
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return _eastern_zone(local)


def _eastern_zone(local: datetime) -> timezone:
    """Return modern US Eastern offset without requiring Windows tzdata."""

    year = local.year
    march_first = datetime(year, 3, 1)
    first_sunday_offset = (6 - march_first.weekday()) % 7
    dst_start_day = 1 + first_sunday_offset + 7
    november_first = datetime(year, 11, 1)
    dst_end_day = 1 + (6 - november_first.weekday()) % 7
    dst_start = datetime(year, 3, dst_start_day, 2)
    dst_end = datetime(year, 11, dst_end_day, 2)
    offset = -4 if dst_start <= local < dst_end else -5
    return timezone(timedelta(hours=offset))


def _extract_period(text: str) -> str:
    month = _MONTH_PATTERN.search(text)
    if month:
        return f"{month.group(1).upper()}_{month.group(2)}"
    quarter = _QUARTER_PATTERN.search(text)
    if quarter:
        return f"{quarter.group(1).upper()}_QUARTER_{quarter.group(2)}"
    return "NOT_PROVIDED_BY_BLS_ICS"
