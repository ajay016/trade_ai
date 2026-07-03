"""Immutable protocol locking before prospective unseen data collection."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def build_prospective_protocol(
    walk_forward_report_path: Path,
    *,
    protocol_id: str,
    holdout_run_prefix: str,
    minimum_holdout_runs: int,
    created_at: datetime | None = None,
) -> dict[str, Any]:
    """Freeze the selected fixed rule and assumptions before new data exist."""

    if not walk_forward_report_path.is_file():
        raise ValueError(f"walk-forward report does not exist: {walk_forward_report_path}")
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("protocol_id contains unsupported characters")
    if not _SAFE_ID.fullmatch(holdout_run_prefix):
        raise ValueError("holdout_run_prefix contains unsupported characters")
    if minimum_holdout_runs <= 0:
        raise ValueError("minimum_holdout_runs must be positive")
    raw = walk_forward_report_path.read_bytes()
    try:
        source = json.loads(raw)
        if source["research_kind"] != "engineering_walk_forward_fixed_baselines":
            raise ValueError("source report is not a fixed-baseline walk-forward report")
        multi_run = source["multi_run_report"]
        walk_forward = source["walk_forward_report"]
        folds = walk_forward["folds"]
        if not folds:
            raise ValueError("walk-forward source report contains no folds")
        selected_fold = folds[-1]
        source_run_ids = tuple(str(value) for value in multi_run["source_run_ids"])
        development_cutoff = max(
            datetime.fromisoformat(str(run["requested_end"]))
            for run in multi_run["evaluations"][0]["runs"]
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid walk-forward source report: {exc}") from exc

    created = created_at or datetime.now(tz=UTC)
    if created.tzinfo is None or created.utcoffset() is None:
        raise ValueError("created_at must be timezone-aware")
    payload: dict[str, Any] = {
        "schema_version": 1,
        "protocol_id": protocol_id,
        "created_at": created.astimezone(UTC).isoformat(),
        "status": "LOCKED",
        "canonical_symbol": "XAUUSD",
        "broker_name": multi_run["broker_name"],
        "broker_server": multi_run["broker_server"],
        "broker_symbol": multi_run["broker_symbol"],
        "development_source_run_ids": list(source_run_ids),
        "development_data_cutoff": development_cutoff.isoformat(),
        "selected_fixed_baseline": selected_fold["selected_baseline"],
        "baseline_config": source["baseline_config"],
        "base_costs": source["base_costs"],
        "selection_cost_multiplier": walk_forward["config"][
            "selection_cost_multiplier"
        ],
        "development_fold_result": {
            "training_summary": selected_fold["training_summary"],
            "validation_summary": selected_fold["validation_summary"],
            "test_summary": selected_fold["test_summary"],
        },
        "holdout_run_prefix": holdout_run_prefix,
        "minimum_holdout_runs": minimum_holdout_runs,
        "holdout_must_start_after": development_cutoff.isoformat(),
        "holdout_rule_changes_allowed": False,
        "ml_training_allowed": False,
        "demo_execution_allowed": False,
        "live_trading_allowed": False,
        "commission_is_measured": False,
        "source_walk_forward_report": str(walk_forward_report_path),
        "source_walk_forward_sha256": hashlib.sha256(raw).hexdigest(),
    }
    payload["protocol_sha256"] = _payload_sha256(payload)
    return payload


def write_locked_protocol(data_dir: Path, payload: Mapping[str, Any]) -> Path:
    """Write a protocol once; existing protocol IDs are never overwritten."""

    protocol_id = str(payload.get("protocol_id", ""))
    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("protocol payload has an invalid protocol_id")
    expected_hash = payload.get("protocol_sha256")
    if expected_hash != _payload_sha256(payload):
        raise ValueError("protocol payload hash is invalid")
    path = data_dir / "research_protocols" / "xauusd" / f"{protocol_id}.json"
    if path.exists():
        raise FileExistsError(f"research protocol already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def load_and_verify_protocol(path: Path) -> dict[str, Any]:
    """Load a locked protocol and fail if its content was modified."""

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid research protocol {path}: {exc}") from exc
    if payload.get("status") != "LOCKED":
        raise ValueError("research protocol is not locked")
    if payload.get("protocol_sha256") != _payload_sha256(payload):
        raise ValueError("research protocol hash mismatch; content was modified")
    return payload


def _payload_sha256(payload: Mapping[str, Any]) -> str:
    unsigned = {key: value for key, value in payload.items() if key != "protocol_sha256"}
    encoded = json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
