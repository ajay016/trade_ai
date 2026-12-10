"""Immutable storage for development-only two-sided forecast datasets."""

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
_SAFETY_FLAGS = (
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "pnl_calculated",
    "orders_enabled",
)


def write_two_sided_forecast_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    quality_report: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
) -> Path:
    """Atomically write a hash-bound dataset and fail closed on unsafe flags."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("two-sided forecast dataset ID contains unsupported characters")
    for payload in (request, quality_report):
        for flag in _SAFETY_FLAGS:
            if payload.get(flag) is not False:
                raise ValueError(f"unsafe two-sided forecast dataset flag: {flag}")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"two-sided forecast dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "quality_report.json"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(
            json.dumps(dict(quality_report), indent=2) + "\n", encoding="utf-8"
        )
        labels_path = temporary / "forecast_rows.jsonl.gz"
        count = 0
        with _deterministic_gzip(labels_path) as handle:
            for row in rows:
                handle.write(json.dumps(dict(row), separators=(",", ":")) + "\n")
                count += 1
        manifest = {
            "schema_version": 1,
            "source": "xauusd_two_sided_tick_forecast_dataset",
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(report_path),
            "files": {
                "forecast_rows": {
                    "path": labels_path.name,
                    "sha256": _sha256(labels_path),
                    "row_count": count,
                    "compressed_bytes": labels_path.stat().st_size,
                }
            },
            **{flag: False for flag in _SAFETY_FLAGS},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


@contextmanager
def _deterministic_gzip(path: Path) -> Iterator[io.TextIOWrapper]:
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
