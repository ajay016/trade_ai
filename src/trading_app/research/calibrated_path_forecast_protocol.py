"""Frozen forecast-first experiment design for XAUUSD development data."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping, Sequence

SIDES = ("LONG", "SHORT")
HORIZONS = (15, 60, 240)
BINARY_TARGETS = ("POSITIVE_ENDPOINT", "MEANINGFUL_FAVORABLE_PATH")
REGRESSION_TARGETS = ("ENDPOINT_NET", "MFE", "MAE")
SCALE_FIELDS = {
    15: "m15_range_ticks",
    60: "h1_range_ticks",
    240: "h4_range_ticks",
}

_SAFE_FLAGS = {
    "development_outcomes_opened": True,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "trade_plan_created": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def build_calibrated_path_forecast_protocol(
    *,
    protocol_id: str,
    dataset: str,
    dataset_manifest_sha256: str,
    dataset_request_sha256: str,
    dataset_quality_report_sha256: str,
    feature_names: Sequence[str],
    source_row_count: int,
    information_set: str = "CONTEXT_ONLY",
) -> dict[str, Any]:
    """Declare forecast targets, chronology, algorithms, and gates before fitting."""

    features = tuple(str(value) for value in feature_names if value != "close_price")
    if not features or len(features) != len(set(features)):
        raise ValueError("calibrated path protocol feature inventory is invalid")
    missing_scales = sorted(set(SCALE_FIELDS.values()) - set(features))
    if missing_scales:
        raise ValueError(f"calibrated path protocol is missing scale fields: {missing_scales}")
    if source_row_count <= 0:
        raise ValueError("calibrated path protocol source row count must be positive")
    if information_set not in {"CONTEXT_ONLY", "CONTEXT_PLUS_MICROSTRUCTURE"}:
        raise ValueError("calibrated path protocol information set is invalid")

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_calibrated_path_forecast_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_CALIBRATED_PATH_FIT",
        "dataset": dataset,
        "dataset_manifest_sha256": dataset_manifest_sha256,
        "dataset_request_sha256": dataset_request_sha256,
        "dataset_quality_report_sha256": dataset_quality_report_sha256,
        "source_row_count": int(source_row_count),
        "information_set": information_set,
        "feature_names": list(features),
        "excluded_input_fields": ["close_price"],
        "sides": list(SIDES),
        "horizons_minutes": list(HORIZONS),
        "target_contract": {
            "binary": {
                "POSITIVE_ENDPOINT": "horizon_close_net_ticks > 0",
                "MEANINGFUL_FAVORABLE_PATH": (
                    "mfe_ticks >= 2 * estimated_round_trip_cost_ticks "
                    "and mfe_ticks > mae_ticks"
                ),
            },
            "regression": {
                "ENDPOINT_NET": "horizon_close_net_ticks / past_scale_ticks",
                "MFE": "mfe_ticks / past_scale_ticks",
                "MAE": "mae_ticks / past_scale_ticks",
            },
            "past_scale_field_by_horizon": {
                str(key): value for key, value in SCALE_FIELDS.items()
            },
            "scale_floor": "max(past_scale_ticks, estimated_round_trip_cost_ticks, 1)",
            "stop_or_take_profit_selected_before_forecast": False,
            "fixed_horizon_is_a_forecast_checkpoint_not_forced_exit": True,
        },
        "chronology": {
            "folds": ["fold_1", "fold_2"],
            "outer_fit_role": "TRAIN",
            "outer_evaluation_role": "VALIDATION",
            "nested_rank_fit_fraction_of_train": 0.75,
            "nested_calibration_fraction_of_train": 0.25,
            "nested_boundary_purge_minutes_equals_horizon": True,
            "calibration_rows_never_fit_ranker_or_regressor": True,
            "validation_rows_never_fit_or_calibrate": True,
            "excluded_rows_are_never_used": True,
        },
        "ranker": {
            "family": "FIXED_HISTOGRAM_GRADIENT_BOOSTING_CLASSIFIER",
            "max_iter": 120,
            "learning_rate": 0.05,
            "max_leaf_nodes": 15,
            "min_samples_leaf": 200,
            "l2_regularization": 1.0,
            "random_seed": 1729,
            "early_stopping": False,
            "weighting_variants": [
                "UNWEIGHTED",
                "BOUNDED_BALANCED_MAX_2X",
            ],
            "variant_selection": "LOWEST_LATER_TRAIN_CALIBRATED_BRIER_THEN_UNWEIGHTED",
            "validation_may_not_select_variant": True,
        },
        "probability_calibration": {
            "method": "PLATT_SIGMOID_ON_RAW_LOG_ODDS",
            "fit_scope": "LATER_TRAIN_ONLY",
            "calibration_sample_weighted": False,
            "probability_clip": [1e-6, 0.999999],
        },
        "magnitude_model": {
            "family": "FIXED_HISTOGRAM_GRADIENT_BOOSTING_REGRESSOR",
            "loss": "squared_error",
            "max_iter": 120,
            "learning_rate": 0.05,
            "max_leaf_nodes": 15,
            "min_samples_leaf": 200,
            "l2_regularization": 1.0,
            "random_seed": 1729,
            "early_stopping": False,
            "bias_calibration": "MEDIAN_LATER_TRAIN_RESIDUAL",
            "uncertainty": "LATER_TRAIN_ABSOLUTE_RESIDUAL_80TH_PERCENTILE",
        },
        "validation_metrics": {
            "binary": [
                "roc_auc",
                "top_decile_lift",
                "brier",
                "brier_ratio_to_train_prior",
                "log_loss",
                "log_loss_ratio_to_train_prior",
                "expected_calibration_error_10_equal_width_bins",
            ],
            "regression": [
                "mae_normalized",
                "mae_ratio_to_train_median",
                "rmse_normalized",
                "calibrated_80pct_residual_interval_coverage",
            ],
        },
        "rejection_gates": {
            "binary_each_fold": {
                "minimum_validation_rows": 500,
                "minimum_positive_and_negative_rows": 100,
                "minimum_roc_auc": 0.55,
                "minimum_top_decile_lift": 1.10,
                "maximum_brier_ratio_to_train_prior": 0.99,
                "maximum_log_loss_ratio_to_train_prior": 0.99,
                "maximum_expected_calibration_error": 0.08,
            },
            "regression_each_fold": {
                "maximum_mae_ratio_to_train_median": 0.99,
                "minimum_residual_interval_coverage": 0.65,
                "maximum_residual_interval_coverage": 0.95,
            },
            "side_horizon_requires_both_binary_and_all_regression_targets": True,
            "both_outer_validation_folds_must_pass": True,
            "failed_component_is_rejected_without_threshold_rescue": True,
        },
        "interpretation": {
            "what_a_pass_means": (
                "DIRECTIONAL_RANKING_CALIBRATION_AND_PATH_MAGNITUDES "
                "GENERALIZE_ACROSS_DEVELOPMENT_FOLDS"
            ),
            "what_a_pass_does_not_mean": "NO_TRADE_PLAN_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_if_pass": "FREEZE_DETERMINISTIC_CANDIDATE_TRADE_PLAN_PROTOCOL",
            "next_if_fail": "REJECT_THIS_FORECAST_MODEL_FAMILY_OR_REVISE_INFORMATION_SET",
        },
        **_SAFE_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_calibrated_path_forecast_protocol(protocol)
    return protocol


def validate_calibrated_path_forecast_protocol(protocol: Mapping[str, Any]) -> None:
    """Reject altered chronology, target, model, or safety declarations."""

    if protocol.get("source") != "xauusd_calibrated_path_forecast_protocol":
        raise ValueError("calibrated path protocol source is invalid")
    if protocol.get("status") != "LOCKED_BEFORE_CALIBRATED_PATH_FIT":
        raise ValueError("calibrated path protocol status is invalid")
    if tuple(protocol.get("sides", ())) != SIDES:
        raise ValueError("calibrated path protocol sides are invalid")
    if tuple(protocol.get("horizons_minutes", ())) != HORIZONS:
        raise ValueError("calibrated path protocol horizons are invalid")
    if protocol.get("information_set", "CONTEXT_ONLY") not in {
        "CONTEXT_ONLY",
        "CONTEXT_PLUS_MICROSTRUCTURE",
    }:
        raise ValueError("calibrated path protocol information set is invalid")
    target = protocol.get("target_contract", {})
    if target.get("stop_or_take_profit_selected_before_forecast") is not False:
        raise ValueError("calibrated path protocol selected geometry before forecast")
    chronology = protocol.get("chronology", {})
    if chronology.get("outer_fit_role") != "TRAIN":
        raise ValueError("calibrated path protocol may fit TRAIN rows only")
    if chronology.get("outer_evaluation_role") != "VALIDATION":
        raise ValueError("calibrated path protocol may evaluate VALIDATION rows only")
    if chronology.get("validation_rows_never_fit_or_calibrate") is not True:
        raise ValueError("calibrated path protocol permits validation leakage")
    if protocol.get("ranker", {}).get("validation_may_not_select_variant") is not True:
        raise ValueError("calibrated path protocol permits validation model selection")
    if protocol.get("probability_calibration", {}).get("fit_scope") != (
        "LATER_TRAIN_ONLY"
    ):
        raise ValueError("calibrated path protocol calibration scope is invalid")
    for key, expected in _SAFE_FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe calibrated path protocol flag: {key}")
    content = dict(protocol)
    declared = str(content.pop("protocol_sha256", ""))
    if declared != _content_hash(content):
        raise ValueError("calibrated path protocol internal hash mismatch")


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
