"""Hash-verified loading and immutable output for hybrid context quality."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.data_storage.cross_asset_m1 import load_cross_asset_m1_chunk
from trading_app.research.hybrid_context_quality import HybridChunkAnalysis
from trading_app.schemas import CanonicalSymbol, MarketBar

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True, slots=True)
class VerifiedHybridChunk:
    manifest_path: Path
    manifest: Mapping[str, Any]
    bars: tuple[MarketBar, ...]


def load_verified_hybrid_chunk(
    manifest_path: Path,
    *,
    protocol_id: str,
    protocol_sha256: str,
) -> VerifiedHybridChunk:
    """Verify raw hashes, source identity, row identity, and chronology."""

    load_cross_asset_m1_chunk(manifest_path)
    manifest = _load(manifest_path)
    if manifest.get("protocol_id") != protocol_id:
        raise ValueError("hybrid raw chunk protocol_id mismatch")
    if manifest.get("protocol_sha256") != protocol_sha256:
        raise ValueError("hybrid raw chunk protocol hash mismatch")
    bars_record = manifest["files"]["bars"]
    bars_path = manifest_path.parent / str(bars_record["path"])
    rows: list[MarketBar] = []
    with gzip.open(bars_path, "rt", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                value = json.loads(raw)
                if value.get("broker_symbol") != manifest["broker_symbol"]:
                    raise ValueError("row broker symbol differs from manifest")
                if value.get("chunk_id") != manifest["chunk_id"]:
                    raise ValueError("row chunk ID differs from manifest")
                if value.get("context_symbol_is_tradeable") is not False:
                    raise ValueError("context symbol became tradeable")
                rows.append(_market_bar(value))
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
                raise ValueError(
                    f"invalid hybrid M1 row {bars_path}:{line_number}: {error}"
                ) from error
    if len(rows) != int(bars_record["row_count"]):
        raise ValueError("hybrid M1 row count differs from manifest")
    return VerifiedHybridChunk(manifest_path, manifest, tuple(rows))


def write_hybrid_quality_artifact(
    *,
    output_root: Path,
    audit_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    analyses: Iterable[HybridChunkAnalysis],
) -> Path:
    """Write derived bars and the quality decision as one immutable artifact."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("audit_id contains unsupported characters")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"hybrid context quality audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        _write_json(temporary / "request.json", {"schema_version": 1, **dict(request)})
        _write_json(temporary / "report.json", report)
        derived_manifests = []
        for analysis in analyses:
            relative = (
                Path("derived")
                / _slug(analysis.broker_symbol)
                / analysis.chunk_id
            )
            chunk_root = temporary / relative
            chunk_root.mkdir(parents=True, exist_ok=False)
            files = {}
            summaries = []
            for result in analysis.derived:
                filename = f"bars_{result.timeframe.lower()}.jsonl.gz"
                path = chunk_root / filename
                with gzip.open(path, "wt", encoding="utf-8", newline="\n") as handle:
                    for row in result.bars:
                        handle.write(json.dumps(_derived_record(row), sort_keys=True) + "\n")
                files[result.timeframe] = {
                    "path": filename,
                    "sha256": _sha256(path),
                    "bytes": path.stat().st_size,
                    "row_count": result.complete_bucket_count,
                }
                summaries.append(
                    {
                        "timeframe": result.timeframe,
                        "complete_bucket_count": result.complete_bucket_count,
                        "incomplete_bucket_count": result.incomplete_bucket_count,
                        "ignored_source_bar_count": result.ignored_source_bar_count,
                    }
                )
            chunk_manifest = {
                "schema_version": 1,
                "source": "xauusd_hybrid_context_derived_chunk",
                "broker_symbol": analysis.broker_symbol,
                "chunk_id": analysis.chunk_id,
                "source_manifest_path": analysis.source_manifest_path,
                "source_manifest_sha256": analysis.source_manifest_sha256,
                "source_bars_sha256": analysis.source_bars_sha256,
                "source_requested_start": analysis.requested_start,
                "source_requested_end": analysis.requested_end,
                "source_m1_bar_count": analysis.m1_bar_count,
                "results": summaries,
                "files": files,
                "feature_values_built": False,
                "source_target_values_opened": False,
                "source_outcome_tables_opened": False,
                "ml_training_performed": False,
                "pnl_calculated": False,
                "orders_enabled": False,
            }
            manifest_path = chunk_root / "manifest.json"
            _write_json(manifest_path, chunk_manifest)
            derived_manifests.append(
                {
                    "path": str(relative / "manifest.json"),
                    "sha256": _sha256(manifest_path),
                }
            )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_hybrid_context_quality_artifact",
            "audit_id": audit_id,
            "request_sha256": _sha256(temporary / "request.json"),
            "report_sha256": _sha256(temporary / "report.json"),
            "derived_chunk_manifests": derived_manifests,
            "raw_market_prices_opened": bool(report.get("raw_market_prices_opened")),
            "derived_context_bars_built": bool(report.get("derived_context_bars_built")),
            "source_target_values_opened": False,
            "source_outcome_tables_opened": False,
            "test_opened": False,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "model_selected": False,
            "pnl_calculated": False,
            "shadow_mode_activated": False,
            "orders_enabled": False,
        }
        _write_json(temporary / "manifest.json", manifest)
        temporary.replace(target)
    return target / "manifest.json"


def load_hybrid_quality_artifact(path: Path) -> dict[str, Any]:
    """Verify every persisted audit and derived-chunk hash."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_hybrid_context_quality_artifact":
        raise ValueError("unsupported hybrid context quality artifact")
    if _sha256(root / "request.json") != manifest.get("request_sha256"):
        raise ValueError("hybrid quality request hash mismatch")
    if _sha256(root / "report.json") != manifest.get("report_sha256"):
        raise ValueError("hybrid quality report hash mismatch")
    for record in manifest.get("derived_chunk_manifests", []):
        relative = Path(str(record.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe hybrid derived manifest path")
        chunk_path = root / relative
        if _sha256(chunk_path) != record.get("sha256"):
            raise ValueError("hybrid derived manifest hash mismatch")
        chunk = _load(chunk_path)
        for value in chunk["files"].values():
            bars = chunk_path.parent / str(value["path"])
            if _sha256(bars) != value["sha256"]:
                raise ValueError("hybrid derived bars hash mismatch")
    for key in (
        "source_target_values_opened",
        "source_outcome_tables_opened",
        "test_opened",
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "model_selected",
        "pnl_calculated",
        "shadow_mode_activated",
        "orders_enabled",
    ):
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe hybrid quality artifact flag: {key}")
    return _load(root / "report.json")


def _market_bar(value: Mapping[str, Any]) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol=str(value["broker_symbol"]),
        timeframe="M1",
        start_time=datetime.fromisoformat(str(value["bar_start_utc"])),
        retrieved_at=datetime.fromisoformat(str(value["retrieved_at_utc"])),
        open=Decimal(str(value["open"])),
        high=Decimal(str(value["high"])),
        low=Decimal(str(value["low"])),
        close=Decimal(str(value["close"])),
        tick_volume=int(value["tick_volume"]),
        spread_points=int(value["spread_points"]),
        real_volume=Decimal(str(value["real_volume"])),
        source_time_raw=dict(value.get("source_server_time_raw", {})),
    )


def _derived_record(value: Any) -> dict[str, Any]:
    bar = value.bar
    return {
        "schema_version": 1,
        "source": "derived_from_hybrid_context_m1",
        "context_for": "XAUUSD",
        "context_symbol_is_tradeable": False,
        "broker_symbol": bar.broker_symbol,
        "timeframe": bar.timeframe,
        "start_time": bar.start_time.isoformat(),
        "retrieved_at": bar.retrieved_at.isoformat(),
        "open": format(bar.open, "f"),
        "high": format(bar.high, "f"),
        "low": format(bar.low, "f"),
        "close": format(bar.close, "f"),
        "tick_volume": bar.tick_volume,
        "spread_points": bar.spread_points,
        "real_volume": format(bar.real_volume, "f"),
        "source_m1_bar_count": value.source_bar_count,
        "expected_source_m1_bar_count": value.expected_source_bar_count,
        "complete": True,
    }


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(dict(payload), indent=2, allow_nan=False, sort_keys=True) + "\n",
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


def _slug(value: str) -> str:
    normalized = "".join(
        character.lower() if character.isalnum() else "-" for character in value
    )
    return "-".join(part for part in normalized.split("-") if part)
