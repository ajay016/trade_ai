"""Immutable storage for combined baseline/prospective readiness progress."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping


def write_prospective_candidate_readiness(
    *, output_root: Path, audit_id: str, request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    for payload in (request, report):
        for key in (
            "future_outcomes_opened", "pnl_calculated", "ml_training_performed",
            "orders_enabled",
        ):
            if payload.get(key) is not False:
                raise ValueError(f"unsafe prospective readiness flag: {key}")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"prospective candidate readiness already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files = {}
        for filename, payload in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(json.dumps(dict(payload), indent=2) + "\n", encoding="utf-8")
            files[filename] = {
                "path": filename, "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            }
        manifest = {
            "schema_version": 1,
            "source": "xauusd_combined_prospective_candidate_readiness",
            "audit_id": audit_id,
            "files": files,
            "future_outcomes_opened": False,
            "pnl_calculated": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
