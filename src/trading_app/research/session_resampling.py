"""ICMarkets session-aligned H4/D1 aggregation from canonical M1 bars."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import groupby
from typing import Callable, Iterable

from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
from trading_app.schemas import MarketBar

SESSION_TIMEFRAME_MINUTES = {"H4": 240, "D1": 1440}
OffsetResolver = Callable[[datetime], timedelta]


@dataclass(frozen=True, slots=True)
class SessionDerivedBar:
    bar: MarketBar
    source_m1_count: int
    expected_trading_minute_count: int
    missing_trading_minute_count: int
    maximum_observed_gap_minutes: int


@dataclass(frozen=True, slots=True)
class SessionResampleResult:
    timeframe: str
    bars: tuple[SessionDerivedBar, ...]
    complete_bar_count: int
    rejected_bar_count: int
    rejected_missing_minutes: int
    rejected_edge_coverage: int


def resample_icmarkets_session_bars(
    bars: Iterable[MarketBar],
    timeframe: str,
    *,
    maximum_missing_trading_minutes: int = 5,
    offset_resolver: OffsetResolver = icmarkets_us_dst_history_offset,
) -> SessionResampleResult:
    """Build broker-session H4/D1 bars and reject abnormal source coverage.

    ICMarkets XAUUSD uses broker-midnight boundaries and normally has no M1
    bars during broker-local 00:00-01:00. A few active-session minutes may also
    have no bar because no tick arrived. The tolerance is explicit and saved in
    the derivation request; it is not used to invent prices.
    """

    normalized = timeframe.upper()
    if normalized not in SESSION_TIMEFRAME_MINUTES:
        raise ValueError("session timeframe must be H4 or D1")
    if not 0 <= maximum_missing_trading_minutes <= 30:
        raise ValueError("maximum missing trading minutes must be between 0 and 30")

    validated = _validated_rows(bars)
    grouped = groupby(
        validated,
        key=lambda row: _local_bucket(row.start_time, normalized, offset_resolver),
    )
    completed: list[SessionDerivedBar] = []
    rejected_missing = 0
    rejected_edges = 0
    rejected = 0
    for local_bucket, values in grouped:
        source = tuple(values)
        expected_start, expected_end = _expected_active_interval(local_bucket, normalized)
        local_times = tuple(_broker_local(row.start_time, offset_resolver) for row in source)
        expected_count = int((expected_end - expected_start).total_seconds() // 60)
        missing = expected_count - len(source)
        edges_ok = (
            local_times[0] >= expected_start
            and local_times[-1] < expected_end
            and local_times[0] <= expected_start + timedelta(
                minutes=maximum_missing_trading_minutes
            )
            and local_times[-1] >= expected_end - timedelta(
                minutes=maximum_missing_trading_minutes + 1
            )
        )
        count_ok = 0 <= missing <= maximum_missing_trading_minutes
        if not edges_ok or not count_ok:
            rejected += 1
            rejected_edges += not edges_ok
            rejected_missing += not count_ok
            continue
        bucket_utc = _bucket_utc(local_bucket, source[0].start_time, offset_resolver)
        completed.append(
            SessionDerivedBar(
                bar=_aggregate(source, bucket_utc, normalized),
                source_m1_count=len(source),
                expected_trading_minute_count=expected_count,
                missing_trading_minute_count=missing,
                maximum_observed_gap_minutes=_maximum_gap_minutes(local_times),
            )
        )
    return SessionResampleResult(
        timeframe=normalized,
        bars=tuple(completed),
        complete_bar_count=len(completed),
        rejected_bar_count=rejected,
        rejected_missing_minutes=rejected_missing,
        rejected_edge_coverage=rejected_edges,
    )


def _validated_rows(bars: Iterable[MarketBar]) -> Iterable[MarketBar]:
    previous: MarketBar | None = None
    identity = None
    for row in bars:
        if row.timeframe.upper() != "M1":
            raise ValueError("session resampling requires M1 source bars")
        current_identity = (row.canonical_symbol, row.broker_symbol)
        if identity is None:
            identity = current_identity
        elif current_identity != identity:
            raise ValueError("session resampling requires one symbol")
        if previous is not None and row.start_time <= previous.start_time:
            raise ValueError("M1 source bars must have unique increasing timestamps")
        previous = row
        yield row


def _broker_local(value: datetime, resolver: OffsetResolver) -> datetime:
    utc = value.astimezone(UTC)
    return (utc + resolver(utc)).replace(tzinfo=None)


def _local_bucket(
    value: datetime,
    timeframe: str,
    resolver: OffsetResolver,
) -> datetime:
    local = _broker_local(value, resolver)
    if timeframe == "D1":
        return local.replace(hour=0, minute=0, second=0, microsecond=0)
    return local.replace(hour=local.hour - local.hour % 4, minute=0, second=0, microsecond=0)


def _expected_active_interval(bucket: datetime, timeframe: str) -> tuple[datetime, datetime]:
    end = bucket + timedelta(minutes=SESSION_TIMEFRAME_MINUTES[timeframe])
    start = bucket + timedelta(hours=1) if bucket.hour == 0 else bucket
    return start, end


def _bucket_utc(
    local_bucket: datetime,
    source_time: datetime,
    resolver: OffsetResolver,
) -> datetime:
    offset = resolver(source_time.astimezone(UTC))
    return local_bucket.replace(tzinfo=UTC) - offset


def _maximum_gap_minutes(local_times: tuple[datetime, ...]) -> int:
    return max(
        (
            int((current - previous).total_seconds() // 60)
            for previous, current in zip(local_times, local_times[1:])
        ),
        default=0,
    )


def _aggregate(
    rows: tuple[MarketBar, ...],
    start: datetime,
    timeframe: str,
) -> MarketBar:
    return MarketBar(
        canonical_symbol=rows[0].canonical_symbol,
        broker_symbol=rows[0].broker_symbol,
        timeframe=timeframe,
        start_time=start,
        retrieved_at=max(row.retrieved_at for row in rows),
        open=rows[0].open,
        high=max(row.high for row in rows),
        low=min(row.low for row in rows),
        close=rows[-1].close,
        tick_volume=sum(row.tick_volume for row in rows),
        spread_points=max(row.spread_points for row in rows),
        real_volume=sum((row.real_volume for row in rows), Decimal("0")),
    )
