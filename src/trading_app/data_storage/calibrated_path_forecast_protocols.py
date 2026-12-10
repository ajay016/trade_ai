"""Immutable storage for calibrated path-forecast protocols."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.calibrated_path_forecast_protocol import (
    validate_calibrated_path_forecast_protocol,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_calibrated_path_forecast_protocol(
    *, output_root: Path, protocol: Mapping[str, Any]
) -> Path:
    """Validate and atomically persist one pre-training protocol."""

    validate_calibrated_path_forecast_protocol(protocol)
    protocol_id = str(protocol["protocol_id"])
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("calibrated path protocol ID is invalid")
    target = output_root / protocol_id
    if target.exists():
        raise FileExistsError(f"calibrated path protocol already exists: {target}")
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
            "source": "xauusd_calibrated_path_forecast_protocol",
            "protocol_id": protocol_id,
            "files": {"protocol": _record(protocol_path)},
            "development_outcomes_opened": True,
            "test_opened": False,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "trade_plan_created": False,
            "pnl_calculated": False,
            "shadow_mode_activated": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_calibrated_path_forecast_protocol(path: Path) -> dict[str, Any]:
    """Hash-verify and safety-check a calibrated path protocol."""

    root = path if path.is_dir() else path.parent
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_calibrated_path_forecast_protocol":
        raise ValueError("unexpected calibrated path protocol source")
    record = manifest["files"]["protocol"]
    protocol_path = root / str(record["path"])
    if _sha256(protocol_path) != record["sha256"]:
        raise ValueError("calibrated path protocol hash mismatch")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    validate_calibrated_path_forecast_protocol(protocol)
    for key in (
        "test_opened",
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "trade_plan_created",
        "pnl_calculated",
        "shadow_mode_activated",
        "orders_enabled",
    ):
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe calibrated path protocol manifest flag: {key}")
    return protocol


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
