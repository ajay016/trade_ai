"""Immutable storage for joined, purged, chronological model-ready rows."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping

from trading_app.research.dataset_folds import DatasetSplit

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_model_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
    feature_names: Iterable[str],
    quality_filter_counts: Mapping[str, int],
) -> Path:
    """Atomically write one compressed file per chronological split."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("model dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"model dataset already exists: {target}")
    selected_features = tuple(feature_names)
    if not selected_features:
        raise ValueError("at least one feature is required")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps({"schema_version": 1, **_json_safe(dict(request))}, indent=2) + "\n",
            encoding="utf-8",
        )
        paths = {
            split: temporary / f"{split.value.lower()}.jsonl.gz"
            for split in DatasetSplit
        }
        counts: Counter[str] = Counter()
        candidate_counts: Counter[str] = Counter()
        target_counts: Counter[str] = Counter()
        first_times: dict[str, str] = {}
        last_times: dict[str, str] = {}
        with ExitStack() as stack:
            handles = {
                split: stack.enter_context(_deterministic_gzip_text(path))
                for split, path in paths.items()
            }
            for row in rows:
                split = DatasetSplit(str(row["split"]))
                checkpoint = str(row["checkpoint_time"])
                counts[split.value] += 1
                candidate_counts[f"{split.value}:{row['candidate_id']}"] += 1
                target_counts[f"{split.value}:{row['target_action']}"] += 1
                first_times.setdefault(split.value, checkpoint)
                last_times[split.value] = checkpoint
                handles[split].write(json.dumps(row, separators=(",", ":")) + "\n")
        files = {
            split.value: {
                "path": path.name,
                "sha256": _sha256(path),
                "compressed_bytes": path.stat().st_size,
                "row_count": counts[split.value],
                "first_checkpoint_time": first_times.get(split.value),
                "last_checkpoint_time": last_times.get(split.value),
            }
            for split, path in paths.items()
        }
        manifest = {
            "schema_version": 1,
            "source": "xauusd_model_ready_barrier_dataset",
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "row_count": sum(counts.values()),
            "split_counts": dict(sorted(counts.items())),
            "candidate_counts": dict(sorted(candidate_counts.items())),
            "target_action_counts": dict(sorted(target_counts.items())),
            "quality_filter_counts": dict(sorted(quality_filter_counts.items())),
            "feature_names": list(selected_features),
            "files": files,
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
