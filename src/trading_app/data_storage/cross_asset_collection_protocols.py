"""Immutable storage for no-price cross-asset collection protocols."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.cross_asset_collection_protocol import (
    validate_cross_asset_collection_protocol,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_MANIFEST_FLAGS = {
    "source_price_values_opened": False,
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


def write_cross_asset_collection_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Atomically write one protocol and refuse mutation or ID reuse."""

    validate_cross_asset_collection_protocol(protocol)
    protocol_id = str(protocol.get("protocol_id", ""))
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("invalid cross-asset collection protocol ID")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"cross-asset collection protocol already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        protocol_path = temporary / "protocol.json"
        protocol_path.write_text(
            json.dumps(dict(protocol), indent=2, allow_nan=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_cross_asset_collection_protocol",
            "protocol_id": protocol_id,
            "files": {"protocol": _record(protocol_path)},
            **_MANIFEST_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_cross_asset_collection_protocol(path: Path) -> dict[str, Any]:
    """Hash-verify a protocol and all no-training/no-execution flags."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_cross_asset_collection_protocol":
        raise ValueError("unsupported cross-asset collection protocol manifest")
    for key, expected in _MANIFEST_FLAGS.items():
        if manifest.get(key) is not expected:
            raise ValueError(f"unsafe cross-asset protocol manifest flag: {key}")
    record = manifest.get("files", {}).get("protocol", {})
    relative = Path(str(record.get("path", "")))
    if relative != Path("protocol.json"):
        raise ValueError("unsafe cross-asset protocol path")
    protocol_path = root / relative
    if _sha256(protocol_path) != record.get("sha256"):
        raise ValueError("cross-asset collection protocol file hash mismatch")
    protocol = _load(protocol_path)
    if protocol.get("protocol_id") != manifest.get("protocol_id"):
        raise ValueError("cross-asset protocol ID mismatch")
    validate_cross_asset_collection_protocol(protocol)
    return protocol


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
