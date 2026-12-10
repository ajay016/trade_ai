"""Immutable storage for fitted dynamic baseline research artifacts."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

import numpy as np
from numpy.typing import NDArray

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_dynamic_baseline_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    model_arrays: Mapping[str, NDArray[np.float64]],
) -> Path:
    """Atomically persist fitted models, report, hashes, and safety state."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("dynamic baseline research ID is invalid")
    _require_result_flags(request)
    _require_result_flags(report)
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"dynamic baseline artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        models_path = temporary / "models.npz"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        report_path.write_text(
            json.dumps(dict(report), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        np.savez_compressed(models_path, **model_arrays)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_dynamic_baseline_research",
            "research_id": research_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
                "models": _record(models_path),
            },
            "development_outcomes_opened": True,
            "microstructure_features_opened": True,
            "test_opened": False,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": True,
            "hyperparameter_selection_performed": True,
            "risk_variant_selection_performed": bool(
                report.get("selected_test_candidate")
            ),
            "target_approved_for_trading": False,
            "pnl_calculated": False,
            "shadow_mode_activated": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def _require_result_flags(payload: Mapping[str, Any]) -> None:
    expected = {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    for key, value in expected.items():
        if payload.get(key) is not value:
            raise ValueError(f"unsafe dynamic baseline result flag: {key}")


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
