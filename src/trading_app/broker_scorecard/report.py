"""Small deterministic summaries for broker spread observations."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from math import ceil, floor
from pathlib import Path
from typing import Any, Iterable, Mapping

from trading_app.schemas import BrokerScorecardRow


@dataclass(frozen=True, slots=True)
class SpreadSummary:
    count: int
    median_points: Decimal
    p90_points: Decimal
    p99_points: Decimal
    maximum_points: Decimal


@dataclass(frozen=True, slots=True)
class MT5SpreadRecord:
    broker_name: str
    broker_server: str
    broker_symbol: str
    collection_run_id: str
    collection_mode: str
    collection_started_at: datetime | None
    event_time: datetime | None
    received_at: datetime
    spread_price: Decimal
    spread_points: Decimal
    source_timestamp_status: str
    tick_age_ms: int | None = None
    source_time_offset_ms: int | None = None
    digits: int | None = None
    point: Decimal | None = None
    tick_size: Decimal | None = None
    tick_value: Decimal | None = None
    contract_size: Decimal | None = None
    volume_min: Decimal | None = None
    volume_max: Decimal | None = None
    volume_step: Decimal | None = None


@dataclass(frozen=True, slots=True)
class BrokerSpreadReport:
    broker_name: str
    broker_server: str
    broker_symbol: str
    collection_run_id: str | None
    collection_mode: str | None
    collection_started_at: datetime | None
    count: int
    first_received_at: datetime
    last_received_at: datetime
    min_spread_price: Decimal
    avg_spread_price: Decimal
    median_spread_price: Decimal
    p90_spread_price: Decimal
    p95_spread_price: Decimal
    max_spread_price: Decimal
    min_spread_points: Decimal
    avg_spread_points: Decimal
    median_spread_points: Decimal
    p90_spread_points: Decimal
    p95_spread_points: Decimal
    max_spread_points: Decimal
    timestamp_status_counts: Mapping[str, int]
    digits: int | None
    point: Decimal | None
    tick_size: Decimal | None
    tick_value: Decimal | None
    contract_size: Decimal | None
    volume_min: Decimal | None
    volume_max: Decimal | None
    volume_step: Decimal | None


def summarize_spreads(rows: Iterable[BrokerScorecardRow]) -> SpreadSummary:
    values = sorted(row.spread.spread_points for row in rows)
    if not values:
        raise ValueError("at least one scorecard row is required")
    return SpreadSummary(
        count=len(values),
        median_points=_quantile(values, Decimal("0.50")),
        p90_points=_quantile(values, Decimal("0.90")),
        p99_points=_quantile(values, Decimal("0.99")),
        maximum_points=values[-1],
    )


def load_mt5_spread_records(input_path: Path) -> list[MT5SpreadRecord]:
    """Load recorder JSONL observations from a file or directory."""

    paths = _jsonl_paths(input_path)
    records: list[MT5SpreadRecord] = []
    for path in paths:
        with path.open("r", encoding="utf-8") as handle:
            for line_number, raw_line in enumerate(handle, 1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                    records.append(_record_from_payload(payload))
                except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                    raise ValueError(f"invalid MT5 JSONL row in {path}:{line_number}: {exc}") from exc
    return records


def summarize_mt5_spread_records(
    records: Iterable[MT5SpreadRecord],
    *,
    group_by_run: bool = False,
) -> list[BrokerSpreadReport]:
    """Summarize MT5 spread records by broker/server/symbol."""

    grouped: dict[tuple[str, str, str, str | None], list[MT5SpreadRecord]] = {}
    for record in records:
        key = (
            record.broker_name,
            record.broker_server,
            record.broker_symbol,
            record.collection_run_id if group_by_run else None,
        )
        grouped.setdefault(key, []).append(record)

    reports = [_summarize_group(key, values) for key, values in grouped.items()]
    return sorted(
        reports,
        key=lambda report: (
            report.avg_spread_price,
            report.p95_spread_price,
            report.broker_name,
            report.broker_symbol,
        ),
    )


def filter_records_by_received_time(
    records: Iterable[MT5SpreadRecord],
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[MT5SpreadRecord]:
    """Filter records by inclusive received-at time bounds."""

    if start is not None and start.tzinfo is None:
        raise ValueError("start time must be timezone-aware")
    if end is not None and end.tzinfo is None:
        raise ValueError("end time must be timezone-aware")
    if start is not None and end is not None and start > end:
        raise ValueError("start time must not be after end time")

    filtered: list[MT5SpreadRecord] = []
    for record in records:
        if start is not None and record.received_at < start:
            continue
        if end is not None and record.received_at > end:
            continue
        filtered.append(record)
    return filtered


def filter_records_by_run_id(
    records: Iterable[MT5SpreadRecord],
    *,
    run_id: str | None = None,
) -> list[MT5SpreadRecord]:
    """Filter records to one collection run ID when supplied."""

    if not run_id:
        return list(records)
    return [record for record in records if record.collection_run_id == run_id]


def has_real_broker_labels(record: MT5SpreadRecord) -> bool:
    """Return whether a record has non-placeholder broker labels."""

    placeholder_labels = {
        "",
        "UNLABELED",
        "Your Broker Demo Name",
        "Your Demo Server Name",
    }
    return (
        record.broker_name not in placeholder_labels
        and record.broker_server not in placeholder_labels
    )


def summarize_mt5_jsonl(input_path: Path) -> list[BrokerSpreadReport]:
    """Load recorder JSONL observations and summarize by broker/server/symbol."""

    return summarize_mt5_spread_records(load_mt5_spread_records(input_path))


def _quantile(values: list[Decimal], probability: Decimal) -> Decimal:
    if len(values) == 1:
        return values[0]
    position = probability * Decimal(len(values) - 1)
    lower = floor(position)
    upper = ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - Decimal(lower)
    return values[lower] + (values[upper] - values[lower]) * weight


def _jsonl_paths(input_path: Path) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() != ".jsonl":
            raise ValueError(f"expected a .jsonl file: {input_path}")
        return [input_path]
    if input_path.is_dir():
        paths = sorted(input_path.glob("*.jsonl"))
        if not paths:
            raise ValueError(f"no .jsonl files found in {input_path}")
        return paths
    raise ValueError(f"input path does not exist: {input_path}")


def _record_from_payload(payload: Mapping[str, Any]) -> MT5SpreadRecord:
    specification = payload.get("symbol_specification") or {}
    if not isinstance(specification, Mapping):
        raise ValueError("symbol_specification must be an object")

    return MT5SpreadRecord(
        broker_name=_label(payload.get("broker_name")),
        broker_server=_label(payload.get("broker_server")),
        broker_symbol=str(payload["broker_symbol"]),
        collection_run_id=_label(payload.get("collection_run_id")),
        collection_mode=_label(payload.get("collection_mode")),
        collection_started_at=_optional_datetime(payload.get("collection_started_at")),
        event_time=_optional_datetime(payload.get("event_time")),
        received_at=datetime.fromisoformat(str(payload["received_at"])),
        spread_price=Decimal(str(payload["spread_price"])),
        spread_points=Decimal(str(payload["spread_points"])),
        source_timestamp_status=str(payload.get("source_timestamp_status", "MISSING")),
        tick_age_ms=_optional_int(payload.get("tick_age_ms")),
        source_time_offset_ms=_optional_int(payload.get("source_time_offset_ms")),
        digits=_optional_int(specification.get("digits")),
        point=_optional_decimal(specification.get("point")),
        tick_size=_optional_decimal(specification.get("tick_size")),
        tick_value=_optional_decimal(specification.get("tick_value")),
        contract_size=_optional_decimal(specification.get("contract_size")),
        volume_min=_optional_decimal(specification.get("volume_min")),
        volume_max=_optional_decimal(specification.get("volume_max")),
        volume_step=_optional_decimal(specification.get("volume_step")),
    )


def _summarize_group(
    key: tuple[str, str, str, str | None],
    values: list[MT5SpreadRecord],
) -> BrokerSpreadReport:
    broker_name, broker_server, broker_symbol, collection_run_id = key
    sorted_values = sorted(values, key=lambda record: record.received_at)
    spread_prices = sorted(record.spread_price for record in sorted_values)
    spread_points = sorted(record.spread_points for record in sorted_values)
    latest = sorted_values[-1]

    return BrokerSpreadReport(
        broker_name=broker_name,
        broker_server=broker_server,
        broker_symbol=broker_symbol,
        collection_run_id=collection_run_id,
        collection_mode=latest.collection_mode if collection_run_id is not None else None,
        collection_started_at=latest.collection_started_at if collection_run_id is not None else None,
        count=len(sorted_values),
        first_received_at=sorted_values[0].received_at,
        last_received_at=latest.received_at,
        min_spread_price=spread_prices[0],
        avg_spread_price=sum(spread_prices, Decimal("0")) / Decimal(len(spread_prices)),
        median_spread_price=_quantile(spread_prices, Decimal("0.50")),
        p90_spread_price=_quantile(spread_prices, Decimal("0.90")),
        p95_spread_price=_quantile(spread_prices, Decimal("0.95")),
        max_spread_price=spread_prices[-1],
        min_spread_points=spread_points[0],
        avg_spread_points=sum(spread_points, Decimal("0")) / Decimal(len(spread_points)),
        median_spread_points=_quantile(spread_points, Decimal("0.50")),
        p90_spread_points=_quantile(spread_points, Decimal("0.90")),
        p95_spread_points=_quantile(spread_points, Decimal("0.95")),
        max_spread_points=spread_points[-1],
        timestamp_status_counts=_timestamp_status_counts(sorted_values),
        digits=latest.digits,
        point=latest.point,
        tick_size=latest.tick_size,
        tick_value=latest.tick_value,
        contract_size=latest.contract_size,
        volume_min=latest.volume_min,
        volume_max=latest.volume_max,
        volume_step=latest.volume_step,
    )


def _timestamp_status_counts(records: Iterable[MT5SpreadRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        counts[record.source_timestamp_status] = counts.get(record.source_timestamp_status, 0) + 1
    return dict(sorted(counts.items()))


def _optional_decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    return int(value)


def _optional_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(str(value))


def _label(value: object) -> str:
    if value is None:
        return "UNLABELED"
    label = str(value).strip()
    return label or "UNLABELED"
