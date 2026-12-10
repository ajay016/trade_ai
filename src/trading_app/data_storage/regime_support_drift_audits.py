"""Immutable storage for no-outcome regime support and drift diagnostics."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "source_feature_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "thresholds_changed": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def write_regime_support_drift_audit(
    *,
    output_root: Path,
    audit_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Write one atomic audit and enforce its diagnostic-only boundary."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("regime support/drift audit ID is invalid")
    _require_flags(request)
    _require_flags(report)
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"regime support/drift audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        request_path.write_text(
            json.dumps(dict(request), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        report_path.write_text(
            json.dumps(dict(report), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_regime_support_drift_audit",
            "audit_id": audit_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
            },
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_regime_support_drift_audit(path: Path) -> dict[str, Any]:
    """Verify request/report hashes and every closed capability."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_regime_support_drift_audit":
        raise ValueError("unsupported regime support/drift audit")
    _require_flags(manifest)
    for name, record in manifest["files"].items():
        if _sha256(root / str(record["path"])) != record["sha256"]:
            raise ValueError(f"regime support/drift {name} hash mismatch")
    return manifest


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe regime support/drift audit flag: {key}")


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value
