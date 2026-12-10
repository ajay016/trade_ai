"""Immutable storage for paired M1 and tick-microstructure research rows."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping, Sequence

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_microstructure_model_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
    m1_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
) -> Path:
    """Atomically write deterministic joined rows and their provenance."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("microstructure model dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"microstructure model dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "quality_report.json"
        rows_path = temporary / "rows.jsonl.gz"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        count = 0
        first: str | None = None
        last: str | None = None
        with _deterministic_gzip(rows_path) as handle:
            for row in rows:
                checkpoint = str(row["checkpoint_time"])
                first = checkpoint if first is None else first
                last = checkpoint
                handle.write(json.dumps(dict(row), separators=(",", ":")) + "\n")
                count += 1
        if count == 0:
            raise ValueError("microstructure model dataset contains no joined rows")
        manifest = {
            "schema_version": 1,
            "source": "xauusd_generation2_microstructure_model_dataset",
            "dataset_id": dataset_id,
            "m1_feature_names": list(m1_feature_names),
            "microstructure_feature_names": list(microstructure_feature_names),
            "total_feature_count": len(m1_feature_names) + len(microstructure_feature_names),
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(report_path),
            "rows": {
                "path": rows_path.name,
                "sha256": _sha256(rows_path),
                "row_count": count,
                "compressed_bytes": rows_path.stat().st_size,
                "first_checkpoint_time": first,
                "last_checkpoint_time": last,
            },
            "development_barrier_labels_opened": True,
            "lifecycle_labels_opened": False,
            "holdout_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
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
