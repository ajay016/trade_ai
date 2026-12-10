"""Frozen regime-adaptive two-sided forecast experiment protocol."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime
from typing import Any, Mapping, Sequence

SIDES = ("LONG", "SHORT")
TASKS = ("ENTRY_PATH", "ENTRY_HARD_STOP", "CONTINUATION_PATH")
HORIZONS = (60, 240)
RISK_PROBES = (
    "h1_range_60m_x1",
    "h1_range_60m_x1.5",
    "h4_range_240m_x1",
    "h4_range_240m_x1.5",
)
REQUIRED_REGIME_FEATURES = {
    "session_asia",
    "session_london",
    "session_new_york",
    "h1_range_ticks",
    "h1_efficiency_ratio",
    "h1_avg_spread_points",
    "tick_intensity_per_minute_15m",
    "mid_realized_volatility_15m",
}

_CHRONOLOGY = {
    "method": "TWO_FOLD_FIXED_WIDTH_ROLLING_WALK_FORWARD",
    "timestamp_semantics": "UTC_HALF_OPEN_INTERVALS",
    "maximum_target_horizon_minutes": 240,
    "purge_minutes_before_calibration_and_validation": 240,
    "folds": [
        {
            "fold": "fold_1",
            "fit": ["2026-04-06T02:00:00+00:00", "2026-05-01T00:00:00+00:00"],
            "calibration": [
                "2026-05-01T00:00:00+00:00",
                "2026-05-16T00:00:00+00:00",
            ],
            "validation": [
                "2026-05-16T00:00:00+00:00",
                "2026-06-01T00:00:00+00:00",
            ],
        },
        {
            "fold": "fold_2",
            "fit": ["2026-05-01T00:00:00+00:00", "2026-06-01T00:00:00+00:00"],
            "calibration": [
                "2026-06-01T00:00:00+00:00",
                "2026-06-16T00:00:00+00:00",
            ],
            "validation": [
                "2026-06-16T00:00:00+00:00",
                "2026-07-01T00:00:00+00:00",
            ],
        },
    ],
    "partial_july_from": "2026-07-01T00:00:00+00:00",
    "partial_july_role": "EXCLUDED_NOT_USED_FOR_FIT_CALIBRATION_SELECTION_OR_VALIDATION",
    "fit_rows_define_all_transforms_regimes_support_and_weights": True,
    "calibration_rows_fit_probability_calibration_only": True,
    "validation_rows_evaluate_frozen_fold_pipeline_only": True,
    "test_holdout_and_prospective_remain_sealed": True,
}

_EVENT_CONTEXT = {
    "allowed_entry_regime": "NORMAL",
    "non_normal_action": "NO_TRADE_EVENT_LOCKOUT",
    "unknown_schedule_coverage_action": "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
    "effective_schedule_must_be_known_at_checkpoint": True,
    "event_context_cannot_predict_direction": True,
    "event_context_cannot_reverse_long_short": True,
}

_REGIME_SUPPORT = {
    "definitions_fit_scope": "EACH_FOLD_FIT_ONLY",
    "regime_dimensions": {
        "session": [
            "ASIA",
            "LONDON",
            "LONDON_NEW_YORK_OVERLAP",
            "NEW_YORK",
            "OTHER",
        ],
        "h1_volatility": "FIT_TERTILES_OF_H1_RANGE_TICKS",
        "h1_efficiency": "FIT_TERTILES_OF_H1_EFFICIENCY_RATIO",
    },
    "minimum_unique_fit_checkpoints_per_regime": 100,
    "unsupported_regime_action": "NO_TRADE_OUTSIDE_TRAINING_SUPPORT",
    "row_support_features": [
        "h1_range_ticks",
        "h1_efficiency_ratio",
        "h1_avg_spread_points",
        "tick_intensity_per_minute_15m",
        "mid_realized_volatility_15m",
    ],
    "row_support_interval": "FIT_1ST_TO_99TH_PERCENTILE_IN_REGIME",
    "outside_row_support_action": "NO_TRADE_OUTSIDE_TRAINING_SUPPORT",
    "drift_reference_bins": "FIT_DECILES",
    "drift_measure": "POPULATION_STABILITY_INDEX",
    "drift_batch": "PREVIOUS_24_HOURS_AVAILABLE_BEFORE_CHECKPOINT",
    "drift_warning_threshold": 0.10,
    "drift_block_threshold": 0.25,
    "drift_block_action": "NO_TRADE_REGIME_DRIFT",
    "calibration_or_validation_may_not_redefine_support": True,
}

_TARGET_CONTRACT = {
    "sides": list(SIDES),
    "tasks": list(TASKS),
    "horizons_minutes": list(HORIZONS),
    "risk_boundary_probe_ids": list(RISK_PROBES),
    "ENTRY_PATH": {
        "target": "opportunity_class",
        "classes": [
            "FAVORABLE_FIRST_OR_ONLY",
            "ADVERSE_FIRST_OR_ONLY",
            "NO_PROBE_REACHED",
        ],
        "separate_model_per_side_and_horizon": True,
    },
    "ENTRY_HARD_STOP": {
        "target": "hard_stop_touched",
        "classes": [False, True],
        "separate_model_per_side_horizon_and_probe": True,
        "probe_is_measurement_not_approved_stop": True,
    },
    "CONTINUATION_PATH": {
        "target": "remaining_path_class",
        "classes": [
            "FAVORABLE_FIRST_OR_ONLY",
            "ADVERSE_FIRST_OR_ONLY",
            "NO_PROBE_REACHED",
        ],
        "separate_model_per_side_horizon_and_probe": True,
        "repeated_rows_total_weight_per_entry": 1.0,
    },
    "future_target_fields_forbidden_as_inputs": True,
    "entry_stop_and_continuation_predictions_remain_separate": True,
    "fixed_horizon_is_research_checkpoint_not_forced_exit": True,
    "stop_or_take_profit_approved_by_protocol": False,
}

_MODEL = {
    "family": "FIXED_HISTOGRAM_GRADIENT_BOOSTING",
    "implementation": "scikit-learn HistGradientBoostingClassifier",
    "one_model_per_side_task_horizon_and_probe_where_applicable": True,
    "max_iter": 120,
    "learning_rate": 0.05,
    "max_leaf_nodes": 15,
    "min_samples_leaf": 100,
    "l2_regularization": 1.0,
    "early_stopping": False,
    "random_seed": 1729,
    "hyperparameter_search_performed": False,
    "preprocessing_fit_scope": "EACH_FOLD_FIT_ONLY",
    "probability_calibration": "PLATT_SIGMOID_ON_CALIBRATION_ONLY",
    "validation_may_not_select_model_or_threshold": True,
}

_GATES = {
    "each_model_group_each_fold": {
        "minimum_supported_validation_rows": 500,
        "minimum_rows_per_class": 100,
        "minimum_roc_auc_or_multiclass_macro_auc": 0.55,
        "minimum_favorable_top_decile_lift": 1.10,
        "maximum_brier_ratio_to_fit_prior": 0.99,
        "maximum_log_loss_ratio_to_fit_prior": 0.99,
        "maximum_expected_calibration_error": 0.08,
    },
    "decision_policy_each_fold": {
        "minimum_supported_trade_coverage": 0.05,
        "maximum_supported_trade_coverage": 0.60,
        "label_utility_must_be_positive": True,
        "label_utility_must_beat_best_constant": True,
        "extra_cost_stress_ticks_per_decision": [5, 10],
        "utility_warning": "OVERLAPPING_LABEL_UTILITY_IS_NOT_PORTFOLIO_PNL",
    },
    "stability": {
        "both_folds_must_pass": True,
        "long_and_short_must_each_have_supported_examples": True,
        "minimum_supported_regimes": 3,
        "no_single_regime_may_supply_more_than_fraction_of_utility": 0.50,
        "drift_blocked_rows_are_never_scored_as_trades": True,
    },
    "coherent_branch": {
        "requires_entry_path_hard_stop_and_continuation": True,
        "all_components_must_pass_both_folds": True,
        "failed_component_rejects_branch_without_retuning": True,
        "maximum_branches_eligible_for_later_test": 1,
    },
}

_SAFE_FLAGS = {
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "trade_plan_created": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def build_regime_adaptive_protocol(
    *,
    protocol_id: str,
    evidence_inventory: str,
    evidence_manifest_sha256: str,
    evidence_report_sha256: str,
    model_dataset: str,
    dataset_manifest_sha256: str,
    dataset_request_sha256: str,
    dataset_quality_report_sha256: str,
    source_contract_manifest_sha256: str,
    source_contract_sha256: str,
    context_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
    source_row_counts: Mapping[str, int],
    source_first_time: str,
    source_last_time: str,
) -> dict[str, Any]:
    """Freeze a regime-adaptive experiment before opening rows or fitting."""

    context = tuple(context_feature_names)
    microstructure = tuple(microstructure_feature_names)
    if not context or not microstructure:
        raise ValueError("regime-adaptive protocol requires both feature families")
    if len(context) != len(set(context)) or len(microstructure) != len(
        set(microstructure)
    ):
        raise ValueError("regime-adaptive feature inventory contains duplicates")
    missing = sorted(REQUIRED_REGIME_FEATURES - set((*context, *microstructure)))
    if missing:
        raise ValueError(f"regime-adaptive protocol missing support features: {missing}")
    if any(int(source_row_counts.get(key, 0)) <= 0 for key in (
        "feature_snapshots",
        "entry_examples",
        "continuation_examples",
    )):
        raise ValueError("regime-adaptive source row counts are incomplete")
    first = _aware(source_first_time)
    last = _aware(source_last_time)
    first_fit = _aware(_CHRONOLOGY["folds"][0]["fit"][0])
    final_validation = _aware(_CHRONOLOGY["folds"][-1]["validation"][1])
    if first > first_fit or last < final_validation:
        raise ValueError("source dataset does not cover frozen chronology")

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_two_sided_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_REGIME_ADAPTIVE_DATASET_OR_FIT",
        "evidence_inventory": evidence_inventory,
        "evidence_manifest_sha256": evidence_manifest_sha256,
        "evidence_report_sha256": evidence_report_sha256,
        "evidence_conclusion_required": "CURRENT_NORMAL_MARKET_MODEL_BRANCH_REJECTED",
        "model_dataset": model_dataset,
        "dataset_manifest_sha256": dataset_manifest_sha256,
        "dataset_request_sha256": dataset_request_sha256,
        "dataset_quality_report_sha256": dataset_quality_report_sha256,
        "source_contract_manifest_sha256": source_contract_manifest_sha256,
        "source_contract_sha256": source_contract_sha256,
        "source_row_counts": dict(source_row_counts),
        "source_first_time": source_first_time,
        "source_last_time": source_last_time,
        "context_feature_names": list(context),
        "microstructure_feature_names": list(microstructure),
        "chronology": deepcopy(_CHRONOLOGY),
        "event_context": deepcopy(_EVENT_CONTEXT),
        "regime_support": deepcopy(_REGIME_SUPPORT),
        "target_contract": deepcopy(_TARGET_CONTRACT),
        "model": deepcopy(_MODEL),
        "comparators": [
            "NO_TRADE",
            "FIT_PRIOR_ARGMAX",
            "BEST_CONSTANT_LONG_SHORT_NO_TRADE_FROM_FIT_ONLY",
            "REJECTED_TWO_SIDED_LINEAR_REFERENCE",
            "REJECTED_TWO_SIDED_BOOSTED_REFERENCE",
        ],
        "rejection_gates": deepcopy(_GATES),
        "required_next_artifact": (
            "REGIME_ADAPTIVE_DATASET_ADAPTER_WITH_EVENT_CONTEXT_AND_SUPPORT_FIELDS"
        ),
        "interpretation": {
            "what_a_protocol_lock_means": (
                "THE_NEXT_EXPERIMENT_RULES_ARE_FIXED_BEFORE_DATASET_ADAPTATION_OR_FIT"
            ),
            "what_it_does_not_mean": (
                "NO_MODEL_PREDICTABILITY_PROFITABILITY_OR_TRADING_APPROVAL"
            ),
            "next_action": (
                "BUILD_HASH_BOUND_REGIME_ADAPTIVE_DATASET_ADAPTER_WITHOUT_TRAINING"
            ),
        },
        **_SAFE_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_regime_adaptive_protocol(protocol)
    return protocol


def validate_regime_adaptive_protocol(protocol: Mapping[str, Any]) -> None:
    """Reject changed chronology, support, targets, gates, or safety state."""

    if protocol.get("source") != "xauusd_regime_adaptive_two_sided_protocol":
        raise ValueError("regime-adaptive protocol source is invalid")
    if protocol.get("status") != "LOCKED_BEFORE_REGIME_ADAPTIVE_DATASET_OR_FIT":
        raise ValueError("regime-adaptive protocol status is invalid")
    fixed = {
        "chronology": _CHRONOLOGY,
        "event_context": _EVENT_CONTEXT,
        "regime_support": _REGIME_SUPPORT,
        "target_contract": _TARGET_CONTRACT,
        "model": _MODEL,
        "rejection_gates": _GATES,
    }
    for key, expected in fixed.items():
        if protocol.get(key) != expected:
            raise ValueError(f"regime-adaptive protocol changed frozen {key}")
    features = set(protocol.get("context_feature_names", ())) | set(
        protocol.get("microstructure_feature_names", ())
    )
    if not REQUIRED_REGIME_FEATURES <= features:
        raise ValueError("regime-adaptive protocol support features are incomplete")
    if protocol.get("evidence_conclusion_required") != (
        "CURRENT_NORMAL_MARKET_MODEL_BRANCH_REJECTED"
    ):
        raise ValueError("regime-adaptive protocol evidence conclusion is invalid")
    for key, expected in _SAFE_FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe regime-adaptive protocol flag: {key}")
    content = dict(protocol)
    declared = str(content.pop("protocol_sha256", ""))
    if declared != _content_hash(content):
        raise ValueError("regime-adaptive protocol internal hash mismatch")


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("regime-adaptive chronology timestamp lacks offset")
    return parsed


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
