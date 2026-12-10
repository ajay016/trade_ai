"""Immutable storage for the XAUUSD decision-episode dataset contract."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

from trading_app.research.decision_episode_contract import (
    validate_decision_episode_contract,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SEALED = (
    "source_market_rows_opened",
    "target_values_opened",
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
)


def write_decision_episode_contract(
    *, output_root: Path, contract: Mapping[str, Any]
) -> Path:
    """Write one atomic contract and refuse mutation by overwrite."""

    validate_decision_episode_contract(contract)
    contract_id = str(contract["contract_id"])
    if not _SAFE_ID.fullmatch(contract_id):
        raise ValueError("decision-episode contract ID contains unsupported characters")
    target = output_root / contract_id
    if target.exists():
        raise FileExistsError(f"decision-episode contract already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        contract_path = temporary / "contract.json"
        contract_path.write_text(
            json.dumps(dict(contract), indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_decision_episode_dataset_contract",
            "contract_id": contract_id,
            "contract_sha256": contract["contract_sha256"],
            "files": {
                "contract": {
                    "path": "contract.json",
                    "sha256": _sha256(contract_path),
                    "bytes": contract_path.stat().st_size,
                }
            },
            **{key: False for key in _SEALED},
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_decision_episode_contract(path: Path) -> dict[str, Any]:
    """Verify the stored file, identity, content hash, and sealed capabilities."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_decision_episode_dataset_contract":
        raise ValueError("unsupported decision-episode contract manifest")
    record = manifest.get("files", {}).get("contract", {})
    if record.get("path") != "contract.json":
        raise ValueError("unsafe decision-episode contract path")
    contract_path = root / "contract.json"
    if _sha256(contract_path) != record.get("sha256"):
        raise ValueError("decision-episode contract file hash mismatch")
    contract = _load(contract_path)
    if contract.get("contract_id") != manifest.get("contract_id"):
        raise ValueError("decision-episode contract identity mismatch")
    if contract.get("contract_sha256") != manifest.get("contract_sha256"):
        raise ValueError("decision-episode contract manifest hash mismatch")
    validate_decision_episode_contract(contract)
    for key in _SEALED:
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe decision-episode manifest flag: {key}")
    return contract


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
