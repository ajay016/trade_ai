"""Hash-verified inputs and immutable storage for paired hybrid features."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping

from trading_app.research.hybrid_features import (
    ContextBar,
    HybridFeatureStats,
    MARKET_SYMBOLS,
    MARKET_TIMEFRAMES_MINUTES,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def iter_verified_base_feature_rows(dataset_root: Path) -> Iterator[dict[str, Any]]:
    """Verify the source feature artifact and stream its rows."""

    manifest = _load(dataset_root / "manifest.json")
    if manifest.get("source") != "xauusd_m1_checkpoint_features":
        raise ValueError("unsupported base XAUUSD feature source")
    request_path = dataset_root / "request.json"
    if _sha256(request_path) != manifest.get("request_sha256"):
        raise ValueError("base feature request hash mismatch")
    record = manifest["files"]["features"]
    rows_path = dataset_root / str(record["path"])
    if _sha256(rows_path) != record["sha256"]:
        raise ValueError("base feature row hash mismatch")
    seen = 0
    with gzip.open(rows_path, "rt", encoding="utf-8") as handle:
        for raw in handle:
            if raw.strip():
                seen += 1
                yield json.loads(raw)
    if seen != int(manifest["row_count"]):
        raise ValueError("base feature row count mismatch")


def derived_context_bar_iterators(
    quality_root: Path,
) -> dict[tuple[str, str], Iterator[ContextBar]]:
    """Create chronological streams from an already verified quality artifact."""

    manifest = _load(quality_root / "manifest.json")
    if manifest.get("source") != "xauusd_hybrid_context_quality_artifact":
        raise ValueError("unsupported hybrid context quality source")
    grouped: dict[tuple[str, str], list[Path]] = {
        (symbol, timeframe): []
        for symbol in MARKET_SYMBOLS
        for timeframe in MARKET_TIMEFRAMES_MINUTES
    }
    for record in manifest.get("derived_chunk_manifests", []):
        manifest_path = quality_root / _safe_relative(record["path"])
        if _sha256(manifest_path) != record["sha256"]:
            raise ValueError("hybrid derived manifest hash mismatch")
        chunk = _load(manifest_path)
        symbol = str(chunk["broker_symbol"]).upper()
        if symbol not in MARKET_SYMBOLS:
            raise ValueError(f"unexpected hybrid context symbol: {symbol}")
        for timeframe in MARKET_TIMEFRAMES_MINUTES:
            value = chunk["files"][timeframe]
            path = manifest_path.parent / _safe_relative(value["path"])
            if _sha256(path) != value["sha256"]:
                raise ValueError("hybrid derived bars hash mismatch")
            grouped[(symbol, timeframe)].append(path)
    missing = [key for key, paths in grouped.items() if not paths]
    if missing:
        raise ValueError(f"hybrid quality artifact is missing derived bars: {missing}")
    return {
        key: _iter_context_files(sorted(paths)) for key, paths in grouped.items()
    }


def write_paired_hybrid_feature_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
    control_feature_names: tuple[str, ...],
    context_feature_names: tuple[str, ...],
    stats: HybridFeatureStats,
) -> Path:
    """Atomically persist a paired feature dataset and structural quality report."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("hybrid feature dataset_id contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"paired hybrid feature dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        _write_json(request_path, {"schema_version": 1, **dict(request)})
        rows_path = temporary / "features.jsonl.gz"
        written = 0
        first: str | None = None
        last: str | None = None
        with _deterministic_gzip_text(rows_path) as handle:
            for row in rows:
                context = row.get("hybrid_context_features")
                control = row.get("control_features")
                if not isinstance(context, Mapping) or tuple(context) != context_feature_names:
                    raise ValueError("hybrid context feature schema or order changed")
                if not isinstance(control, Mapping) or tuple(control) != control_feature_names:
                    raise ValueError("control feature schema or order changed")
                checkpoint = str(row["checkpoint_time"])
                first = first or checkpoint
                last = checkpoint
                handle.write(
                    json.dumps(dict(row), allow_nan=False, separators=(",", ":")) + "\n"
                )
                written += 1
        if written == 0:
            raise ValueError("paired hybrid feature dataset contains no rows")
        if written != stats.counts["rows_written"]:
            raise ValueError("hybrid feature writer and generator row counts differ")
        quality = _quality_report(
            dataset_id=dataset_id,
            written=written,
            stats=stats,
            control_feature_names=control_feature_names,
            context_feature_names=context_feature_names,
        )
        quality_path = temporary / "quality_report.json"
        _write_json(quality_path, quality)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_paired_hybrid_feature_dataset",
            "dataset_id": dataset_id,
            "status": quality["status"],
            "row_count": written,
            "trading_date_count": len(stats.trading_dates),
            "first_checkpoint_time": first,
            "last_checkpoint_time": last,
            "control_feature_names": list(control_feature_names),
            "hybrid_context_feature_names": list(context_feature_names),
            "treatment_feature_count": len(control_feature_names)
            + len(context_feature_names),
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(quality_path),
            "files": {
                "features": {
                    "path": rows_path.name,
                    "sha256": _sha256(rows_path),
                    "compressed_bytes": rows_path.stat().st_size,
                }
            },
            "paired_control_treatment_same_checkpoints": True,
            "market_price_values_opened": True,
            "macro_observation_values_opened": True,
            "feature_values_built": True,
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


def load_paired_hybrid_feature_dataset(path: Path) -> dict[str, Any]:
    """Verify immutable files and safety flags without opening feature rows."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_paired_hybrid_feature_dataset":
        raise ValueError("unsupported paired hybrid feature dataset")
    if _sha256(root / "request.json") != manifest.get("request_sha256"):
        raise ValueError("paired hybrid feature request hash mismatch")
    if _sha256(root / "quality_report.json") != manifest.get(
        "quality_report_sha256"
    ):
        raise ValueError("paired hybrid feature quality hash mismatch")
    record = manifest["files"]["features"]
    if _sha256(root / str(record["path"])) != record["sha256"]:
        raise ValueError("paired hybrid feature row hash mismatch")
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
            raise ValueError(f"unsafe paired hybrid feature flag: {key}")
    return manifest


def iter_verified_paired_hybrid_rows(path: Path) -> Iterator[dict[str, Any]]:
    """Verify and stream paired rows without loading the large artifact in memory."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = load_paired_hybrid_feature_dataset(root)
    record = manifest["files"]["features"]
    rows_path = root / _safe_relative(record["path"])
    seen = 0
    previous: str | None = None
    with gzip.open(rows_path, "rt", encoding="utf-8") as handle:
        for raw in handle:
            if not raw.strip():
                continue
            row = json.loads(raw)
            checkpoint = str(row["checkpoint_time"])
            # A streaming future-path join is only safe when checkpoint order
            # cannot move backwards or silently duplicate a target.
            if previous is not None and checkpoint <= previous:
                raise ValueError("paired hybrid rows are not strictly chronological")
            previous = checkpoint
            seen += 1
            yield row
    if seen != int(manifest["row_count"]):
        raise ValueError("paired hybrid feature row count mismatch")


def _iter_context_files(paths: list[Path]) -> Iterator[ContextBar]:
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for raw in handle:
                if not raw.strip():
                    continue
                row = json.loads(raw)
                if row.get("complete") is not True:
                    raise ValueError("incomplete context bar entered feature source")
                yield ContextBar(
                    symbol=str(row["broker_symbol"]).upper(),
                    timeframe=str(row["timeframe"]).upper(),
                    start_time=_datetime(row["start_time"]),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    tick_volume=int(row["tick_volume"]),
                    spread_points=int(row["spread_points"]),
                )


def _quality_report(
    *,
    dataset_id: str,
    written: int,
    stats: HybridFeatureStats,
    control_feature_names: tuple[str, ...],
    context_feature_names: tuple[str, ...],
) -> dict[str, Any]:
    minimum_dates = 252
    enough_dates = len(stats.trading_dates) >= minimum_dates
    status = (
        "PAIRED_FEATURE_QUALITY_PASSED_ABLATION_LOCK_ALLOWED"
        if enough_dates
        else "PAIRED_FEATURE_QUALITY_FAILED_INSUFFICIENT_DATES"
    )
    return {
        "schema_version": 1,
        "source": "xauusd_paired_hybrid_feature_quality",
        "dataset_id": dataset_id,
        "status": status,
        "row_count": written,
        "trading_date_count": len(stats.trading_dates),
        "minimum_trading_dates": minimum_dates,
        "control_feature_count": len(control_feature_names),
        "hybrid_context_feature_count": len(context_feature_names),
        "treatment_feature_count": len(control_feature_names)
        + len(context_feature_names),
        "build_counts": dict(sorted(stats.counts.items())),
        "maximum_market_age_minutes": dict(
            sorted(stats.maximum_market_age_minutes.items())
        ),
        "maximum_macro_age_days": dict(sorted(stats.maximum_macro_age_days.items())),
        "interpretation": {
            "same_checkpoint_pairing_passed": True,
            "chronology_guard_passed": True,
            "missing_or_stale_values_are_explicit": True,
            "feature_quality_can_approve_model": False,
            "next_action": (
                "LOCK_PAIRED_ABLATION_EVALUATION_PROTOCOL"
                if enough_dates
                else "STOP_HYBRID_BRANCH_BEFORE_ABLATION"
            ),
        },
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


@contextmanager
def _deterministic_gzip_text(path: Path) -> Iterator[io.TextIOWrapper]:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
                yield text


def _safe_relative(value: object) -> Path:
    path = Path(str(value))
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("unsafe relative path in hybrid artifact")
    return path


def _datetime(value: object):
    from datetime import datetime

    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("hybrid context time must be timezone-aware")
    return parsed


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(dict(payload), allow_nan=False, indent=2, sort_keys=True) + "\n",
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
