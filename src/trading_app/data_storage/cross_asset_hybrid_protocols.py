"""Immutable storage for the no-price hybrid context source protocol."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.cross_asset_hybrid_protocol import (
    validate_hybrid_context_protocol,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "source_price_values_opened": False,
    "macro_observation_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "network_accessed": False,
    "orders_enabled": False,
}


def write_hybrid_context_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Write one immutable protocol after revalidating every safety boundary."""

    validate_hybrid_context_protocol(protocol)
    protocol_id = str(protocol.get("protocol_id", ""))
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("hybrid context protocol ID is invalid")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"hybrid context protocol already exists: {target}")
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
            "source": "xauusd_cross_asset_hybrid_context_protocol",
            "protocol_id": protocol_id,
            "files": {"protocol": _record(protocol_path)},
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_hybrid_context_protocol(path: Path) -> dict[str, Any]:
    """Hash-verify a protocol and its sealed no-training/no-order manifest."""

    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_cross_asset_hybrid_context_protocol":
        raise ValueError("unsupported hybrid context protocol manifest")
    for key, expected in _FLAGS.items():
        if manifest.get(key) is not expected:
            raise ValueError(f"unsafe hybrid context manifest flag: {key}")
    record = manifest.get("files", {}).get("protocol", {})
    relative = Path(str(record.get("path", "")))
    if relative != Path("protocol.json"):
        raise ValueError("unsafe hybrid context protocol path")
    protocol_path = root / relative
    if _sha256(protocol_path) != record.get("sha256"):
        raise ValueError("hybrid context protocol file hash mismatch")
    protocol = _load(protocol_path)
    if protocol.get("protocol_id") != manifest.get("protocol_id"):
        raise ValueError("hybrid context protocol ID mismatch")
    validate_hybrid_context_protocol(protocol)
    return protocol


def _record(path: Path) -> dict[str, Any]:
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
