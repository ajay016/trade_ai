"""Immutable storage for no-outcome quote-gap feasibility audits."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping


def write_gap_feasibility(
    *, output_root: Path, audit_id: str, request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    for payload in (request, report):
        for key in (
            "price_values_used", "outcome_files_opened", "holdout_file_opened",
            "prospective_outcomes_opened", "ml_training_performed", "orders_enabled",
        ):
            if payload.get(key) is not False:
                raise ValueError(f"unsafe gap-audit flag: {key}")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"quote-gap feasibility audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files = {}
        for filename, payload in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(json.dumps(dict(payload), indent=2) + "\n", encoding="utf-8")
            files[filename] = {
                "path": filename, "sha256": _sha256(path), "bytes": path.stat().st_size,
            }
        manifest = {
            "schema_version": 1,
            "source": "xauusd_multitimeframe_quote_gap_feasibility",
            "audit_id": audit_id,
            "files": files,
            "price_values_used": False,
            "outcome_files_opened": False,
            "holdout_file_opened": False,
            "prospective_outcomes_opened": False,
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
