"""Immutable storage for real version-two dynamic target datasets."""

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
_REQUIRED_FLAGS = {
    "real_market_data_opened": True,
    "development_outcomes_opened": True,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "risk_variant_selection_performed": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def write_dynamic_target_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    quality_report: Mapping[str, Any],
    feature_rows: Iterable[Mapping[str, Any]],
    entry_rows: Iterable[Mapping[str, Any]],
    continuation_rows: Iterable[Mapping[str, Any]],
    dataset_source: str = "xauusd_dynamic_target_development_dataset_v2",
    schema_version: int = 2,
) -> Path:
    """Write compressed, hash-bound tables once without selecting a policy."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("dynamic target dataset ID contains unsupported characters")
    for payload in (request, quality_report):
        for key, expected in _REQUIRED_FLAGS.items():
            if payload.get(key) is not expected:
                raise ValueError(f"unsafe dynamic target dataset flag: {key}")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"dynamic target dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        feature_path = temporary / "feature_rows.jsonl.gz"
        entry_path = temporary / "entry_targets.jsonl.gz"
        continuation_path = temporary / "continuation_targets.jsonl.gz"
        report_path = temporary / "quality_report.json"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        feature_record = _write_rows(feature_path, feature_rows, "FEATURE_SNAPSHOT")
        entry_record = _write_rows(entry_path, entry_rows, "ENTRY_TARGET")
        continuation_record = _write_rows(
            continuation_path, continuation_rows, "CONTINUATION_TARGET"
        )
        report_path.write_text(
            json.dumps(dict(quality_report), indent=2) + "\n", encoding="utf-8"
        )
        manifest = {
            "schema_version": schema_version,
            "source": dataset_source,
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(report_path),
            "files": {
                "features": feature_record,
                "entry_targets": entry_record,
                "continuation_targets": continuation_record,
            },
            **_REQUIRED_FLAGS,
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
    last_key: tuple[str, str] | None = None
    with _gzip_text(path) as handle:
        for row in rows:
            record = dict(row)
            if record.get("record_type") != expected_type:
                raise ValueError(f"unexpected dynamic target record type: {expected_type}")
            _validate_nontrading_row(record)
            timestamp = str(
                record.get("checkpoint_time")
                or record.get("entry_time")
                or record.get("feature_checkpoint_time")
            )
            key = (str(record.get("entry_time") or timestamp), timestamp)
            if last_key is not None and key < last_key:
                raise ValueError(f"{expected_type} rows are not chronological")
            first_time = timestamp if first_time is None else min(first_time, timestamp)
            last_time = timestamp if last_time is None else max(last_time, timestamp)
            last_key = key
            handle.write(json.dumps(record, separators=(",", ":")) + "\n")
            count += 1
    if count == 0:
        raise ValueError(f"dynamic target dataset has no {expected_type} rows")
    return {
        "path": path.name,
        "sha256": _sha256(path),
        "row_count": count,
        "compressed_bytes": path.stat().st_size,
        "first_time": first_time,
        "last_time": last_time,
    }


def _validate_nontrading_row(row: Mapping[str, Any]) -> None:
    if row.get("record_type") == "CONTINUATION_TARGET":
        target = row.get("target")
        if not isinstance(target, Mapping):
            raise ValueError("continuation row has no target mapping")
        if target.get("recommended_action") is not None:
            raise ValueError("continuation target contains a hindsight action")
        if target.get("best_exit_minute_label") is not None:
            raise ValueError("continuation target contains a best-exit action")
    # Dataset tables are measurements only. Any order-shaped field is a hard
    # persistence error rather than something downstream code may ignore.
    if any("order" in str(key).lower() for key in row):
        raise ValueError("dynamic target row contains an order-shaped field")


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
