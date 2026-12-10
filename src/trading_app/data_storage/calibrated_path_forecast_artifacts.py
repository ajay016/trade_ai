"""Immutable artifacts for calibrated path-forecast research."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import joblib

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_RESULT_FLAGS = {
    "development_outcomes_opened": True,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": True,
    "trade_plan_created": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def write_calibrated_path_forecast_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[str, Any],
    feature_names: Sequence[str],
) -> Path:
    """Atomically store trusted local models, metrics, hashes, and safety flags."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("calibrated path research ID is invalid")
    for payload in (request, report):
        for key, expected in _RESULT_FLAGS.items():
            if payload.get(key) is not expected:
                raise ValueError(f"unsafe calibrated path artifact flag: {key}")
    if not models or not feature_names:
        raise ValueError("calibrated path artifact requires models and features")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"calibrated path artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        models_path = temporary / "models.joblib"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        report_path.write_text(
            json.dumps(dict(report), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        # joblib is executable serialization. Only load this local file after
        # verifying the manifest hash; never accept a model file from users.
        joblib.dump(
            {"models": dict(models), "feature_names": tuple(feature_names)},
            models_path,
            compress=3,
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_calibrated_path_forecast_research",
            "research_id": research_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
                "models": _record(models_path),
            },
            **_RESULT_FLAGS,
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
