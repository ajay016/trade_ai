"""Immutable storage for synthetic candidate-evaluator reports."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence


def write_candidate_evaluation(
    *, output_root: Path, evaluation_id: str, request: Mapping[str, Any],
    report: Mapping[str, Any], positions: Sequence[Mapping[str, Any]],
) -> Path:
    if request.get("input_role") != "SYNTHETIC_TEST":
        raise ValueError("candidate evaluator currently accepts synthetic tests only")
    for payload in (request, report):
        for key in (
            "holdout_file_opened", "prospective_outcomes_opened",
            "ml_training_performed", "orders_enabled",
        ):
            if key in payload and payload.get(key) is not False:
                raise ValueError(f"unsafe synthetic evaluation flag: {key}")
    target = output_root / evaluation_id
    if target.exists():
        raise FileExistsError(f"candidate evaluation already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        paths = {}
        for filename, payload in (("request.json", request), ("report.json", report)):
            path = temporary / filename
            path.write_text(json.dumps(dict(payload), indent=2) + "\n", encoding="utf-8")
            paths[filename] = path
        positions_path = temporary / "positions.jsonl"
        positions_path.write_text("".join(json.dumps(dict(row)) + "\n" for row in positions), encoding="utf-8")
        paths[positions_path.name] = positions_path
        manifest = {
            "schema_version": 1,
            "source": "xauusd_multitimeframe_candidate_evaluator_selftest",
            "evaluation_id": evaluation_id,
            "files": {key: _record(path) for key, path in paths.items()},
            "input_role": "SYNTHETIC_TEST",
            "holdout_file_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        }
        (temporary / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        temporary.replace(target)
    return target / "manifest.json"


def _record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes())
    return digest.hexdigest()
