"""Immutable research rules for dynamic XAUUSD position-lifecycle labels."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Mapping

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
DEVELOPMENT_SPLITS = ("TRAIN", "VALIDATION", "TEST")


@dataclass(frozen=True, slots=True)
class PositionLifecycleProtocolConfig:
    """Small, predeclared lifecycle experiment that remains practical on a PC."""

    entry_interval_minutes: int = 60
    decision_interval_minutes: int = 5
    maximum_holding_minutes: int = 240
    utility_horizons_minutes: tuple[int, ...] = (5, 15, 60)
    stop_range_lookback_minutes: int = 60
    stop_range_multipliers: tuple[float, ...] = (1.5, 2.0)

    def __post_init__(self) -> None:
        if self.entry_interval_minutes <= 0:
            raise ValueError("entry interval must be positive")
        if self.decision_interval_minutes <= 0:
            raise ValueError("decision interval must be positive")
        if self.maximum_holding_minutes <= self.decision_interval_minutes:
            raise ValueError("maximum holding time must exceed the decision interval")
        horizons = self.utility_horizons_minutes
        if not horizons or tuple(sorted(set(horizons))) != horizons:
            raise ValueError("utility horizons must be unique and increasing")
        if any(
            horizon <= 0 or horizon > self.maximum_holding_minutes
            for horizon in horizons
        ):
            raise ValueError("utility horizons must be inside the holding boundary")
        if any(horizon % self.decision_interval_minutes for horizon in horizons):
            raise ValueError("utility horizons must align with decision checkpoints")
        if self.stop_range_lookback_minutes <= 0:
            raise ValueError("stop range lookback must be positive")
        if not self.stop_range_multipliers or any(
            not math.isfinite(value) or value <= 1 for value in self.stop_range_multipliers
        ):
            raise ValueError("stop multipliers must be finite and greater than one")


def build_position_lifecycle_protocol(
    geometry_audit: Path,
    *,
    protocol_id: str,
    config: PositionLifecycleProtocolConfig | None = None,
    created_at: datetime | None = None,
) -> dict[str, Any]:
    """Bind lifecycle label rules to one verified no-HOLDOUT geometry audit."""

    if not _SAFE_ID.fullmatch(protocol_id):
        raise ValueError("protocol ID contains unsupported characters")
    selected = config or PositionLifecycleProtocolConfig()
    audit_manifest = _read_json(geometry_audit / "manifest.json")
    if audit_manifest.get("source") != "xauusd_fixed_barrier_geometry_continuation_audit":
        raise ValueError("source is not a geometry/continuation audit")
    _require_disabled(audit_manifest)
    audit_request_path = _verified_record(geometry_audit, audit_manifest, "request")
    audit_report_path = _verified_record(geometry_audit, audit_manifest, "report")
    audit_request = _read_json(audit_request_path)
    audit_report = _read_json(audit_report_path)
    _require_disabled(audit_request)
    _require_disabled(audit_report)
    if audit_request.get("holdout_file_opened") is not False:
        raise ValueError("geometry audit did not preserve HOLDOUT isolation")
    if tuple(audit_request.get("development_splits_opened", ())) != DEVELOPMENT_SPLITS:
        raise ValueError("geometry audit did not use the declared development splits")
    if int(audit_report.get("row_count", 0)) <= 0:
        raise ValueError("geometry audit contains no development rows")

    model_dataset = Path(str(audit_request["model_dataset"]))
    path_dataset = Path(str(audit_request["path_label_dataset"]))
    barrier_dataset = Path(str(audit_request["barrier_label_dataset"]))
    _verify_manifest(model_dataset, str(audit_request["model_manifest_sha256"]))
    _verify_manifest(path_dataset, str(audit_request["path_manifest_sha256"]))
    _verify_manifest(barrier_dataset, str(audit_request["barrier_manifest_sha256"]))
    model_request = _read_json(model_dataset / "request.json")
    barrier_request = _read_json(barrier_dataset / "request.json")
    _require_disabled(model_request)
    _require_disabled(barrier_request)

    tick_size = float(barrier_request["tick_size"])
    point = float(barrier_request["point"])
    tick_value = float(barrier_request["tick_value_per_lot"])
    slippage_ticks = float(barrier_request["slippage_points_per_side"]) * point / tick_size
    commission_ticks = float(barrier_request["commission_per_lot_per_side"]) / tick_value
    # A neutral band equal to one uncertain exit's slippage plus commission keeps
    # tiny price differences from becoming fake HOLD/CLOSE certainty.
    indifference_margin_ticks = math.ceil(slippage_ticks + commission_ticks)
    created = created_at or datetime.now(tz=UTC)
    if created.tzinfo is None or created.utcoffset() is None:
        raise ValueError("created_at must be timezone-aware")

    payload: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_position_lifecycle_research_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED",
        "created_at": created.astimezone(UTC).isoformat(),
        "canonical_symbol": "XAUUSD",
        "broker_name": barrier_request["broker_name"],
        "broker_server": barrier_request["broker_server"],
        "broker_symbol": barrier_request["broker_symbol"],
        "source_geometry_audit": str(geometry_audit),
        "source_geometry_manifest_sha256": _sha256(geometry_audit / "manifest.json"),
        "source_geometry_report_sha256": _sha256(audit_report_path),
        "source_model_dataset": str(model_dataset),
        "source_model_manifest_sha256": audit_request["model_manifest_sha256"],
        "source_path_label_dataset": str(path_dataset),
        "source_path_manifest_sha256": audit_request["path_manifest_sha256"],
        "source_barrier_label_dataset": str(barrier_dataset),
        "source_barrier_manifest_sha256": audit_request["barrier_manifest_sha256"],
        "development_splits": list(DEVELOPMENT_SPLITS),
        "holdout_start": model_request["boundaries"]["holdout_start"],
        "holdout_file_must_remain_unopened": True,
        "entry_cohort": {
            "rule": "FIXED_UTC_INTERVAL_MODEL_FREE",
            "interval_minutes": selected.entry_interval_minutes,
            "sides": ["LONG", "SHORT"],
            "entry_price_rule": "NEXT_CONTIGUOUS_M1_OPEN_EXECUTABLE_SIDE_APPROXIMATION",
            "long_entry_side": "ASK_APPROXIMATED_FROM_BID_PLUS_RECORDED_SPREAD",
            "short_entry_side": "BID",
            "purpose": "UNBIASED_RESEARCH_COHORT_NOT_AN_ENTRY_STRATEGY",
        },
        "position_state": {
            "decision_interval_minutes": selected.decision_interval_minutes,
            "maximum_holding_minutes": selected.maximum_holding_minutes,
            "profit_target_enabled": False,
            "position_ends_on": ["PROTECTIVE_STOP", "MAXIMUM_HOLD", "DATA_CENSOR"],
            "protective_stop_candidates": [
                {
                    "candidate_id": f"avg_range_{selected.stop_range_lookback_minutes}m_x{value:g}",
                    "past_only_range_lookback_minutes": selected.stop_range_lookback_minutes,
                    "range_multiplier": value,
                    "broker_minimum_distance_must_be_applied_later": True,
                }
                for value in selected.stop_range_multipliers
            ],
            "stop_gap_rule": "FIRST_EXECUTABLE_M1_OPEN_BEYOND_STOP_PLUS_SLIPPAGE",
            "m1_stop_touch_requires_later_tick_confirmation": True,
        },
        "state_fields": [
            "entry_time_and_side",
            "elapsed_minutes",
            "entry_and_current_past_only_market_features",
            "executable_unrealized_net_ticks",
            "mfe_and_mae_observed_so_far",
            "distance_to_protective_stop_ticks",
            "progress_since_entry_ticks",
            "spread_session_volatility_and_structure",
        ],
        "label_specification": {
            "utility_horizons_minutes": list(selected.utility_horizons_minutes),
            "close_now_utility": "EXECUTABLE_SIDE_NET_TICKS_IF_CLOSED_AT_CHECKPOINT",
            "hold_utility": (
                "EXECUTABLE_SIDE_NET_TICKS_AT_FIXED_HORIZON_OR_EARLIER_PROTECTIVE_STOP"
            ),
            "comparison": "HOLD_UTILITY_MINUS_CLOSE_NOW_UTILITY",
            "indifference_margin_ticks": indifference_margin_ticks,
            "indifference_margin_source": (
                "CEILING_OF_ONE_EXIT_SLIPPAGE_PLUS_COMMISSION_TICKS"
            ),
            "labels": {
                "HOLD_BETTER": "comparison > indifference_margin_ticks",
                "CLOSE_BETTER": "comparison < -indifference_margin_ticks",
                "INDIFFERENT": "absolute comparison <= indifference_margin_ticks",
                "CENSORED": "future comparison cannot be reproduced safely",
            },
            "separate_label_per_fixed_horizon": True,
            "hindsight_best_exit_label_forbidden": True,
            "future_mfe_may_be_diagnostic_only": True,
        },
        "cost_assumptions": {
            "point": barrier_request["point"],
            "tick_size": barrier_request["tick_size"],
            "tick_value_per_lot": barrier_request["tick_value_per_lot"],
            "slippage_points_per_side": barrier_request["slippage_points_per_side"],
            "commission_per_lot_per_side": barrier_request[
                "commission_per_lot_per_side"
            ],
            "spread_rule": "RECORDED_POINT_IN_TIME_SPREAD",
        },
        "censor_and_leakage_rules": {
            "censor_on": [
                "MISSING_CONTIGUOUS_M1_BAR",
                "UNKNOWN_EXECUTABLE_SPREAD",
                "AMBIGUOUS_OR_UNSAFE_STOP_PATH",
                "SCHEDULED_SESSION_BOUNDARY_NOT_MODELLED",
            ],
            "purge_if_label_crosses_split_boundary": True,
            "purge_if_label_crosses_maximum_hold": True,
            "normalization_must_fit_train_only": True,
            "overlapping_examples_are_not_portfolio_pnl": True,
        },
        "research_sequence": [
            "BUILD_DEVELOPMENT_LIFECYCLE_DATASET",
            "QUALITY_AND_CLASS_BALANCE_REPORT",
            "SIMPLE_HOLD_CLOSE_BASELINE",
            "NON_OVERLAPPING_REPLAY",
            "LATER_TICK_CONFIRMATION",
        ],
        "orders_enabled": False,
        "ml_training_performed": False,
        "ml_training_allowed_by_this_step": False,
        "demo_execution_allowed": False,
        "live_trading_allowed": False,
        "holdout_file_opened": False,
    }
    payload["protocol_sha256"] = protocol_sha256(payload)
    return payload


def validate_position_lifecycle_protocol(payload: Mapping[str, Any]) -> None:
    """Fail closed if a locked lifecycle protocol was edited or made unsafe."""

    if payload.get("source") != "xauusd_position_lifecycle_research_protocol":
        raise ValueError("not a position-lifecycle protocol")
    if payload.get("status") != "LOCKED":
        raise ValueError("position-lifecycle protocol is not locked")
    if payload.get("protocol_sha256") != protocol_sha256(payload):
        raise ValueError("position-lifecycle protocol hash mismatch")
    if payload.get("development_splits") != list(DEVELOPMENT_SPLITS):
        raise ValueError("position-lifecycle protocol has unsafe development splits")
    if payload.get("holdout_file_must_remain_unopened") is not True:
        raise ValueError("position-lifecycle protocol does not protect HOLDOUT")
    _require_disabled(payload)
    if payload.get("ml_training_allowed_by_this_step") is not False:
        raise ValueError("position-lifecycle protocol unexpectedly permits training")
    labels = payload.get("label_specification")
    if (
        not isinstance(labels, Mapping)
        or labels.get("hindsight_best_exit_label_forbidden") is not True
    ):
        raise ValueError("position-lifecycle protocol permits hindsight-best labels")


def protocol_sha256(payload: Mapping[str, Any]) -> str:
    unsigned = {key: value for key, value in payload.items() if key != "protocol_sha256"}
    encoded = json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _require_disabled(payload: Mapping[str, Any]) -> None:
    for key in ("orders_enabled", "ml_training_performed", "holdout_file_opened"):
        if key in payload and payload.get(key) is not False:
            raise ValueError(f"unsafe source flag: {key}")
    for key in ("demo_execution_allowed", "live_trading_allowed"):
        if key in payload and payload.get(key) is not False:
            raise ValueError(f"unsafe protocol flag: {key}")


def _verified_record(root: Path, manifest: Mapping[str, Any], name: str) -> Path:
    try:
        record = manifest["files"][name]
        path = root / str(record["path"])
        expected = str(record["sha256"])
    except (KeyError, TypeError) as exc:
        raise ValueError(f"audit manifest has no valid {name} record") from exc
    if not path.is_file() or _sha256(path) != expected:
        raise ValueError(f"audit {name} file is missing or has a hash mismatch")
    return path


def _verify_manifest(dataset: Path, expected_sha256: str) -> None:
    path = dataset / "manifest.json"
    if not path.is_file() or _sha256(path) != expected_sha256:
        raise ValueError(f"source dataset manifest is missing or changed: {dataset}")


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
