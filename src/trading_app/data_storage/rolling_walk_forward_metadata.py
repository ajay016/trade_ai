"""Immutable storage for weekly rolling metadata-feasibility artifacts."""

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

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "source_feature_values_opened": True,
    "source_event_coverage_opened": True,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def write_rolling_walk_forward_metadata(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    annotations: Iterable[Mapping[str, Any]],
    references: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Write one atomic artifact and enforce the feature-only safety boundary."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("weekly rolling metadata dataset ID is invalid")
    _require_flags(request)
    _require_flags(report)
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"weekly rolling metadata already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        annotation_path = temporary / "checkpoint_annotations.jsonl.gz"
        annotation_record = _write_annotations(annotation_path, annotations)
        reference_path = temporary / "references.json"
        reference_path.write_text(
            json.dumps(dict(references), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        report_path = temporary / "report.json"
        report_path.write_text(
            json.dumps(dict(report), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_weekly_rolling_metadata_feasibility",
            "dataset_id": dataset_id,
            "files": {
                "request": _record(request_path),
                "checkpoint_annotations": annotation_record,
                "references": _record(reference_path),
                "report": _record(report_path),
            },
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_rolling_walk_forward_metadata(path: Path) -> dict[str, Any]:
    """Hash-verify every file and all target/training/execution closures."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_weekly_rolling_metadata_feasibility":
        raise ValueError("unsupported weekly rolling metadata artifact")
    _require_flags(manifest)
    for name, record in manifest["files"].items():
        if _sha256(root / str(record["path"])) != record["sha256"]:
            raise ValueError(f"weekly rolling metadata {name} hash mismatch")
    return manifest


def _write_annotations(path: Path, rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    count = 0
    with _gzip_text(path) as handle:
        for row in rows:
            value = dict(row)
            if value.get("source") != "xauusd_weekly_rolling_metadata_annotation":
                raise ValueError("unexpected weekly rolling annotation source")
            handle.write(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n")
            count += 1
    if count == 0:
        raise ValueError("weekly rolling metadata has no annotations")
    return {**_record(path), "row_count": count}


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe weekly rolling metadata flag: {key}")


@contextmanager
def _gzip_text(path: Path) -> Iterator[io.TextIOWrapper]:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
                yield text


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value
