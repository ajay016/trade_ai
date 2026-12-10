"""Immutable storage for two-sided target-formulation audits."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_two_sided_target_audit_artifact(
    *,
    output_root: Path,
    audit_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Persist diagnostic evidence once without approving a replacement target."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("two-sided target audit ID contains unsupported characters")
    required = {
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "feature_selection_performed": False,
        "target_selection_performed": False,
        "target_approved": False,
        "candidate_selected": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    for payload in (request, report):
        for key, expected in required.items():
            if payload.get(key) is not expected:
                raise ValueError(f"unsafe two-sided target audit flag: {key}")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"two-sided target audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "source": "xauusd_two_sided_target_formulation_audit",
            "audit_id": audit_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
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
