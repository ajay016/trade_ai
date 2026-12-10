"""Immutable storage for microstructure-enriched full-path forecast rows."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import math
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping, Sequence

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SAFETY_FLAGS = (
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "pnl_calculated",
    "orders_enabled",
)


def write_calibrated_path_forecast_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    quality_report: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
    context_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
) -> Path:
    """Atomically persist one paired-sample forecast information-set dataset."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("calibrated path dataset ID is invalid")
    for payload in (request, quality_report):
        for flag in _SAFETY_FLAGS:
            if payload.get(flag) is not False:
                raise ValueError(f"unsafe calibrated path dataset flag: {flag}")
    context = tuple(str(value) for value in context_feature_names)
    micro = tuple(str(value) for value in microstructure_feature_names)
    if (
        not context
        or not micro
        or len(context) != len(set(context))
        or len(micro) != len(set(micro))
        or set(context) & set(micro)
    ):
        raise ValueError("calibrated path dataset feature inventories are invalid")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"calibrated path dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "quality_report.json"
        rows_path = temporary / "forecast_rows.jsonl.gz"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        report_path.write_text(
            json.dumps(dict(quality_report), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        row_count = 0
        first: str | None = None
        last: str | None = None
        previous: str | None = None
        expected_features = set((*context, *micro))
        with _deterministic_gzip(rows_path) as handle:
            for row in rows:
                checkpoint = str(row["checkpoint_time"])
                # Exact increasing checkpoints and a closed feature inventory
                # make the paired experiment reproducible and prevent a later
                # caller from silently adding or omitting an information field.
                if previous is not None and checkpoint <= previous:
                    raise ValueError(
                        "calibrated path dataset rows are not uniquely chronological"
                    )
                features = row.get("features")
                if not isinstance(features, Mapping) or set(features) != expected_features:
                    raise ValueError(
                        "calibrated path dataset row feature inventory changed"
                    )
                if any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(float(value))
                    for value in features.values()
                ):
                    raise ValueError(
                        "calibrated path dataset row has a non-finite feature"
                    )
                first = checkpoint if first is None else first
                last = checkpoint
                previous = checkpoint
                handle.write(json.dumps(dict(row), separators=(",", ":")) + "\n")
                row_count += 1
        if row_count == 0:
            raise ValueError("calibrated path dataset contains no joined rows")
        manifest = {
            "schema_version": 1,
            "source": "xauusd_calibrated_path_forecast_v2_dataset",
            "dataset_id": dataset_id,
            "context_feature_names": list(context),
            "microstructure_feature_names": list(micro),
            "feature_names": [*context, *micro],
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(report_path),
            "files": {
                "forecast_rows": {
                    "path": rows_path.name,
                    "sha256": _sha256(rows_path),
                    "row_count": row_count,
                    "compressed_bytes": rows_path.stat().st_size,
                    "first_checkpoint_time": first,
                    "last_checkpoint_time": last,
                }
            },
            **{flag: False for flag in _SAFETY_FLAGS},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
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
