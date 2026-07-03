"""Immutable storage for trained offline research models and reports."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.research.logistic_baseline import LogisticModel, Standardizer

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_logistic_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    model: LogisticModel,
    standardizer: Standardizer,
    feature_names: Sequence[str],
    candidate_ids: Sequence[str],
    trade_probability_threshold: float,
) -> Path:
    """Atomically store one immutable logistic model and audit report."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("research ID contains unsupported characters")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"logistic research artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    # Build every file in a sibling temporary directory, then rename the whole
    # directory once. A crash cannot leave a half-written final artifact.
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        model_path = temporary / "model.npz"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        np.savez_compressed(
            model_path,
            weights=model.weights,
            bias=model.bias,
            feature_mean=standardizer.mean,
            feature_scale=standardizer.scale,
            feature_names=np.asarray(feature_names),
            candidate_ids=np.asarray(candidate_ids),
            action_classes=np.asarray(("GOOD_LONG", "GOOD_SHORT", "NO_EDGE")),
            trade_probability_threshold=np.asarray([trade_probability_threshold]),
        )
        # Hash each payload so later analysis can reject accidental or manual
        # modification before loading model weights or reported results.
        manifest = {
            "schema_version": 1,
            "source": "xauusd_regularized_logistic_research",
            "research_id": research_id,
            "files": {
                "request": _file_record(request_path),
                "report": _file_record(report_path),
                "model": _file_record(model_path),
            },
            "orders_enabled": False,
            "holdout_file_opened": False,
        }
        manifest_path = temporary / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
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
