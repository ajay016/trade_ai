"""Immutable storage for generation-two boosted entry models."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import joblib

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_generation2_entry_boosted_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[str, object],
    feature_names: Sequence[str],
) -> Path:
    """Atomically persist trusted local tree models and hash every payload."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("boosted entry research ID contains unsupported characters")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"boosted entry artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        model_path = temporary / "models.joblib"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        # Joblib is only used for models created locally and protected by the
        # manifest hash. Never load an untrusted external pickle/joblib file.
        joblib.dump(
            {"models": dict(models), "feature_names": tuple(feature_names)},
            model_path,
            compress=3,
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_generation2_walk_forward_entry_hist_gradient_boosting",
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
