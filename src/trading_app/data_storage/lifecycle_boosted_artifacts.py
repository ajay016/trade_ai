"""Immutable storage for offline lifecycle gradient-boosted tree research."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import joblib

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_lifecycle_boosted_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[int, object],
    thresholds: Mapping[int, float],
    feature_names: Sequence[str],
) -> Path:
    """Atomically persist models and hash every payload before publication."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("boosted lifecycle research ID contains unsupported characters")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"boosted lifecycle artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        model_path = temporary / "models.joblib"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        # Joblib is used only for project-created, hash-verified local models.
        # Never load an untrusted pickle/joblib payload from another source.
        joblib.dump(
            {
                "models": dict(models),
                "thresholds": dict(thresholds),
                "feature_names": tuple(feature_names),
            },
            model_path,
            compress=3,
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_lifecycle_hist_gradient_boosting_research",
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
