"""Immutable local storage and quality summaries for MT5 history downloads."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from math import ceil, floor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.schemas import HistoricalMarketTick, MarketBar, SymbolSpecification

_SAFE_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True, slots=True)
class HistoricalQualitySummary:
    tick_count: int
    bar_count: int
    expected_bar_count: int
    missing_bar_estimate: int
    first_tick_time: datetime
    last_tick_time: datetime
    first_bar_time: datetime
    last_bar_time: datetime
    max_tick_gap_seconds: Decimal
    max_bar_gap_seconds: Decimal
    bar_gap_count: int
    duplicate_tick_count: int
    min_spread_price: Decimal
    avg_spread_price: Decimal
    p50_spread_price: Decimal
    p90_spread_price: Decimal
    p99_spread_price: Decimal
    max_spread_price: Decimal


@dataclass(frozen=True, slots=True)
class HistoricalRunManifest:
    path: Path
    run_id: str
    broker_name: str
    broker_server: str
    broker_symbol: str
    requested_start: datetime
    requested_end: datetime
    timeframe: str
    history_time_offset_hours: int | None
    quality: HistoricalQualitySummary


def summarize_historical_data(
    ticks: Iterable[HistoricalMarketTick],
    bars: Iterable[MarketBar],
    *,
    requested_start: datetime,
    requested_end: datetime,
    timeframe_seconds: int = 60,
) -> HistoricalQualitySummary:
    """Measure spread and coverage for one half-open historical UTC window."""

    tick_rows = sorted(ticks, key=lambda row: row.event_time)
    bar_rows = sorted(bars, key=lambda row: row.start_time)
    if not tick_rows:
        raise ValueError("historical summary requires at least one tick")
    if not bar_rows:
        raise ValueError("historical summary requires at least one bar")
    if requested_start.tzinfo is None or requested_end.tzinfo is None:
        raise ValueError("historical summary range must include a timezone")
    if requested_start >= requested_end:
        raise ValueError("historical summary start must be before end")
    if timeframe_seconds <= 0:
        raise ValueError("timeframe_seconds must be positive")

    spreads = sorted(row.spread for row in tick_rows)
    tick_gaps = _time_gaps([row.event_time for row in tick_rows])
    bar_gaps = _time_gaps([row.start_time for row in bar_rows])
    expected_bars = ceil((requested_end - requested_start).total_seconds() / timeframe_seconds)
    exact_tick_keys = {
        (row.event_time, row.bid, row.ask, row.last, row.flags) for row in tick_rows
    }

    return HistoricalQualitySummary(
        tick_count=len(tick_rows),
        bar_count=len(bar_rows),
        expected_bar_count=expected_bars,
        missing_bar_estimate=max(0, expected_bars - len(bar_rows)),
        first_tick_time=tick_rows[0].event_time,
        last_tick_time=tick_rows[-1].event_time,
        first_bar_time=bar_rows[0].start_time,
        last_bar_time=bar_rows[-1].start_time,
        max_tick_gap_seconds=max(tick_gaps, default=Decimal("0")),
        max_bar_gap_seconds=max(bar_gaps, default=Decimal("0")),
        bar_gap_count=sum(gap > Decimal(timeframe_seconds) for gap in bar_gaps),
        duplicate_tick_count=len(tick_rows) - len(exact_tick_keys),
        min_spread_price=spreads[0],
        avg_spread_price=sum(spreads, Decimal("0")) / Decimal(len(spreads)),
        p50_spread_price=_quantile(spreads, Decimal("0.50")),
        p90_spread_price=_quantile(spreads, Decimal("0.90")),
        p99_spread_price=_quantile(spreads, Decimal("0.99")),
        max_spread_price=spreads[-1],
    )


def write_historical_run(
    *,
    data_dir: Path,
    run_id: str,
    broker_name: str,
    broker_server: str,
    account_type: str,
    broker_symbol: str,
    requested_start: datetime,
    requested_end: datetime,
    retrieved_at: datetime,
    specification: SymbolSpecification,
    ticks: list[HistoricalMarketTick],
    bars: list[MarketBar],
    quality: HistoricalQualitySummary,
    history_time_offset_hours: int,
) -> Path:
    """Write one immutable history run and return its manifest path."""

    if not _SAFE_RUN_ID.fullmatch(run_id):
        raise ValueError("run_id must use only letters, numbers, dot, underscore, and hyphen")
    if account_type.lower() != "demo":
        raise ValueError("historical MT5 storage is demo-only")

    broker_directory = _slug(f"{broker_name}-{broker_server}-{broker_symbol}")
    parent = data_dir / "raw" / "mt5" / "xauusd" / "history" / broker_directory
    target = parent / run_id
    if target.exists():
        raise FileExistsError(
            f"historical run already exists and will not be overwritten: {target}"
        )
    parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(prefix=".partial-", dir=parent) as temporary_directory:
        temporary = Path(temporary_directory)
        _write_jsonl(
            temporary / "ticks.jsonl",
            (_tick_record(row, run_id, broker_name, broker_server, account_type) for row in ticks),
        )
        _write_jsonl(
            temporary / "bars_m1.jsonl",
            (_bar_record(row, run_id, broker_name, broker_server, account_type) for row in bars),
        )
        manifest = {
            "schema_version": 1,
            "source": "mt5_history",
            "run_id": run_id,
            "broker_name": broker_name,
            "broker_server": broker_server,
            "account_type": account_type,
            "canonical_symbol": "XAUUSD",
            "broker_symbol": broker_symbol,
            "requested_start": requested_start.isoformat(),
            "requested_end": requested_end.isoformat(),
            "range_semantics": "start_inclusive_end_exclusive",
            "retrieved_at": retrieved_at.isoformat(),
            "timeframe": "M1",
            "history_time_offset_hours": history_time_offset_hours,
            "live_latency_available": False,
            "quality": _json_safe(asdict(quality)),
            "symbol_specification": _specification_record(specification),
            "files": {"ticks": "ticks.jsonl", "bars": "bars_m1.jsonl"},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)

    return target / "manifest.json"


def load_historical_manifests(input_path: Path) -> list[HistoricalRunManifest]:
    """Load one manifest or recursively load all manifests below a directory."""

    if input_path.is_file():
        paths = [input_path]
    elif input_path.is_dir():
        paths = sorted(input_path.rglob("manifest.json"))
    else:
        raise ValueError(f"history report input does not exist: {input_path}")
    if not paths:
        raise ValueError(f"no historical manifest.json files found in {input_path}")
    return [_manifest_from_path(path) for path in paths]


def _manifest_from_path(path: Path) -> HistoricalRunManifest:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        quality = payload["quality"]
        return HistoricalRunManifest(
            path=path,
            run_id=str(payload["run_id"]),
            broker_name=str(payload["broker_name"]),
            broker_server=str(payload["broker_server"]),
            broker_symbol=str(payload["broker_symbol"]),
            requested_start=datetime.fromisoformat(str(payload["requested_start"])),
            requested_end=datetime.fromisoformat(str(payload["requested_end"])),
            timeframe=str(payload["timeframe"]),
            history_time_offset_hours=(
                int(payload["history_time_offset_hours"])
                if "history_time_offset_hours" in payload
                else None
            ),
            quality=HistoricalQualitySummary(
                tick_count=int(quality["tick_count"]),
                bar_count=int(quality["bar_count"]),
                expected_bar_count=int(quality["expected_bar_count"]),
                missing_bar_estimate=int(quality["missing_bar_estimate"]),
                first_tick_time=datetime.fromisoformat(str(quality["first_tick_time"])),
                last_tick_time=datetime.fromisoformat(str(quality["last_tick_time"])),
                first_bar_time=datetime.fromisoformat(str(quality["first_bar_time"])),
                last_bar_time=datetime.fromisoformat(str(quality["last_bar_time"])),
                max_tick_gap_seconds=Decimal(str(quality["max_tick_gap_seconds"])),
                max_bar_gap_seconds=Decimal(str(quality["max_bar_gap_seconds"])),
                bar_gap_count=int(quality["bar_gap_count"]),
                duplicate_tick_count=int(quality["duplicate_tick_count"]),
                min_spread_price=Decimal(str(quality["min_spread_price"])),
                avg_spread_price=Decimal(str(quality["avg_spread_price"])),
                p50_spread_price=Decimal(str(quality["p50_spread_price"])),
                p90_spread_price=Decimal(str(quality["p90_spread_price"])),
                p99_spread_price=Decimal(str(quality["p99_spread_price"])),
                max_spread_price=Decimal(str(quality["max_spread_price"])),
            ),
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid historical manifest {path}: {exc}") from exc


def _time_gaps(values: list[datetime]) -> list[Decimal]:
    return [
        Decimal(str((current - previous).total_seconds()))
        for previous, current in zip(values, values[1:])
    ]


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


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def _tick_record(
    row: HistoricalMarketTick,
    run_id: str,
    broker_name: str,
    broker_server: str,
    account_type: str,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": "mt5_history",
        "record_type": "tick",
        "run_id": run_id,
        "broker_name": broker_name,
        "broker_server": broker_server,
        "account_type": account_type,
        "canonical_symbol": row.canonical_symbol.value,
        "broker_symbol": row.broker_symbol,
        "event_time": row.event_time.isoformat(),
        "retrieved_at": row.retrieved_at.isoformat(),
        "bid": _decimal_text(row.bid),
        "ask": _decimal_text(row.ask),
        "last": _decimal_text(row.last),
        "volume": _decimal_text(row.volume),
        "volume_real": _decimal_text(row.volume_real),
        "spread_price": _decimal_text(row.spread),
        "flags": row.flags,
        "source_time_raw": dict(row.source_time_raw),
    }


def _bar_record(
    row: MarketBar,
    run_id: str,
    broker_name: str,
    broker_server: str,
    account_type: str,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": "mt5_history",
        "record_type": "bar",
        "run_id": run_id,
        "broker_name": broker_name,
        "broker_server": broker_server,
        "account_type": account_type,
        "canonical_symbol": row.canonical_symbol.value,
        "broker_symbol": row.broker_symbol,
        "timeframe": row.timeframe,
        "start_time": row.start_time.isoformat(),
        "retrieved_at": row.retrieved_at.isoformat(),
        "open": _decimal_text(row.open),
        "high": _decimal_text(row.high),
        "low": _decimal_text(row.low),
        "close": _decimal_text(row.close),
        "tick_volume": row.tick_volume,
        "spread_points": row.spread_points,
        "real_volume": _decimal_text(row.real_volume),
    }


def _specification_record(specification: SymbolSpecification) -> dict[str, Any]:
    return {
        "observed_at": specification.observed_at.isoformat(),
        "digits": specification.digits,
        "point": _decimal_text(specification.point),
        "tick_size": _decimal_text(specification.tick_size),
        "tick_value": _decimal_text(specification.tick_value),
        "contract_size": _decimal_text(specification.contract_size),
        "volume_min": _decimal_text(specification.volume_min),
        "volume_max": _decimal_text(specification.volume_max),
        "volume_step": _decimal_text(specification.volume_step),
        "stops_level_points": specification.stops_level_points,
        "freeze_level_points": specification.freeze_level_points,
        "trade_enabled": specification.trade_enabled,
    }


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return _decimal_text(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    return value


def _decimal_text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def _slug(value: str) -> str:
    normalized = "".join(character.lower() if character.isalnum() else "-" for character in value)
    return "-".join(part for part in normalized.split("-") if part) or "unlabeled"
