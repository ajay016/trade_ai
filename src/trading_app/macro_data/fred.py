"""Read-only downloader for official FRED graph CSV exports."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from trading_app.macro_data.schemas import (
    APPROVED_FRED_SERIES,
    AvailabilityBasis,
    MacroObservation,
)

FRED_CSV_ENDPOINT = "https://fred.stlouisfed.org/graph/fredgraph.csv"
CsvTransport = Callable[[str, float], bytes]


class FredCsvGateway:
    """Fetch latest-vintage CSV from FRED without credentials or paid APIs."""

    def __init__(
        self,
        *,
        transport: CsvTransport | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._transport = transport or _download
        self._timeout_seconds = timeout_seconds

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
        url = _series_url(series_id, start_date=start_date, end_date=end_date)
        payload = self._transport(url, self._timeout_seconds)
        return _parse_csv(
            payload,
            series_id=series_id,
            retrieved_at=retrieved_at,
            source_url=url,
        )


def _series_url(series_id: str, *, start_date: date, end_date: date) -> str:
    query = urlencode(
        {
            "id": series_id,
            "cosd": start_date.isoformat(),
            "coed": end_date.isoformat(),
        }
    )
    return f"{FRED_CSV_ENDPOINT}?{query}"


def _download(url: str, timeout_seconds: float) -> bytes:
    request = Request(url, headers={"User-Agent": "trade-ai-research/0.1"})
    with urlopen(request, timeout=timeout_seconds) as response:  # noqa: S310
        return response.read()


def _parse_csv(
    payload: bytes,
    *,
    series_id: str,
    retrieved_at: datetime,
    source_url: str,
) -> list[MacroObservation]:
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("FRED response is not UTF-8 CSV") from error
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("FRED CSV has no header")
    date_column = next(
        (name for name in ("observation_date", "DATE", "date") if name in reader.fieldnames),
        None,
    )
    if date_column is None or series_id not in reader.fieldnames:
        raise ValueError(f"FRED CSV columns do not contain date and {series_id}")
    observations: list[MacroObservation] = []
    previous_date: date | None = None
    for row in reader:
        raw_value = (row.get(series_id) or "").strip()
        if raw_value in {"", ".", "NA", "NaN"}:
            continue
        observation_date = date.fromisoformat((row.get(date_column) or "").strip())
        if previous_date is not None and observation_date <= previous_date:
            raise ValueError("FRED observations are not strictly chronological")
        previous_date = observation_date
        # A graph CSV contains the latest values at download time, not historical
        # publication timestamps. Marking availability at retrieval is conservative:
        # it prevents revised history from leaking into earlier model checkpoints.
        observations.append(
            MacroObservation(
                series_id=series_id,
                observation_date=observation_date,
                value=float(raw_value),
                retrieved_at=retrieved_at,
                available_at=retrieved_at,
                availability_basis=AvailabilityBasis.RETRIEVAL_TIME_CONSERVATIVE,
                revision_identity=f"LATEST_AT_{retrieved_at.isoformat()}",
                source_url=source_url,
                vintage_date=None,
            )
        )
    if not observations:
        raise ValueError(f"FRED returned no usable values for {series_id}")
    return observations
