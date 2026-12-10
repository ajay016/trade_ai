"""Immutable storage for the XAUUSD event-information feasibility gate."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FALSE_FLAGS = (
    "network_requests_performed",
    "source_payloads_downloaded",
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "pnl_calculated",
    "orders_enabled",
)


def write_event_data_feasibility(
    *,
    output_root: Path,
    audit_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Atomically write a hash-bound audit and reject unsafe state."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("event feasibility audit ID is invalid")
    if report.get("audit_id") != audit_id:
        raise ValueError("event feasibility report ID does not match")
    for payload in (request, report):
        for flag in _FALSE_FLAGS:
            if payload.get(flag) is not False:
                raise ValueError(f"unsafe event feasibility flag: {flag}")
    target = output_root / audit_id
    if target.exists():
        raise FileExistsError(f"event feasibility audit already exists: {target}")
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
            "source": "xauusd_event_data_feasibility_audit",
            "audit_id": audit_id,
            "files": {
                "request": _record(request_path),
                "report": _record(report_path),
            },
            **{flag: False for flag in _FALSE_FLAGS},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_event_data_feasibility(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify immutable hashes before returning the request and report."""

    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_event_data_feasibility_audit":
        raise ValueError("unsupported event feasibility artifact")
    for flag in _FALSE_FLAGS:
        if manifest.get(flag) is not False:
            raise ValueError(f"unsafe event feasibility manifest flag: {flag}")
    values: dict[str, dict[str, Any]] = {}
    for name in ("request", "report"):
        record = manifest["files"][name]
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"event feasibility {name} hash mismatch")
        values[name] = json.loads(path.read_text(encoding="utf-8"))
        for flag in _FALSE_FLAGS:
            if values[name].get(flag) is not False:
                raise ValueError(f"unsafe event feasibility {name} flag: {flag}")
    return values["request"], values["report"]


def _record(path: Path) -> dict[str, object]:
    return {
        "path": path.name,
        "sha256": _sha256(path),
        "bytes": path.stat().st_size,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
