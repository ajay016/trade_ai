"""Immutable storage for the XAUUSD end-to-end decision research reset."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.end_to_end_decision_protocol import (
    validate_end_to_end_decision_protocol,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_MANIFEST_FLAGS = {
    "source_market_rows_opened": False,
    "new_target_values_opened": False,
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


def write_end_to_end_decision_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Atomically write one hash-bound protocol and refuse overwrite."""

    validate_end_to_end_decision_protocol(protocol)
    protocol_id = str(protocol["protocol_id"])
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("end-to-end protocol ID contains unsupported characters")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"end-to-end protocol already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        protocol_path = temporary / "protocol.json"
        protocol_path.write_text(
            json.dumps(dict(protocol), indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_end_to_end_decision_research_protocol",
            "protocol_id": protocol_id,
            "protocol_sha256": protocol["protocol_sha256"],
            "files": {
                "protocol": {
                    "path": "protocol.json",
                    "sha256": _sha256(protocol_path),
                    "bytes": protocol_path.stat().st_size,
                }
            },
            **_MANIFEST_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_end_to_end_decision_protocol(path: Path) -> dict[str, Any]:
    """Verify the stored file, internal protocol hash, and all safety seals."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_end_to_end_decision_research_protocol":
        raise ValueError("unsupported end-to-end protocol manifest")
    record = manifest.get("files", {}).get("protocol", {})
    if record.get("path") != "protocol.json":
        raise ValueError("unsafe end-to-end protocol path")
    protocol_path = root / "protocol.json"
    if _sha256(protocol_path) != record.get("sha256"):
        raise ValueError("end-to-end protocol file hash mismatch")
    protocol = _load(protocol_path)
    if protocol.get("protocol_id") != manifest.get("protocol_id"):
        raise ValueError("end-to-end protocol identity mismatch")
    if protocol.get("protocol_sha256") != manifest.get("protocol_sha256"):
        raise ValueError("end-to-end protocol manifest hash mismatch")
    validate_end_to_end_decision_protocol(protocol)
    for key, expected in _MANIFEST_FLAGS.items():
        if manifest.get(key) is not expected:
            raise ValueError(f"unsafe end-to-end manifest flag: {key}")
    return protocol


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
