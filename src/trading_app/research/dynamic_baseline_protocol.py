"""Frozen experiment design for dynamic XAUUSD logistic baselines."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping, Sequence

SIDES = ("LONG", "SHORT")
PATH_CLASSES = (
    "FAVORABLE_FIRST_OR_ONLY",
    "ADVERSE_FIRST_OR_ONLY",
    "NO_PROBE_REACHED",
)
PROBE_SPECS = {
    "h1_range_60m_x1": (60, 1.0),
    "h1_range_60m_x1.5": (60, 1.5),
    "h4_range_240m_x1": (240, 1.0),
    "h4_range_240m_x1.5": (240, 1.5),
}


def build_dynamic_baseline_protocol(
    *,
    protocol_id: str,
    model_dataset: str,
    model_dataset_manifest_sha256: str,
    model_dataset_request_sha256: str,
    model_dataset_quality_report_sha256: str,
    context_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
    risk_boundary_probe_ids: Sequence[str],
    source_row_counts: Mapping[str, int],
) -> dict[str, Any]:
    """Declare the complete model experiment without fitting or selecting it."""

    probes = tuple(sorted(str(value) for value in risk_boundary_probe_ids))
    if set(probes) != set(PROBE_SPECS):
        raise ValueError("dynamic baseline protocol requires the frozen four-probe grid")
    context = tuple(str(value) for value in context_feature_names)
    micro = tuple(str(value) for value in microstructure_feature_names)
    if not context or not micro or "close_price" in context:
        raise ValueError("dynamic baseline feature inventory is invalid")

    # Path classes are identical for x1 and x1.5 inside a side/horizon. One
    # path model prevents duplicated labels from receiving artificial weight;
    # the variant-specific hard-stop models retain the risk distinction.
    entry_path_groups = [
        {
            "model_group_id": f"entry_path_{side.lower()}_{horizon}m",
            "side": side,
            "maximum_horizon_minutes": horizon,
            "source_probe_ids": [
                probe for probe in probes if PROBE_SPECS[probe][0] == horizon
            ],
            "deduplication_key": [
                "feature_checkpoint_time",
                "side",
                "maximum_horizon_minutes",
            ],
            "duplicate_target_values_must_match": True,
            "target": "opportunity_class",
            "classes": list(PATH_CLASSES),
        }
        for side in SIDES
        for horizon in (60, 240)
    ]
    hard_stop_groups = [
        {
            "model_group_id": f"entry_stop_{side.lower()}_{probe}",
            "side": side,
            "risk_boundary_probe_id": probe,
            "maximum_horizon_minutes": PROBE_SPECS[probe][0],
            "target": "hard_stop_touched",
            "classes": [False, True],
        }
        for side in SIDES
        for probe in probes
    ]
    continuation_groups = [
        {
            "model_group_id": f"continuation_path_{side.lower()}_{probe}",
            "side": side,
            "risk_boundary_probe_id": probe,
            "maximum_horizon_minutes": PROBE_SPECS[probe][0],
            "target": "remaining_path_class",
            "classes": list(PATH_CLASSES),
            "group_key": "entry_id",
            "per_entry_total_base_weight": 1.0,
        }
        for side in SIDES
        for probe in probes
    ]

    flags = {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_dynamic_baseline_training_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_BASELINE_FIT",
        "model_dataset": model_dataset,
        "model_dataset_manifest_sha256": model_dataset_manifest_sha256,
        "model_dataset_request_sha256": model_dataset_request_sha256,
        "model_dataset_quality_report_sha256": model_dataset_quality_report_sha256,
        "source_row_counts": {
            key: int(value) for key, value in sorted(source_row_counts.items())
        },
        "context_feature_names": list(context),
        "microstructure_feature_names": list(micro),
        "risk_boundary_probe_ids": list(probes),
        "model_tasks": {
            "ENTRY_PATH": entry_path_groups,
            "ENTRY_HARD_STOP": hard_stop_groups,
            "CONTINUATION_PATH": continuation_groups,
        },
        "feature_rules": {
            "shared_point_in_time_features": [
                "context_features",
                "microstructure_features",
            ],
            "absolute_entry_price_excluded": True,
            "future_target_fields_forbidden_as_inputs": True,
            "entry_path_geometry": [
                "estimated_cost_over_pre_entry_volatility",
                "favorable_probe_over_pre_entry_volatility",
                "adverse_probe_over_pre_entry_volatility",
            ],
            "entry_stop_additional_geometry": [
                "hard_stop_over_pre_entry_volatility"
            ],
            "continuation_state": [
                "elapsed_fraction_of_horizon",
                "immediate_close_net_over_hard_stop",
                "hard_stop_headroom_over_hard_stop",
            ],
            "zero_or_negative_denominator_rejected": True,
        },
        "preprocessing": {
            "fit_scope": "EACH_FOLD_TRAIN_ONLY",
            "transform": "STANDARD_SCALER",
            "standardized_value_clip": [-10.0, 10.0],
            "validation_statistics_may_not_change_transform": True,
        },
        "algorithm": {
            "family": "L2_REGULARIZED_LOGISTIC_REGRESSION",
            "implementation": "scikit-learn LogisticRegression",
            "solver": "saga",
            "regularization_c_grid": [0.1, 1.0],
            "maximum_iterations": 200,
            "tolerance": 0.0001,
            "random_seed": 1729,
            "multiclass_decision": "HIGHEST_PREDICTED_PROBABILITY",
            "probability_threshold_search": False,
        },
        "imbalance_and_repeated_rows": {
            "class_weight_formula": "N_DIVIDED_BY_K_TIMES_CLASS_COUNT",
            "maximum_class_weight_before_mean_normalization": 4.0,
            "weights_derived_from": "EACH_FOLD_TRAIN_ONLY",
            "entry_base_weight": 1.0,
            "continuation_base_weight": "ONE_DIVIDED_BY_ENTRY_CHECKPOINT_COUNT",
            "validation_metrics_are_unweighted": True,
        },
        "chronology": {
            "fit_roles": ["TRAIN"],
            "evaluation_roles": ["VALIDATION"],
            "folds": ["fold_1", "fold_2"],
            "excluded_rows_are_never_used": True,
            "test_remains_sealed_until_gate": True,
            "holdout_and_prospective_remain_sealed": True,
        },
        "reference_models": {
            "multiclass": "TRAIN_EMPIRICAL_CLASS_PRIOR",
            "hard_stop": "TRAIN_EMPIRICAL_POSITIVE_RATE",
        },
        "validation_metrics": {
            "multiclass": [
                "macro_f1",
                "balanced_accuracy",
                "log_loss",
                "multiclass_brier",
                "expected_calibration_error_10_equal_width_bins",
                "favorable_top_decile_lift",
            ],
            "hard_stop": [
                "roc_auc",
                "brier",
                "expected_calibration_error_10_equal_width_bins",
            ],
        },
        "rejection_gates": {
            "multiclass_each_fold": {
                "minimum_validation_rows": 1000,
                "minimum_validation_rows_per_class": 100,
                "minimum_macro_f1_gain_over_prior_argmax": 0.03,
                "minimum_balanced_accuracy": 0.40,
                "maximum_log_loss_ratio_to_prior": 0.98,
                "maximum_brier_ratio_to_prior": 0.98,
                "maximum_expected_calibration_error": 0.10,
                "minimum_favorable_top_decile_lift": 1.25,
            },
            "hard_stop_each_fold": {
                "minimum_validation_rows": 1000,
                "minimum_positive_and_negative_rows": 100,
                "minimum_roc_auc": 0.60,
                "maximum_brier_ratio_to_prior": 0.98,
                "maximum_expected_calibration_error": 0.10,
            },
            "all_metrics_must_be_finite": True,
            "both_validation_folds_must_pass": True,
            "model_group_failure_is_rejection_not_retuning": True,
        },
        "coherent_branch_gate": {
            "branch_key": ["side", "risk_boundary_probe_id"],
            "requires_matching_entry_path_group": True,
            "requires_matching_entry_hard_stop_group": True,
            "requires_matching_continuation_path_group": True,
            "all_three_groups_must_pass_both_folds": True,
            "maximum_branches_eligible_for_one_time_test": 1,
            "ranking_if_multiple_pass": [
                "HIGHEST_WORST_FOLD_MEAN_RELATIVE_BRIER_IMPROVEMENT",
                "HIGHEST_WORST_FOLD_FAVORABLE_TOP_DECILE_LIFT",
                "LEXICOGRAPHIC_BRANCH_KEY",
            ],
        },
        "interpretation": {
            "what_a_pass_means": "PATH_AND_STOP_PROBABILITIES_GENERALIZE_ACROSS_DEVELOPMENT_FOLDS",
            "what_a_pass_does_not_mean": "NO_PROFITABILITY_OR_TRADING_APPROVAL",
            "what_a_failure_means": "REJECT_THE_FAILED_MODEL_GROUP_WITHOUT_THRESHOLD_RESCUE",
            "next_action": "FIT_FROZEN_BASELINES_ON_DEVELOPMENT_TRAIN_AND_SCORE_VALIDATION_ONLY",
        },
        **flags,
    }
    protocol["protocol_sha256"] = hashlib.sha256(
        json.dumps(protocol, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    validate_dynamic_baseline_protocol(protocol)
    return protocol


def validate_dynamic_baseline_protocol(protocol: Mapping[str, Any]) -> None:
    """Reject altered, incomplete, hindsight-enabled, or trading-enabled designs."""

    if protocol.get("source") != "xauusd_dynamic_baseline_training_protocol":
        raise ValueError("dynamic baseline protocol source is invalid")
    if protocol.get("status") != "LOCKED_BEFORE_BASELINE_FIT":
        raise ValueError("dynamic baseline protocol status is invalid")
    probes = tuple(str(value) for value in protocol.get("risk_boundary_probe_ids", ()))
    if set(probes) != set(PROBE_SPECS):
        raise ValueError("dynamic baseline protocol probe grid is invalid")
    tasks = protocol.get("model_tasks", {})
    if {key: len(value) for key, value in tasks.items()} != {
        "ENTRY_PATH": 4,
        "ENTRY_HARD_STOP": 8,
        "CONTINUATION_PATH": 8,
    }:
        raise ValueError("dynamic baseline model group inventory is incomplete")
    if protocol.get("algorithm", {}).get("probability_threshold_search") is not False:
        raise ValueError("dynamic baseline protocol enabled threshold search")
    if protocol.get("chronology", {}).get("fit_roles") != ["TRAIN"]:
        raise ValueError("dynamic baseline protocol may fit TRAIN rows only")
    if protocol.get("chronology", {}).get("evaluation_roles") != ["VALIDATION"]:
        raise ValueError("dynamic baseline protocol may evaluate VALIDATION rows only")
    if protocol.get("coherent_branch_gate", {}).get(
        "maximum_branches_eligible_for_one_time_test"
    ) != 1:
        raise ValueError("dynamic baseline protocol did not preserve one-time TEST use")
    expected_flags = {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    for key, expected in expected_flags.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe dynamic baseline protocol flag: {key}")
    content = dict(protocol)
    declared = str(content.pop("protocol_sha256", ""))
    calculated = hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if declared != calculated:
        raise ValueError("dynamic baseline protocol internal hash mismatch")
