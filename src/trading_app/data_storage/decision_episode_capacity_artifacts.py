"""Immutable storage for timestamp-only decision-episode capacity audits."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "source_manifest_metadata_opened": True,
    "source_timestamp_records_opened": True,
    "source_price_values_parsed": False,
    "tick_payload_records_opened": False,
    "target_values_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def write_decision_episode_capacity_artifact(
    *,
    output_root: Path,
    audit_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Write one atomic request/report pair and refuse unsafe capabilities."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("decision-episode capacity audit ID is invalid")
    _validate_payload(request, audit_id)
    _validate_payload(report, audit_id)
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"decision-episode capacity audit already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files: dict[str, Any] = {}
        for filename, payload in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(
                json.dumps(dict(payload), indent=2, sort_keys=True, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            files[filename] = {
                "path": filename,
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            }
        manifest = {
            "schema_version": 1,
            "source": "xauusd_decision_episode_capacity_audit",
            "audit_id": audit_id,
            "files": files,
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_decision_episode_capacity_artifact(
    path: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Hash-verify request/report files and all timestamp-only safety flags."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_decision_episode_capacity_audit":
        raise ValueError("unsupported decision-episode capacity manifest")
    audit_id = str(manifest.get("audit_id", ""))
    files = manifest.get("files", {})
    if set(files) != {"request.json", "report.json"}:
        raise ValueError("decision-episode capacity manifest files changed")
    for filename, record in files.items():
        if record.get("path") != filename:
            raise ValueError("unsafe decision-episode capacity file path")
        if _sha256(root / filename) != record.get("sha256"):
            raise ValueError(f"decision-episode capacity {filename} hash mismatch")
    request = _load(root / "request.json")
    report = _load(root / "report.json")
    _validate_payload(request, audit_id)
    _validate_payload(report, audit_id)
    for key, expected in _FLAGS.items():
        if manifest.get(key) is not expected:
            raise ValueError(f"unsafe decision-episode capacity flag: {key}")
    return manifest, request, report


def _validate_payload(payload: Mapping[str, Any], audit_id: str) -> None:
    if payload.get("source") != "xauusd_decision_episode_capacity_audit":
        raise ValueError("decision-episode capacity payload source is invalid")
    if payload.get("audit_id") != audit_id:
        raise ValueError("decision-episode capacity payload ID is invalid")
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe decision-episode capacity payload flag: {key}")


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
