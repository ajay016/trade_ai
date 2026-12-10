"""Atomic storage for locked multi-timeframe candidate protocols."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.multitimeframe_candidate_protocol import (
    validate_multitimeframe_candidate_protocol,
)


def write_multitimeframe_candidate_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Write one immutable protocol; never overwrite rules after results exist."""

    validate_multitimeframe_candidate_protocol(protocol)
    protocol_id = str(protocol["protocol_id"])
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"multi-timeframe candidate protocol already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        protocol_path = temporary / "protocol.json"
        protocol_path.write_text(json.dumps(dict(protocol), indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "source": "xauusd_multitimeframe_candidate_protocol",
            "protocol_id": protocol_id,
            "files": {"protocol": _file_record(protocol_path)},
            "orders_enabled": False,
            "ml_training_performed": False,
            "holdout_file_opened": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_multitimeframe_candidate_protocol(path: Path) -> dict[str, Any]:
    root = path if path.is_dir() else path.parent
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    record = manifest["files"]["protocol"]
    protocol_path = root / str(record["path"])
    if _sha256(protocol_path) != record["sha256"]:
        raise ValueError("multi-timeframe candidate protocol file hash mismatch")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    validate_multitimeframe_candidate_protocol(protocol)
    return protocol


def _file_record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
