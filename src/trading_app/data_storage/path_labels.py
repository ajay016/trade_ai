"""Immutable compressed storage for multi-horizon M1 path labels."""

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

from trading_app.research.path_labels import (
    LabelCostAssumptions,
    M1BarSeries,
    generate_horizon_path_labels,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_path_label_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    series: M1BarSeries,
    costs: LabelCostAssumptions,
    horizons: Iterable[int],
) -> Path:
    """Generate and atomically store one immutable compressed label dataset."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("label dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"path-label dataset already exists: {target}")
    selected = tuple(dict.fromkeys(horizons))
    if not selected:
        raise ValueError("at least one label horizon is required")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_payload = {"schema_version": 1, **_json_safe(dict(request))}
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps(request_payload, indent=2) + "\n",
            encoding="utf-8",
        )
        files: dict[str, dict[str, object]] = {}
        summaries = []
        for horizon in selected:
            path = temporary / f"labels_{horizon}m.jsonl.gz"
            censor_counts: Counter[str] = Counter()
            action_counts: Counter[str] = Counter()
            row_count = 0
            with _deterministic_gzip_text(path) as handle:
                for row in generate_horizon_path_labels(
                    series,
                    horizon_minutes=horizon,
                    costs=costs,
                ):
                    handle.write(json.dumps(row, separators=(",", ":")) + "\n")
                    row_count += 1
                    censor_counts[str(row["censor_reason"])] += 1
                    action_counts[str(row["best_action"])] += 1
            files[str(horizon)] = {
                "path": path.name,
                "sha256": _sha256(path),
                "compressed_bytes": path.stat().st_size,
            }
            summaries.append(
                {
                    "horizon_minutes": horizon,
                    "row_count": row_count,
                    "censor_counts": dict(sorted(censor_counts.items())),
                    "best_action_counts": dict(sorted(action_counts.items())),
                }
            )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_m1_bar_path_labels",
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "source_m1_bar_count": len(series),
            "results": summaries,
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
