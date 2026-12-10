"""Frozen price-only versus hybrid-context XAUUSD ablation design."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Mapping, Sequence

SIDES = ("LONG", "SHORT")
HORIZONS = (15, 60, 240)
BINARY_TARGETS = ("POSITIVE_ENDPOINT", "MEANINGFUL_FAVORABLE_PATH")
REGRESSION_TARGETS = ("ENDPOINT_NET", "MFE", "MAE")
FOLDS = (
    ("fold_1", "2025-03-01T00:00:00+00:00", "2025-06-01T00:00:00+00:00"),
    ("fold_2", "2025-06-01T00:00:00+00:00", "2025-09-01T00:00:00+00:00"),
    ("fold_3", "2025-09-01T00:00:00+00:00", "2025-12-01T00:00:00+00:00"),
    ("fold_4", "2025-12-01T00:00:00+00:00", "2026-03-01T00:00:00+00:00"),
    ("fold_5", "2026-03-01T00:00:00+00:00", "2026-06-30T00:00:00+00:00"),
)

_SAFE_FLAGS = {
    "feature_rows_opened_during_lock": False,
    "development_targets_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "trade_plan_created": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def build_hybrid_ablation_protocol(
    *,
    protocol_id: str,
    created_at: datetime,
    feature_dataset: str,
    feature_manifest_sha256: str,
    feature_request_sha256: str,
    feature_quality_sha256: str,
    source_protocol_sha256: str,
    source_row_count: int,
    source_trading_date_count: int,
    first_checkpoint_time: str,
    last_checkpoint_time: str,
    control_feature_names: Sequence[str],
    context_feature_names: Sequence[str],
) -> dict[str, Any]:
    """Freeze a fair paired experiment before any future path is opened."""

    created = _aware_utc(created_at)
    control = tuple(str(value) for value in control_feature_names)
    context = tuple(str(value) for value in context_feature_names)
    _validate_source_inventory(control, context, source_row_count, source_trading_date_count)
    # Absolute price can let a model memorize eras; both arms remove it equally.
    model_control = tuple(value for value in control if value != "close_price")
    model_treatment = model_control + context
    if len(model_treatment) != len(set(model_treatment)):
        raise ValueError("hybrid ablation feature names overlap")

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_hybrid_feature_ablation_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_PAIRED_HYBRID_ABLATION",
        "created_at": created.isoformat(),
        "scope": {
            "canonical_symbol": "XAUUSD",
            "broker": "ICMARKETS_STANDARD_DEMO_RESEARCH_LINEAGE",
            "purpose": "DEVELOPMENT_ONLY_CONTEXT_INFORMATION_ABLATION",
            "context_symbols_are_tradeable": False,
            "paid_data_required": False,
        },
        "feature_source": {
            "dataset": feature_dataset,
            "manifest_sha256": feature_manifest_sha256,
            "request_sha256": feature_request_sha256,
            "quality_report_sha256": feature_quality_sha256,
            "source_protocol_sha256": source_protocol_sha256,
            "row_count": int(source_row_count),
            "trading_date_count": int(source_trading_date_count),
            "first_checkpoint_time": first_checkpoint_time,
            "last_checkpoint_time": last_checkpoint_time,
            "paired_checkpoint_invariant": True,
        },
        "experiment_arms": {
            "control": {
                "id": "PRICE_ONLY_CONTROL",
                "features": list(model_control),
                "excluded": ["close_price"],
            },
            "treatment": {
                "id": "PRICE_PLUS_HYBRID_CONTEXT",
                "features": list(model_treatment),
                "added_features": list(context),
                "excluded": ["close_price"],
            },
            "same_checkpoint_rows_required": True,
            "same_targets_required": True,
            "same_folds_required": True,
            "same_model_family_and_budget_required": True,
            "same_random_seeds_required": True,
            "same_missing_value_policy_required": True,
            "treatment_only_difference": "98_LOCKED_HYBRID_CONTEXT_FEATURES",
        },
        "checkpoint_contract": {
            "interval_minutes": 5,
            "selection": "UTC_MINUTE_DIVISIBLE_BY_5",
            "base_quality_required": "OK",
            "outcome_based_row_filtering_allowed": False,
            "treatment_availability_based_row_filtering_allowed": False,
            "missing_future_path_action": "CENSOR_IDENTICALLY_FROM_BOTH_ARMS",
            "scheduled_closure_rule": (
                "CHECKPOINT_AND_HORIZON_END_MUST_SHARE_ICMARKETS_BROKER_LOCAL_DATE"
            ),
            "scheduled_closure_rule_uses_prices": False,
        },
        "target_contract": {
            "purpose": "M1_PATH_INFORMATION_SCREENING_NOT_PORTFOLIO_PNL",
            "sides": list(SIDES),
            "horizons_minutes": list(HORIZONS),
            "source": "HASH_VERIFIED_ICMARKETS_STANDARD_XAUUSD_M1_BID_BARS",
            "entry_exit_approximation": (
                "LONG_ASK_APPROX_FROM_BID_PLUS_ENTRY_SPREAD_TO_FUTURE_BID;"
                "SHORT_BID_TO_FUTURE_ASK_APPROX_FROM_BID_PLUS_FUTURE_SPREAD"
            ),
            "costs": {
                "spread": "RECORDED_M1_SPREAD_POINTS_AT_ENTRY_AND_EXIT",
                "slippage_ticks_per_side": 1.0,
                "commission_per_lot_per_side": 0.0,
                "pricing_type": "ICMARKETS_STANDARD",
            },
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
            "past_scale_by_horizon": {
                "15": "avg_range_15m * close_price / tick_size",
                "60": "avg_range_60m * close_price / tick_size",
                "240": "avg_range_240m * close_price / tick_size",
            },
            "scale_floor": "max(past_scale_ticks, estimated_round_trip_cost_ticks, 1)",
            "fixed_horizon_forces_trade_exit": False,
            "stop_or_take_profit_selected_before_forecast": False,
            "limitations": [
                "M1_OHLC_CANNOT_RESOLVE_INTRAMINUTE_PATH_ORDER",
                "NO_LATENCY_REJECTION_OR_FILL_SIMULATION",
                "SCREENING_RESULT_CANNOT_APPROVE_TRADING",
                "LATER_TICK_ACCURATE_CONFIRMATION_REQUIRED_IF_SCREEN_PASSES",
            ],
        },
        "chronology": {
            "development_start": "2024-09-10T00:00:00+00:00",
            "development_end_exclusive": "2026-06-30T00:00:00+00:00",
            "folds": [
                {
                    "fold_id": fold_id,
                    "train_start": "2024-09-10T00:00:00+00:00",
                    "train_end_exclusive": train_end,
                    "validation_start": train_end,
                    "validation_end_exclusive": validation_end,
                }
                for fold_id, train_end, validation_end in FOLDS
            ],
            "nested_rank_fit_fraction_of_train": 0.75,
            "nested_calibration_fraction_of_train": 0.25,
            "purge_minutes_equals_target_horizon": True,
            "validation_never_fits_calibrates_or_selects": True,
            "no_historical_test_claimed_untouched": True,
            "prospective_start_on_or_after": "2026-07-06T00:00:00+00:00",
            "prospective_outcomes_remain_sealed": True,
        },
        "model_contract": {
            "binary_family": "FIXED_HISTOGRAM_GRADIENT_BOOSTING_CLASSIFIER",
            "regression_family": "FIXED_HISTOGRAM_GRADIENT_BOOSTING_REGRESSOR",
            "max_iter": 120,
            "learning_rate": 0.05,
            "max_leaf_nodes": 15,
            "min_samples_leaf": 200,
            "l2_regularization": 1.0,
            "random_seed": 1729,
            "early_stopping": False,
            "weighting_variants": ["UNWEIGHTED", "BOUNDED_BALANCED_MAX_2X"],
            "weighting_selection": "LATER_TRAIN_CALIBRATED_BRIER_THEN_UNWEIGHTED",
            "probability_calibration": "PLATT_SIGMOID_LATER_TRAIN_ONLY",
            "regression_bias_calibration": "MEDIAN_LATER_TRAIN_RESIDUAL",
            "uncertainty": "LATER_TRAIN_ABSOLUTE_RESIDUAL_80TH_PERCENTILE",
            "missing_value_policy": (
                "PRESERVE_EXPLICIT_AVAILABLE_AGE_STALE_FLAGS_AND_PASS_NUMERIC_NULL_AS_NAN"
            ),
            "search_budget_per_arm_is_identical": True,
        },
        "metrics": {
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
            "paired": [
                "treatment_minus_control_roc_auc",
                "treatment_to_control_brier_ratio",
                "treatment_to_control_log_loss_ratio",
                "treatment_to_control_mae_ratio",
            ],
        },
        "gates": {
            "binary_fold_absolute": {
                "minimum_validation_rows": 500,
                "minimum_positive_and_negative_rows": 100,
                "minimum_roc_auc": 0.55,
                "minimum_top_decile_lift": 1.10,
                "maximum_brier_ratio_to_train_prior": 0.99,
                "maximum_log_loss_ratio_to_train_prior": 0.99,
                "maximum_expected_calibration_error": 0.08,
            },
            "binary_fold_paired_improvement": {
                "minimum_roc_auc_delta": 0.01,
                "maximum_brier_ratio_to_control": 0.99,
                "maximum_log_loss_ratio_to_control": 0.99,
            },
            "regression_fold_absolute": {
                "maximum_mae_ratio_to_train_median": 0.99,
                "minimum_residual_interval_coverage": 0.65,
                "maximum_residual_interval_coverage": 0.95,
            },
            "regression_fold_paired_improvement": {
                "maximum_mae_ratio_to_control": 0.99
            },
            "side_horizon_package": {
                "requires_both_binary_and_all_regression_targets": True,
                "minimum_passing_folds_out_of_5": 4,
                "final_two_folds_must_pass": True,
            },
            "branch_pass": (
                "AT_LEAST_ONE_LONG_AND_ONE_SHORT_SIDE_HORIZON_PACKAGE_PASS"
            ),
            "no_threshold_rescue_after_results": True,
            "failure_action": "REJECT_HYBRID_INFORMATION_SET_FOR_THIS_MODEL_AND_TARGET_CONTRACT",
        },
        "interpretation": {
            "what_a_pass_means": (
                "HYBRID_CONTEXT_ADDS_STABLE_DEVELOPMENT_INFORMATION_BEYOND_PRICE_CONTROL"
            ),
            "what_a_pass_does_not_mean": (
                "NO_PROFITABILITY_HOLDOUT_SHADOW_DEMO_OR_LIVE_APPROVAL"
            ),
            "next_if_pass": "BUILD_TICK_ACCURATE_CONFIRMATION_PROTOCOL_FOR_PASSED_PACKAGES",
            "next_if_fail": "CLOSE_THIS_HYBRID_INFORMATION_ABLATION_WITHOUT_RETUNING",
        },
        "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
        **_SAFE_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_hybrid_ablation_protocol(protocol)
    return protocol


def validate_hybrid_ablation_protocol(protocol: Mapping[str, Any]) -> None:
    """Fail closed if the paired experiment or safety boundary changes."""

    if protocol.get("source") != "xauusd_hybrid_feature_ablation_protocol":
        raise ValueError("unsupported hybrid ablation protocol source")
    if protocol.get("status") != "LOCKED_BEFORE_PAIRED_HYBRID_ABLATION":
        raise ValueError("hybrid ablation protocol status changed")
    arms = protocol.get("experiment_arms", {})
    if arms.get("same_checkpoint_rows_required") is not True:
        raise ValueError("hybrid ablation permits unpaired checkpoints")
    if arms.get("same_targets_required") is not True:
        raise ValueError("hybrid ablation permits different targets")
    if arms.get("treatment_only_difference") != "98_LOCKED_HYBRID_CONTEXT_FEATURES":
        raise ValueError("hybrid ablation treatment difference changed")
    control = tuple(arms.get("control", {}).get("features", ()))
    treatment = tuple(arms.get("treatment", {}).get("features", ()))
    added = tuple(arms.get("treatment", {}).get("added_features", ()))
    if len(control) != 50 or len(added) != 98 or treatment != control + added:
        raise ValueError("hybrid ablation feature arms are not the frozen 50/148 design")
    target = protocol.get("target_contract", {})
    if tuple(target.get("sides", ())) != SIDES:
        raise ValueError("hybrid ablation sides changed")
    if tuple(target.get("horizons_minutes", ())) != HORIZONS:
        raise ValueError("hybrid ablation horizons changed")
    if target.get("stop_or_take_profit_selected_before_forecast") is not False:
        raise ValueError("hybrid ablation selected stop/target before forecast")
    costs = target.get("costs", {})
    if costs.get("pricing_type") != "ICMARKETS_STANDARD":
        raise ValueError("hybrid ablation pricing type changed")
    if float(costs.get("commission_per_lot_per_side", -1)) != 0:
        raise ValueError("ICMarkets Standard hybrid commission must be zero")
    chronology = protocol.get("chronology", {})
    actual_folds = tuple(
        (
            row.get("fold_id"),
            row.get("train_end_exclusive"),
            row.get("validation_end_exclusive"),
        )
        for row in chronology.get("folds", ())
    )
    if actual_folds != FOLDS:
        raise ValueError("hybrid ablation chronological folds changed")
    if chronology.get("validation_never_fits_calibrates_or_selects") is not True:
        raise ValueError("hybrid ablation permits validation leakage")
    if chronology.get("prospective_outcomes_remain_sealed") is not True:
        raise ValueError("hybrid ablation opens prospective outcomes")
    model = protocol.get("model_contract", {})
    if model.get("search_budget_per_arm_is_identical") is not True:
        raise ValueError("hybrid ablation search budgets differ")
    if model.get("random_seed") != 1729 or model.get("max_iter") != 120:
        raise ValueError("hybrid ablation model budget changed")
    if protocol.get("gates", {}).get("no_threshold_rescue_after_results") is not True:
        raise ValueError("hybrid ablation permits result-driven threshold rescue")
    for key, expected in _SAFE_FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe hybrid ablation flag: {key}")
    supplied = str(protocol.get("protocol_sha256", ""))
    if supplied != _content_hash(protocol):
        raise ValueError("hybrid ablation protocol content hash mismatch")


def _validate_source_inventory(
    control: tuple[str, ...],
    context: tuple[str, ...],
    row_count: int,
    trading_dates: int,
) -> None:
    if len(control) != 51 or "close_price" not in control:
        raise ValueError("hybrid ablation requires the exact 51-feature control source")
    if len(context) != 98:
        raise ValueError("hybrid ablation requires the exact 98-feature context source")
    if len(set(control)) != len(control) or len(set(context)) != len(context):
        raise ValueError("hybrid ablation source feature names are duplicated")
    if row_count <= 0 or trading_dates < 252:
        raise ValueError("hybrid ablation source has insufficient development coverage")


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("hybrid ablation created_at must be timezone-aware")
    return value.astimezone(UTC)


def _content_hash(value: Mapping[str, Any]) -> str:
    payload = dict(value)
    payload.pop("protocol_sha256", None)
    encoded = json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
