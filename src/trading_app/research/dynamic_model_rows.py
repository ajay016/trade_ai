"""Leakage-safe row contracts for duration-aware entry and continuation models."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

ENTRY_KNOWN_GEOMETRY_FIELDS = (
    "entry_fill_ticks",
    "estimated_round_trip_cost_ticks",
    "pre_entry_volatility_ticks",
    "hard_stop_distance_ticks",
    "favorable_probe_distance_ticks",
    "adverse_probe_distance_ticks",
)
ENTRY_FUTURE_TARGET_FIELDS = (
    "mfe_ticks",
    "mae_ticks",
    "normalized_mfe",
    "normalized_mae",
    "time_to_mfe_minutes",
    "time_to_mae_minutes",
    "first_favorable_probe_minutes",
    "first_adverse_probe_minutes",
    "probe_order",
    "path_end_minutes",
    "path_end_reason",
    "hard_stop_touched",
    "fixed_horizon_close_net_ticks",
)
CONTINUATION_KNOWN_STATE_FIELDS = (
    "checkpoint_minutes",
    "immediate_executable_close_net_ticks",
    "hard_stop_headroom_ticks",
)
CONTINUATION_FUTURE_TARGET_FIELDS = (
    "remaining_max_net_ticks",
    "remaining_min_net_ticks",
    "remaining_favorable_from_now_ticks",
    "remaining_adverse_from_now_ticks",
    "normalized_remaining_favorable",
    "normalized_remaining_adverse",
    "time_to_remaining_max_minutes",
    "time_to_remaining_min_minutes",
    "first_remaining_favorable_probe_minutes",
    "first_remaining_adverse_probe_minutes",
    "remaining_probe_order",
    "path_censor_reason",
)


def build_model_feature_snapshot(
    source: Mapping[str, Any],
    microstructure: Mapping[str, Any],
    *,
    context_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
) -> dict[str, Any]:
    """Join only information available strictly at the checkpoint."""

    checkpoint = str(source["feature_checkpoint_time"])
    if microstructure.get("checkpoint_time") != checkpoint:
        raise ValueError("microstructure checkpoint differs from context checkpoint")
    if microstructure.get("latest_allowed_tick_time_exclusive") != checkpoint:
        raise ValueError("microstructure features violate checkpoint-exclusive chronology")
    context = _vector(source.get("features"), context_feature_names, "context")
    micro = _vector(
        microstructure.get("features"), microstructure_feature_names, "microstructure"
    )
    return {
        "schema_version": 1,
        "source": "xauusd_dynamic_model_feature_snapshot",
        "record_type": "MODEL_FEATURE_SNAPSHOT",
        "feature_checkpoint_time": checkpoint,
        "entry_eligible": bool(source.get("entry_eligible", True)),
        "context_features": context,
        "microstructure_features": micro,
    }


def build_entry_model_example(source: Mapping[str, Any]) -> dict[str, Any]:
    """Separate entry-time geometry from future path outcomes."""

    target = _mapping(source.get("target"), "entry target")
    known = _selected(target, ENTRY_KNOWN_GEOMETRY_FIELDS, "entry known geometry")
    future = _selected(target, ENTRY_FUTURE_TARGET_FIELDS, "entry future target")
    future["opportunity_class"] = _path_class(str(future["probe_order"]))
    return {
        "schema_version": 1,
        "source": "xauusd_dynamic_entry_model_example",
        "record_type": "ENTRY_MODEL_EXAMPLE",
        "entry_id": str(source["entry_id"]),
        "entry_time": str(source["entry_time"]),
        "feature_checkpoint_time": str(source["feature_checkpoint_time"]),
        "side": _side(source.get("side")),
        "risk_boundary_probe_id": str(source["risk_boundary_probe_id"]),
        "risk_scale_field": str(source["risk_scale_field"]),
        "maximum_horizon_minutes": int(source["maximum_horizon_minutes"]),
        "fold_roles": _fold_roles(source.get("fold_roles")),
        "known_geometry": known,
        "future_targets": future,
    }


def build_continuation_model_example(source: Mapping[str, Any]) -> dict[str, Any]:
    """Keep observable position state separate from the remaining future path."""

    target = _mapping(source.get("target"), "continuation target")
    if target.get("recommended_action") is not None:
        raise ValueError("continuation example contains a hindsight action")
    if target.get("best_exit_minute_label") is not None:
        raise ValueError("continuation example contains a best-exit action")
    known = _selected(
        target, CONTINUATION_KNOWN_STATE_FIELDS, "continuation known state"
    )
    future = _selected(
        target, CONTINUATION_FUTURE_TARGET_FIELDS, "continuation future target"
    )
    future["remaining_path_class"] = _path_class(
        str(future["remaining_probe_order"])
    )
    return {
        "schema_version": 1,
        "source": "xauusd_dynamic_continuation_model_example",
        "record_type": "CONTINUATION_MODEL_EXAMPLE",
        "entry_id": str(source["entry_id"]),
        "entry_time": str(source["entry_time"]),
        "checkpoint_time": str(source["checkpoint_time"]),
        "feature_checkpoint_time": str(source["feature_checkpoint_time"]),
        "side": _side(source.get("side")),
        "risk_boundary_probe_id": str(source["risk_boundary_probe_id"]),
        "risk_scale_field": str(source["risk_scale_field"]),
        "maximum_horizon_minutes": int(source["maximum_horizon_minutes"]),
        "fold_roles": _fold_roles(source.get("fold_roles")),
        "known_position_state": known,
        "future_targets": future,
    }


def _path_class(value: str) -> str:
    if value in {"FAVORABLE_FIRST", "FAVORABLE_ONLY"}:
        return "FAVORABLE_FIRST_OR_ONLY"
    if value in {"ADVERSE_FIRST", "ADVERSE_ONLY"}:
        return "ADVERSE_FIRST_OR_ONLY"
    if value == "NEITHER":
        return "NO_PROBE_REACHED"
    if value == "SAME_MINUTE_AMBIGUOUS":
        return "AMBIGUOUS"
    raise ValueError(f"unknown path order: {value}")


def _vector(
    value: object, names: Sequence[str], label: str
) -> dict[str, float]:
    source = _mapping(value, f"{label} features")
    return {name: _finite(source.get(name), f"{label}:{name}") for name in names}


def _selected(
    source: Mapping[str, Any], names: Sequence[str], label: str
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name in names:
        if name not in source:
            raise ValueError(f"{label} is missing {name}")
        value = source[name]
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{label} contains non-finite {name}")
        result[name] = value
    return result


def _mapping(value: object, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} is not a mapping")
    return value


def _finite(value: object, label: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} is not numeric") from exc
    if not math.isfinite(parsed):
        raise ValueError(f"{label} is not finite")
    return parsed


def _side(value: object) -> str:
    side = str(value)
    if side not in {"LONG", "SHORT"}:
        raise ValueError("model example side is invalid")
    return side


def _fold_roles(value: object) -> dict[str, str]:
    source = _mapping(value, "fold roles")
    roles = {str(key): str(role) for key, role in source.items()}
    if not roles or any(
        role not in {"TRAIN", "VALIDATION", "EXCLUDED"}
        for role in roles.values()
    ):
        raise ValueError("model example fold roles are invalid")
    return roles
