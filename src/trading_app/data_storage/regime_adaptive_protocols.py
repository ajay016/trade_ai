"""Immutable storage for regime-adaptive two-sided protocols."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.regime_adaptive_protocol import (
    validate_regime_adaptive_protocol,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_regime_adaptive_protocol(
    *,
    output_root: Path,
    protocol: Mapping[str, Any],
) -> Path:
    validate_regime_adaptive_protocol(protocol)
    protocol_id = str(protocol["protocol_id"])
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("regime-adaptive protocol ID is invalid")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"regime-adaptive protocol already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        protocol_path = temporary / "protocol.json"
        protocol_path.write_text(
            json.dumps(dict(protocol), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_regime_adaptive_two_sided_protocol",
            "protocol_id": protocol_id,
            "files": {"protocol": _record(protocol_path)},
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
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_regime_adaptive_protocol(path: Path) -> dict[str, Any]:
    root = path if path.is_dir() else path.parent
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_regime_adaptive_two_sided_protocol":
        raise ValueError("unexpected regime-adaptive protocol source")
    record = manifest.get("files", {}).get("protocol")
    if not isinstance(record, Mapping):
        raise ValueError("regime-adaptive protocol file record is missing")
    protocol_path = root / str(record["path"])
    if _sha256(protocol_path) != record.get("sha256"):
        raise ValueError("regime-adaptive protocol hash mismatch")
    protocol = _load(protocol_path)
    validate_regime_adaptive_protocol(protocol)
    for key in (
        "development_outcomes_opened",
        "test_opened",
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "model_selected",
        "pnl_calculated",
        "shadow_mode_activated",
        "mt5_connected",
        "orders_enabled",
    ):
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe regime-adaptive manifest flag: {key}")
    return protocol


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


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value
