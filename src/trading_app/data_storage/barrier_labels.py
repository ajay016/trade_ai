"""Immutable compressed storage for first-barrier label datasets."""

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


def write_barrier_label_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
) -> Path:
    """Atomically write one immutable compressed barrier-label dataset."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("barrier-label dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"barrier-label dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps({"schema_version": 1, **_json_safe(dict(request))}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        labels_path = temporary / "barrier_labels.jsonl.gz"
        row_count = 0
        censor_counts: Counter[str] = Counter()
        long_outcomes: Counter[str] = Counter()
        short_outcomes: Counter[str] = Counter()
        best_actions: Counter[str] = Counter()
        with _deterministic_gzip_text(labels_path) as handle:
            for row in rows:
                handle.write(json.dumps(row, separators=(",", ":")) + "\n")
                row_count += 1
                censor_counts[str(row["censor_reason"])] += 1
                best_actions[str(row["best_action"])] += 1
                long_outcomes[str(row["long"]["outcome"])] += 1
                short_outcomes[str(row["short"]["outcome"])] += 1
        manifest = {
            "schema_version": 1,
            "source": "xauusd_m1_first_barrier_labels",
            "dataset_id": dataset_id,
            "request_sha256": _sha256(request_path),
            "row_count": row_count,
            "censor_counts": dict(sorted(censor_counts.items())),
            "best_action_counts": dict(sorted(best_actions.items())),
            "long_outcome_counts": dict(sorted(long_outcomes.items())),
            "short_outcome_counts": dict(sorted(short_outcomes.items())),
            "files": {
                "barrier_labels": {
                    "path": labels_path.name,
                    "sha256": _sha256(labels_path),
                    "compressed_bytes": labels_path.stat().st_size,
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
