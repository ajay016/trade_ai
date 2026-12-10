"""Immutable storage for the dynamic model-dataset contract."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FLAGS = {
    "development_outcomes_opened": True,
    "microstructure_features_opened": True,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "risk_variant_selection_performed": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def write_dynamic_model_contract(
    *, output_root: Path, contract: Mapping[str, Any]
) -> Path:
    """Atomically persist one hash-bound non-training contract."""

    _validate(contract)
    contract_id = str(contract["contract_id"])
    target = output_root / contract_id
    if target.exists():
        raise FileExistsError(f"dynamic model contract already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        contract_path = temporary / "contract.json"
        contract_path.write_text(
            json.dumps(dict(contract), indent=2) + "\n", encoding="utf-8"
        )
        manifest = {
            "schema_version": 1,
            "source": "xauusd_dynamic_model_dataset_contract",
            "contract_id": contract_id,
            "files": {"contract": _record(contract_path)},
            **_FLAGS,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_dynamic_model_contract(path: Path) -> dict[str, Any]:
    """Verify and load a previously frozen model-dataset contract."""

    root = path if path.is_dir() else path.parent
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_dynamic_model_dataset_contract":
        raise ValueError("unexpected dynamic model contract source")
    _require_flags(manifest)
    record = manifest["files"]["contract"]
    contract_path = root / str(record["path"])
    if _sha256(contract_path) != record["sha256"]:
        raise ValueError("dynamic model contract hash mismatch")
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    _validate(contract)
    return contract


def _validate(contract: Mapping[str, Any]) -> None:
    if contract.get("source") != "xauusd_dynamic_model_dataset_contract":
        raise ValueError("dynamic model contract source is invalid")
    if not _SAFE_ID.fullmatch(str(contract.get("contract_id", ""))):
        raise ValueError("dynamic model contract ID is invalid")
    _require_flags(contract)
    context = tuple(str(value) for value in contract.get("context_feature_names", ()))
    micro = tuple(
        str(value) for value in contract.get("microstructure_feature_names", ())
    )
    if not context or len(context) != len(set(context)) or "close_price" in context:
        raise ValueError("dynamic model context feature contract is invalid")
    if not micro or len(micro) != len(set(micro)):
        raise ValueError("dynamic model microstructure feature contract is invalid")
    tasks = contract.get("tasks", {})
    if set(tasks) != {"ENTRY_PATH", "CONTINUATION_PATH"}:
        raise ValueError("dynamic model task contract is incomplete")
    if tasks["ENTRY_PATH"].get("sides") != ["LONG", "SHORT"]:
        raise ValueError("entry task must keep LONG and SHORT separate")
    if tasks["CONTINUATION_PATH"].get("recommended_action_target") is not False:
        raise ValueError("continuation task may not encode a recommended action")
    if contract.get("all_risk_variants_retained") is not True:
        raise ValueError("dynamic model contract selected a risk variant")
    content = dict(contract)
    declared = str(content.pop("contract_sha256", ""))
    calculated = hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if declared != calculated:
        raise ValueError("dynamic model contract internal hash mismatch")


def _require_flags(payload: Mapping[str, Any]) -> None:
    for key, expected in _FLAGS.items():
        if payload.get(key) is not expected:
            raise ValueError(f"unsafe dynamic model contract flag: {key}")


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
