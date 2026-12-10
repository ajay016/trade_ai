"""Immutable storage for hybrid source protocol v2."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.hybrid_source_protocol_v2 import (
    validate_hybrid_source_protocol_v2,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_hybrid_source_protocol_v2(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Write one immutable, hash-bound v2 protocol."""

    validate_hybrid_source_protocol_v2(protocol)
    protocol_id = str(protocol["protocol_id"])
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("hybrid source protocol v2 ID contains unsupported characters")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"hybrid source protocol v2 already exists: {target}")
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
            "source": "xauusd_hybrid_source_protocol_v2",
            "protocol_id": protocol_id,
            "protocol_sha256": protocol["protocol_sha256"],
            "files": {
                "protocol": {
                    "path": "protocol.json",
                    "sha256": _sha256(protocol_path),
                    "bytes": protocol_path.stat().st_size,
                }
            },
            "feature_values_built": False,
            "source_target_values_opened": False,
            "source_outcome_tables_opened": False,
            "ml_training_performed": False,
            "pnl_calculated": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_hybrid_source_protocol_v2(path: Path) -> dict[str, Any]:
    """Verify storage hash, content hash, and sealed v2 capabilities."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_hybrid_source_protocol_v2":
        raise ValueError("unsupported hybrid source protocol v2 manifest")
    record = manifest.get("files", {}).get("protocol", {})
    if record.get("path") != "protocol.json":
        raise ValueError("unsafe hybrid source protocol v2 path")
    protocol_path = root / "protocol.json"
    if _sha256(protocol_path) != record.get("sha256"):
        raise ValueError("hybrid source protocol v2 file hash mismatch")
    protocol = _load(protocol_path)
    if protocol.get("protocol_id") != manifest.get("protocol_id"):
        raise ValueError("hybrid source protocol v2 identity mismatch")
    if protocol.get("protocol_sha256") != manifest.get("protocol_sha256"):
        raise ValueError("hybrid source protocol v2 manifest hash mismatch")
    validate_hybrid_source_protocol_v2(protocol)
    for key in (
        "feature_values_built",
        "source_target_values_opened",
        "source_outcome_tables_opened",
        "ml_training_performed",
        "pnl_calculated",
        "orders_enabled",
    ):
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe hybrid source protocol v2 manifest flag: {key}")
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
