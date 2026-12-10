"""Immutable storage for paired XAUUSD hybrid-ablation protocols."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.hybrid_ablation_protocol import (
    validate_hybrid_ablation_protocol,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SEALED = (
    "feature_rows_opened_during_lock",
    "development_targets_opened",
    "development_outcomes_opened",
    "test_opened",
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "model_selected",
    "pnl_calculated",
    "trade_plan_created",
    "shadow_mode_activated",
    "orders_enabled",
)


def write_hybrid_ablation_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Validate and atomically persist one immutable experiment rulebook."""

    validate_hybrid_ablation_protocol(protocol)
    protocol_id = str(protocol["protocol_id"])
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("hybrid ablation protocol ID contains unsupported characters")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"hybrid ablation protocol already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        protocol_path = temporary / "protocol.json"
        protocol_path.write_text(
            json.dumps(dict(protocol), allow_nan=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_hybrid_feature_ablation_protocol",
            "protocol_id": protocol_id,
            "protocol_sha256": protocol["protocol_sha256"],
            "files": {
                "protocol": {
                    "path": "protocol.json",
                    "sha256": _sha256(protocol_path),
                    "bytes": protocol_path.stat().st_size,
                }
            },
            **{key: False for key in _SEALED},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_hybrid_ablation_protocol(path: Path) -> dict[str, Any]:
    """Verify storage/content hashes and every sealed capability."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_hybrid_feature_ablation_protocol":
        raise ValueError("unsupported hybrid ablation protocol manifest")
    record = manifest.get("files", {}).get("protocol", {})
    if record.get("path") != "protocol.json":
        raise ValueError("unsafe hybrid ablation protocol path")
    protocol_path = root / "protocol.json"
    if _sha256(protocol_path) != record.get("sha256"):
        raise ValueError("hybrid ablation protocol file hash mismatch")
    protocol = _load(protocol_path)
    if protocol.get("protocol_id") != manifest.get("protocol_id"):
        raise ValueError("hybrid ablation protocol identity mismatch")
    if protocol.get("protocol_sha256") != manifest.get("protocol_sha256"):
        raise ValueError("hybrid ablation protocol manifest hash mismatch")
    validate_hybrid_ablation_protocol(protocol)
    for key in _SEALED:
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe hybrid ablation manifest flag: {key}")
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
