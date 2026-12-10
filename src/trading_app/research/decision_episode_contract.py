"""Blueprint-aligned dataset contract for XAUUSD entry and position episodes."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Mapping

SIDES = ("LONG", "SHORT")
ENTRY_HORIZONS_MINUTES = (2, 5, 10, 15, 30, 60, 240, 1440)
SUPERVISION_HORIZONS_MINUTES = (2, 5, 10, 15, 30, 60)
STOP_GEOMETRIES = ("STRUCTURE_20", "VOL_1_0", "VOL_1_5", "VOL_2_0")
WAIT_PROBES = ("PULLBACK_0_25_VOL", "CONTINUATION_0_25_VOL")

_SAFETY_FLAGS = {
    "reset_protocol_metadata_opened": True,
    "source_market_rows_opened": False,
    "target_values_opened": False,
    "development_outcomes_opened": False,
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


def build_decision_episode_contract(
    *,
    contract_id: str,
    created_at: datetime,
    reset_protocol: str,
    reset_manifest_sha256: str,
    reset_protocol_file_sha256: str,
    reset_protocol_sha256: str,
) -> dict[str, Any]:
    """Define exact rows, prices, labels, chronology, and no-training boundary."""

    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise ValueError("decision-episode contract timestamp must be timezone-aware")
    for name, value in (
        ("reset_manifest_sha256", reset_manifest_sha256),
        ("reset_protocol_file_sha256", reset_protocol_file_sha256),
        ("reset_protocol_sha256", reset_protocol_sha256),
    ):
        _require_sha256(name, value)

    contract: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_decision_episode_dataset_contract",
        "contract_id": contract_id,
        "created_at": created_at.isoformat(),
        "status": "DECISION_EPISODE_CONTRACT_LOCKED_NO_ROWS_OPENED",
        "instrument": "XAUUSD",
        "broker_contract": {
            "broker": "ICMarkets",
            "account_type": "demo",
            "pricing_type": "STANDARD",
            "broker_symbol": "XAUUSD",
            "commission_per_lot_per_side": 0.0,
            "commission_reason": "STANDARD_MARKUP_IS_ALREADY_PRESENT_IN_OBSERVED_SPREAD",
            "spread_source": "CONTEMPORANEOUS_RECORDED_BID_ASK_OR_M1_SPREAD",
            "slippage_points_per_side_base": 1,
            "validation_cost_multipliers": [1.0, 1.5, 2.0],
            "swap_required_for_paths_crossing_rollover": True,
            "missing_swap_censors_financing_dependent_net_labels": True,
        },
        "reset_binding": {
            "path": reset_protocol,
            "manifest_sha256": reset_manifest_sha256,
            "protocol_file_sha256": reset_protocol_file_sha256,
            "protocol_sha256": reset_protocol_sha256,
            "required_status": "LOCKED_RESET_BEFORE_DECISION_EPISODE_DATASET",
        },
        "source_requirements": {
            "primary": "HASH_VERIFIED_ICMARKETS_STANDARD_XAUUSD_M1_BID_OHLC_AND_SPREAD",
            "tick_fidelity": "USE_VERIFIED_BID_ASK_TICKS_WHERE_AVAILABLE",
            "bar_proxy": (
                "M1_BID_OHLC_PLUS_RECORDED_SPREAD_WITH_AMBIGUOUS_INTRAMINUTE_"
                "BARRIER_ORDER_CENSORED"
            ),
            "tick_confirmation_required_before_strategy_pnl_or_promotion": True,
            "all_source_manifests_must_be_bound_before_rows_are_built": True,
            "no_interpolation_of_missing_executable_minutes": True,
            "crossed_or_stale_quotes_are_invalid": True,
        },
        "row_identity": {
            "flat_decision_key": [
                "broker_profile",
                "symbol",
                "checkpoint_utc",
            ],
            "candidate_key": ["flat_decision_key", "side", "geometry_id"],
            "episode_key": ["candidate_key", "entry_mode", "entry_trigger_id"],
            "supervision_key": ["episode_key", "supervision_checkpoint_utc"],
            "keys_are_deterministic_and_unique": True,
        },
        "flat_decision_rows": {
            "checkpoint": "EACH_COMPLETED_UTC_ALIGNED_M5_BAR",
            "feature_cutoff": "ONLY_INFORMATION_WITH_AVAILABLE_AT_OR_BEFORE_CHECKPOINT",
            "entry_time": "FIRST_EXECUTABLE_QUOTE_AFTER_CHECKPOINT_AND_DECLARED_LATENCY",
            "one_policy_row_per_checkpoint": True,
            "two_independent_side_views_per_checkpoint": list(SIDES),
            "side_views_share_identical_checkpoint_features": True,
            "higher_timeframe_alignment_is_not_an_eligibility_filter": True,
            "event_rows": "SEPARATE_DEDUPLICATED_QUALITY_APPROVED_EVENT_CHECKPOINTS",
        },
        "executable_price_rules": {
            "long_entry": "ASK",
            "long_mark_stop_and_exit": "BID",
            "short_entry": "BID",
            "short_mark_stop_and_exit": "ASK",
            "market_entry_never_uses_completed_candle_close_as_fill": True,
            "tick_entry": "FIRST_SIDE_CORRECT_QUOTE_AT_OR_AFTER_DECISION_PLUS_LATENCY",
            "m1_proxy_entry": "NEXT_M1_SIDE_CORRECT_OPEN_PLUS_DECLARED_SLIPPAGE",
            "gap_through_stop_exit": "FIRST_EXECUTABLE_SIDE_CORRECT_QUOTE_NOT_STOP_PRICE",
        },
        "past_only_scale": {
            "name": "PAST_VOLATILITY_UNIT_TICKS",
            "formula": "MAX(ATR20_COMPLETED_M1_TICKS,MEDIAN_SPREAD20_TICKS,1)",
            "normalization_statistics_fit_on_fold_train_only": True,
        },
        "candidate_geometry": {
            "sides": list(SIDES),
            "stop_geometry_ids": list(STOP_GEOMETRIES),
            "structure_20_long": (
                "LOWEST_BID_LOW_OF_PREVIOUS_20_COMPLETED_M1_BARS_MINUS_"
                "ONE_BASE_SLIPPAGE_BUFFER"
            ),
            "structure_20_short": (
                "HIGHEST_RECONSTRUCTED_ASK_HIGH_OF_PREVIOUS_20_COMPLETED_M1_BARS_PLUS_"
                "ONE_BASE_SLIPPAGE_BUFFER"
            ),
            "volatility_stop_multipliers": [1.0, 1.5, 2.0],
            "duplicate_price_geometries_are_deduplicated": True,
            "broker_minimum_stop_and_risk_feasibility_are_recorded_not_ignored": True,
            "target_zone_r_multiples": [1.0, 2.0, 3.0],
            "target_zones_are_diagnostics_not_forced_exits": True,
            "hard_stop_ends_the_counterfactual_episode": True,
            "post_stop_recovery_is_never_used": True,
            "predicted_mae_may_propose_geometry_only_after_out_of_fold_path_forecast": True,
        },
        "wait_probe_contract": {
            "probe_ids": list(WAIT_PROBES),
            "expiry_minutes": 15,
            "distance_ticks": "0.25_TIMES_PAST_VOLATILITY_UNIT_TICKS",
            "long_pullback_trigger": "ASK_AT_OR_BELOW_REFERENCE_ASK_MINUS_DISTANCE",
            "long_continuation_trigger": "ASK_AT_OR_ABOVE_REFERENCE_ASK_PLUS_DISTANCE",
            "short_pullback_trigger": "BID_AT_OR_ABOVE_REFERENCE_BID_PLUS_DISTANCE",
            "short_continuation_trigger": "BID_AT_OR_BELOW_REFERENCE_BID_MINUS_DISTANCE",
            "fill_uses_first_executable_trigger_quote_plus_slippage": True,
            "unfilled_probe_expires_without_invented_fill": True,
            "labels_compare_immediate_and_waited_paths_without_recommended_action": True,
        },
        "entry_path_labels": {
            "horizons_minutes": list(ENTRY_HORIZONS_MINUTES),
            "for_each_side_and_horizon": [
                "endpoint_net_ticks_after_costs",
                "mfe_ticks_and_time",
                "mae_ticks_and_time",
                "positive_after_costs",
                "path_complete_or_censor_reason",
            ],
            "for_each_geometry": [
                "stop_touched",
                "time_to_stop",
                "zone_1r_2r_3r_touch_and_time",
                "first_stop_or_zone_event",
                "broker_and_risk_feasibility",
            ],
            "for_each_wait_probe": [
                "filled_or_expired",
                "time_to_fill",
                "waited_path_net_mfe_mae",
                "utility_delta_vs_immediate_before_position_sizing",
            ],
            "fixed_horizon_is_a_path_probe_not_forced_exit": True,
            "best_hindsight_exit_minute_is_not_a_label": True,
        },
        "open_position_supervision_rows": {
            "research_episode_seeds": (
                "UTC_HOURLY_FLAT_CHECKPOINTS_PLUS_QUALITY_APPROVED_EVENT_CHECKPOINTS"
            ),
            "canonical_safety_envelope": (
                "FARTHEST_VALID_OF_STRUCTURE_20_AND_VOL_1_5_CAPPED_AT_VOL_2_0"
            ),
            "checkpoint": "EACH_COMPLETED_M1_AFTER_COUNTERFACTUAL_FILL",
            "maximum_research_window_minutes": 240,
            "maximum_window_is_CENSOR_BOUNDARY_NOT_FORCED_LIVE_EXIT": True,
            "horizons_minutes": list(SUPERVISION_HORIZONS_MINUTES),
            "outputs": [
                "immediate_executable_close_net_ticks",
                "remaining_endpoint_net_ticks_by_horizon",
                "remaining_mfe_mae_and_times",
                "remaining_stop_headroom_ticks",
                "failure_to_progress_state",
                "new_structure_invalidation_state",
                "spread_liquidity_and_event_state",
            ],
            "recommended_hold_reduce_or_exit_action_is_not_a_hindsight_label": True,
            "episode_ends_at_hard_stop_invalid_data_or_research_censor_boundary": True,
        },
        "censoring": {
            "horizon_specific_so_shorter_valid_labels_survive": True,
            "reasons": [
                "MISSING_EXECUTABLE_MINUTE",
                "STALE_OR_CROSSED_QUOTE",
                "AMBIGUOUS_M1_BARRIER_ORDER",
                "SCHEDULED_MARKET_CLOSURE",
                "SOURCE_END",
                "FOLD_BOUNDARY_CROSSING",
                "HARD_STOP_ALREADY_ENDED_EPISODE",
                "MISSING_REQUIRED_SWAP_OR_BROKER_RULE",
            ],
            "scheduled_closure_is_never_interpolated": True,
            "ambiguous_same_bar_stop_and_zone_touch_is_censored_without_ticks": True,
            "censored_is_neither_win_nor_loss": True,
        },
        "chronology": {
            "all_market_information_through_exclusive": "2026-07-03T00:00:00+00:00",
            "historical_role": "DEVELOPMENT_ONLY_BECAUSE_PREVIOUS_RESEARCH_INSPECTED_IT",
            "walk_forward_unit": "COMPLETED_UTC_TRADING_MONTH",
            "minimum_expanding_train_months": 12,
            "later_train_calibration_months": 1,
            "validation_months": 1,
            "step_months": 1,
            "purge_minutes_equals_maximum_target_horizon": 1440,
            "embargo_minutes_after_boundary": 1440,
            "feature_scalers_regimes_and_support_fit_on_fold_train_only": True,
            "out_of_fold_predictions_required_for_meta_policy": True,
            "prospective_confirmation_pool_starts": "2026-07-06T00:00:00+00:00",
            "prospective_confirmation_outcomes_remain_sealed": True,
            "final_holdout_must_be_locked_prospectively_after_bundle_freeze": True,
        },
        "quality_gate_before_label_build": {
            "required": [
                "SOURCE_MANIFESTS_HASH_VERIFIED",
                "BROKER_PROFILE_IS_ICMARKETS_STANDARD",
                "COMMISSION_IS_ZERO_AND_SPREAD_IS_OBSERVED",
                "M5_AND_M1_CHECKPOINT_BOUNDARIES_ARE_ALIGNED",
                "NO_DUPLICATE_OR_OUT_OF_ORDER_SOURCE_ROWS",
                "EXPECTED_ROW_CAPACITY_REPORTED_BY_MONTH_AND_SESSION",
                "EXPECTED_CENSOR_CAPACITY_REPORTED_BY_HORIZON",
                "TICK_COVERAGE_REPORTED_SEPARATELY_FROM_M1_PROXY",
            ],
            "all_must_pass_before_target_values_open": True,
        },
        "evaluation_boundary": {
            "forecast_metrics": [
                "calibration",
                "proper_probability_scores",
                "quantile_coverage_and_pinball_loss",
                "time_to_event_concordance_and_calibration",
            ],
            "economic_metrics_after_model_is_frozen": [
                "expectancy_after_base_and_stressed_costs",
                "drawdown_and_tail_loss",
                "trade_coverage_and_abstention",
                "stability_by_month_session_regime_and_event_state",
            ],
            "tick_confirmation_required_before_economic_promotion": True,
            "accuracy_alone_cannot_pass": True,
        },
        "implementation_boundary": {
            "this_artifact_authorizes": "SOURCE_METADATA_AND_CAPACITY_AUDIT_ONLY",
            "next_action": "AUDIT_DECISION_EPISODE_SOURCE_CAPACITY_WITHOUT_TARGETS",
            "dataset_rows_authorized": False,
            "target_values_authorized": False,
            "model_training_authorized": False,
            "test_holdout_or_prospective_open_authorized": False,
            "pnl_shadow_or_execution_authorized": False,
        },
        **_SAFETY_FLAGS,
    }
    contract["contract_sha256"] = _content_hash(contract)
    validate_decision_episode_contract(contract)
    return contract


def validate_decision_episode_contract(contract: Mapping[str, Any]) -> None:
    """Reject leakage, wrong execution sides, forced exits, or premature training."""

    if contract.get("source") != "xauusd_decision_episode_dataset_contract":
        raise ValueError("decision-episode contract source is invalid")
    if contract.get("status") != "DECISION_EPISODE_CONTRACT_LOCKED_NO_ROWS_OPENED":
        raise ValueError("decision-episode contract status is invalid")
    broker = contract.get("broker_contract", {})
    if broker.get("pricing_type") != "STANDARD":
        raise ValueError("decision-episode contract requires Standard pricing")
    if float(broker.get("commission_per_lot_per_side", -1)) != 0:
        raise ValueError("IC Markets Standard commission must be zero")
    prices = contract.get("executable_price_rules", {})
    expected_prices = {
        "long_entry": "ASK",
        "long_mark_stop_and_exit": "BID",
        "short_entry": "BID",
        "short_mark_stop_and_exit": "ASK",
    }
    if any(prices.get(key) != value for key, value in expected_prices.items()):
        raise ValueError("decision-episode executable price side changed")
    geometry = contract.get("candidate_geometry", {})
    if tuple(geometry.get("stop_geometry_ids", ())) != STOP_GEOMETRIES:
        raise ValueError("decision-episode stop geometry inventory changed")
    if geometry.get("target_zones_are_diagnostics_not_forced_exits") is not True:
        raise ValueError("decision-episode target zones became forced exits")
    entry = contract.get("entry_path_labels", {})
    if tuple(entry.get("horizons_minutes", ())) != ENTRY_HORIZONS_MINUTES:
        raise ValueError("decision-episode entry horizons changed")
    if entry.get("best_hindsight_exit_minute_is_not_a_label") is not True:
        raise ValueError("decision-episode contract introduced hindsight exit labels")
    supervision = contract.get("open_position_supervision_rows", {})
    if supervision.get("recommended_hold_reduce_or_exit_action_is_not_a_hindsight_label") is not True:
        raise ValueError("decision-episode contract introduced hindsight actions")
    chronology = contract.get("chronology", {})
    if chronology.get("historical_role") != (
        "DEVELOPMENT_ONLY_BECAUSE_PREVIOUS_RESEARCH_INSPECTED_IT"
    ):
        raise ValueError("decision-episode contract relabeled inspected history")
    if chronology.get("prospective_confirmation_outcomes_remain_sealed") is not True:
        raise ValueError("decision-episode contract opened prospective outcomes")
    boundary = contract.get("implementation_boundary", {})
    if boundary.get("next_action") != "AUDIT_DECISION_EPISODE_SOURCE_CAPACITY_WITHOUT_TARGETS":
        raise ValueError("decision-episode contract next action changed")
    for key in (
        "dataset_rows_authorized",
        "target_values_authorized",
        "model_training_authorized",
        "test_holdout_or_prospective_open_authorized",
        "pnl_shadow_or_execution_authorized",
    ):
        if boundary.get(key) is not False:
            raise ValueError(f"decision-episode contract prematurely authorized {key}")
    for key, expected in _SAFETY_FLAGS.items():
        if contract.get(key) is not expected:
            raise ValueError(f"unsafe decision-episode contract flag: {key}")
    content = dict(contract)
    declared = str(content.pop("contract_sha256", ""))
    if declared != _content_hash(content):
        raise ValueError("decision-episode contract content hash mismatch")


def _require_sha256(name: str, value: str) -> None:
    if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
