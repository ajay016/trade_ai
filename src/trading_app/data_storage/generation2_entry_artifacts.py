"""Immutable storage for generation-two entry screening models."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.generation2_entry import EntryModel, EntryStandardizer

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_generation2_entry_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[str, EntryModel],
    standardizers: Mapping[str, EntryStandardizer],
    feature_names: Sequence[str],
) -> Path:
    """Atomically save fold/candidate entry models and their provenance."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("generation-two entry research ID contains unsupported characters")
    if set(models) != set(standardizers):
        raise ValueError("entry model and standardizer keys differ")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"generation-two entry artifact already exists: {target}")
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
            arrays[f"{key}_weights"] = models[key].weights
            arrays[f"{key}_bias"] = models[key].bias
            arrays[f"{key}_mean"] = standardizers[key].mean
            arrays[f"{key}_scale"] = standardizers[key].scale
        np.savez_compressed(model_path, **arrays)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_generation2_walk_forward_entry_logistic",
            "research_id": research_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
                "models": _record(model_path),
            },
            "holdout_opened": False,
            "ml_training_performed": True,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
