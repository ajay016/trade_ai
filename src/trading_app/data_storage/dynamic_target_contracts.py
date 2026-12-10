"""Immutable storage for the synthetic version-two dynamic target contract."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_dynamic_target_contract_artifact(
    *,
    output_root: Path,
    contract_id: str,
    contract: Mapping[str, Any],
    scenarios: Iterable[Mapping[str, Any]],
    report: Mapping[str, Any],
) -> Path:
    """Write a synthetic contract once and enforce its non-trading boundary."""

    if not _SAFE_ID.fullmatch(contract_id):
        raise ValueError("dynamic target contract ID contains unsupported characters")
    required = {
        "synthetic_paths_only": True,
        "real_market_data_opened": False,
        "development_outcomes_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "target_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    for payload in (contract, report):
        for key, expected in required.items():
            if payload.get(key) is not expected:
                raise ValueError(f"unsafe dynamic target contract flag: {key}")
    target = output_root / contract_id
    if target.exists():
        raise FileExistsError(f"dynamic target contract already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        contract_path = temporary / "contract.json"
        scenario_path = temporary / "synthetic_scenarios.jsonl"
        report_path = temporary / "report.json"
        contract_path.write_text(
            json.dumps(dict(contract), indent=2) + "\n", encoding="utf-8"
        )
        with scenario_path.open("w", encoding="utf-8") as handle:
            for scenario in scenarios:
                handle.write(json.dumps(dict(scenario), separators=(",", ":")) + "\n")
        report_path.write_text(json.dumps(dict(report), indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 2,
            "source": "xauusd_dynamic_target_contract_selftest",
            "contract_id": contract_id,
            "files": {
                "contract": _record(contract_path),
                "scenarios": _record(scenario_path),
                "report": _record(report_path),
            },
            **required,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def _record(path: Path) -> dict[str, object]:
    return {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }
