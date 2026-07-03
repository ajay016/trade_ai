"""Compare broker-native bars with canonical native M1 history."""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Iterable

from trading_app.schemas import MarketBar

NATIVE_TIMEFRAME_MINUTES = {
    "M3": 3,
    "M5": 5,
    "M10": 10,
    "M15": 15,
    "M30": 30,
    "H1": 60,
    "H4": 240,
    "D1": 1440,
}


@dataclass(frozen=True, slots=True)
class NativeBarMatch:
    """One native bar checked against M1 rows in its declared interval."""

    start_time: datetime
    end_time: datetime
    source_m1_count: int
    open_matches: bool
    high_matches: bool
    low_matches: bool
    close_matches: bool

    @property
    def ohlc_matches(self) -> bool:
        return (
            self.open_matches
            and self.high_matches
            and self.low_matches
            and self.close_matches
        )


@dataclass(frozen=True, slots=True)
class NativeTimeframeComparison:
    timeframe: str
    native_bar_count: int
    compared_bar_count: int
    matching_ohlc_count: int
    missing_m1_interval_count: int
    native_start_times_utc: tuple[str, ...]
    minimum_source_m1_count: int | None
    maximum_source_m1_count: int | None
    matches: tuple[NativeBarMatch, ...]

    @property
    def state(self) -> str:
        if self.compared_bar_count == 0:
            return "BLOCKED"
        if self.matching_ohlc_count != self.compared_bar_count:
            return "REVIEW"
        return "OK"


def compare_native_bars_to_m1(
    *,
    m1_bars: Iterable[MarketBar],
    native_bars: Iterable[MarketBar],
    timeframe: str,
    requested_start: datetime,
    requested_end: datetime,
) -> NativeTimeframeComparison:
    """Check native OHLC and expose its real UTC/session boundaries.

    The comparison deliberately does not require 1,440 M1 rows for D1. Metals
    have scheduled daily closures, so the observed M1 count is evidence used to
    define the later session calendar rather than an assumed completeness rule.
    """

    normalized = timeframe.upper()
    if normalized not in NATIVE_TIMEFRAME_MINUTES:
        raise ValueError("unsupported native comparison timeframe")
    start = _utc(requested_start)
    end = _utc(requested_end)
    if start >= end:
        raise ValueError("requested_start must be before requested_end")

    source = tuple(m1_bars)
    native = tuple(native_bars)
    _validate_rows(source, "M1")
    _validate_rows(native, normalized)
    _validate_compatible(source, native)
    source_times = [row.start_time.astimezone(UTC) for row in source]
    duration = timedelta(minutes=NATIVE_TIMEFRAME_MINUTES[normalized])
    matches: list[NativeBarMatch] = []
    missing = 0

    for row in native:
        bar_start = row.start_time.astimezone(UTC)
        bar_end = bar_start + duration
        if bar_start < start or bar_end > end:
            continue
        left = bisect_left(source_times, bar_start)
        right = bisect_left(source_times, bar_end)
        interval = source[left:right]
        if not interval:
            missing += 1
            continue
        matches.append(_compare_one(row, interval, bar_start, bar_end))

    source_counts = [row.source_m1_count for row in matches]
    boundaries = tuple(
        sorted(
            {
                row.start_time.astimezone(UTC).strftime("%H:%M")
                for row in native
                if start <= row.start_time.astimezone(UTC) < end
            }
        )
    )
    return NativeTimeframeComparison(
        timeframe=normalized,
        native_bar_count=sum(
            1 for row in native if start <= row.start_time.astimezone(UTC) < end
        ),
        compared_bar_count=len(matches),
        matching_ohlc_count=sum(row.ohlc_matches for row in matches),
        missing_m1_interval_count=missing,
        native_start_times_utc=boundaries,
        minimum_source_m1_count=min(source_counts) if source_counts else None,
        maximum_source_m1_count=max(source_counts) if source_counts else None,
        matches=tuple(matches),
    )


def _compare_one(
    native: MarketBar,
    source: tuple[MarketBar, ...],
    start: datetime,
    end: datetime,
) -> NativeBarMatch:
    return NativeBarMatch(
        start_time=start,
        end_time=end,
        source_m1_count=len(source),
        open_matches=native.open == source[0].open,
        high_matches=native.high == max(row.high for row in source),
        low_matches=native.low == min(row.low for row in source),
        close_matches=native.close == source[-1].close,
    )


def _validate_rows(rows: tuple[MarketBar, ...], timeframe: str) -> None:
    if any(row.timeframe.upper() != timeframe for row in rows):
        raise ValueError(f"expected {timeframe} bars only")
    if any(
        current.start_time <= previous.start_time
        for previous, current in zip(rows, rows[1:])
    ):
        raise ValueError(f"{timeframe} bars must have unique increasing timestamps")


def _validate_compatible(
    source: tuple[MarketBar, ...],
    native: tuple[MarketBar, ...],
) -> None:
    identities = {
        (row.canonical_symbol, row.broker_symbol)
        for row in source + native
    }
    if len(identities) > 1:
        raise ValueError("native and M1 bars must use the same symbol")


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("comparison timestamps must be timezone-aware")
    return value.astimezone(UTC)
