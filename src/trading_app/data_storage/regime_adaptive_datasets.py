"""Immutable storage for compact regime-adaptive checkpoint annotations."""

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
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def write_regime_adaptive_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    annotations: Iterable[Mapping[str, Any]],
    support_reference: Mapping[str, Any],
    quality_report: Mapping[str, Any],
) -> Path:
    """Atomically persist the adapter index and bind every file by SHA-256."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("regime-adaptive dataset ID is invalid")
    _require_flags(request)
    _require_flags(quality_report)
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"regime-adaptive dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        reference_path = temporary / "support_reference.json"
        reference_path.write_text(
            json.dumps(dict(support_reference), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        annotations_path = temporary / "checkpoint_annotations.jsonl.gz"
        annotation_record = _write_annotations(annotations_path, annotations)
        quality_path = temporary / "quality_report.json"
        quality_path.write_text(
            json.dumps(dict(quality_report), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_regime_adaptive_dataset_adapter",
            "dataset_id": dataset_id,
            "files": {
                "request": _record(request_path),
                "support_reference": _record(reference_path),
                "checkpoint_annotations": annotation_record,
                "quality_report": _record(quality_path),
            },
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_regime_adaptive_dataset(root: Path) -> dict[str, Any]:
    """Hash-verify adapter metadata before later model code may consume it."""

    folder = root if root.is_dir() else root.parent
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_regime_adaptive_dataset_adapter":
        raise ValueError("unsupported regime-adaptive dataset")
    _require_flags(manifest)
    for record in manifest["files"].values():
        path = folder / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError("regime-adaptive dataset hash mismatch")
    return manifest


def _write_annotations(
    path: Path, rows: Iterable[Mapping[str, Any]]
) -> dict[str, Any]:
    count = 0
    first_time: str | None = None
    last_time: str | None = None
    with _gzip_text(path) as handle:
        for row in rows:
            value = dict(row)
            if value.get("record_type") != "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION":
                raise ValueError("unexpected regime-adaptive annotation type")
            timestamp = str(value["feature_checkpoint_time"])
            handle.write(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n")
            first_time = timestamp if first_time is None else min(first_time, timestamp)
            last_time = timestamp if last_time is None else max(last_time, timestamp)
            count += 1
    if count == 0:
        raise ValueError("regime-adaptive dataset has no annotations")
    return {
        **_record(path),
        "row_count": count,
        "first_time": first_time,
        "last_time": last_time,
    }


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe regime-adaptive dataset flag: {key}")


@contextmanager
def _gzip_text(path: Path) -> Iterator[io.TextIOWrapper]:
    # A fixed gzip timestamp makes identical logical rows hash identically.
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
