"""Immutable storage for point-in-time macro checkpoint features."""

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
from typing import Any, Iterable, Iterator, Mapping, Sequence

from trading_app.research.macro_features import MacroFeatureStats, SERIES_IDS

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SPLITS = ("TRAIN", "VALIDATION", "TEST")


def write_macro_feature_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    rows: Iterable[Mapping[str, object]],
    feature_names: Sequence[str],
    stats: MacroFeatureStats,
) -> Path:
    """Write chronological feature splits atomically without HOLDOUT."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("macro feature dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"macro feature dataset already exists: {target}")
    if not feature_names:
        raise ValueError("macro feature schema is empty")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps({"schema_version": 1, **dict(request)}, indent=2) + "\n",
            encoding="utf-8",
        )
        paths = {split: temporary / f"{split.lower()}.jsonl.gz" for split in _SPLITS}
        counts: Counter[str] = Counter()
        first_times: dict[str, str] = {}
        last_times: dict[str, str] = {}
        with ExitStack() as stack:
            handles = {
                split: stack.enter_context(_deterministic_gzip_text(path))
                for split, path in paths.items()
            }
            for row in rows:
                split = str(row["split"])
                if split not in handles:
                    raise ValueError(f"macro feature row has unsafe split: {split}")
                checkpoint = str(row["checkpoint_time"])
                counts[split] += 1
                first_times.setdefault(split, checkpoint)
                last_times[split] = checkpoint
                handles[split].write(json.dumps(row, separators=(",", ":")) + "\n")
        written = sum(counts.values())
        quality = {
            "schema_version": 1,
            "source": "xauusd_point_in_time_macro_feature_quality",
            "dataset_id": dataset_id,
            "row_counts": dict(sorted(counts.items())),
            "build_counts": dict(sorted(stats.counts.items())),
            "series_mean_age_days": {
                series_id: stats.age_sum_days[series_id] / written if written else None
                for series_id in SERIES_IDS
            },
            "series_max_age_days": {
                series_id: stats.age_max_days.get(series_id)
                for series_id in SERIES_IDS
            },
            "feature_names": list(feature_names),
            "holdout_file_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        }
        quality_path = temporary / "quality_report.json"
        quality_path.write_text(json.dumps(quality, indent=2) + "\n", encoding="utf-8")
        files = {
            split: {
                "path": path.name,
                "sha256": _sha256(path),
                "compressed_bytes": path.stat().st_size,
                "row_count": counts[split],
                "first_checkpoint_time": first_times.get(split),
                "last_checkpoint_time": last_times.get(split),
            }
            for split, path in paths.items()
        }
        manifest = {
            "schema_version": 1,
            "source": "xauusd_point_in_time_macro_features",
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "row_count": written,
            "split_counts": dict(sorted(counts.items())),
            "feature_names": list(feature_names),
            "files": files,
            "quality_report": {
                "path": quality_path.name,
                "sha256": _sha256(quality_path),
            },
            "holdout_file_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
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
