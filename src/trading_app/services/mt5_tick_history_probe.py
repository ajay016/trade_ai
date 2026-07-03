"""Probe read-only MT5 bid/ask tick-history depth without bulk downloading."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Callable, Iterable

from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings, load_settings
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError, MT5HistoryUnavailableError
from trading_app.schemas import HistoricalMarketTick, SymbolSpecification
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

Clock = Callable[[], datetime]
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class TickSampleStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class TickWindowResult:
    start: str
    end: str
    status: TickSampleStatus
    tick_count: int = 0
    first_tick: str | None = None
    last_tick: str | None = None
    out_of_order_count: int = 0
    same_timestamp_count: int = 0
    maximum_gap_seconds: float | None = None
    spread_points_p50: float | None = None
    spread_points_p90: float | None = None
    spread_points_p99: float | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class TickChunkProbe:
    chunk_id: str
    requested_start: str
    requested_end: str
    status: TickSampleStatus
    windows: tuple[TickWindowResult, ...]


def probe_tick_history(
    settings: Settings,
    *,
    start_date: date,
    end_date: date,
    probe_id: str,
    chunk_days: int = 31,
    samples_per_chunk: int = 3,
    sample_minutes: int = 15,
    sample_hour_utc: int = 12,
    gateway: MT5MarketDataGateway | None = None,
    clock: Clock | None = None,
) -> Path:
    """Sample several weekday windows per chunk and write one immutable report."""

    _validate_request(
        settings,
        start_date=start_date,
        end_date=end_date,
        probe_id=probe_id,
        chunk_days=chunk_days,
        samples_per_chunk=samples_per_chunk,
        sample_minutes=sample_minutes,
        sample_hour_utc=sample_hour_utc,
        clock=clock,
    )
    output = settings.data_dir / "research" / "xauusd" / "tick_history_probes"
    report_path = output / f"{probe_id}.json"
    if report_path.exists():
        raise FileExistsError(f"tick-history probe already exists: {report_path}")
    active = gateway or build_real_xauusd_gateway(settings)
    owned = gateway is None
    chunks: list[TickChunkProbe] = []
    try:
        _initialize(active)
        specification = active.get_symbol_specification(settings.broker_symbol)
        for chunk_start, chunk_end in _date_chunks(start_date, end_date, chunk_days):
            windows = tuple(
                _probe_window(
                    active,
                    specification,
                    broker_symbol=settings.broker_symbol,
                    start=sample,
                    end=sample + timedelta(minutes=sample_minutes),
                )
                for sample in _sample_starts(
                    chunk_start,
                    chunk_end,
                    count=samples_per_chunk,
                    hour_utc=sample_hour_utc,
                )
            )
            chunks.append(
                TickChunkProbe(
                    chunk_id=f"{chunk_start:%Y%m%d}-{chunk_end:%Y%m%d}",
                    requested_start=chunk_start.isoformat(),
                    requested_end=chunk_end.isoformat(),
                    status=_chunk_status(windows),
                    windows=windows,
                )
            )
    finally:
        if owned:
            _close(active)

    payload = _report_payload(
        settings,
        probe_id=probe_id,
        start_date=start_date,
        end_date=end_date,
        chunk_days=chunk_days,
        samples_per_chunk=samples_per_chunk,
        sample_minutes=sample_minutes,
        sample_hour_utc=sample_hour_utc,
        chunks=chunks,
    )
    output.mkdir(parents=True, exist_ok=True)
    # One final write is enough: this probe stores metrics, never market rows.
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return report_path


def _probe_window(
    gateway: MT5MarketDataGateway,
    specification: SymbolSpecification,
    *,
    broker_symbol: str,
    start: datetime,
    end: datetime,
) -> TickWindowResult:
    try:
        ticks = gateway.get_ticks_range(broker_symbol, start, end)
        if not ticks:
            raise MT5HistoryUnavailableError("MT5 returned no ticks")
        return _summarize_window(ticks, specification, start=start, end=end)
    except (LookupError, MT5HistoryUnavailableError) as exc:
        return TickWindowResult(
            start=start.isoformat(),
            end=end.isoformat(),
            status=TickSampleStatus.UNAVAILABLE,
            error=str(exc),
        )
    except (MT5GatewayError, OSError, TypeError, ValueError) as exc:
        return TickWindowResult(
            start=start.isoformat(),
            end=end.isoformat(),
            status=TickSampleStatus.FAILED,
            error=str(exc),
        )


def _summarize_window(
    ticks: list[HistoricalMarketTick],
    specification: SymbolSpecification,
    *,
    start: datetime,
    end: datetime,
) -> TickWindowResult:
    previous: datetime | None = None
    out_of_order = 0
    same_timestamp = 0
    gaps: list[float] = []
    spreads: list[float] = []
    for tick in ticks:
        if tick.broker_symbol != specification.broker_symbol:
            raise ValueError("tick and symbol specification differ")
        if not start <= tick.event_time < end:
            raise ValueError("MT5 tick fell outside the requested UTC window")
        if previous is not None:
            delta = (tick.event_time - previous).total_seconds()
            if delta < 0:
                out_of_order += 1
            elif delta == 0:
                same_timestamp += 1
            else:
                gaps.append(delta)
        previous = tick.event_time
        spreads.append(float(tick.spread / specification.point))
    return TickWindowResult(
        start=start.isoformat(),
        end=end.isoformat(),
        status=TickSampleStatus.AVAILABLE,
        tick_count=len(ticks),
        first_tick=ticks[0].event_time.isoformat(),
        last_tick=ticks[-1].event_time.isoformat(),
        out_of_order_count=out_of_order,
        same_timestamp_count=same_timestamp,
        maximum_gap_seconds=round(max(gaps), 6) if gaps else None,
        spread_points_p50=_percentile(spreads, 0.50),
        spread_points_p90=_percentile(spreads, 0.90),
        spread_points_p99=_percentile(spreads, 0.99),
    )


def _report_payload(
    settings: Settings,
    *,
    probe_id: str,
    start_date: date,
    end_date: date,
    chunk_days: int,
    samples_per_chunk: int,
    sample_minutes: int,
    sample_hour_utc: int,
    chunks: list[TickChunkProbe],
) -> dict[str, object]:
    windows = [window for chunk in chunks for window in chunk.windows]
    available = [window for window in windows if window.status == TickSampleStatus.AVAILABLE]
    total_ticks = sum(window.tick_count for window in available)
    sampled_minutes = len(available) * sample_minutes
    density = total_ticks / sampled_minutes if sampled_minutes else 0.0
    first = min((window.first_tick for window in available if window.first_tick), default=None)
    last = max((window.last_tick for window in available if window.last_tick), default=None)
    available_chunks = sum(chunk.status == TickSampleStatus.AVAILABLE for chunk in chunks)
    unavailable_chunks = sum(chunk.status == TickSampleStatus.UNAVAILABLE for chunk in chunks)
    failed_chunks = sum(chunk.status == TickSampleStatus.FAILED for chunk in chunks)
    core = {
        "schema_version": 1,
        "source": "mt5_read_only_tick_history_probe",
        "probe_id": probe_id,
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "account_type": settings.account_type,
        "broker_pricing_type": settings.broker_pricing_type.value,
        "canonical_symbol": settings.canonical_symbol,
        "broker_symbol": settings.broker_symbol,
        "requested_from_date": start_date.isoformat(),
        "requested_to_date": end_date.isoformat(),
        "chunk_days": chunk_days,
        "samples_per_chunk": samples_per_chunk,
        "sample_minutes": sample_minutes,
        "sample_hour_utc": sample_hour_utc,
        "history_time_offset_mode": settings.mt5_history_offset_mode.value,
        "history_time_offset_hours": settings.mt5_history_time_offset_hours,
        "query_policy": "UP_TO_THREE_WEEKDAY_WINDOWS_PER_CHUNK_NO_BULK_TICK_STORAGE",
        "summary": {
            "chunks": len(chunks),
            "available_chunks": available_chunks,
            "unavailable_chunks": unavailable_chunks,
            "failed_chunks": failed_chunks,
            "available_windows": len(available),
            "total_sampled_ticks": total_ticks,
            "ticks_per_available_sample_minute": round(density, 6),
            "estimated_uncompressed_jsonl_mb_per_23h_trading_day": round(
                density * 23 * 60 * 200 / (1024 * 1024), 2
            ),
            "first_sampled_tick": first,
            "last_sampled_tick": last,
            "bulk_collection_performed": False,
            "orders_enabled": False,
        },
        "chunks_detail": [
            {
                **{key: value for key, value in asdict(chunk).items() if key != "windows"},
                "status": chunk.status.value,
                "windows": [
                    {**asdict(window), "status": window.status.value}
                    for window in chunk.windows
                ],
            }
            for chunk in chunks
        ],
    }
    core["content_sha256"] = _content_hash(core)
    return core


def _sample_starts(
    start_date: date,
    end_date_exclusive: date,
    *,
    count: int,
    hour_utc: int,
) -> tuple[datetime, ...]:
    weekdays = [
        value
        for value in _dates(start_date, end_date_exclusive)
        if value.weekday() < 5
    ]
    if not weekdays:
        return ()
    if len(weekdays) <= count:
        selected = weekdays
    else:
        indices = {
            round(index * (len(weekdays) - 1) / (count - 1))
            for index in range(count)
        }
        selected = [weekdays[index] for index in sorted(indices)]
    return tuple(
        datetime.combine(value, time(hour=hour_utc), tzinfo=UTC)
        for value in selected
    )


def _date_chunks(
    start_date: date, end_date: date, chunk_days: int
) -> Iterable[tuple[date, date]]:
    current = start_date
    exclusive_end = end_date + timedelta(days=1)
    while current < exclusive_end:
        chunk_end = min(current + timedelta(days=chunk_days), exclusive_end)
        yield current, chunk_end
        current = chunk_end


def _dates(start: date, end_exclusive: date) -> Iterable[date]:
    current = start
    while current < end_exclusive:
        yield current
        current += timedelta(days=1)


def _chunk_status(windows: tuple[TickWindowResult, ...]) -> TickSampleStatus:
    if any(window.status == TickSampleStatus.AVAILABLE for window in windows):
        return TickSampleStatus.AVAILABLE
    if any(window.status == TickSampleStatus.FAILED for window in windows):
        return TickSampleStatus.FAILED
    return TickSampleStatus.UNAVAILABLE


def _percentile(values: list[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(probability * len(ordered)) - 1)
    return round(ordered[index], 6)


def _content_hash(payload: dict[str, object]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _validate_request(
    settings: Settings,
    *,
    start_date: date,
    end_date: date,
    probe_id: str,
    chunk_days: int,
    samples_per_chunk: int,
    sample_minutes: int,
    sample_hour_utc: int,
    clock: Clock | None,
) -> None:
    if settings.account_type != "demo":
        raise ValueError("tick-history probe requires a demo account")
    if (
        settings.broker_name != "ICMarkets"
        or settings.broker_symbol != "XAUUSD"
        or settings.broker_pricing_type != BrokerPricingType.STANDARD
        or settings.mt5_history_offset_mode != HistoryOffsetMode.ICMARKETS_US_DST
    ):
        raise ValueError(
            "tick-history probe currently requires ICMarkets Standard XAUUSD "
            "with ICMARKETS_US_DST history mode"
        )
    if not settings.broker_server:
        raise ValueError("broker server is required")
    if not _SAFE_ID.fullmatch(probe_id):
        raise ValueError("tick-history probe ID contains unsupported characters")
    if start_date > end_date:
        raise ValueError("from-date must not be after to-date")
    now = (clock or (lambda: datetime.now(UTC)))()
    if now.tzinfo is None or end_date >= now.astimezone(UTC).date():
        raise ValueError("to-date must be a completed UTC date before today")
    if not 1 <= chunk_days <= 93:
        raise ValueError("chunk-days must be between 1 and 93")
    if not 1 <= samples_per_chunk <= 5:
        raise ValueError("samples-per-chunk must be between 1 and 5")
    if not 1 <= sample_minutes <= 60:
        raise ValueError("sample-minutes must be between 1 and 60")
    if not 0 <= sample_hour_utc <= 23:
        raise ValueError("sample-hour-utc must be between 0 and 23")


def _initialize(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "initialize"):
        gateway.initialize()  # type: ignore[attr-defined]


def _close(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "close"):
        gateway.close()  # type: ignore[attr-defined]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--from-date", required=True)
    parser.add_argument("--to-date", required=True)
    parser.add_argument("--probe-id", required=True)
    parser.add_argument("--chunk-days", type=int, default=31)
    parser.add_argument("--samples-per-chunk", type=int, default=3)
    parser.add_argument("--sample-minutes", type=int, default=15)
    parser.add_argument("--sample-hour-utc", type=int, default=12)
    args = parser.parse_args(argv)
    try:
        report_path = probe_tick_history(
            load_settings(args.env_file),
            start_date=date.fromisoformat(args.from_date),
            end_date=date.fromisoformat(args.to_date),
            probe_id=args.probe_id,
            chunk_days=args.chunk_days,
            samples_per_chunk=args.samples_per_chunk,
            sample_minutes=args.sample_minutes,
            sample_hour_utc=args.sample_hour_utc,
        )
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (FileExistsError, MT5GatewayError, OSError, TypeError, ValueError) as exc:
        print(f"MT5 tick-history probe failed safely: {exc}", file=sys.stderr)
        return 2
    summary = report["summary"]
    print(
        "tick-history probe "
        f"chunks={summary['chunks']} available={summary['available_chunks']} "
        f"unavailable={summary['unavailable_chunks']} failed={summary['failed_chunks']} "
        f"windows={summary['available_windows']} ticks={summary['total_sampled_ticks']} "
        f"ticks_per_minute={summary['ticks_per_available_sample_minute']} "
        f"first={summary['first_sampled_tick'] or '-'} "
        f"last={summary['last_sampled_tick'] or '-'} "
        f"estimated_mb_per_23h={summary['estimated_uncompressed_jsonl_mb_per_23h_trading_day']}"
    )
    print("bulk_collection=False orders=False")
    print(f"wrote tick-history probe {report_path}")
    return 0 if summary["failed_chunks"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
