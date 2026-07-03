"""Resumable immutable storage for large bars-only MT5 history datasets."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.schemas import MarketBar, SymbolSpecification

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class BarChunkStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    WRITTEN = "WRITTEN"
    SKIPPED_EXISTING = "SKIPPED_EXISTING"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class BarChunkQuality:
    bar_count: int
    unique_start_count: int
    duplicate_start_count: int
    out_of_order_count: int
    outside_requested_range_count: int
    first_bar_time: datetime | None
    last_bar_time: datetime | None
    max_observed_gap_seconds: Decimal
    observed_gap_count: int
    quality_state: str


@dataclass(frozen=True, slots=True)
class BarChunkResult:
    chunk_id: str
    requested_start: datetime
    requested_end: datetime
    status: BarChunkStatus
    quality: BarChunkQuality | None = None
    manifest_path: Path | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class BarHistorySummary:
    operation_id: str
    mode: str
    requested_start: datetime
    requested_end: datetime
    chunks: tuple[BarChunkResult, ...]
    report_path: Path | None = None

    @property
    def available(self) -> int:
        return sum(row.status == BarChunkStatus.AVAILABLE for row in self.chunks)

    @property
    def written(self) -> int:
        return sum(row.status == BarChunkStatus.WRITTEN for row in self.chunks)

    @property
    def skipped_existing(self) -> int:
        return sum(row.status == BarChunkStatus.SKIPPED_EXISTING for row in self.chunks)

    @property
    def unavailable(self) -> int:
        return sum(row.status == BarChunkStatus.UNAVAILABLE for row in self.chunks)

    @property
    def failed(self) -> int:
        return sum(row.status == BarChunkStatus.FAILED for row in self.chunks)

    @property
    def bar_count(self) -> int:
        return sum(row.quality.bar_count for row in self.chunks if row.quality is not None)

    @property
    def estimated_jsonl_bytes(self) -> int:
        """Conservative planning estimate; actual chunk files remain authoritative."""

        return self.bar_count * 512

    @property
    def first_bar_time(self) -> datetime | None:
        values = [
            row.quality.first_bar_time
            for row in self.chunks
            if row.quality is not None and row.quality.first_bar_time is not None
        ]
        return min(values, default=None)

    @property
    def last_bar_time(self) -> datetime | None:
        values = [
            row.quality.last_bar_time
            for row in self.chunks
            if row.quality is not None and row.quality.last_bar_time is not None
        ]
        return max(values, default=None)


def summarize_bar_chunk(
    bars: Iterable[MarketBar],
    *,
    requested_start: datetime,
    requested_end: datetime,
) -> BarChunkQuality:
    """Describe raw M1 coverage without inventing broker trading sessions."""

    rows = tuple(bars)
    source_times = tuple(row.start_time for row in rows)
    outside = sum(
        not requested_start <= value < requested_end for value in source_times
    )
    out_of_order = sum(
        current < previous for previous, current in zip(source_times, source_times[1:])
    )
    ordered_times = sorted(source_times)
    unique_count = len(set(ordered_times))
    gaps = tuple(
        Decimal(str((current - previous).total_seconds()))
        for previous, current in zip(ordered_times, ordered_times[1:])
        if current > previous
    )
    duplicates = len(rows) - unique_count
    blocked = duplicates > 0 or out_of_order > 0 or outside > 0
    return BarChunkQuality(
        bar_count=len(rows),
        unique_start_count=unique_count,
        duplicate_start_count=duplicates,
        out_of_order_count=out_of_order,
        outside_requested_range_count=outside,
        first_bar_time=ordered_times[0] if ordered_times else None,
        last_bar_time=ordered_times[-1] if ordered_times else None,
        max_observed_gap_seconds=max(gaps, default=Decimal("0")),
        observed_gap_count=sum(value > Decimal("60") for value in gaps),
        quality_state="BLOCKED" if blocked else "OK",
    )


def prepare_dataset_request(
    *,
    data_dir: Path,
    dataset_id: str,
    request: Mapping[str, Any],
) -> Path:
    """Create one request contract or verify an identical resumable request."""

    _validate_id(dataset_id, "dataset_id")
    root = _dataset_root(data_dir, request, dataset_id)
    path = root / "request.json"
    expected = _json_safe(dict(request))
    expected["schema_version"] = 1
    expected["dataset_id"] = dataset_id
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing != expected:
            raise ValueError(
                "dataset_id already exists with a different bars-history request"
            )
        return root
    root.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")
    return root


def write_bar_chunk(
    *,
    dataset_root: Path,
    dataset_id: str,
    chunk_id: str,
    broker_name: str,
    broker_server: str,
    account_type: str,
    bars: list[MarketBar],
    quality: BarChunkQuality,
    requested_start: datetime,
    requested_end: datetime,
    history_time_offset_hours: int,
    history_time_offset_mode: str,
    specification: SymbolSpecification,
) -> Path:
    """Atomically write one immutable M1 chunk and return its manifest path."""

    _validate_id(dataset_id, "dataset_id")
    _validate_id(chunk_id, "chunk_id")
    if account_type.lower() != "demo":
        raise ValueError("bars-only MT5 storage is demo-only")
    chunks_root = dataset_root / "chunks"
    target = chunks_root / chunk_id
    if target.exists():
        raise FileExistsError(f"bar-history chunk already exists: {target}")
    chunks_root.mkdir(parents=True, exist_ok=True)

    ordered = sorted(bars, key=lambda row: row.start_time)
    with TemporaryDirectory(prefix=".partial-", dir=chunks_root) as temporary_name:
        temporary = Path(temporary_name)
        bars_path = temporary / "bars_m1.jsonl"
        _write_jsonl(
            bars_path,
            (
                _bar_record(row, dataset_id, chunk_id, broker_name, broker_server)
                for row in ordered
            ),
        )
        manifest = {
            "schema_version": 1,
            "source": "mt5_bar_history",
            "dataset_id": dataset_id,
            "chunk_id": chunk_id,
            "broker_name": broker_name,
            "broker_server": broker_server,
            "account_type": account_type,
            "canonical_symbol": "XAUUSD",
            "broker_symbol": specification.broker_symbol,
            "timeframe": "M1",
            "requested_start": requested_start.isoformat(),
            "requested_end": requested_end.isoformat(),
            "range_semantics": "start_inclusive_end_exclusive",
            "history_time_offset_hours": history_time_offset_hours,
            "history_time_offset_mode": history_time_offset_mode,
            "quality": _json_safe(asdict(quality)),
            "symbol_specification": _specification_record(specification),
            "files": {
                "bars": "bars_m1.jsonl",
                "bars_sha256": _sha256(bars_path),
            },
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_bar_chunk_result(path: Path, *, status: BarChunkStatus) -> BarChunkResult:
    """Load enough immutable chunk metadata to resume and report safely."""

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        quality = payload["quality"]
        bars_path = path.parent / str(payload["files"]["bars"])
        if not bars_path.is_file():
            raise ValueError("saved bars file is missing")
        if _sha256(bars_path) != payload["files"]["bars_sha256"]:
            raise ValueError("saved bars file hash mismatch")
        return BarChunkResult(
            chunk_id=str(payload["chunk_id"]),
            requested_start=datetime.fromisoformat(str(payload["requested_start"])),
            requested_end=datetime.fromisoformat(str(payload["requested_end"])),
            status=status,
            quality=_quality_from_mapping(quality),
            manifest_path=path,
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid bar-history chunk manifest {path}: {exc}") from exc


def write_summary_report(
    data_dir: Path,
    summary: BarHistorySummary,
    *,
    immutable: bool,
) -> Path:
    """Write a probe once or refresh a collection's derived progress report."""

    _validate_id(summary.operation_id, "operation_id")
    if summary.mode == "probe":
        path = (
            data_dir
            / "research"
            / "xauusd"
            / "bar_history_probes"
            / f"{summary.operation_id}.json"
        )
    elif summary.mode == "collect":
        manifest = next(
            (row.manifest_path for row in summary.chunks if row.manifest_path),
            None,
        )
        if manifest is None:
            raise ValueError("collection report requires at least one saved chunk")
        path = manifest.parents[2] / "collection_report.json"
    else:
        raise ValueError(f"unsupported bar-history report mode: {summary.mode}")
    if immutable and path.exists():
        raise FileExistsError(f"bar-history report already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "operation_id": summary.operation_id,
        "mode": summary.mode,
        "requested_start": summary.requested_start,
        "requested_end": summary.requested_end,
        "available_chunks": summary.available,
        "written_chunks": summary.written,
        "skipped_existing_chunks": summary.skipped_existing,
        "unavailable_chunks": summary.unavailable,
        "failed_chunks": summary.failed,
        "bar_count": summary.bar_count,
        "estimated_jsonl_bytes": summary.estimated_jsonl_bytes,
        "estimated_jsonl_megabytes": str(
            Decimal(summary.estimated_jsonl_bytes) / Decimal(1024 * 1024)
        ),
        "first_bar_time": summary.first_bar_time,
        "last_bar_time": summary.last_bar_time,
        "chunks": [asdict(row) for row in summary.chunks],
    }
    encoded = json.dumps(_json_safe(payload), indent=2) + "\n"
    if immutable:
        path.write_text(encoded, encoding="utf-8")
    else:
        temporary = path.with_suffix(".json.partial")
        temporary.write_text(encoded, encoding="utf-8")
        temporary.replace(path)
    return path


def dataset_root(
    data_dir: Path,
    *,
    broker_name: str,
    broker_server: str,
    broker_symbol: str,
    dataset_id: str,
) -> Path:
    request = {
        "broker_name": broker_name,
        "broker_server": broker_server,
        "broker_symbol": broker_symbol,
    }
    return _dataset_root(data_dir, request, dataset_id)


def _dataset_root(
    data_dir: Path,
    request: Mapping[str, Any],
    dataset_id: str,
) -> Path:
    broker = _slug(
        f"{request['broker_name']}-{request['broker_server']}-{request['broker_symbol']}"
    )
    return data_dir / "raw" / "mt5" / "xauusd" / "bar_history" / broker / dataset_id


def _quality_from_mapping(value: Mapping[str, Any]) -> BarChunkQuality:
    first = value.get("first_bar_time")
    last = value.get("last_bar_time")
    return BarChunkQuality(
        bar_count=int(value["bar_count"]),
        unique_start_count=int(value["unique_start_count"]),
        duplicate_start_count=int(value["duplicate_start_count"]),
        out_of_order_count=int(value["out_of_order_count"]),
        outside_requested_range_count=int(value["outside_requested_range_count"]),
        first_bar_time=datetime.fromisoformat(str(first)) if first else None,
        last_bar_time=datetime.fromisoformat(str(last)) if last else None,
        max_observed_gap_seconds=Decimal(str(value["max_observed_gap_seconds"])),
        observed_gap_count=int(value["observed_gap_count"]),
        quality_state=str(value["quality_state"]),
    )


def _bar_record(
    row: MarketBar,
    dataset_id: str,
    chunk_id: str,
    broker_name: str,
    broker_server: str,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": "mt5_bar_history",
        "record_type": "bar",
        "dataset_id": dataset_id,
        "chunk_id": chunk_id,
        "broker_name": broker_name,
        "broker_server": broker_server,
        "account_type": "demo",
        "canonical_symbol": row.canonical_symbol.value,
        "broker_symbol": row.broker_symbol,
        "timeframe": row.timeframe,
        "start_time": row.start_time.isoformat(),
        "retrieved_at": row.retrieved_at.isoformat(),
        "open": format(row.open, "f"),
        "high": format(row.high, "f"),
        "low": format(row.low, "f"),
        "close": format(row.close, "f"),
        "tick_volume": row.tick_volume,
        "spread_points": row.spread_points,
        "real_volume": format(row.real_volume, "f"),
    }


def _specification_record(value: SymbolSpecification) -> dict[str, Any]:
    return {
        "observed_at": value.observed_at.isoformat(),
        "digits": value.digits,
        "point": format(value.point, "f"),
        "tick_size": format(value.tick_size, "f"),
        "tick_value": format(value.tick_value, "f"),
        "contract_size": format(value.contract_size, "f"),
        "volume_min": format(value.volume_min, "f"),
        "volume_max": format(value.volume_max, "f"),
        "volume_step": format(value.volume_step, "f"),
        "stops_level_points": value.stops_level_points,
        "freeze_level_points": value.freeze_level_points,
        "trade_enabled": value.trade_enabled,
    }


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _validate_id(value: str, name: str) -> None:
    if not _SAFE_ID.fullmatch(value):
        raise ValueError(f"{name} contains unsupported characters")


def _slug(value: str) -> str:
    normalized = "".join(
        character.lower() if character.isalnum() else "-" for character in value
    )
    return "-".join(part for part in normalized.split("-") if part) or "unlabeled"
