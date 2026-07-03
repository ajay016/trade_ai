"""Immutable storage for horizon-specific lifecycle logistic baselines."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.lifecycle_logistic import (
    BinaryLifecycleModel,
    BinaryStandardizer,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_lifecycle_logistic_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[int, BinaryLifecycleModel],
    standardizers: Mapping[int, BinaryStandardizer],
    thresholds: Mapping[int, float],
    feature_names: Sequence[str],
) -> Path:
    """Atomically store three models, TRAIN preprocessing, reports, and hashes."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("lifecycle research ID contains unsupported characters")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"lifecycle research artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        model_path = temporary / "models.npz"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        arrays: dict[str, np.ndarray] = {
            "feature_names": np.asarray(feature_names),
            "horizons": np.asarray(sorted(models), dtype=np.int64),
        }
        for horizon in sorted(models):
            arrays[f"h{horizon}_weights"] = models[horizon].weights
            arrays[f"h{horizon}_bias"] = np.asarray([models[horizon].bias])
            arrays[f"h{horizon}_mean"] = standardizers[horizon].mean
            arrays[f"h{horizon}_scale"] = standardizers[horizon].scale
            arrays[f"h{horizon}_confidence_threshold"] = np.asarray(
                [thresholds[horizon]]
            )
        np.savez_compressed(model_path, **arrays)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_lifecycle_logistic_research",
            "research_id": research_id,
            "files": {
                "request": _file_record(request_path),
                "report": _file_record(report_path),
                "models": _file_record(model_path),
            },
            "orders_enabled": False,
            "ml_training_performed": True,
            "holdout_file_opened": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _file_record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
