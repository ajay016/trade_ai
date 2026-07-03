"""Locked research contract joining broad M1 features to tick-accurate labels."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Mapping


def build_multifidelity_protocol(
    *,
    protocol_id: str,
    created_at: datetime,
    prospective_holdout_start: datetime,
    m1_inventory: Mapping[str, Any],
    tick_inventory: Mapping[str, Any],
    fidelity_inventory: Mapping[str, Any],
    correction_inventory: Mapping[str, Any],
    retired_protocol_inventory: Mapping[str, Any],
) -> dict[str, Any]:
    """Create the generation-two protocol without reading future HOLDOUT data."""

    created = _aware_utc(created_at, "created_at")
    holdout = _aware_utc(prospective_holdout_start, "prospective_holdout_start")
    development_end = datetime.fromisoformat(str(tick_inventory["requested_end"]))
    m1_end = datetime.fromisoformat(str(m1_inventory["requested_end"]))
    tick_start = datetime.fromisoformat(str(tick_inventory["requested_start"]))
    if m1_end != development_end:
        raise ValueError("M1 and tick development cutoffs must match")
    if not created < holdout:
        raise ValueError("prospective HOLDOUT must begin after protocol creation")
    if not development_end < holdout:
        raise ValueError("prospective HOLDOUT must begin after all development data")
    correction_end = datetime.fromisoformat(
        str(correction_inventory["development_end_exclusive"])
    )
    if correction_end > development_end:
        raise ValueError("correction dataset crosses the development cutoff")

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_multifidelity_research_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED",
        "generation": 2,
        "created_at": created.isoformat(),
        "canonical_symbol": "XAUUSD",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
        "account_pricing_type": "STANDARD",
        "boundary_reset": {
            "authorized_by_owner": True,
            "reason": (
                "PRIOR_PROTOCOL_AND_MODELS_REJECTED_AND_POST_BOUNDARY_DATA_WAS_"
                "INSPECTED_FOR_EXECUTION_FIDELITY"
            ),
            "retired_protocol": dict(retired_protocol_inventory),
            "retired_protocol_must_not_be_used_for_promotion": True,
            "all_data_before_new_holdout_is_development": True,
        },
        "source_inventory": {
            "m1": dict(m1_inventory),
            "ticks": dict(tick_inventory),
            "fidelity": dict(fidelity_inventory),
            "development_correction": dict(correction_inventory),
        },
        "chronology": {
            "m1_feature_start": str(m1_inventory["requested_start"]),
            "tick_label_start": tick_start.isoformat(),
            "development_end_exclusive": development_end.isoformat(),
            "embargo_start": development_end.isoformat(),
            "embargo_end": holdout.isoformat(),
            "prospective_holdout_start": holdout.isoformat(),
            "maximum_label_horizon_minutes": 240,
            "purge_minutes": 240,
            "embargo_minutes_minimum": 60,
        },
        "data_roles": {
            "m1_bid_history": (
                "PAST_ONLY_PRICE_FEATURES_AND_REGIME_CONTEXT_NOT_EXECUTABLE_LABEL_TRUTH"
            ),
            "recorded_bid_ask_ticks": (
                "EXECUTABLE_ENTRY_EXIT_STOP_AND_HOLD_CLOSE_LABEL_TRUTH"
            ),
            "m1_recorded_spread": (
                "FEATURE_AND_DIAGNOSTIC_ONLY_NOT_CONSTANT_ASK_RECONSTRUCTION"
            ),
            "development_correction": (
                "QUANTIFIES_LEGACY_LABEL_BIAS_AND_MUST_NOT_BE_TREATED_AS_PNL"
            ),
            "macro_context": "OPTIONAL_POINT_IN_TIME_FEATURES_AFTER_PRICE_BASELINE",
        },
        "development_validation": {
            "historical_untouched_test_claim_allowed": False,
            "reason": "ALL_PRE_HOLDOUT_DATA_HAS_BEEN_INSPECTED_DURING_RESEARCH",
            "method": "EXPANDING_MONTHLY_WALK_FORWARD_WITH_PURGE_AND_EMBARGO",
            "first_tick_training_window": {
                "start": tick_start.isoformat(),
                "end_exclusive": "2026-05-01T00:00:00+00:00",
            },
            "walk_forward_validation_windows": [
                {
                    "train_end_exclusive": "2026-05-01T00:00:00+00:00",
                    "validation_start": "2026-05-01T00:00:00+00:00",
                    "validation_end_exclusive": "2026-06-01T00:00:00+00:00",
                },
                {
                    "train_end_exclusive": "2026-06-01T00:00:00+00:00",
                    "validation_start": "2026-06-01T00:00:00+00:00",
                    "validation_end_exclusive": development_end.isoformat(),
                },
            ],
            "july_partial_window_role": "DEVELOPMENT_CALIBRATION_ONLY",
            "model_selection_must_use_development_walk_forward_only": True,
        },
        "label_contract": {
            "entry": "FIRST_EXECUTABLE_TICK_AT_OR_AFTER_DECISION_PLUS_SLIPPAGE",
            "long_exit_and_stop": "BID_TICKS",
            "short_exit_and_stop": "ASK_TICKS",
            "stop_gap": "FIRST_EXECUTABLE_TICK_BEYOND_STOP_PLUS_SLIPPAGE",
            "fixed_targets_required": False,
            "protective_stop_required": True,
            "dynamic_exit_destination": [
                "HOLD", "CLOSE", "PARTIAL_CLOSE", "TIGHTEN_STOP"
            ],
            "initial_research_actions": ["HOLD", "CLOSE"],
            "m1_only_executable_labels_forbidden": True,
            "unknown_or_missing_tick_path": "CENSOR",
        },
        "prospective_holdout": {
            "start": holdout.isoformat(),
            "minimum_completed_trading_days": 20,
            "minimum_calendar_days": 28,
            "collection_source": "ICMARKETS_STANDARD_XAUUSD_BID_ASK_TICKS",
            "may_collect_without_opening_labels": True,
            "may_inspect_operational_quality_only": True,
            "outcomes_must_remain_unopened_until_candidate_frozen": True,
            "opened": False,
        },
        "allowed_next_steps": [
            "REBUILD_FULL_APRIL_JULY_TICK_LABELS_AS_DEVELOPMENT",
            "BUILD_M1_FEATURES_AT_TICK_DECISION_CHECKPOINTS",
            "RUN_SIMPLE_PRICE_ONLY_WALK_FORWARD_BASELINES",
            "ADD_POINT_IN_TIME_MACRO_ONLY_AS_PAIRED_ABLATION",
            "COLLECT_PROSPECTIVE_HOLDOUT_TICKS_WITHOUT_LABEL_INSPECTION",
        ],
        "forbidden_until_gate": [
            "OPEN_PROSPECTIVE_HOLDOUT_OUTCOMES",
            "SHADOW_SIGNAL_PROMOTION",
            "DEMO_ORDER_EXECUTION",
            "LIVE_TRADING",
            "DEEP_LEARNING",
            "REINFORCEMENT_LEARNING",
            "BTCUSD_OR_ETHUSD_EXPANSION",
        ],
        "orders_enabled": False,
        "ml_training_performed": False,
        "holdout_opened": False,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_multifidelity_protocol(protocol)
    return protocol


def validate_multifidelity_protocol(protocol: Mapping[str, Any]) -> None:
    """Fail closed if chronology, safety flags, or the payload hash changes."""

    if protocol.get("source") != "xauusd_multifidelity_research_protocol":
        raise ValueError("unsupported multi-fidelity protocol source")
    supplied = protocol.get("protocol_sha256")
    without_hash = dict(protocol)
    without_hash.pop("protocol_sha256", None)
    if supplied != _content_hash(without_hash):
        raise ValueError("multi-fidelity protocol content hash mismatch")
    chronology = protocol["chronology"]
    development_end = datetime.fromisoformat(str(chronology["development_end_exclusive"]))
    holdout = datetime.fromisoformat(str(chronology["prospective_holdout_start"]))
    created = datetime.fromisoformat(str(protocol["created_at"]))
    if not created < holdout or not development_end < holdout:
        raise ValueError("multi-fidelity chronology is invalid")
    if protocol["prospective_holdout"].get("opened") is not False:
        raise ValueError("prospective HOLDOUT must remain unopened")
    for flag in ("orders_enabled", "ml_training_performed", "holdout_opened"):
        if protocol.get(flag) is not False:
            raise ValueError(f"unsafe protocol flag: {flag}")
    if protocol["label_contract"].get("m1_only_executable_labels_forbidden") is not True:
        raise ValueError("protocol must forbid M1-only executable labels")


def _aware_utc(value: datetime, label: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware")
    return value.astimezone(UTC)


def _content_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
