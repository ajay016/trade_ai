"""Immutable storage for no-outcome XAUUSD information-direction decisions."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "source_metadata_opened": True,
    "prior_development_reports_opened": True,
    "source_feature_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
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


def write_information_direction_decision(
    *, output_root: Path, decision_id: str,
    request: Mapping[str, Any], report: Mapping[str, Any],
) -> Path:
    """Write one atomic decision and refuse mutation or unsafe capabilities."""

    if not _SAFE_ID.fullmatch(decision_id):
        raise ValueError("information-direction decision ID is invalid")
    _validate(request, decision_id)
    _validate(report, decision_id)
    target = output_root / decision_id
    if target.exists():
        raise FileExistsError(f"information-direction decision already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files: dict[str, Any] = {}
        for filename, payload in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(
                json.dumps(dict(payload), indent=2, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            files[filename] = _record(path)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_information_direction_decision",
            "decision_id": decision_id,
            "files": files,
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_information_direction_decision(path: Path) -> dict[str, Any]:
    """Hash-verify a decision and ensure it did not authorize model training."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_information_direction_decision":
        raise ValueError("unsupported information-direction decision")
    decision_id = str(manifest.get("decision_id", ""))
    _require_flags(manifest)
    files = manifest.get("files")
    if not isinstance(files, Mapping) or set(files) != {"request.json", "report.json"}:
        raise ValueError("information-direction manifest has unexpected files")
    for name, record in files.items():
        if not isinstance(record, Mapping):
            raise ValueError(f"information-direction {name} record is invalid")
        relative = Path(str(record.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError(f"information-direction {name} path is unsafe")
        if _sha256(root / relative) != record.get("sha256"):
            raise ValueError(f"information-direction {name} hash mismatch")
    request = _load(root / "request.json")
    report = _load(root / "report.json")
    _validate(request, decision_id)
    _validate(report, decision_id)
    if report.get("decision", {}).get("new_model_training_allowed") is not False:
        raise ValueError("information-direction decision authorized training")
    return manifest


def _validate(payload: Mapping[str, Any], decision_id: str) -> None:
    if payload.get("source") != "xauusd_information_direction_decision":
        raise ValueError("information-direction payload has wrong source")
    if payload.get("decision_id") != decision_id:
        raise ValueError("information-direction payload has wrong ID")
    _require_flags(payload)


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe information-direction flag: {key}")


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
