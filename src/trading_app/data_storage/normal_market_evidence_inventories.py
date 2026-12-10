"""Immutable persistence for read-only normal-market evidence inventories."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FALSE_FLAGS = (
    "development_outcomes_opened_by_inventory",
    "test_opened",
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed_by_inventory",
    "model_selected_by_inventory",
    "pnl_calculated",
    "shadow_mode_activated",
    "mt5_connected",
    "orders_enabled",
)


def write_normal_market_evidence_inventory(
    *,
    output_root: Path,
    inventory_id: str,
    request: Mapping[str, Any],
    report: Mapping[str, Any],
) -> Path:
    """Atomically write a closed, immutable evidence inventory."""

    if not _SAFE_ID.fullmatch(inventory_id):
        raise ValueError("normal-market inventory ID contains unsupported characters")
    if (
        request.get("input_role")
        != "HASH_VERIFIED_NORMAL_MARKET_DEVELOPMENT_ARTIFACTS_ONLY"
    ):
        raise ValueError("normal-market inventory input role is unsafe")
    for payload in (request, report):
        for key in _FALSE_FLAGS:
            if payload.get(key) is not False:
                raise ValueError(f"unsafe normal-market inventory flag: {key}")
    target = output_root / inventory_id
    if target.exists():
        raise FileExistsError(f"normal-market inventory already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        files: dict[str, dict[str, object]] = {}
        for filename, value in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(
                json.dumps(dict(value), indent=2) + "\n",
                encoding="utf-8",
            )
            files[filename] = _record(path)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_normal_market_evidence_inventory",
            "inventory_id": inventory_id,
            "files": files,
            **{key: False for key in _FALSE_FLAGS},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_normal_market_evidence_inventory(path: Path) -> dict[str, Any]:
    """Verify stored inventory hashes and safety flags before returning it."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_normal_market_evidence_inventory":
        raise ValueError("unexpected normal-market inventory source")
    for key in _FALSE_FLAGS:
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe normal-market inventory manifest flag: {key}")
    files = manifest.get("files")
    if not isinstance(files, Mapping):
        raise ValueError("normal-market inventory file index is missing")
    loaded: dict[str, Any] = {"manifest": manifest}
    for filename in ("request.json", "report.json"):
        record = files.get(filename)
        if not isinstance(record, Mapping):
            raise ValueError(f"normal-market inventory is missing {filename}")
        path_value = root / filename
        if hashlib.sha256(path_value.read_bytes()).hexdigest() != record.get("sha256"):
            raise ValueError(f"normal-market inventory hash mismatch: {filename}")
        loaded[filename.removesuffix(".json")] = _load(path_value)
    return loaded


def _record(path: Path) -> dict[str, object]:
    return {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value
