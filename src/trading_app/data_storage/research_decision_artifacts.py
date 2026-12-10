"""Immutable storage for XAUUSD research-decision close-out reports."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_research_decision_artifact(
    *,
    output_root: Path,
    report_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Atomically persist a no-training, no-HOLDOUT research decision."""

    if not _SAFE_ID.fullmatch(report_id):
        raise ValueError("research-decision report ID is invalid")
    target = output_root / report_id
    if target.exists():
        raise FileExistsError(f"research-decision artifact already exists: {target}")

    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        request_path.write_text(
            json.dumps(dict(request), indent=2) + "\n", encoding="utf-8"
        )
        report_path.write_text(
            json.dumps(dict(report), indent=2) + "\n", encoding="utf-8"
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_research_decision_closeout",
            "report_id": report_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
            },
            "holdout_opened": False,
            "ml_training_performed": False,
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
