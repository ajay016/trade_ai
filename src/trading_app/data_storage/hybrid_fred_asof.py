"""Immutable storage for the hybrid FRED point-in-time coverage audit."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_hybrid_fred_asof_audit(
    *, output_root: Path, audit_id: str, request: Mapping[str, Any], report: Mapping[str, Any]
) -> Path:
    """Atomically write one report without persisting selected macro values."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("hybrid FRED audit ID contains unsupported characters")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"hybrid FRED as-of audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        _write(temporary / "request.json", {"schema_version": 1, **dict(request)})
        _write(temporary / "report.json", report)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_hybrid_fred_asof_audit",
            "audit_id": audit_id,
            "request_sha256": _sha256(temporary / "request.json"),
            "report_sha256": _sha256(temporary / "report.json"),
            "macro_observation_values_opened": True,
            "macro_observation_values_persisted_in_audit": False,
            "source_target_values_opened": False,
            "source_outcome_tables_opened": False,
            "test_opened": False,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "model_selected": False,
            "pnl_calculated": False,
            "shadow_mode_activated": False,
            "orders_enabled": False,
        }
        _write(temporary / "manifest.json", manifest)
        temporary.replace(target)
    return target / "manifest.json"


def load_hybrid_fred_asof_audit(path: Path) -> dict[str, Any]:
    """Verify hashes and sealed capabilities before returning the report."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_hybrid_fred_asof_audit":
        raise ValueError("unsupported hybrid FRED as-of audit")
    if _sha256(root / "request.json") != manifest.get("request_sha256"):
        raise ValueError("hybrid FRED audit request hash mismatch")
    if _sha256(root / "report.json") != manifest.get("report_sha256"):
        raise ValueError("hybrid FRED audit report hash mismatch")
    if manifest.get("macro_observation_values_persisted_in_audit") is not False:
        raise ValueError("hybrid FRED audit must not persist selected values")
    for key in (
        "source_target_values_opened",
        "source_outcome_tables_opened",
        "test_opened",
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "model_selected",
        "pnl_calculated",
        "shadow_mode_activated",
        "orders_enabled",
    ):
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe hybrid FRED audit flag: {key}")
    return _load(root / "report.json")


def sha256_file(path: Path) -> str:
    return _sha256(path)


def _write(path: Path, value: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(dict(value), indent=2, allow_nan=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
