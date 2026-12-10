"""Immutable storage for dynamic-target quality audit evidence."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_REQUIRED = {
    "development_outcomes_opened": True,
    "microstructure_features_opened": True,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "risk_variant_selection_performed": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def write_dynamic_target_quality_artifact(
    *,
    output_root: Path,
    audit_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Atomically write one audit while enforcing its diagnostic boundary."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("dynamic target quality audit ID contains unsupported characters")
    for payload in (request, report):
        for key, expected in _REQUIRED.items():
            if payload.get(key) is not expected:
                raise ValueError(f"unsafe dynamic target quality flag: {key}")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"dynamic target quality audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "source": "xauusd_dynamic_target_quality_audit",
            "audit_id": audit_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
            },
            **_REQUIRED,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _record(path: Path) -> dict[str, Any]:
    return {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }
