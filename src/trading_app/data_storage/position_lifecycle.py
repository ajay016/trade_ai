"""Immutable compressed storage for normalized position-lifecycle rows."""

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

from trading_app.research.position_lifecycle import LifecycleBuildStats

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SPLITS = ("TRAIN", "VALIDATION", "TEST")


def write_position_lifecycle_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
    stats: LifecycleBuildStats,
) -> Path:
    """Write split files and a quality report atomically; never overwrite."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("lifecycle dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"position-lifecycle dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps({"schema_version": 1, **dict(request)}, indent=2) + "\n",
            encoding="utf-8",
        )
        paths = {split: temporary / f"{split.lower()}.jsonl.gz" for split in _SPLITS}
        row_counts: Counter[str] = Counter()
        side_counts: Counter[str] = Counter()
        stop_counts: Counter[str] = Counter()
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
                    raise ValueError(f"lifecycle row has unsafe split: {split}")
                state_time = str(row["state_checkpoint_time"])
                row_counts[split] += 1
                side_counts[f"{split}:{row['side']}"] += 1
                stop_counts[f"{split}:{row['stop_candidate_id']}"] += 1
                first_times.setdefault(split, state_time)
                last_times[split] = state_time
                handles[split].write(json.dumps(row, separators=(",", ":")) + "\n")
        quality = {
            "schema_version": 1,
            "source": "xauusd_position_lifecycle_dataset_quality",
            "dataset_id": dataset_id,
            "row_counts": dict(sorted(row_counts.items())),
            "side_counts": dict(sorted(side_counts.items())),
            "stop_candidate_counts": dict(sorted(stop_counts.items())),
            "build_counts": dict(sorted(stats.counts.items())),
            "label_counts": dict(sorted(stats.label_counts.items())),
            "censor_counts": dict(sorted(stats.censor_counts.items())),
            "interpretation_limits": [
                "M1_BID_OHLC_PLUS_RECORDED_SPREAD_APPROXIMATION",
                "OVERLAPPING_RESEARCH_POSITIONS_ARE_NOT_PORTFOLIO_PNL",
                "PROTECTIVE_STOP_TOUCHES_REQUIRE_LATER_TICK_CONFIRMATION",
                "NO_HOLDOUT_ROWS",
                "NO_MODEL_TRAINING",
            ],
            "orders_enabled": False,
            "ml_training_performed": False,
            "holdout_file_opened": False,
        }
        quality_path = temporary / "quality_report.json"
        quality_path.write_text(json.dumps(quality, indent=2) + "\n", encoding="utf-8")
        files = {
            split: {
                "path": path.name,
                "sha256": _sha256(path),
                "compressed_bytes": path.stat().st_size,
                "row_count": row_counts[split],
                "first_state_checkpoint_time": first_times.get(split),
                "last_state_checkpoint_time": last_times.get(split),
            }
            for split, path in paths.items()
        }
        manifest = {
            "schema_version": 1,
            "source": "xauusd_position_lifecycle_dataset",
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "row_count": sum(row_counts.values()),
            "split_counts": dict(sorted(row_counts.items())),
            "files": files,
            "quality_report": {
                "path": quality_path.name,
                "sha256": _sha256(quality_path),
            },
            "orders_enabled": False,
            "ml_training_performed": False,
            "holdout_file_opened": False,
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
