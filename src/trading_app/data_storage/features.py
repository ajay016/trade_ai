"""Immutable compressed storage for point-in-time feature datasets."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_feature_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
    feature_names: Iterable[str],
    source: str = "xauusd_m1_checkpoint_features",
) -> Path:
    """Atomically write one immutable compressed feature dataset."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("feature dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"feature dataset already exists: {target}")
    selected_features = tuple(feature_names)
    if not selected_features:
        raise ValueError("at least one feature is required")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_payload = {"schema_version": 1, **_json_safe(dict(request))}
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps(request_payload, indent=2) + "\n",
            encoding="utf-8",
        )
        features_path = temporary / "features.jsonl.gz"
        row_count = 0
        quality_counts: Counter[str] = Counter()
        missing_reason_counts: Counter[str] = Counter()
        first_checkpoint: str | None = None
        last_checkpoint: str | None = None
        with _deterministic_gzip_text(features_path) as handle:
            for row in rows:
                checkpoint_time = str(row["checkpoint_time"])
                first_checkpoint = first_checkpoint or checkpoint_time
                last_checkpoint = checkpoint_time
                row_count += 1
                quality_counts[str(row["quality_state"])] += 1
                missing = row.get("missing_feature_reasons", {})
                if isinstance(missing, Mapping):
                    for reason, count in missing.items():
                        missing_reason_counts[str(reason)] += int(count)
                handle.write(json.dumps(row, separators=(",", ":")) + "\n")
        manifest = {
            "schema_version": 1,
            "source": source,
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "row_count": row_count,
            "first_checkpoint_time": first_checkpoint,
            "last_checkpoint_time": last_checkpoint,
            "feature_names": list(selected_features),
            "quality_counts": dict(sorted(quality_counts.items())),
            "missing_feature_reason_counts": dict(sorted(missing_reason_counts.items())),
            "files": {
                "features": {
                    "path": features_path.name,
                    "sha256": _sha256(features_path),
                    "compressed_bytes": features_path.stat().st_size,
                }
            },
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


@contextmanager
def _deterministic_gzip_text(path: Path) -> Iterator[io.TextIOWrapper]:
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


def _json_safe(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_safe(item) for item in value]
    return value
