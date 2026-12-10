"""Immutable storage for duration-aware dynamic-target protocols."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SAFE_FLAGS = {
    "development_outcomes_opened": True,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "risk_variant_selection_performed": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def write_duration_aware_target_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Validate and atomically write one non-trading protocol bundle."""

    _validate(protocol)
    protocol_id = str(protocol["protocol_id"])
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"duration-aware target protocol already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        protocol_path = temporary / "protocol.json"
        protocol_path.write_text(
            json.dumps(dict(protocol), indent=2) + "\n", encoding="utf-8"
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_duration_aware_target_protocol",
            "protocol_id": protocol_id,
            "files": {"protocol": _record(protocol_path)},
            **_SAFE_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_duration_aware_target_protocol(path: Path) -> dict[str, Any]:
    """Load a hash-bound protocol and reject any altered or unsafe bundle."""

    root = path if path.is_dir() else path.parent
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_duration_aware_target_protocol":
        raise ValueError("unexpected duration-aware target protocol source")
    for key, expected in _SAFE_FLAGS.items():
        if manifest.get(key) is not expected:
            raise ValueError(f"unsafe duration-aware protocol manifest flag: {key}")
    record = manifest["files"]["protocol"]
    protocol_path = root / str(record["path"])
    if _sha256(protocol_path) != record["sha256"]:
        raise ValueError("duration-aware target protocol hash mismatch")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    _validate(protocol)
    return protocol


def _validate(protocol: Mapping[str, Any]) -> None:
    protocol_id = str(protocol.get("protocol_id", ""))
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("duration-aware target protocol ID is invalid")
    if protocol.get("source") != "xauusd_duration_aware_target_protocol":
        raise ValueError("duration-aware target protocol source is invalid")
    for key, expected in _SAFE_FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe duration-aware protocol flag: {key}")
    probes = protocol.get("risk_boundary_probes")
    if not isinstance(probes, list) or len(probes) != 4:
        raise ValueError("duration-aware protocol must declare exactly four probes")
    expected = {
        ("h1_range_60m_x1", "h1_range_ticks", 60, 1.0),
        ("h1_range_60m_x1.5", "h1_range_ticks", 60, 1.5),
        ("h4_range_240m_x1", "h4_range_ticks", 240, 1.0),
        ("h4_range_240m_x1.5", "h4_range_ticks", 240, 1.5),
    }
    actual = {
        (
            str(value.get("probe_id")),
            str(value.get("risk_scale_field")),
            int(value.get("maximum_horizon_minutes", 0)),
            float(value.get("risk_scale_multiple", 0)),
        )
        for value in probes
    }
    if actual != expected:
        raise ValueError("duration-aware risk probe grid differs from the frozen grid")
    eligibility = protocol.get("entry_eligibility", {})
    if eligibility.get("rule") != "ICMARKETS_SAME_BROKER_LOCAL_TRADING_DATE":
        raise ValueError("duration-aware entry eligibility rule is invalid")
    if eligibility.get("comparison_horizon_minutes") != 240:
        raise ValueError("duration-aware eligibility horizon must be 240 minutes")
    content = dict(protocol)
    declared_hash = str(content.pop("protocol_sha256", ""))
    calculated = hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if declared_hash != calculated:
        raise ValueError("duration-aware protocol internal hash mismatch")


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
