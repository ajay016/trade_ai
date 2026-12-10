"""Immutable final and resumable work artifacts for hybrid ablation models."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_RESULT_FLAGS = {
    "development_outcomes_opened": True,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": True,
    "model_selected": False,
    "pnl_calculated": False,
    "trade_plan_created": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def load_or_write_work_unit(
    *,
    work_root: Path,
    unit_id: str,
    binding_sha256: str,
    report: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Read a trusted completed unit or atomically store a newly fitted one."""

    if not _SAFE_ID.fullmatch(unit_id):
        raise ValueError("hybrid ablation work-unit ID is invalid")
    path = work_root / f"{unit_id}.json"
    if path.exists():
        payload = _load(path)
        declared = str(payload.pop("checkpoint_sha256", ""))
        if declared != _content_hash(payload):
            raise ValueError(f"hybrid ablation work unit was modified: {unit_id}")
        if payload.get("binding_sha256") != binding_sha256:
            raise ValueError(f"hybrid ablation work-unit binding changed: {unit_id}")
        value = payload.get("report")
        if not isinstance(value, dict):
            raise ValueError(f"hybrid ablation work-unit report is invalid: {unit_id}")
        return value
    if report is None:
        return None
    work_root.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_hybrid_ablation_model_work_unit",
        "unit_id": unit_id,
        "binding_sha256": binding_sha256,
        "report": dict(report),
    }
    payload["checkpoint_sha256"] = _content_hash(payload)
    temporary = path.with_suffix(".json.partial")
    _write_json(temporary, payload)
    temporary.replace(path)
    return dict(report)


def write_hybrid_ablation_model_artifact(
    *,
    output_root: Path,
    research_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Atomically store the paired metrics and sealed research conclusion."""

    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("hybrid ablation research ID is invalid")
    for payload in (request, report):
        for key, expected in _RESULT_FLAGS.items():
            if payload.get(key) is not expected:
                raise ValueError(f"unsafe hybrid ablation result flag: {key}")
    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"hybrid ablation model artifact already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        report_path = temporary / "report.json"
        _write_json(request_path, request)
        _write_json(report_path, report)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_paired_hybrid_ablation_model_research",
            "research_id": research_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
            },
            "development_models_persisted": False,
            **_RESULT_FLAGS,
        }
        _write_json(temporary / "manifest.json", manifest)
        temporary.replace(target)
    return target / "manifest.json"


def load_hybrid_ablation_model_artifact(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify final report hashes and every sealed capability."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_paired_hybrid_ablation_model_research":
        raise ValueError("unsupported hybrid ablation model artifact")
    for name in ("request", "report"):
        record = manifest["files"][name]
        if _sha256(root / str(record["path"])) != record["sha256"]:
            raise ValueError(f"hybrid ablation model {name} hash mismatch")
    for key, expected in _RESULT_FLAGS.items():
        if manifest.get(key) is not expected:
            raise ValueError(f"unsafe hybrid ablation model manifest flag: {key}")
    return manifest, _load(root / str(manifest["files"]["report"]["path"]))


def binding_hash(value: Mapping[str, Any]) -> str:
    """Create the stable binding used by every resumable fit unit."""

    return _content_hash(value)


def _record(path: Path) -> dict[str, Any]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(dict(value), sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(dict(payload), allow_nan=False, indent=2, sort_keys=True) + "\n",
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
