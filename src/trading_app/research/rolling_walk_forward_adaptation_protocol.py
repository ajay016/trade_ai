"""Frozen weekly rolling-adaptation hypothesis for XAUUSD development data."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime
from typing import Any, Mapping, Sequence

_CHRONOLOGY = {
    "method": "SEVEN_WEEKLY_ROLLING_WALK_FORWARD_FOLDS",
    "timestamp_semantics": "UTC_HALF_OPEN_INTERVALS",
    "training_lookback_days": 28,
    "calibration_days": 7,
    "validation_days": 7,
    "refit_step_days": 7,
    "maximum_target_horizon_minutes": 240,
    "purge_minutes_before_calibration_and_validation": 240,
    "embargo_minutes_after_calibration_and_validation_boundaries": 240,
    "folds": [
        {
            "fold": "weekly_fold_1",
            "fit": ["2026-04-06T02:00:00+00:00", "2026-05-04T00:00:00+00:00"],
            "calibration": ["2026-05-04T00:00:00+00:00", "2026-05-11T00:00:00+00:00"],
            "validation": ["2026-05-11T00:00:00+00:00", "2026-05-18T00:00:00+00:00"],
        },
        {
            "fold": "weekly_fold_2",
            "fit": ["2026-04-13T00:00:00+00:00", "2026-05-11T00:00:00+00:00"],
            "calibration": ["2026-05-11T00:00:00+00:00", "2026-05-18T00:00:00+00:00"],
            "validation": ["2026-05-18T00:00:00+00:00", "2026-05-25T00:00:00+00:00"],
        },
        {
            "fold": "weekly_fold_3",
            "fit": ["2026-04-20T00:00:00+00:00", "2026-05-18T00:00:00+00:00"],
            "calibration": ["2026-05-18T00:00:00+00:00", "2026-05-25T00:00:00+00:00"],
            "validation": ["2026-05-25T00:00:00+00:00", "2026-06-01T00:00:00+00:00"],
        },
        {
            "fold": "weekly_fold_4",
            "fit": ["2026-04-27T00:00:00+00:00", "2026-05-25T00:00:00+00:00"],
            "calibration": ["2026-05-25T00:00:00+00:00", "2026-06-01T00:00:00+00:00"],
            "validation": ["2026-06-01T00:00:00+00:00", "2026-06-08T00:00:00+00:00"],
        },
        {
            "fold": "weekly_fold_5",
            "fit": ["2026-05-04T00:00:00+00:00", "2026-06-01T00:00:00+00:00"],
            "calibration": ["2026-06-01T00:00:00+00:00", "2026-06-08T00:00:00+00:00"],
            "validation": ["2026-06-08T00:00:00+00:00", "2026-06-15T00:00:00+00:00"],
        },
        {
            "fold": "weekly_fold_6",
            "fit": ["2026-05-11T00:00:00+00:00", "2026-06-08T00:00:00+00:00"],
            "calibration": ["2026-06-08T00:00:00+00:00", "2026-06-15T00:00:00+00:00"],
            "validation": ["2026-06-15T00:00:00+00:00", "2026-06-22T00:00:00+00:00"],
        },
        {
            "fold": "weekly_fold_7",
            "fit": ["2026-05-18T00:00:00+00:00", "2026-06-15T00:00:00+00:00"],
            "calibration": ["2026-06-15T00:00:00+00:00", "2026-06-22T00:00:00+00:00"],
            "validation": ["2026-06-22T00:00:00+00:00", "2026-06-29T00:00:00+00:00"],
        },
    ],
    "data_after_final_validation": "EXCLUDED_FROM_THIS_DEVELOPMENT_BRANCH",
    "fit_rows_define_all_transforms_support_weights_and_models": True,
    "calibration_rows_fit_probability_calibration_only": True,
    "validation_rows_evaluate_the_frozen_fold_pipeline_only": True,
    "overlapping_fold_results_clustered_by_calendar_week": True,
    "test_holdout_and_prospective_remain_sealed": True,
}

_INFORMATION_AND_SUPPORT = {
    "canonical_symbol": "XAUUSD",
    "broker_scope": "ICMARKETS_STANDARD_DEMO_RESEARCH_LINEAGE",
    "feature_information_set": "CONTEXT_PLUS_MICROSTRUCTURE_AS_OF_CHECKPOINT",
    "event_context": {
        "allowed": "STRICT_ASOF_NORMAL_ONLY",
        "unknown_action": "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
        "non_normal_action": "NO_TRADE_EVENT_LOCKOUT",
    },
    "regime_definition": (
        "EACH_FOLD_FIT_SESSION_X_H1_VOLATILITY_TERTILE_X_"
        "H1_EFFICIENCY_TERTILE"
    ),
    "minimum_unique_fit_checkpoints_per_regime": 100,
    "row_support": "EACH_FOLD_FINE_REGIME_FIT_P01_TO_P99",
    "outside_row_support_action": "NO_TRADE_OUTSIDE_TRAINING_SUPPORT",
    "drift_method": "SESSION_LEVEL_TRAILING_168H_FIT_QUINTILE_PSI_V1",
    "minimum_drift_reference_rows_per_session": 500,
    "minimum_drift_current_rows": 100,
    "drift_warning_threshold": 0.10,
    "drift_block_threshold": 0.25,
    "drift_capacity_unknown_action": "NO_TRADE_DRIFT_CAPACITY_UNKNOWN",
    "drift_block_action": "NO_TRADE_REGIME_DRIFT",
}

_FORECAST_CONTRACT = {
    "sides": ["LONG", "SHORT"],
    "final_entry_decisions": ["LONG", "SHORT", "WAIT", "NO_TRADE"],
    "tasks": ["ENTRY_PATH", "ENTRY_HARD_STOP", "CONTINUATION_PATH"],
    "horizons_minutes": [60, 240],
    "risk_boundary_probe_ids": [
        "h1_range_60m_x1",
        "h1_range_60m_x1.5",
        "h4_range_240m_x1",
        "h4_range_240m_x1.5",
    ],
    "long_and_short_models_are_independent": True,
    "entry_stop_and_continuation_predictions_remain_separate": True,
    "fixed_horizon_is_research_checkpoint_not_forced_exit": True,
    "future_target_fields_forbidden_as_inputs": True,
    "no_trade_is_first_class_output": True,
    "stop_or_take_profit_approved_by_protocol": False,
}

_MODEL = {
    "primary_family": "FIXED_HISTOGRAM_GRADIENT_BOOSTING",
    "primary_implementation": "scikit-learn HistGradientBoostingClassifier",
    "linear_reference_family": "L2_REGULARIZED_LOGISTIC_REGRESSION",
    "one_model_per_side_task_horizon_and_probe_where_applicable": True,
    "primary_parameters": {
        "max_iter": 120,
        "learning_rate": 0.05,
        "max_leaf_nodes": 15,
        "min_samples_leaf": 100,
        "l2_regularization": 1.0,
        "early_stopping": False,
        "random_seed": 1729,
    },
    "hyperparameter_search_performed": False,
    "preprocessing_fit_scope": "EACH_WEEKLY_FOLD_FIT_ONLY",
    "probability_calibration": "PLATT_SIGMOID_ON_CALIBRATION_ONLY",
    "calibration_rows_never_fit_primary_or_reference_model": True,
    "validation_may_not_select_model_threshold_or_feature": True,
    "automatic_live_retraining": False,
    "offline_refit_requires_complete_frozen_fold": True,
}

_GATES = {
    "metadata_before_target_join": {
        "minimum_eligible_fit_rows_per_fold_horizon": 2000,
        "minimum_eligible_calibration_rows_per_fold_horizon": 500,
        "minimum_eligible_validation_rows_per_fold_horizon": 500,
        "all_seven_folds_and_both_horizons_must_pass": True,
        "failure_action": "CLOSE_WEEKLY_ROLLING_BRANCH_BEFORE_TARGET_JOIN",
    },
    "future_model_each_side_task_horizon_fold": {
        "minimum_rows_per_class": 100,
        "minimum_roc_auc_or_multiclass_macro_auc": 0.55,
        "minimum_favorable_top_decile_lift": 1.10,
        "maximum_brier_ratio_to_fit_prior": 0.99,
        "maximum_log_loss_ratio_to_fit_prior": 0.99,
        "maximum_expected_calibration_error": 0.08,
    },
    "future_utility": {
        "label_utility_must_be_positive_after_recorded_costs": True,
        "must_beat_no_trade_and_linear_reference": True,
        "cost_stress_multipliers": [1.0, 1.5, 2.0],
        "overlapping_label_utility_is_not_portfolio_pnl": True,
    },
    "future_stability": {
        "minimum_passing_folds": 6,
        "last_three_folds_must_all_pass": True,
        "long_and_short_must_each_have_supported_examples": True,
        "no_single_week_may_supply_more_than_fraction_of_utility": 0.35,
        "uncertainty_cluster_unit": "CALENDAR_WEEK",
        "failed_gate_is_rejection_not_threshold_relaxation": True,
    },
}

_RISK_BOUNDARY = {
    "model_may_propose_structure_and_mae_invalidation_candidates": True,
    "deterministic_risk_engine_owns_hard_stop_and_position_size": True,
    "stop_must_respect_broker_stop_freeze_spread_slippage_and_risk_budget": True,
    "stop_may_never_be_widened_beyond_approved_initial_monetary_risk": True,
    "dynamic_hold_close_reduce_tighten_is_future_validated_position_logic": True,
    "model_or_llm_may_not_send_orders": True,
}

_PROHIBITIONS = [
    "DO_NOT_OPEN_TARGETS_OR_OUTCOMES_WHILE_LOCKING_OR_CHECKING_METADATA_CAPACITY",
    "DO_NOT_REUSE_THE_CLOSED_FIXED_REFERENCE_BRANCH_AS_A_PASS",
    "DO_NOT_CHANGE_WEEKLY_WINDOWS_AFTER_VIEWING_TARGET_RESULTS",
    "DO_NOT_FIT_ON_CALIBRATION_OR_VALIDATION_ROWS",
    "DO_NOT_USE_VALIDATION_TO_SELECT_THRESHOLDS_FEATURES_OR_MODEL_VARIANTS",
    "DO_NOT_OPEN_TEST_HOLDOUT_OR_PROSPECTIVE_OUTCOMES",
    "DO_NOT_CALCULATE_PNL_START_SHADOW_CONNECT_MT5_OR_ENABLE_ORDERS",
    "DO_NOT_TRAIN_DEEP_LEARNING_OR_REINFORCEMENT_LEARNING",
]

_FLAGS = {
    "source_feature_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def build_rolling_walk_forward_adaptation_protocol(
    *,
    protocol_id: str,
    reviewed_on: str,
    closed_branch_adapter: str,
    closed_branch_manifest_sha256: str,
    closed_branch_report_sha256: str,
    source_dataset: str,
    source_manifest_sha256: str,
    source_feature_snapshots_sha256: str,
    event_evidence: str,
    event_evidence_manifest_sha256: str,
    event_coverage_sha256: str,
    context_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
    source_feature_rows: int,
    source_first_time: str,
    source_last_time: str,
    measured_annotations: int,
    measured_evaluation_rows: int,
    measured_eligible_calibration_rows: int,
    measured_eligible_validation_rows: int,
    measured_drift_block_rows: int,
    measured_all_gate_survivors: int,
) -> dict[str, Any]:
    """Freeze a materially new weekly adaptation branch before reading rows."""

    if not protocol_id:
        raise ValueError("rolling adaptation protocol ID is required")
    _aware(reviewed_on)
    context = tuple(str(item) for item in context_feature_names)
    microstructure = tuple(str(item) for item in microstructure_feature_names)
    if not context or not microstructure or len(context) != len(set(context)) or len(microstructure) != len(set(microstructure)):
        raise ValueError("rolling adaptation feature inventory is invalid")
    required = {
        "session_asia", "session_london", "session_new_york",
        "h1_range_ticks", "h1_efficiency_ratio", "h1_avg_spread_points",
        "tick_intensity_per_minute_15m", "mid_realized_volatility_15m",
    }
    missing = sorted(required - set((*context, *microstructure)))
    if missing:
        raise ValueError(f"rolling adaptation protocol missing features: {missing}")
    if source_feature_rows <= 0:
        raise ValueError("rolling adaptation feature row count must be positive")
    if _aware(source_first_time) > _aware(_CHRONOLOGY["folds"][0]["fit"][0]) or _aware(source_last_time) < _aware(_CHRONOLOGY["folds"][-1]["validation"][1]):
        raise ValueError("source data does not cover weekly rolling chronology")
    measured = {
        "annotations": measured_annotations,
        "evaluation_rows": measured_evaluation_rows,
        "eligible_calibration_rows": measured_eligible_calibration_rows,
        "eligible_validation_rows": measured_eligible_validation_rows,
        "drift_block_rows": measured_drift_block_rows,
        "all_gate_survivors": measured_all_gate_survivors,
    }
    expected = {
        "annotations": 56520,
        "evaluation_rows": 18820,
        "eligible_calibration_rows": 0,
        "eligible_validation_rows": 22,
        "drift_block_rows": 18336,
        "all_gate_survivors": 22,
    }
    if measured != expected:
        raise ValueError("rolling adaptation closed-branch evidence changed")

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_rolling_walk_forward_adaptation_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_WEEKLY_METADATA_FEASIBILITY",
        "reviewed_on": reviewed_on,
        "closed_branch_adapter": closed_branch_adapter,
        "closed_branch_manifest_sha256": closed_branch_manifest_sha256,
        "closed_branch_report_sha256": closed_branch_report_sha256,
        "closed_branch_diagnostic_basis": measured,
        "source_dataset": source_dataset,
        "source_manifest_sha256": source_manifest_sha256,
        "source_feature_snapshots_sha256": source_feature_snapshots_sha256,
        "event_evidence": event_evidence,
        "event_evidence_manifest_sha256": event_evidence_manifest_sha256,
        "event_coverage_sha256": event_coverage_sha256,
        "source_feature_rows": source_feature_rows,
        "source_first_time": source_first_time,
        "source_last_time": source_last_time,
        "context_feature_names": list(context),
        "microstructure_feature_names": list(microstructure),
        "chronology": deepcopy(_CHRONOLOGY),
        "information_and_support": deepcopy(_INFORMATION_AND_SUPPORT),
        "forecast_contract": deepcopy(_FORECAST_CONTRACT),
        "model": deepcopy(_MODEL),
        "gates": deepcopy(_GATES),
        "risk_boundary": deepcopy(_RISK_BOUNDARY),
        "prohibitions": list(_PROHIBITIONS),
        "required_next_artifact": "WEEKLY_ROLLING_METADATA_FEASIBILITY_NO_TARGETS_NO_TRAINING",
        "interpretation": {
            "status": "WEEKLY_ROLLING_ADAPTATION_RULES_LOCKED",
            "what_is_proven": "ONE_MATERIALLY_NEW_WEEKLY_ADAPTATION_HYPOTHESIS_IS_FIXED_BEFORE_ROW_INSPECTION",
            "what_is_not_proven": "NO_METADATA_CAPACITY_TARGET_PREDICTABILITY_MODEL_ACCURACY_UTILITY_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_action": "BUILD_WEEKLY_ROLLING_METADATA_FEASIBILITY_WITH_TARGETS_SEALED",
        },
        **_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_rolling_walk_forward_adaptation_protocol(protocol)
    return protocol


def validate_rolling_walk_forward_adaptation_protocol(
    protocol: Mapping[str, Any]
) -> None:
    """Reject chronology, model, gate, risk, or safety weakening after lock."""

    if protocol.get("source") != "xauusd_rolling_walk_forward_adaptation_protocol":
        raise ValueError("rolling adaptation protocol source is invalid")
    if protocol.get("status") != "LOCKED_BEFORE_WEEKLY_METADATA_FEASIBILITY":
        raise ValueError("rolling adaptation protocol status is invalid")
    fixed = {
        "chronology": _CHRONOLOGY,
        "information_and_support": _INFORMATION_AND_SUPPORT,
        "forecast_contract": _FORECAST_CONTRACT,
        "model": _MODEL,
        "gates": _GATES,
        "risk_boundary": _RISK_BOUNDARY,
        "prohibitions": _PROHIBITIONS,
    }
    for key, expected in fixed.items():
        if protocol.get(key) != expected:
            raise ValueError(f"rolling adaptation protocol changed frozen {key}")
    expected_basis = {
        "annotations": 56520,
        "evaluation_rows": 18820,
        "eligible_calibration_rows": 0,
        "eligible_validation_rows": 22,
        "drift_block_rows": 18336,
        "all_gate_survivors": 22,
    }
    if protocol.get("closed_branch_diagnostic_basis") != expected_basis:
        raise ValueError("rolling adaptation diagnostic basis is invalid")
    _aware(str(protocol.get("reviewed_on")))
    for key, expected in _FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe rolling adaptation protocol flag: {key}")
    content = dict(protocol)
    declared = str(content.pop("protocol_sha256", ""))
    if declared != _content_hash(content):
        raise ValueError("rolling adaptation protocol internal hash mismatch")


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("rolling adaptation timestamp must include a UTC offset")
    return parsed


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
