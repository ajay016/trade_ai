"""Immutable storage for paired microstructure expected-utility experiments."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import joblib

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_microstructure_expected_utility_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[str, object],
    m1_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
) -> Path:
    """Atomically save local models, reports, and hashes.

    The models are project-created scikit-learn objects. The manifest hash is
    the guardrail: never load a joblib payload from outside this trusted local
    artifact path.
    """

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("microstructure expected-utility research ID is invalid")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(
            f"microstructure expected-utility artifact already exists: {target}"
        )
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        models_path = temporary / "models.joblib"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        joblib.dump(
            {
                "models": dict(models),
                "m1_feature_names": tuple(m1_feature_names),
                "microstructure_feature_names": tuple(microstructure_feature_names),
            },
            models_path,
            compress=3,
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_microstructure_expected_utility",
            "research_id": research_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
                "models": _record(models_path),
            },
            "development_barrier_labels_opened": True,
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
