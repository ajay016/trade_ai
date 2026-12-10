"""Frozen sample-capacity-aware replacement for the unusable PSI drift gate."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime
from typing import Any, Mapping

_PRESERVED_GATES = {
    "chronology": "UNCHANGED_FROM_ORIGINAL_REGIME_ADAPTIVE_PROTOCOL",
    "event_context": {
        "allowed": "STRICT_ASOF_NORMAL_ONLY",
        "unknown_action": "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
        "non_normal_action": "NO_TRADE_EVENT_LOCKOUT",
    },
    "fine_regime_definition": (
        "UNCHANGED_SESSION_X_FIT_H1_VOLATILITY_TERTILE_X_"
        "FIT_H1_EFFICIENCY_TERTILE"
    ),
    "minimum_unique_fit_checkpoints_per_fine_regime": 100,
    "row_support": "UNCHANGED_FINE_REGIME_FIT_P01_TO_P99",
    "outside_row_support_action": "NO_TRADE_OUTSIDE_TRAINING_SUPPORT",
    "sides_tasks_horizons_risk_probes": "UNCHANGED",
}

_REPLACEMENT_DRIFT = {
    "method_id": "SESSION_LEVEL_TRAILING_168H_FIT_QUINTILE_PSI_V1",
    "purpose": "ENTRY_ABSTENTION_DATA_QUALITY_GATE_NOT_DIRECTION_PREDICTION",
    "features": [
        "h1_range_ticks",
        "h1_efficiency_ratio",
        "h1_avg_spread_points",
        "tick_intensity_per_minute_15m",
        "mid_realized_volatility_15m",
    ],
    "grouping": "SESSION_BUCKET_ONLY",
    "session_buckets": [
        "ASIA",
        "LONDON",
        "LONDON_NEW_YORK_OVERLAP",
        "NEW_YORK",
        "OTHER",
    ],
    "reference_scope": "EACH_FOLD_FIT_ONLY_WITHIN_SESSION",
    "minimum_reference_observations_per_session": 500,
    "reference_bins": "FIT_SESSION_QUINTILES_FIVE_BINS",
    "current_scope": (
        "SAME_SESSION_ROWS_STRICTLY_BEFORE_CHECKPOINT_WITHIN_PREVIOUS_168_HOURS"
    ),
    "minimum_current_observations": 100,
    "maximum_current_age_hours": 168,
    "smoothing": {
        "method": "ADD_HALF_COUNT_TO_EACH_REFERENCE_AND_CURRENT_BIN",
        "pseudocount_per_bin": 0.5,
        "renormalize_after_smoothing": True,
        "purpose": "FINITE_LOG_RATIOS_NOT_SAMPLE_CAPACITY_SUBSTITUTE",
    },
    "measure": "POPULATION_STABILITY_INDEX",
    "feature_aggregation": "MAXIMUM_FEATURE_PSI",
    "warning_threshold": 0.10,
    "block_threshold": 0.25,
    "thresholds_changed_from_original": False,
    "states": {
        "REFERENCE_OR_NOT_EVALUATED": "FIT_OR_EXCLUDED_PURGED",
        "CAPACITY_UNKNOWN": (
            "REFERENCE_BELOW_500_OR_CURRENT_BELOW_100_OR_REQUIRED_FEATURE_MISSING"
        ),
        "OK": "MAXIMUM_PSI_NO_GREATER_THAN_0_10",
        "WARNING": "MAXIMUM_PSI_GREATER_THAN_0_10_AND_NO_GREATER_THAN_0_25",
        "BLOCK": "MAXIMUM_PSI_GREATER_THAN_0_25",
    },
    "actions": {
        "CAPACITY_UNKNOWN": "NO_TRADE_DRIFT_CAPACITY_UNKNOWN",
        "BLOCK": "NO_TRADE_REGIME_DRIFT",
        "OK": "CONTINUE_TO_OTHER_FROZEN_GATES",
        "WARNING": "CONTINUE_WITH_WARNING_AND_AUDIT_FIELD",
    },
    "checkpoint_recalculation": "DETERMINISTIC_FROM_ROWS_STRICTLY_BEFORE_CHECKPOINT",
}

_EVALUATION_RULES = {
    "one_replacement_method_only": True,
    "candidate_sweep_forbidden": True,
    "threshold_search_forbidden": True,
    "outcomes_may_not_define_capacity_grouping_window_bins_or_thresholds": True,
    "first_rerun_is_metadata_only": True,
    "first_rerun_must_report": [
        "REFERENCE_AND_CURRENT_CAPACITY_BY_FOLD_ROLE_SESSION",
        "DRIFT_STATE_COUNTS_BY_FOLD_ROLE_SESSION",
        "FEATURE_PSI_DISTRIBUTIONS_AND_MAXIMUM_DRIVERS",
        "EVENT_SUPPORT_DRIFT_COMBINED_SURVIVAL",
        "CALIBRATION_AND_VALIDATION_ELIGIBLE_ROWS",
    ],
    "minimum_rows_before_target_join": {
        "FIT_PER_FOLD_HORIZON": 500,
        "CALIBRATION_PER_FOLD_HORIZON": 500,
        "VALIDATION_PER_FOLD_HORIZON": 500,
    },
    "failure_action": (
        "CLOSE_REVISED_REGIME_ADAPTIVE_BRANCH_WITHOUT_ANOTHER_DRIFT_REDESIGN"
    ),
}

_PROHIBITIONS = [
    "DO_NOT_CHANGE_EVENT_OR_ROW_SUPPORT_GATES",
    "DO_NOT_USE_FINE_REGIME_PSI_WITH_UNDERCAPACITY_SAMPLES",
    "DO_NOT_TREAT_SMOOTHING_AS_A_REPLACEMENT_FOR_MINIMUM_SAMPLE_CAPACITY",
    "DO_NOT_SWEEP_WINDOWS_GROUPINGS_BINS_SMOOTHING_OR_THRESHOLDS",
    "DO_NOT_OPEN_TARGETS_TEST_HOLDOUT_OR_PROSPECTIVE_OUTCOMES_BEFORE_RERUN_REVIEW",
    "DO_NOT_TRAIN_SELECT_OR_PROMOTE_A_MODEL_IN_THE_FIRST_RERUN",
    "DO_NOT_CALCULATE_PNL_ENABLE_SHADOW_CONNECT_MT5_OR_ENABLE_ORDERS",
]

_FLAGS = {
    "source_feature_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "thresholds_changed": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def build_revised_regime_drift_protocol(
    *,
    protocol_id: str,
    reviewed_on: str,
    original_regime_protocol: str,
    original_regime_protocol_manifest_sha256: str,
    original_regime_protocol_sha256: str,
    evidence_backed_adapter: str,
    evidence_backed_adapter_manifest_sha256: str,
    evidence_backed_adapter_quality_sha256: str,
    capacity_audit: str,
    capacity_audit_manifest_sha256: str,
    capacity_audit_report_sha256: str,
    measured_evaluation_rows: int,
    measured_event_support_rows: int,
    measured_drift_survivors: int,
    measured_psi_rows: int,
    measured_median_current_sample: float,
    measured_maximum_current_sample: int,
) -> dict[str, Any]:
    """Freeze one capacity-aware method before another adapter is calculated."""

    if not protocol_id:
        raise ValueError("revised drift protocol ID is required")
    _aware(reviewed_on)
    expected = {
        "evaluation_rows": 18820,
        "event_support_rows": 8028,
        "drift_survivors": 0,
        "psi_rows": 13978,
        "median_current_sample": 9.0,
        "maximum_current_sample": 38,
    }
    measured = {
        "evaluation_rows": measured_evaluation_rows,
        "event_support_rows": measured_event_support_rows,
        "drift_survivors": measured_drift_survivors,
        "psi_rows": measured_psi_rows,
        "median_current_sample": float(measured_median_current_sample),
        "maximum_current_sample": measured_maximum_current_sample,
    }
    if measured != expected:
        raise ValueError("revised drift protocol diagnostic evidence changed")

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_revised_regime_drift_capacity_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_REVISED_DRIFT_ADAPTER_RERUN",
        "reviewed_on": reviewed_on,
        "canonical_symbol": "XAUUSD",
        "original_regime_protocol": original_regime_protocol,
        "original_regime_protocol_manifest_sha256": (
            original_regime_protocol_manifest_sha256
        ),
        "original_regime_protocol_sha256": original_regime_protocol_sha256,
        "evidence_backed_adapter": evidence_backed_adapter,
        "evidence_backed_adapter_manifest_sha256": (
            evidence_backed_adapter_manifest_sha256
        ),
        "evidence_backed_adapter_quality_sha256": (
            evidence_backed_adapter_quality_sha256
        ),
        "capacity_audit": capacity_audit,
        "capacity_audit_manifest_sha256": capacity_audit_manifest_sha256,
        "capacity_audit_report_sha256": capacity_audit_report_sha256,
        "diagnostic_basis": measured,
        "design_reason": (
            "ORIGINAL_FINE_REGIME_24H_DECILE_PSI_USED_1_TO_38_CURRENT_ROWS_"
            "AND_BLOCKED_ALL_EVALUATION_ROWS"
        ),
        "preserved_gates": deepcopy(_PRESERVED_GATES),
        "replacement_drift": deepcopy(_REPLACEMENT_DRIFT),
        "evaluation_rules": deepcopy(_EVALUATION_RULES),
        "prohibitions": list(_PROHIBITIONS),
        "required_next_artifact": "REVISED_DRIFT_CAPACITY_ADAPTER_RERUN_NO_TRAINING",
        "interpretation": {
            "status": "REVISED_REGIME_DRIFT_CAPACITY_RULES_LOCKED",
            "what_is_proven": (
                "ONE_SAMPLE_CAPACITY_AWARE_DRIFT_METHOD_IS_FIXED_BEFORE_RERUN"
            ),
            "what_is_not_proven": (
                "NO_CAPACITY_RESULT_TARGET_PREDICTABILITY_MODEL_ACCURACY_"
                "PROFITABILITY_OR_TRADING_APPROVAL"
            ),
            "next_action": (
                "BUILD_METADATA_ONLY_REVISED_DRIFT_ADAPTER_AND_AUDIT_"
                "CALIBRATION_VALIDATION_CAPACITY"
            ),
        },
        **_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_revised_regime_drift_protocol(protocol)
    return protocol


def validate_revised_regime_drift_protocol(protocol: Mapping[str, Any]) -> None:
    """Reject post-result weakening even if a modified protocol is rehashed."""

    if protocol.get("source") != "xauusd_revised_regime_drift_capacity_protocol":
        raise ValueError("revised drift protocol source is invalid")
    if protocol.get("status") != "LOCKED_BEFORE_REVISED_DRIFT_ADAPTER_RERUN":
        raise ValueError("revised drift protocol status is invalid")
    fixed = {
        "preserved_gates": _PRESERVED_GATES,
        "replacement_drift": _REPLACEMENT_DRIFT,
        "evaluation_rules": _EVALUATION_RULES,
        "prohibitions": _PROHIBITIONS,
    }
    for key, expected in fixed.items():
        if protocol.get(key) != expected:
            raise ValueError(f"revised drift protocol changed frozen {key}")
    expected_basis = {
        "evaluation_rows": 18820,
        "event_support_rows": 8028,
        "drift_survivors": 0,
        "psi_rows": 13978,
        "median_current_sample": 9.0,
        "maximum_current_sample": 38,
    }
    if protocol.get("diagnostic_basis") != expected_basis:
        raise ValueError("revised drift protocol diagnostic basis is invalid")
    _aware(str(protocol.get("reviewed_on")))
    for key, expected in _FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe revised drift protocol flag: {key}")
    content = dict(protocol)
    declared = str(content.pop("protocol_sha256", ""))
    if declared != _content_hash(content):
        raise ValueError("revised drift protocol internal hash mismatch")


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("revised drift timestamp must include a UTC offset")
    return parsed


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
