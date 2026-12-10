"""Immutable storage for weekly rolling branch-closeout decisions."""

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
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def write_rolling_walk_forward_closeout(
    *,
    output_root: Path,
    closeout_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Atomically write one immutable closeout with every runtime path sealed."""

    if not _SAFE_ID.fullmatch(closeout_id):
        raise ValueError("weekly rolling closeout ID is invalid")
    _validate_payload(request, closeout_id=closeout_id, source="request")
    _validate_payload(report, closeout_id=closeout_id, source="report")
    target = output_root / closeout_id
    if target.exists():
        raise FileExistsError(f"weekly rolling closeout already exists: {target}")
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
            "source": "xauusd_weekly_rolling_branch_closeout",
            "closeout_id": closeout_id,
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


def load_rolling_walk_forward_closeout(path: Path) -> dict[str, Any]:
    """Verify the closeout files, identity, decision, and all safety closures."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_weekly_rolling_branch_closeout":
        raise ValueError("unsupported weekly rolling closeout artifact")
    closeout_id = str(manifest.get("closeout_id", ""))
    _require_flags(manifest)
    files = manifest.get("files")
    if not isinstance(files, Mapping) or set(files) != {"request", "report"}:
        raise ValueError("weekly rolling closeout manifest has unexpected files")
    for name, record in files.items():
        if not isinstance(record, Mapping):
            raise ValueError(f"weekly rolling closeout {name} record is invalid")
        relative = Path(str(record.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError(f"weekly rolling closeout {name} path is unsafe")
        path = root / relative
        if _sha256(path) != record.get("sha256"):
            raise ValueError(f"weekly rolling closeout {name} hash mismatch")
    request = _load(root / "request.json")
    report = _load(root / "report.json")
    _validate_payload(request, closeout_id=closeout_id, source="request")
    _validate_payload(report, closeout_id=closeout_id, source="report")
    if report.get("decision", {}).get("status") != "WEEKLY_ROLLING_BRANCH_CLOSED":
        raise ValueError("weekly rolling closeout decision is not closed")
    return manifest


def _validate_payload(
    payload: Mapping[str, Any], *, closeout_id: str, source: str
) -> None:
    if payload.get("source") != "xauusd_weekly_rolling_branch_closeout":
        raise ValueError(f"weekly rolling closeout {source} has wrong source")
    if payload.get("closeout_id") != closeout_id:
        raise ValueError(f"weekly rolling closeout {source} has wrong ID")
    _require_flags(payload)


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe weekly rolling closeout flag: {key}")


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
