"""Immutable model storage for two-sided chronological linear baselines."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.two_sided_linear import SideLinearModel

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_two_sided_linear_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[str, SideLinearModel],
    feature_names: Sequence[str],
) -> Path:
    """Write model coefficients once and reject unsafe research provenance."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("two-sided linear research ID contains unsupported characters")
    required = {
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    for payload in (request, report):
        for key, expected in required.items():
            if payload.get(key) is not expected:
                raise ValueError(f"unsafe two-sided linear artifact flag: {key}")
    if not models or not feature_names:
        raise ValueError("two-sided linear artifact requires models and features")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"two-sided linear artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        model_path = temporary / "models.npz"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        arrays: dict[str, np.ndarray] = {
            "feature_names": np.asarray(feature_names),
            "model_keys": np.asarray(sorted(models)),
        }
        for key, model in sorted(models.items()):
            arrays[f"{key}_mean"] = model.mean
            arrays[f"{key}_scale"] = model.scale
            arrays[f"{key}_net_weights"] = model.net_weights
            arrays[f"{key}_net_bias"] = np.asarray([model.net_bias])
            arrays[f"{key}_probability_weights"] = model.probability_weights
            arrays[f"{key}_probability_bias"] = np.asarray([model.probability_bias])
            arrays[f"{key}_residual_mae_ticks"] = np.asarray([model.residual_mae_ticks])
            arrays[f"{key}_training_rows"] = np.asarray([model.training_rows])
        np.savez_compressed(model_path, **arrays)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_two_sided_linear_baseline",
            "research_id": research_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
                "models": _record(model_path),
            },
            **required,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _record(path: Path) -> dict[str, object]:
    return {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }
