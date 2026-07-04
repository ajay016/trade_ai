"""Immutable storage for generation-two walk-forward lifecycle models."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.lifecycle_logistic import BinaryLifecycleModel, BinaryStandardizer

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_generation2_lifecycle_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[str, BinaryLifecycleModel],
    standardizers: Mapping[str, BinaryStandardizer],
    feature_names: Sequence[str],
    artifact_source: str = "xauusd_generation2_walk_forward_lifecycle_logistic",
) -> Path:
    """Atomically persist fold-specific models, preprocessing, reports, and hashes."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("generation-two research ID contains unsupported characters")
    if set(models) != set(standardizers):
        raise ValueError("model and standardizer keys differ")
    if artifact_source not in {
        "xauusd_generation2_walk_forward_lifecycle_logistic",
        "xauusd_generation2_walk_forward_lifecycle_macro_logistic",
    }:
        raise ValueError("unsupported generation-two artifact source")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"generation-two lifecycle artifact already exists: {target}")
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
            "model_keys": np.asarray(sorted(models)),
        }
        for key in sorted(models):
            model = models[key]
            standardizer = standardizers[key]
            arrays[f"{key}_weights"] = model.weights
            arrays[f"{key}_bias"] = np.asarray([model.bias])
            arrays[f"{key}_mean"] = standardizer.mean
            arrays[f"{key}_scale"] = standardizer.scale
        np.savez_compressed(model_path, **arrays)
        manifest = {
            "schema_version": 1,
            "source": artifact_source,
            "research_id": research_id,
            "files": {
                "request": _file_record(request_path),
                "report": _file_record(report_path),
                "models": _file_record(model_path),
            },
            "orders_enabled": False,
            "ml_training_performed": True,
            "holdout_opened": False,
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
