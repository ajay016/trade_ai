"""Hash-verified loading and immutable storage for derived bar datasets."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.research.bar_resampling import ResampleResult
from trading_app.schemas import CanonicalSymbol, MarketBar

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def discover_m1_chunk_manifests(dataset_root: Path) -> tuple[Path, ...]:
    """Find ordered source chunks beneath one bars-only dataset request."""

    request = dataset_root / "request.json"
    if not request.is_file():
        raise ValueError(f"M1 dataset request does not exist: {request}")
    manifests = tuple(sorted((dataset_root / "chunks").glob("*/manifest.json")))
    if not manifests:
        raise ValueError(f"M1 dataset contains no saved chunks: {dataset_root}")
    return manifests


def load_verified_m1_chunk(manifest_path: Path) -> tuple[dict[str, Any], list[MarketBar]]:
    """Verify one saved chunk hash and load typed native M1 rows."""

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["quality"]["quality_state"] != "OK":
            raise ValueError("source M1 chunk quality is not OK")
        bars_path = manifest_path.parent / str(manifest["files"]["bars"])
        expected_hash = str(manifest["files"]["bars_sha256"])
        if not bars_path.is_file():
            raise ValueError("bars file is missing")
        if _sha256(bars_path) != expected_hash:
            raise ValueError("bars file hash mismatch")
        rows = _load_rows(bars_path, manifest)
        if len(rows) != int(manifest["quality"]["bar_count"]):
            raise ValueError("bars row count does not match chunk manifest")
        return manifest, rows
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid M1 chunk {manifest_path}: {exc}") from exc


def prepare_derivation_request(
    *,
    dataset_root: Path,
    output_root: Path,
    derivation_id: str,
    timeframes: tuple[str, ...],
) -> Path:
    """Create or verify the immutable contract for a derived-bar dataset."""

    if not _SAFE_ID.fullmatch(derivation_id):
        raise ValueError("derivation_id contains unsupported characters")
    source_request = dataset_root / "request.json"
    source_hash = _sha256(source_request)
    target = output_root / derivation_id
    request_path = target / "request.json"
    payload = {
        "schema_version": 1,
        "source": "derived_from_native_m1",
        "derivation_id": derivation_id,
        "source_dataset_root": str(dataset_root),
        "source_request_sha256": source_hash,
        "timeframes": list(timeframes),
        "alignment": "UTC_EPOCH_ALIGNED",
        "incomplete_bucket_policy": "DROP_AND_REPORT",
        "spread_points_policy": "MAX_SOURCE_SPREAD_POINTS",
    }
    if request_path.exists():
        if json.loads(request_path.read_text(encoding="utf-8")) != payload:
            raise ValueError("derivation_id exists with a different request")
        return target
    target.mkdir(parents=True, exist_ok=True)
    request_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return target


def write_derived_chunk(
    *,
    derivation_root: Path,
    source_manifest: Mapping[str, Any],
    source_manifest_path: Path,
    results: Iterable[ResampleResult],
) -> Path:
    """Write all requested derived timeframes for one source chunk atomically."""

    chunk_id = str(source_manifest["chunk_id"])
    target = derivation_root / "chunks" / chunk_id
    if target.exists():
        raise FileExistsError(f"derived chunk already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = tuple(results)
    with TemporaryDirectory(prefix=".partial-", dir=target.parent) as temporary_name:
        temporary = Path(temporary_name)
        files: dict[str, dict[str, Any]] = {}
        summaries = []
        for result in rows:
            filename = f"bars_{result.timeframe.lower()}.jsonl"
            path = temporary / filename
            _write_jsonl(path, (_derived_record(row) for row in result.bars))
            files[result.timeframe] = {
                "path": filename,
                "sha256": _sha256(path),
            }
            summaries.append(
                {
                    "timeframe": result.timeframe,
                    "timeframe_minutes": result.timeframe_minutes,
                    "complete_bucket_count": result.complete_bucket_count,
                    "incomplete_bucket_count": result.incomplete_bucket_count,
                    "ignored_source_bar_count": result.ignored_source_bar_count,
                }
            )
        manifest = {
            "schema_version": 1,
            "source": "derived_bar_history",
            "chunk_id": chunk_id,
            "source_chunk_manifest": str(source_manifest_path),
            "source_chunk_manifest_sha256": _sha256(source_manifest_path),
            "source_bars_sha256": source_manifest["files"]["bars_sha256"],
            "results": _json_safe(summaries),
            "files": files,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def verify_existing_derived_chunk(
    manifest_path: Path,
    *,
    source_manifest_path: Path,
) -> None:
    """Reject stale/tampered derived chunks before a resume skips them."""

    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        if payload["source_chunk_manifest_sha256"] != _sha256(source_manifest_path):
            raise ValueError("source chunk manifest changed")
        for value in payload["files"].values():
            path = manifest_path.parent / str(value["path"])
            if not path.is_file() or _sha256(path) != value["sha256"]:
                raise ValueError("derived bars file is missing or has a hash mismatch")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid derived chunk {manifest_path}: {exc}") from exc


def _load_rows(path: Path, manifest: Mapping[str, Any]) -> list[MarketBar]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                value = json.loads(raw)
                if value["dataset_id"] != manifest["dataset_id"]:
                    raise ValueError("dataset_id does not match manifest")
                if value["chunk_id"] != manifest["chunk_id"]:
                    raise ValueError("chunk_id does not match manifest")
                rows.append(_market_bar(value))
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ValueError(f"invalid M1 row {path}:{line_number}: {exc}") from exc
    return rows


def _market_bar(value: Mapping[str, Any]) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol(str(value["canonical_symbol"])),
        broker_symbol=str(value["broker_symbol"]),
        timeframe=str(value["timeframe"]),
        start_time=datetime.fromisoformat(str(value["start_time"])),
        retrieved_at=datetime.fromisoformat(str(value["retrieved_at"])),
        open=Decimal(str(value["open"])),
        high=Decimal(str(value["high"])),
        low=Decimal(str(value["low"])),
        close=Decimal(str(value["close"])),
        tick_volume=int(value["tick_volume"]),
        spread_points=int(value["spread_points"]),
        real_volume=Decimal(str(value["real_volume"])),
    )


def _derived_record(value) -> dict[str, Any]:
    row = value.bar
    return {
        "schema_version": 1,
        "source": "derived_from_native_m1",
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
        "source_bar_count": value.source_bar_count,
        "expected_source_bar_count": value.expected_source_bar_count,
        "complete": True,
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
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value
