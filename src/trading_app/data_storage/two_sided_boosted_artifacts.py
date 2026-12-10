"""Immutable storage for bounded two-sided boosted experiments."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence

import joblib

from trading_app.research.two_sided_boosted import BoostedSideModel

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_two_sided_boosted_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    models: Mapping[str, BoostedSideModel],
    feature_names: Sequence[str],
) -> Path:
    """Atomically persist trusted local models with safety provenance."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("two-sided boosted research ID contains unsupported characters")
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
                raise ValueError(f"unsafe two-sided boosted artifact flag: {key}")
    if not models or not feature_names:
        raise ValueError("two-sided boosted artifact requires models and features")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"two-sided boosted artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        models_path = temporary / "models.joblib"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        # joblib files are executable Python serialization. The manifest hash
        # makes this a local, integrity-bound artifact; do not load untrusted files.
        joblib.dump(
            {"models": dict(models), "feature_names": tuple(feature_names)},
            models_path,
            compress=3,
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_two_sided_boosted_baseline",
            "research_id": research_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
                "models": _record(models_path),
            },
            **required,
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
