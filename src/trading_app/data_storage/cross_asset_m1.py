"""Resumable compressed storage for raw cross-asset MT5 M1 bars."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.data_storage.bar_history import BarChunkQuality
from trading_app.schemas import BrokerSymbolMetadata, MarketBar

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class CrossAssetChunkStatus(StrEnum):
    WRITTEN = "WRITTEN"
    SKIPPED_EXISTING = "SKIPPED_EXISTING"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class CrossAssetChunkResult:
    broker_symbol: str
    chunk_id: str
    requested_start: datetime
    requested_end: datetime
    status: CrossAssetChunkStatus
    bar_count: int = 0
    quality_state: str | None = None
    manifest_path: Path | None = None
    error: str | None = None


def prepare_cross_asset_collection(
    *, data_dir: Path, collection_id: str, request: Mapping[str, Any]
) -> Path:
    """Create or verify the exact resumable collection request."""

    _validate_id(collection_id, "collection_id")
    root = (
        data_dir / "raw" / "mt5" / "xauusd" / "cross_asset_context" / collection_id
    )
    expected = _json_safe(dict(request))
    expected.update(
        schema_version=1,
        source="mt5_cross_asset_m1_collection",
        collection_id=collection_id,
    )
    path = root / "request.json"
    if path.exists():
        if _load(path) != expected:
            raise ValueError(
                "collection_id already exists with a different cross-asset request"
            )
        return root
    root.mkdir(parents=True, exist_ok=True)
    _write_json(path, expected)
    return root


def cross_asset_chunk_manifest(
    collection_root: Path, broker_symbol: str, chunk_id: str
) -> Path:
    return collection_root / "symbols" / _slug(broker_symbol) / "chunks" / chunk_id / "manifest.json"


def write_cross_asset_m1_chunk(
    *,
    collection_root: Path,
    collection_id: str,
    protocol_id: str,
    protocol_sha256: str,
    category: str,
    source_role: str,
    metadata: BrokerSymbolMetadata,
    bars: list[MarketBar],
    quality: BarChunkQuality,
    chunk_id: str,
    requested_start: datetime,
    requested_end: datetime,
    history_offset_mode: str,
) -> Path:
    """Atomically persist one symbol/contract chunk without cross-symbol joins."""

    _validate_id(collection_id, "collection_id")
    _validate_id(chunk_id, "chunk_id")
    if not bars:
        raise ValueError("cross-asset chunk cannot be empty")
    if any(row.broker_symbol != metadata.broker_symbol for row in bars):
        raise ValueError("cross-asset chunk contains another broker symbol")
    if any(row.timeframe != "M1" for row in bars):
        raise ValueError("cross-asset raw collection accepts M1 bars only")
    target = cross_asset_chunk_manifest(
        collection_root, metadata.broker_symbol, chunk_id
    ).parent
    if target.exists():
        raise FileExistsError(f"cross-asset M1 chunk already exists: {target}")
    chunks_root = target.parent
    chunks_root.mkdir(parents=True, exist_ok=True)
    ordered = sorted(bars, key=lambda row: row.start_time)
    with TemporaryDirectory(prefix=".partial-", dir=chunks_root) as name:
        temporary = Path(name)
        bars_path = temporary / "bars_m1.jsonl.gz"
        with gzip.open(bars_path, "wt", encoding="utf-8", newline="\n") as handle:
            for row in ordered:
                handle.write(
                    json.dumps(
                        _bar_record(
                            row,
                            collection_id=collection_id,
                            chunk_id=chunk_id,
                            category=category,
                            source_role=source_role,
                            history_offset_mode=history_offset_mode,
                        ),
                        allow_nan=False,
                        sort_keys=True,
                    )
                    + "\n"
                )
        manifest = {
            "schema_version": 1,
            "source": "mt5_cross_asset_m1_chunk",
            "collection_id": collection_id,
            "protocol_id": protocol_id,
            "protocol_sha256": protocol_sha256,
            "context_for": "XAUUSD",
            "context_symbols_are_tradeable": False,
            "broker_symbol": metadata.broker_symbol,
            "category": category,
            "source_role": source_role,
            "timeframe": "M1",
            "chunk_id": chunk_id,
            "requested_start": requested_start.isoformat(),
            "requested_end": requested_end.isoformat(),
            "range_semantics": "start_inclusive_end_exclusive",
            "history_offset_mode": history_offset_mode,
            "quality": _json_safe(asdict(quality)),
            "symbol_metadata": _metadata_record(metadata),
            "files": {
                "bars": {
                    "path": bars_path.name,
                    "sha256": _sha256(bars_path),
                    "bytes": bars_path.stat().st_size,
                    "compression": "gzip",
                    "row_count": len(ordered),
                }
            },
            "raw_market_prices_persisted": True,
            "source_price_values_opened": True,
            "feature_values_built": False,
            "source_target_values_opened": False,
            "source_outcome_tables_opened": False,
            "test_opened": False,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "model_selected": False,
            "pnl_calculated": False,
            "shadow_mode_activated": False,
            "mt5_connected": True,
            "orders_enabled": False,
        }
        _write_json(temporary / "manifest.json", manifest)
        temporary.replace(target)
    return target / "manifest.json"


def load_cross_asset_m1_chunk(
    path: Path, *, status: CrossAssetChunkStatus = CrossAssetChunkStatus.SKIPPED_EXISTING
) -> CrossAssetChunkResult:
    """Verify a saved gzip chunk before treating it as resumable evidence."""

    manifest_path = path if path.name == "manifest.json" else path / "manifest.json"
    payload = _load(manifest_path)
    if payload.get("source") != "mt5_cross_asset_m1_chunk":
        raise ValueError("unsupported cross-asset M1 chunk")
    record = payload.get("files", {}).get("bars", {})
    relative = Path(str(record.get("path", "")))
    if relative != Path("bars_m1.jsonl.gz"):
        raise ValueError("unsafe cross-asset bars path")
    bars_path = manifest_path.parent / relative
    if _sha256(bars_path) != record.get("sha256"):
        raise ValueError("cross-asset M1 chunk hash mismatch")
    _require_chunk_flags(payload)
    return CrossAssetChunkResult(
        broker_symbol=str(payload["broker_symbol"]),
        chunk_id=str(payload["chunk_id"]),
        requested_start=datetime.fromisoformat(str(payload["requested_start"])),
        requested_end=datetime.fromisoformat(str(payload["requested_end"])),
        status=status,
        bar_count=int(record["row_count"]),
        quality_state=str(payload["quality"]["quality_state"]),
        manifest_path=manifest_path,
    )


def scan_cross_asset_collection(collection_root: Path) -> list[CrossAssetChunkResult]:
    """Hash-verify every persisted chunk in a collection."""

    return [
        load_cross_asset_m1_chunk(path)
        for path in sorted((collection_root / "symbols").glob("*/chunks/*/manifest.json"))
    ]


def write_cross_asset_progress(
    *,
    collection_root: Path,
    expected_chunk_count: int,
    last_run_results: Iterable[CrossAssetChunkResult] | None,
) -> Path:
    """Refresh progress while preserving the last attempt during status reads."""

    saved = scan_cross_asset_collection(collection_root)
    path = collection_root / "collection_report.json"
    previous = _load(path) if path.exists() else {}
    recent = list(last_run_results) if last_run_results is not None else None
    statuses = (
        _counts(row.status.value for row in recent)
        if recent is not None
        else dict(previous.get("last_run_statuses", {}))
    )
    failures = (
        [
            {
                "broker_symbol": row.broker_symbol,
                "chunk_id": row.chunk_id,
                "status": row.status.value,
                "error": row.error,
            }
            for row in recent
            if row.status
            in {CrossAssetChunkStatus.UNAVAILABLE, CrossAssetChunkStatus.FAILED}
        ]
        if recent is not None
        else list(previous.get("last_run_failures", []))
    )
    report = {
        "schema_version": 1,
        "source": "mt5_cross_asset_m1_collection_progress",
        "collection_id": _load(collection_root / "request.json")["collection_id"],
        "expected_chunk_count": expected_chunk_count,
        "verified_saved_chunk_count": len(saved),
        "remaining_chunk_count": max(0, expected_chunk_count - len(saved)),
        "collection_complete": len(saved) == expected_chunk_count,
        "verified_bar_count": sum(row.bar_count for row in saved),
        "quality_states": _counts(row.quality_state or "UNKNOWN" for row in saved),
        "saved_symbols": _counts(row.broker_symbol for row in saved),
        "last_run_statuses": statuses,
        "last_run_failures": failures,
        "raw_market_prices_persisted": bool(saved),
        "feature_values_built": False,
        "source_target_values_opened": False,
        "source_outcome_tables_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    temporary = collection_root / "collection_report.json.partial"
    _write_json(temporary, report)
    temporary.replace(path)
    return path


def _bar_record(
    row: MarketBar,
    *,
    collection_id: str,
    chunk_id: str,
    category: str,
    source_role: str,
    history_offset_mode: str,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": "mt5_cross_asset_m1",
        "record_type": "bar",
        "collection_id": collection_id,
        "chunk_id": chunk_id,
        "context_for": "XAUUSD",
        "context_symbol_is_tradeable": False,
        "category": category,
        "source_role": source_role,
        "broker_symbol": row.broker_symbol,
        "timeframe": "M1",
        "bar_start_utc": row.start_time.isoformat(),
        "bar_end_utc": (row.start_time + timedelta(minutes=1)).isoformat(),
        "retrieved_at_utc": row.retrieved_at.isoformat(),
        "source_server_time_raw": dict(row.source_time_raw),
        "history_offset_rule": history_offset_mode,
        "open": format(row.open, "f"),
        "high": format(row.high, "f"),
        "low": format(row.low, "f"),
        "close": format(row.close, "f"),
        "tick_volume": row.tick_volume,
        "spread_points": row.spread_points,
        "real_volume": format(row.real_volume, "f"),
    }


def _metadata_record(value: BrokerSymbolMetadata) -> dict[str, Any]:
    return {
        "observed_at": value.observed_at.isoformat(),
        "broker_symbol": value.broker_symbol,
        "path": value.path,
        "description": value.description,
        "currency_base": value.currency_base,
        "currency_profit": value.currency_profit,
        "digits": value.digits,
        "point": format(value.point, "f"),
        "trade_mode": value.trade_mode,
        "start_time": value.start_time.isoformat() if value.start_time else None,
        "expiration_time": (
            value.expiration_time.isoformat() if value.expiration_time else None
        ),
        "account_login_persisted": False,
        "account_name_persisted": False,
    }


def _require_chunk_flags(payload: Mapping[str, Any]) -> None:
    expected = {
        "raw_market_prices_persisted": True,
        "source_price_values_opened": True,
        "feature_values_built": False,
        "source_target_values_opened": False,
        "source_outcome_tables_opened": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "mt5_connected": True,
        "orders_enabled": False,
    }
    for key, value in expected.items():
        if payload.get(key) is not value:
            raise ValueError(f"unsafe cross-asset M1 chunk flag: {key}")


def _counts(values: Iterable[str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for value in values:
        result[value] = result.get(value, 0) + 1
    return dict(sorted(result.items()))


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(_json_safe(dict(payload)), indent=2, allow_nan=False, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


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
    return "-".join(part for part in normalized.split("-") if part)
