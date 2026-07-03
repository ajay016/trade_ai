"""Deterministic UTC-aligned intraday bars derived from complete native M1 bars."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Iterable

from trading_app.schemas import MarketBar

SUPPORTED_TIMEFRAMES = {
    "M3": 3,
    "M5": 5,
    "M10": 10,
    "M15": 15,
    "M30": 30,
    "M45": 45,
    "H1": 60,
    "H4": 240,
}


@dataclass(frozen=True, slots=True)
class DerivedMarketBar:
    bar: MarketBar
    source_bar_count: int
    expected_source_bar_count: int


@dataclass(frozen=True, slots=True)
class ResampleResult:
    timeframe: str
    timeframe_minutes: int
    bars: tuple[DerivedMarketBar, ...]
    complete_bucket_count: int
    incomplete_bucket_count: int
    ignored_source_bar_count: int


def resample_complete_m1_bars(
    bars: Iterable[MarketBar],
    timeframe: str,
) -> ResampleResult:
    """Aggregate only complete UTC buckets; incomplete buckets are reported."""

    normalized = timeframe.upper()
    if normalized not in SUPPORTED_TIMEFRAMES:
        raise ValueError(
            "derived timeframe must be one of: "
            + ", ".join(SUPPORTED_TIMEFRAMES)
        )
    minutes = SUPPORTED_TIMEFRAMES[normalized]
    rows = tuple(bars)
    _validate_m1_rows(rows)

    groups: dict[datetime, list[MarketBar]] = {}
    for row in rows:
        bucket = _bucket_start(row.start_time, minutes)
        groups.setdefault(bucket, []).append(row)

    derived: list[DerivedMarketBar] = []
    incomplete = 0
    ignored = 0
    for bucket, source in sorted(groups.items()):
        if not _is_complete_bucket(source, bucket, minutes):
            incomplete += 1
            ignored += len(source)
            continue
        derived.append(
            DerivedMarketBar(
                bar=_aggregate(source, bucket, normalized),
                source_bar_count=len(source),
                expected_source_bar_count=minutes,
            )
        )
    return ResampleResult(
        timeframe=normalized,
        timeframe_minutes=minutes,
        bars=tuple(derived),
        complete_bucket_count=len(derived),
        incomplete_bucket_count=incomplete,
        ignored_source_bar_count=ignored,
    )


def _validate_m1_rows(rows: tuple[MarketBar, ...]) -> None:
    if any(row.timeframe.upper() != "M1" for row in rows):
        raise ValueError("bar resampling requires M1 source bars only")
    if any(row.start_time.second or row.start_time.microsecond for row in rows):
        raise ValueError("M1 source bars must start on exact minute boundaries")
    if any(
        current.start_time <= previous.start_time
        for previous, current in zip(rows, rows[1:])
    ):
        raise ValueError("M1 source bars must have unique increasing start times")
    if rows:
        symbols = {
            (row.canonical_symbol, row.broker_symbol)
            for row in rows
        }
        if len(symbols) != 1:
            raise ValueError("M1 source bars must use one canonical/broker symbol")


def _bucket_start(value: datetime, minutes: int) -> datetime:
    utc = value.astimezone(UTC)
    minute_number = int(utc.timestamp()) // 60
    bucket_number = minute_number - minute_number % minutes
    return datetime.fromtimestamp(bucket_number * 60, tz=UTC)


def _is_complete_bucket(
    rows: list[MarketBar],
    bucket: datetime,
    minutes: int,
) -> bool:
    if len(rows) != minutes:
        return False
    expected = tuple(bucket + timedelta(minutes=index) for index in range(minutes))
    return tuple(row.start_time.astimezone(UTC) for row in rows) == expected


def _aggregate(
    rows: list[MarketBar],
    bucket: datetime,
    timeframe: str,
) -> MarketBar:
    first = rows[0]
    last = rows[-1]
    return MarketBar(
        canonical_symbol=first.canonical_symbol,
        broker_symbol=first.broker_symbol,
        timeframe=timeframe,
        start_time=bucket,
        retrieved_at=max(row.retrieved_at for row in rows),
        open=first.open,
        high=max(row.high for row in rows),
        low=min(row.low for row in rows),
        close=last.close,
        tick_volume=sum(row.tick_volume for row in rows),
        spread_points=max(row.spread_points for row in rows),
        real_volume=sum((row.real_volume for row in rows), Decimal("0")),
    )
