"""Vintage-aware read-only client for the official FRED/ALFRED API v1."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from trading_app.macro_data.schemas import (
    APPROVED_FRED_SERIES,
    AvailabilityBasis,
    MacroObservation,
)

FRED_OBSERVATIONS_ENDPOINT = (
    "https://api.stlouisfed.org/fred/series/observations"
)
JsonTransport = Callable[[str, Mapping[str, str], float], Mapping[str, Any]]
_API_KEY = re.compile(r"^[a-z0-9]{32}$")


class FredApiError(RuntimeError):
    """Sanitized provider error that never contains the API key or full URL."""


class FredVintageGateway:
    """Read historical observation versions using FRED real-time periods."""

    def __init__(
        self,
        *,
        api_key: str,
        realtime_start: date,
        realtime_end: date,
        transport: JsonTransport | None = None,
        timeout_seconds: float = 30.0,
        page_size: int = 100_000,
    ) -> None:
        if not _API_KEY.fullmatch(api_key):
            raise ValueError("FRED API key must be 32 lowercase alphanumeric characters")
        if realtime_start > realtime_end:
            raise ValueError("FRED real-time start must not be after end")
        if not 1 <= page_size <= 100_000:
            raise ValueError("FRED API page size must be between 1 and 100000")
        self._api_key = api_key
        self._realtime_start = realtime_start
        self._realtime_end = realtime_end
        self._transport = transport or _get_json
        self._timeout_seconds = timeout_seconds
        self._page_size = page_size

    def fetch_series(
        self,
        series_id: str,
        *,
        start_date: date,
        end_date: date,
        retrieved_at: datetime,
    ) -> Sequence[MacroObservation]:
        if series_id not in APPROVED_FRED_SERIES:
            raise ValueError(f"FRED series is not approved: {series_id}")
        if start_date > end_date:
            raise ValueError("macro start date must not be after end date")
        if retrieved_at.tzinfo is None:
            raise ValueError("macro retrieval timestamp must be timezone-aware")
        retrieved_at = retrieved_at.astimezone(UTC)
        # FRED gives a calendar date, not an exact publication time. Requiring
        # the real-time range to end before retrieval lets us delay every value
        # until next-day UTC without inventing knowledge from the future.
        if self._realtime_end >= retrieved_at.date():
            raise ValueError("FRED real-time end must be before the retrieval date")

        raw_rows: list[Mapping[str, Any]] = []
        offset = 0
        expected_count: int | None = None
        while expected_count is None or offset < expected_count:
            parameters = {
                "api_key": self._api_key,
                "file_type": "json",
                "series_id": series_id,
                "realtime_start": self._realtime_start.isoformat(),
                "realtime_end": self._realtime_end.isoformat(),
                "observation_start": start_date.isoformat(),
                "observation_end": end_date.isoformat(),
                "output_type": "1",
                "sort_order": "asc",
                "limit": str(self._page_size),
                "offset": str(offset),
            }
            try:
                payload = self._transport(
                    FRED_OBSERVATIONS_ENDPOINT,
                    parameters,
                    self._timeout_seconds,
                )
            except FredApiError:
                raise
            except Exception as error:
                # Third-party transports used by callers are also sanitized.
                raise FredApiError(
                    f"FRED request failed for approved series {series_id}"
                ) from error
            page = payload.get("observations")
            if not isinstance(page, list):
                raise FredApiError(f"FRED returned malformed observations for {series_id}")
            try:
                expected_count = int(payload["count"])
            except (KeyError, TypeError, ValueError) as error:
                raise FredApiError(f"FRED returned an invalid count for {series_id}") from error
            if not page and offset < expected_count:
                raise FredApiError(f"FRED pagination stopped early for {series_id}")
            raw_rows.extend(page)
            offset += len(page)
            if not page:
                break

        return _parse_vintage_rows(
            raw_rows,
            series_id=series_id,
            retrieved_at=retrieved_at,
        )


def _parse_vintage_rows(
    rows: Sequence[Mapping[str, Any]],
    *,
    series_id: str,
    retrieved_at: datetime,
) -> list[MacroObservation]:
    observations: list[MacroObservation] = []
    seen: set[tuple[date, date, str]] = set()
    for row in rows:
        raw_value = str(row.get("value", "")).strip()
        if raw_value in {"", ".", "NA", "NaN"}:
            continue
        try:
            observation_date = date.fromisoformat(str(row["date"]))
            realtime_start = date.fromisoformat(str(row["realtime_start"]))
            realtime_end = date.fromisoformat(str(row["realtime_end"]))
            value = float(raw_value)
        except (KeyError, TypeError, ValueError) as error:
            raise FredApiError(f"FRED returned malformed vintage data for {series_id}") from error
        identity_key = (observation_date, realtime_start, raw_value)
        if identity_key in seen:
            raise FredApiError(f"FRED returned a duplicate vintage for {series_id}")
        seen.add(identity_key)
        available_at = datetime.combine(
            realtime_start + timedelta(days=1), time.min, tzinfo=UTC
        )
        if available_at > retrieved_at:
            raise FredApiError(
                f"FRED returned a vintage not yet conservatively available for {series_id}"
            )
        revision_digest = hashlib.sha256(
            f"{series_id}|{observation_date}|{realtime_start}|{raw_value}".encode()
        ).hexdigest()[:16]
        observations.append(
            MacroObservation(
                series_id=series_id,
                observation_date=observation_date,
                value=value,
                retrieved_at=retrieved_at,
                available_at=available_at,
                availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
                revision_identity=f"FRED_VINTAGE_{revision_digest}",
                source_url=(
                    f"{FRED_OBSERVATIONS_ENDPOINT}?series_id={series_id}"
                    "&output_type=1"
                ),
                vintage_date=realtime_start,
                vintage_end_date=realtime_end,
            )
        )
    observations.sort(
        key=lambda item: (
            item.observation_date,
            item.available_at,
            item.revision_identity,
        )
    )
    if not observations:
        raise FredApiError(f"FRED returned no usable vintage values for {series_id}")
    return observations


def _get_json(
    endpoint: str, parameters: Mapping[str, str], timeout_seconds: float
) -> Mapping[str, Any]:
    url = f"{endpoint}?{urlencode(parameters)}"
    request = Request(url, headers={"User-Agent": "trade-ai-research/0.1"})
    try:
        with urlopen(request, timeout=timeout_seconds) as response:  # noqa: S310
            payload = response.read()
    except HTTPError as error:
        raise FredApiError(f"FRED HTTP error status={error.code}") from error
    except URLError as error:
        raise FredApiError("FRED network request failed") from error
    try:
        parsed = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise FredApiError("FRED returned invalid JSON") from error
    if not isinstance(parsed, dict):
        raise FredApiError("FRED returned an invalid JSON object")
    return parsed
