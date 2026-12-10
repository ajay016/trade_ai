"""Immutable storage for metadata-only MT5 futures contract inventories."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "mt5_connected": True,
    "symbol_catalog_opened": True,
    "bar_history_opened": False,
    "price_values_persisted": False,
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


def write_contract_inventory(
    *,
    output_root: Path,
    inventory_id: str,
    request: Mapping[str, Any],
    contracts: Iterable[Mapping[str, Any]],
    report: Mapping[str, Any],
) -> Path:
    """Atomically write a no-price inventory and its integrity manifest."""

    if not _SAFE_ID.fullmatch(inventory_id):
        raise ValueError("cross-asset contract inventory ID is invalid")
    rows = [dict(row) for row in contracts]
    _validate_payload(request, inventory_id)
    _validate_payload(report, inventory_id)
    _reject_prices(rows)
    target = output_root / inventory_id
    if target.exists():
        raise FileExistsError(f"cross-asset contract inventory already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        contracts_path = temporary / "contracts.jsonl"
        report_path = temporary / "report.json"
        _write_json(request_path, request)
        with contracts_path.open("w", encoding="utf-8", newline="\n") as handle:
            for row in rows:
                handle.write(json.dumps(row, allow_nan=False, sort_keys=True) + "\n")
        _write_json(report_path, report)
        files = {
            path.name: _file_record(path)
            for path in (request_path, contracts_path, report_path)
        }
        _write_json(
            temporary / "manifest.json",
            {
                "schema_version": 1,
                "source": "mt5_cross_asset_contract_inventory",
                "inventory_id": inventory_id,
                "files": files,
                **_FLAGS,
            },
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_contract_inventory(path: Path) -> dict[str, Any]:
    """Hash-verify an inventory and reassert every sealed capability."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "mt5_cross_asset_contract_inventory":
        raise ValueError("unsupported cross-asset contract inventory")
    _require_flags(manifest)
    files = manifest.get("files")
    expected = {"request.json", "contracts.jsonl", "report.json"}
    if not isinstance(files, Mapping) or set(files) != expected:
        raise ValueError("cross-asset contract inventory has unexpected files")
    for filename, record in files.items():
        if not isinstance(record, Mapping):
            raise ValueError(f"invalid contract inventory file record: {filename}")
        relative = Path(str(record.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts or relative.name != filename:
            raise ValueError(f"unsafe contract inventory path: {filename}")
        if _sha256(root / relative) != record.get("sha256"):
            raise ValueError(f"cross-asset contract inventory hash mismatch: {filename}")
    inventory_id = str(manifest.get("inventory_id", ""))
    _validate_payload(_load(root / "request.json"), inventory_id)
    _validate_payload(_load(root / "report.json"), inventory_id)
    return manifest


def _validate_payload(payload: Mapping[str, Any], inventory_id: str) -> None:
    if payload.get("source") != "mt5_cross_asset_contract_inventory":
        raise ValueError("contract inventory payload has wrong source")
    if payload.get("inventory_id") != inventory_id:
        raise ValueError("contract inventory payload has wrong ID")
    _require_flags(payload)


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe contract inventory flag: {key}")


def _reject_prices(rows: Iterable[Mapping[str, Any]]) -> None:
    forbidden = {"open", "high", "low", "close", "bid", "ask", "last"}
    for row in rows:
        if forbidden.intersection(row):
            raise ValueError("contract inventory cannot persist market prices")


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(dict(payload), indent=2, allow_nan=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _file_record(path: Path) -> dict[str, Any]:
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
