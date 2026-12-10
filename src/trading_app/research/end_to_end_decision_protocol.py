"""Locked reset from isolated forecasts to one end-to-end XAUUSD decision problem."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Mapping

ACTIONS = ("NO_TRADE", "WAIT", "LONG", "SHORT", "HOLD", "REDUCE", "EXIT")
SIDES = ("LONG", "SHORT")
PATH_HORIZONS_MINUTES = (2, 5, 10, 15, 30, 60, 240, 1440)

_SAFETY_FLAGS = {
    "blueprint_opened": True,
    "rejected_development_report_metadata_opened": True,
    "source_market_rows_opened": False,
    "new_target_values_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def build_end_to_end_decision_protocol(
    *,
    protocol_id: str,
    created_at: datetime,
    blueprint_path: str,
    blueprint_sha256: str,
    rejected_artifact: str,
    rejected_manifest_sha256: str,
    rejected_report_sha256: str,
    rejected_status: str,
) -> dict[str, Any]:
    """Freeze the corrected research direction before new rows or outcomes are read."""

    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise ValueError("end-to-end protocol timestamp must be timezone-aware")
    for name, value in (
        ("blueprint_sha256", blueprint_sha256),
        ("rejected_manifest_sha256", rejected_manifest_sha256),
        ("rejected_report_sha256", rejected_report_sha256),
    ):
        if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
            raise ValueError(f"{name} must be a lowercase SHA-256 digest")
    if rejected_status != "HYBRID_CONTEXT_ABLATION_REJECTED_ON_DEVELOPMENT":
        raise ValueError("end-to-end reset requires the rejected hybrid-ablation result")

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_end_to_end_decision_research_protocol",
        "protocol_id": protocol_id,
        "created_at": created_at.isoformat(),
        "status": "LOCKED_RESET_BEFORE_DECISION_EPISODE_DATASET",
        "instrument": "XAUUSD",
        "broker_scope": "ICMARKETS_STANDARD_DEMO_RESEARCH",
        "authoritative_blueprint": {
            "path": blueprint_path,
            "sha256": blueprint_sha256,
            "controlling_sections": [
                "Core decision model",
                "Labels: teaching path, not merely direction",
                "Model portfolio",
                "Trade construction and deterministic risk",
                "Dynamic entry and exit",
                "End-to-end model training recipe",
            ],
        },
        "closed_branch": {
            "artifact": rejected_artifact,
            "manifest_sha256": rejected_manifest_sha256,
            "report_sha256": rejected_report_sha256,
            "status": rejected_status,
            "hypothesis": (
                "LOCKED_XAUUSD_PRICE_FEATURES_PLUS_XAGUSD_US500_US30_FRED_CONTEXT_"
                "FOR_FIXED_PATH_COMPONENT_TARGETS"
            ),
            "decision": "CLOSED_WITHOUT_THRESHOLD_SEED_OR_COMPLEXITY_RESCUE",
            "may_be_used_as_future_reference": True,
            "may_be_retuned_after_observed_failure": False,
        },
        "decision_problem": {
            "objective": (
                "CHOOSE_THE_BEST_BROKER_EXECUTABLE_LONG_SHORT_WAIT_OR_NO_TRADE_"
                "ACTION_AFTER_COSTS_AND_WHEN_OPEN_CHOOSE_HOLD_REDUCE_OR_EXIT"
            ),
            "actions": list(ACTIONS),
            "candidate_sides": list(SIDES),
            "long_and_short_opportunity_models_are_independent": True,
            "final_policy_compares_both_sides_and_abstention": True,
            "direction_probability_alone_can_never_authorize_a_trade": True,
        },
        "decision_clock": {
            "flat_regular_scan": "EACH_COMPLETED_M5_CHECKPOINT",
            "flat_event_scan": "QUALITY_APPROVED_SCHEDULED_EVENT_CHECKPOINT",
            "open_position_supervision": "EACH_COMPLETED_M1_CHECKPOINT",
            "tick_data_role": "EXECUTION_AND_STOP_PATH_REALISM_WHERE_AVAILABLE",
            "fixed_horizon_forces_exit": False,
        },
        "information_contract": {
            "entry_timing": ["M1", "M5"],
            "local_structure": ["M15", "M30"],
            "higher_context": ["H1", "H4", "D1"],
            "higher_timeframe_alignment_is_a_hard_entry_rule": False,
            "price_families": [
                "returns_and_momentum",
                "range_and_volatility",
                "market_structure_and_liquidity_levels",
                "spread_and_quote_quality",
                "session_and_time_to_close",
            ],
            "context_families": [
                "cross_asset_point_in_time_context",
                "official_macro_release_context",
                "event_lockout_and_post_event_state",
            ],
            "fred_level_is_a_standalone_intraday_signal": False,
            "feature_families_require_out_of_fold_ablation": True,
            "future_revisions_and_final_unavailable_candles_forbidden": True,
        },
        "forecast_contract": {
            "path_horizons_minutes": list(PATH_HORIZONS_MINUTES),
            "horizons_describe_path_and_do_not_force_position_expiry": True,
            "for_each_side": [
                "calibrated_probability_positive_after_costs",
                "return_quantiles_after_costs",
                "mfe_quantiles",
                "mae_quantiles",
                "stop_before_target_probability_by_candidate_geometry",
                "time_to_target_stop_invalidation_and_signal_decay",
                "wait_for_better_entry_utility",
                "model_disagreement_and_out_of_distribution_score",
            ],
            "cost_forecasts": ["spread_quantiles", "slippage_quantiles", "commission"],
            "exact_future_price_point_prediction_is_primary_target": False,
        },
        "candidate_geometry": {
            "generated_for_both_sides": True,
            "initial_stop_candidates": [
                "confirmed_structure_invalidation",
                "past_only_volatility_multiple",
                "predicted_mae_quantile_after_path_model_exists",
            ],
            "target_zones": [
                "risk_multiple_reference",
                "confirmed_structure_reference",
                "predicted_mfe_quantile_reference",
            ],
            "target_zone_is_mandatory_forced_exit": False,
            "hard_protective_stop_is_always_required_for_eligible_plan": True,
            "generator_must_be_frozen_before_model_selection": True,
        },
        "specialist_portfolio": {
            "market_state": "REGIME_LIQUIDITY_EVENT_AND_OUT_OF_DISTRIBUTION_CONTEXT",
            "direction_return": "TWO_SIDED_PROBABILITIES_AND_RETURN_QUANTILES",
            "path": "MFE_MAE_AND_STOP_BEFORE_TARGET_DISTRIBUTIONS",
            "time": "CENSORED_TIME_TO_EVENT_OR_SIGNAL_DECAY",
            "cost": "SPREAD_SLIPPAGE_AND_FILL_RISK",
            "meta_policy_inputs": (
                "OUT_OF_FOLD_SPECIALIST_FORECASTS_PLUS_COMPACT_REGIME_QUALITY_AND_COST"
            ),
            "monolithic_unconstrained_super_model": False,
            "deep_learning_or_reinforcement_learning_authorized": False,
        },
        "policy_and_risk": {
            "entry_comparison": ["LONG_UTILITY", "SHORT_UTILITY", "WAIT", "NO_TRADE"],
            "utility_includes": [
                "expected_return",
                "spread",
                "commission",
                "slippage",
                "downside_tail_risk",
                "forecast_uncertainty",
            ],
            "conflicting_long_and_short_scores_default_to_abstention": True,
            "model_proposes_geometry_but_never_sets_unbounded_risk": True,
            "deterministic_risk_service_can_reject_or_resize": True,
            "initial_stop_may_be_tightened_but_not_widened_beyond_initial_risk": True,
            "position_size_uses_broker_profit_math_and_owner_risk_limits": True,
        },
        "position_lifecycle": {
            "flat_actions": ["NO_TRADE", "WAIT", "LONG", "SHORT"],
            "open_actions": ["HOLD", "REDUCE", "EXIT"],
            "reforecast_while_open": True,
            "exit_reasons": [
                "protective_stop",
                "account_or_portfolio_emergency",
                "structural_invalidation",
                "forecast_reversal_or_confidence_decay",
                "partial_profit_or_target_zone",
                "approved_trailing_logic",
                "time_to_event_expiry_or_failure_to_progress",
                "abnormal_spread_or_liquidity_policy",
            ],
            "original_forecast_horizon_alone_forces_hold": False,
        },
        "chronology_and_evaluation": {
            "ordered_stages": [
                "LOCK_DECISION_EPISODE_DATASET_CONTRACT",
                "BUILD_AND_AUDIT_DEVELOPMENT_EPISODES",
                "FIT_OUT_OF_FOLD_SPECIALISTS_ON_TRAIN_ONLY",
                "CALIBRATE_ON_LATER_TRAIN",
                "SELECT_ONE_POLICY_ON_VALIDATION_WITH_REALISTIC_SIMULATION",
                "FREEZE_COMPLETE_MODEL_POLICY_RISK_BUNDLE",
                "OPEN_TEST_ONCE_FOR_CONFIRMATION",
                "RUN_PROSPECTIVE_SHADOW_IF_TEST_PASSES",
            ],
            "purged_embargoed_chronological_walk_forward_required": True,
            "overlapping_path_windows_must_be_purged": True,
            "specialist_stacking_uses_out_of_fold_predictions": True,
            "validation_must_include_after_cost_event_driven_simulation": True,
            "test_may_not_select_features_models_or_thresholds": True,
            "holdout_and_prospective_open_only_after_prior_gates": True,
            "failure_does_not_relax_thresholds": True,
        },
        "success_definition": {
            "forecast_quality_required": True,
            "calibration_required": True,
            "positive_expectancy_after_stressed_costs_required": True,
            "drawdown_within_owner_approved_risk_budget_required": True,
            "stability_across_time_sessions_and_regimes_required": True,
            "profit_may_not_depend_on_one_month_or_event": True,
            "must_materially_beat_no_trade_naive_and_simple_rule_references": True,
            "accuracy_percentage_alone_is_not_a_promotion_gate": True,
        },
        "implementation_boundary": {
            "this_artifact_authorizes": "DECISION_EPISODE_DATASET_CONTRACT_ONLY",
            "next_action": "BUILD_DECISION_EPISODE_DATASET_CONTRACT_WITHOUT_TRAINING",
            "new_model_training_authorized": False,
            "test_or_holdout_evaluation_authorized": False,
            "pnl_calculation_authorized": False,
            "shadow_or_execution_authorized": False,
        },
        **_SAFETY_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_end_to_end_decision_protocol(protocol)
    return protocol


def validate_end_to_end_decision_protocol(protocol: Mapping[str, Any]) -> None:
    """Fail closed if the reset is changed into a training or trading authorization."""

    if protocol.get("source") != "xauusd_end_to_end_decision_research_protocol":
        raise ValueError("end-to-end protocol source is invalid")
    if protocol.get("status") != "LOCKED_RESET_BEFORE_DECISION_EPISODE_DATASET":
        raise ValueError("end-to-end protocol status is invalid")
    decision = protocol.get("decision_problem", {})
    if tuple(decision.get("actions", ())) != ACTIONS:
        raise ValueError("end-to-end action space changed")
    if tuple(decision.get("candidate_sides", ())) != SIDES:
        raise ValueError("end-to-end candidate sides changed")
    if decision.get("final_policy_compares_both_sides_and_abstention") is not True:
        raise ValueError("end-to-end policy no longer compares both directions")
    clock = protocol.get("decision_clock", {})
    if clock.get("fixed_horizon_forces_exit") is not False:
        raise ValueError("end-to-end protocol turned horizons into forced exits")
    information = protocol.get("information_contract", {})
    if information.get("higher_timeframe_alignment_is_a_hard_entry_rule") is not False:
        raise ValueError("end-to-end protocol hard-gates higher-timeframe alignment")
    geometry = protocol.get("candidate_geometry", {})
    if geometry.get("hard_protective_stop_is_always_required_for_eligible_plan") is not True:
        raise ValueError("end-to-end protocol removed the protective stop")
    if geometry.get("target_zone_is_mandatory_forced_exit") is not False:
        raise ValueError("end-to-end protocol made target zones forced exits")
    boundary = protocol.get("implementation_boundary", {})
    if boundary.get("new_model_training_authorized") is not False:
        raise ValueError("end-to-end reset prematurely authorized training")
    if boundary.get("next_action") != "BUILD_DECISION_EPISODE_DATASET_CONTRACT_WITHOUT_TRAINING":
        raise ValueError("end-to-end protocol next action changed")
    closed = protocol.get("closed_branch", {})
    if closed.get("may_be_retuned_after_observed_failure") is not False:
        raise ValueError("end-to-end protocol permits post-result rescue")
    for key, expected in _SAFETY_FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe end-to-end protocol flag: {key}")
    content = dict(protocol)
    declared = str(content.pop("protocol_sha256", ""))
    if declared != _content_hash(content):
        raise ValueError("end-to-end protocol content hash mismatch")


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
