"""Immutable storage for offline research diagnostic reports."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_diagnostic_report(
    *,
    output_root: Path,
    diagnostic_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
    artifact_source: str = "xauusd_fixed_barrier_geometry_continuation_audit",
) -> Path:
    """Atomically write one immutable request/report/hash bundle."""

    if not _SAFE_ID.fullmatch(diagnostic_id):
        raise ValueError("diagnostic ID contains unsupported characters")
    if artifact_source not in {
        "xauusd_fixed_barrier_geometry_continuation_audit",
        "xauusd_generation2_lifecycle_60m_robustness_audit",
        "xauusd_multitimeframe_regime_audit",
    }:
        raise ValueError("unsupported diagnostic artifact source")
    target = output_root / diagnostic_id
    if target.exists():
        raise FileExistsError(f"diagnostic report already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    # Build beside the final directory and rename once so interruption cannot
    # leave a report that looks complete but has only some of its files.
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        request_path.write_text(json.dumps(dict(request), indent=2) + "\n", encoding="utf-8")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "source": artifact_source,
            "diagnostic_id": diagnostic_id,
            "files": {
                "request": _file_record(request_path),
                "report": _file_record(report_path),
            },
            "orders_enabled": False,
            "ml_training_performed": False,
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
