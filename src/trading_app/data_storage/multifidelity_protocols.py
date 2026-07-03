"""Atomic immutable storage for generation-two multi-fidelity protocols."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.multifidelity_protocol import validate_multifidelity_protocol

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_multifidelity_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Write one protocol bundle once and return its manifest path."""

    validate_multifidelity_protocol(protocol)
    protocol_id = str(protocol.get("protocol_id", ""))
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("invalid multi-fidelity protocol ID")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"multi-fidelity protocol already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        protocol_path = temporary / "protocol.json"
        protocol_path.write_text(
            json.dumps(dict(protocol), indent=2) + "\n", encoding="utf-8"
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_multifidelity_research_protocol",
            "protocol_id": protocol_id,
            "files": {
                "protocol": {
                    "path": protocol_path.name,
                    "sha256": _sha256(protocol_path),
                    "bytes": protocol_path.stat().st_size,
                }
            },
            "orders_enabled": False,
            "ml_training_performed": False,
            "holdout_opened": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_multifidelity_protocol(path: Path) -> dict[str, Any]:
    """Verify the bundle file hash and the protocol's internal content hash."""

    root = path if path.is_dir() else path.parent
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    record = manifest["files"]["protocol"]
    protocol_path = root / str(record["path"])
    if _sha256(protocol_path) != record["sha256"]:
        raise ValueError("multi-fidelity protocol file hash mismatch")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    validate_multifidelity_protocol(protocol)
    return protocol


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
