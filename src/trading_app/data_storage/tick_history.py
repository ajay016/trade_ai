"""Compressed, immutable storage for historical MT5 tick chunks."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.schemas import HistoricalMarketTick

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True, slots=True)
class TickChunkQuality:
    tick_count: int
    first_tick_time: str
    last_tick_time: str
    duplicate_tick_count: int
    out_of_order_tick_count: int
    max_gap_seconds: str
    min_spread_price: str
    average_spread_price: str
    p50_spread_price: str
    p90_spread_price: str
    p99_spread_price: str
    max_spread_price: str


def prepare_tick_dataset(*, root: Path, dataset_id: str, request: Mapping[str, Any]) -> Path:
    """Create or verify the immutable request that defines one tick dataset."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("dataset ID contains unsupported characters")
    target = root / dataset_id
    target.mkdir(parents=True, exist_ok=True)
    request_path = target / "request.json"
    payload = _json_safe(dict(request))
    payload["content_sha256"] = _content_hash(payload)
    if request_path.exists():
        existing = json.loads(request_path.read_text(encoding="utf-8"))
        if existing != payload:
            raise ValueError("existing tick dataset request differs from this request")
    else:
        request_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return target


def summarize_ticks(ticks: list[HistoricalMarketTick]) -> TickChunkQuality:
    """Measure chronology, duplicate rows, quote gaps, and spread distribution."""

    if not ticks:
        raise ValueError("tick chunk requires at least one tick")
    spreads = sorted(row.spread for row in ticks)
    gaps: list[Decimal] = []
    out_of_order = 0
    for previous, current in zip(ticks, ticks[1:]):
        gap = Decimal(str((current.event_time - previous.event_time).total_seconds()))
        if gap < 0:
            out_of_order += 1
        else:
            gaps.append(gap)
    exact = {(row.event_time, row.bid, row.ask, row.last, row.flags) for row in ticks}
    return TickChunkQuality(
        tick_count=len(ticks),
        first_tick_time=ticks[0].event_time.isoformat(),
        last_tick_time=ticks[-1].event_time.isoformat(),
        duplicate_tick_count=len(ticks) - len(exact),
        out_of_order_tick_count=out_of_order,
        max_gap_seconds=str(max(gaps, default=Decimal("0"))),
        min_spread_price=str(spreads[0]),
        average_spread_price=str(sum(spreads, Decimal("0")) / len(spreads)),
        p50_spread_price=str(_quantile(spreads, 0.50)),
        p90_spread_price=str(_quantile(spreads, 0.90)),
        p99_spread_price=str(_quantile(spreads, 0.99)),
        max_spread_price=str(spreads[-1]),
    )


def write_tick_chunk(
    *, dataset_root: Path, chunk_id: str, ticks: Iterable[HistoricalMarketTick],
    quality: TickChunkQuality, requested_start: datetime, requested_end: datetime,
) -> Path:
    """Atomically write one gzip JSONL chunk and its hash-bearing manifest."""

    target = dataset_root / "chunks" / chunk_id
    if target.exists():
        raise FileExistsError(f"tick chunk already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=target.parent) as temporary_name:
        temporary = Path(temporary_name)
        data_path = temporary / "ticks.jsonl.gz"
        with gzip.open(data_path, "wt", encoding="utf-8", newline="\n") as handle:
            for row in ticks:
                handle.write(json.dumps(_tick_record(row), separators=(",", ":")) + "\n")
        digest = _file_hash(data_path)
        manifest = {
            "schema_version": 1,
            "source": "mt5_compressed_tick_history_chunk",
            "chunk_id": chunk_id,
            "requested_start": requested_start.isoformat(),
            "requested_end": requested_end.isoformat(),
            "range_semantics": "start_inclusive_end_exclusive",
            "quality": asdict(quality),
            "file": {"path": "ticks.jsonl.gz", "sha256": digest, "bytes": data_path.stat().st_size},
            "orders_enabled": False,
        }
        manifest["content_sha256"] = _content_hash(manifest)
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def verify_existing_chunk(path: Path) -> TickChunkQuality:
    """Verify both hashes before allowing a resumable collection to skip a chunk."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    expected = payload.pop("content_sha256", None)
    if expected != _content_hash(payload):
        raise ValueError(f"tick chunk manifest hash mismatch: {path}")
    data = path.parent / payload["file"]["path"]
    if _file_hash(data) != payload["file"]["sha256"]:
        raise ValueError(f"tick chunk data hash mismatch: {data}")
    return TickChunkQuality(**payload["quality"])


def _tick_record(row: HistoricalMarketTick) -> dict[str, Any]:
    return {
        "canonical_symbol": row.canonical_symbol.value,
        "broker_symbol": row.broker_symbol,
        "event_time": row.event_time.isoformat(),
        "retrieved_at": row.retrieved_at.isoformat(),
        "bid": str(row.bid), "ask": str(row.ask),
        "last": None if row.last is None else str(row.last),
        "volume": None if row.volume is None else str(row.volume),
        "volume_real": None if row.volume_real is None else str(row.volume_real),
        "flags": row.flags,
    }


def _quantile(values: list[Decimal], probability: float) -> Decimal:
    return values[round((len(values) - 1) * probability)]


def _content_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(_json_safe(dict(payload)), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value
