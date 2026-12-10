"""Immutable normalized storage for dynamic entry/continuation model rows."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "development_outcomes_opened": True,
    "microstructure_features_opened": True,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "risk_variant_selection_performed": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def write_dynamic_model_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    feature_rows: Iterable[Mapping[str, Any]],
    entry_rows: Iterable[Mapping[str, Any]],
    continuation_rows: Iterable[Mapping[str, Any]],
    report_factory: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    context_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
) -> Path:
    """Write three normalized tables, then hash the completed quality report."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("dynamic model dataset ID is invalid")
    _require_flags(request)
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"dynamic model dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        records = {
            "feature_snapshots": _write_rows(
                temporary / "feature_snapshots.jsonl.gz",
                feature_rows,
                "MODEL_FEATURE_SNAPSHOT",
            ),
            "entry_examples": _write_rows(
                temporary / "entry_examples.jsonl.gz", entry_rows, "ENTRY_MODEL_EXAMPLE"
            ),
            "continuation_examples": _write_rows(
                temporary / "continuation_examples.jsonl.gz",
                continuation_rows,
                "CONTINUATION_MODEL_EXAMPLE",
            ),
        }
        report = dict(report_factory(records))
        _require_flags(report)
        report_path = temporary / "quality_report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "source": "xauusd_dynamic_model_ready_dataset",
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(report_path),
            "context_feature_names": list(context_feature_names),
            "microstructure_feature_names": list(microstructure_feature_names),
            "files": records,
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _write_rows(
    path: Path, rows: Iterable[Mapping[str, Any]], expected_type: str
) -> dict[str, Any]:
    count = 0
    first_time: str | None = None
    last_time: str | None = None
    with _gzip_text(path) as handle:
        for row in rows:
            value = dict(row)
            if value.get("record_type") != expected_type:
                raise ValueError(f"unexpected model dataset row type: {expected_type}")
            if any("order" in str(key).lower() for key in value):
                raise ValueError("model dataset row contains an order-shaped field")
            encoded = json.dumps(value, separators=(",", ":"), allow_nan=False)
            handle.write(encoded + "\n")
            timestamp = str(
                value.get("checkpoint_time")
                or value.get("entry_time")
                or value.get("feature_checkpoint_time")
            )
            first_time = timestamp if first_time is None else min(first_time, timestamp)
            last_time = timestamp if last_time is None else max(last_time, timestamp)
            count += 1
    if count == 0:
        raise ValueError(f"dynamic model dataset has no {expected_type} rows")
    return {
        "path": path.name,
        "sha256": _sha256(path),
        "row_count": count,
        "compressed_bytes": path.stat().st_size,
        "first_time": first_time,
        "last_time": last_time,
    }


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe dynamic model dataset flag: {key}")


@contextmanager
def _gzip_text(path: Path) -> Iterator[io.TextIOWrapper]:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
                yield text


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
