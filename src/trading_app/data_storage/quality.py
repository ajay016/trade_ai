"""Data-quality summaries for saved read-only MT5 observations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Iterable, Mapping

from trading_app.broker_scorecard.report import MT5SpreadRecord


@dataclass(frozen=True, slots=True)
class MT5DataQualityReport:
    broker_name: str
    broker_server: str
    broker_symbol: str
    collection_run_id: str | None
    collection_mode: str | None
    collection_started_at: datetime | None
    count: int
    first_received_at: datetime
    last_received_at: datetime
    expected_interval_seconds: int
    expected_samples: int
    missing_samples_estimate: int
    max_gap_seconds: Decimal
    avg_gap_seconds: Decimal
    gap_count: int
    duplicate_received_at_count: int
    timestamp_status_counts: Mapping[str, int]
    max_tick_age_ms: int | None
    max_abs_source_time_offset_ms: int | None
    min_spread_price: Decimal
    max_spread_price: Decimal


def summarize_mt5_record_quality(
    records: Iterable[MT5SpreadRecord],
    *,
    expected_interval_seconds: int,
    gap_tolerance_multiplier: Decimal = Decimal("1.5"),
    group_by_run: bool = False,
) -> list[MT5DataQualityReport]:
    """Summarize collection quality by broker/server/symbol."""

    if expected_interval_seconds <= 0:
        raise ValueError("expected_interval_seconds must be positive")
    if gap_tolerance_multiplier <= 0:
        raise ValueError("gap_tolerance_multiplier must be positive")

    grouped: dict[tuple[str, str, str, str | None], list[MT5SpreadRecord]] = {}
    for record in records:
        key = (
            record.broker_name,
            record.broker_server,
            record.broker_symbol,
            record.collection_run_id if group_by_run else None,
        )
        grouped.setdefault(key, []).append(record)

    reports = [
        _summarize_quality_group(
            key,
            values,
            expected_interval_seconds=expected_interval_seconds,
            gap_tolerance_multiplier=gap_tolerance_multiplier,
        )
        for key, values in grouped.items()
    ]
    return sorted(reports, key=lambda report: (report.broker_name, report.broker_symbol))


def _summarize_quality_group(
    key: tuple[str, str, str, str | None],
    values: list[MT5SpreadRecord],
    *,
    expected_interval_seconds: int,
    gap_tolerance_multiplier: Decimal,
) -> MT5DataQualityReport:
    broker_name, broker_server, broker_symbol, collection_run_id = key
    sorted_values = sorted(values, key=lambda record: record.received_at)
    first = sorted_values[0].received_at
    last = sorted_values[-1].received_at
    gaps = _gap_seconds(sorted_values)
    gap_threshold = Decimal(expected_interval_seconds) * gap_tolerance_multiplier
    timestamp_status_counts = _timestamp_status_counts(sorted_values)
    tick_ages = [record.tick_age_ms for record in sorted_values if record.tick_age_ms is not None]
    source_offsets = [
        abs(record.source_time_offset_ms)
        for record in sorted_values
        if record.source_time_offset_ms is not None
    ]
    spread_prices = [record.spread_price for record in sorted_values]
    expected_samples = _expected_sample_count(first, last, expected_interval_seconds)

    return MT5DataQualityReport(
        broker_name=broker_name,
        broker_server=broker_server,
        broker_symbol=broker_symbol,
        collection_run_id=collection_run_id,
        collection_mode=sorted_values[-1].collection_mode if collection_run_id is not None else None,
        collection_started_at=(
            sorted_values[-1].collection_started_at if collection_run_id is not None else None
        ),
        count=len(sorted_values),
        first_received_at=first,
        last_received_at=last,
        expected_interval_seconds=expected_interval_seconds,
        expected_samples=expected_samples,
        missing_samples_estimate=max(0, expected_samples - len(sorted_values)),
        max_gap_seconds=max(gaps, default=Decimal("0")),
        avg_gap_seconds=_average(gaps),
        gap_count=sum(1 for gap in gaps if gap > gap_threshold),
        duplicate_received_at_count=_duplicate_received_count(sorted_values),
        timestamp_status_counts=timestamp_status_counts,
        max_tick_age_ms=max(tick_ages) if tick_ages else None,
        max_abs_source_time_offset_ms=max(source_offsets) if source_offsets else None,
        min_spread_price=min(spread_prices),
        max_spread_price=max(spread_prices),
    )


def _gap_seconds(records: list[MT5SpreadRecord]) -> list[Decimal]:
    return [
        Decimal(str((current.received_at - previous.received_at).total_seconds()))
        for previous, current in zip(records, records[1:])
    ]


def _average(values: list[Decimal]) -> Decimal:
    if not values:
        return Decimal("0")
    return sum(values, Decimal("0")) / Decimal(len(values))


def _expected_sample_count(
    first_received_at: datetime,
    last_received_at: datetime,
    expected_interval_seconds: int,
) -> int:
    duration = Decimal(str((last_received_at - first_received_at).total_seconds()))
    if duration <= 0:
        return 1
    return int(duration // Decimal(expected_interval_seconds)) + 1


def _duplicate_received_count(records: list[MT5SpreadRecord]) -> int:
    seen: set[datetime] = set()
    duplicates = 0
    for record in records:
        if record.received_at in seen:
            duplicates += 1
        seen.add(record.received_at)
    return duplicates


def _timestamp_status_counts(records: Iterable[MT5SpreadRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        counts[record.source_timestamp_status] = counts.get(record.source_timestamp_status, 0) + 1
    return dict(sorted(counts.items()))
