"""Frozen no-price protocol for broker-aligned XAUUSD context collection."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Mapping, Sequence

REQUIRED_SYMBOLS = {
    "USD_DXY_PROXY": "DXY_U6",
    "YIELD_PROXY": "UST10Y_U6",
    "SILVER": "XAGUSD",
    "EQUITY_RISK": "US500",
}
AUXILIARY_SYMBOLS = {
    "YIELD_PROXY": "UST30Y_U6",
    "EQUITY_RISK": "US30",
}
NATIVE_COLLECTION_TIMEFRAME = "M1"
DERIVED_TIMEFRAMES = ("M5", "M15", "H1")
DEVELOPMENT_START = "2024-09-10T00:00:00+00:00"
DEVELOPMENT_END_EXCLUSIVE = "2026-06-30T00:00:00+00:00"
MINIMUM_COMMON_TRADING_DAYS = 252
MINIMUM_REQUIRED_COVERAGE = 0.90

_SEALED_FLAGS = {
    "source_price_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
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


def build_cross_asset_collection_protocol(
    *,
    protocol_id: str,
    created_at: datetime,
    availability_inventory: Mapping[str, Any],
    candidates: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Freeze source and chronology rules without opening any market prices."""

    created = _aware_utc(created_at, "created_at")
    _validate_availability(availability_inventory, candidates)
    by_symbol = {str(row["broker_symbol"]): row for row in candidates}
    required = [
        _source_contract(category, symbol, "REQUIRED", by_symbol[symbol])
        for category, symbol in REQUIRED_SYMBOLS.items()
    ]
    auxiliary = [
        _source_contract(category, symbol, "AUXILIARY", by_symbol[symbol])
        for category, symbol in AUXILIARY_SYMBOLS.items()
    ]
    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_cross_asset_collection_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_RAW_COLLECTION_ONLY_ROLL_AUDIT_REQUIRED",
        "created_at": created.isoformat(),
        "broker": {
            "name": "ICMarkets",
            "server_family": "ICMarketsSC-Demo",
            "account_type": "demo",
            "pricing_type": "STANDARD",
        },
        "scope": {
            "only_trading_instrument": "XAUUSD",
            "context_symbols_are_never_tradeable": True,
            "context_use": "FUTURE_PAIRED_ABLATION_AFTER_QUALITY_GATE",
            "paid_data_required": False,
        },
        "availability_lineage": dict(availability_inventory),
        "sources": {
            "required": required,
            "auxiliary": auxiliary,
            "silent_substitution_allowed": False,
            "missing_required_source_action": "MARK_CONTEXT_CHECKPOINT_INELIGIBLE",
            "missing_auxiliary_source_action": "RETAIN_WITH_EXPLICIT_MISSING_FLAG",
        },
        "raw_collection": {
            "canonical_native_timeframe": NATIVE_COLLECTION_TIMEFRAME,
            "derive_from_m1": list(DERIVED_TIMEFRAMES),
            "also_collect_native_higher_timeframes": False,
            "reason": (
                "ONE_M1_SOURCE_PREVENTS_CROSS_TIMEFRAME_REVISION_AND_ALIGNMENT_DRIFT"
            ),
            "bar_completion_rule": "BAR_END_MUST_BE_AT_OR_BEFORE_CHECKPOINT_UTC",
            "store_fields": [
                "broker_symbol", "contract_identity", "bar_start_utc",
                "bar_end_utc", "open", "high", "low", "close",
                "tick_volume", "spread_points", "retrieved_at_utc",
                "source_server_time_raw", "history_offset_rule",
            ],
            "historical_arrival_semantics": (
                "RETRIEVED_AT_IS_LOCAL_RETRIEVAL_TIME_NOT_ORIGINAL_LIVE_ARRIVAL"
            ),
            "chunk_days": 7,
            "immutable_chunks": True,
            "hash_every_chunk": True,
            "overwrite_existing_chunk": False,
        },
        "alignment": {
            "canonical_timezone": "UTC",
            "checkpoint_grid_minutes": 5,
            "join": "BACKWARD_ASOF_COMPLETED_BARS_ONLY",
            "future_bar_access_allowed": False,
            "raw_level_forward_fill_allowed": False,
            "maximum_completed_bar_age_minutes": {
                "M1": 3,
                "M5": 10,
                "M15": 30,
                "H1": 120,
            },
            "store_age_and_availability_flags": True,
            "scheduled_closed_market": "MISSING_WITH_CLOSED_SESSION_REASON",
            "unexpected_gap": "MISSING_WITH_DATA_GAP_REASON",
        },
        "futures_roll": {
            "affected_initial_symbols": ["DXY_U6", "UST10Y_U6", "UST30Y_U6"],
            "raw_contracts_stored_separately": True,
            "price_level_splicing_allowed": False,
            "back_adjustment_allowed_before_audit": False,
            "required_metadata": [
                "broker_symbol", "description", "path", "start_time",
                "expiration_time", "retrieved_at_utc",
            ],
            "next_contract_discovery": "EXACT_ROOT_AND_LATER_EXPIRATION_ONLY",
            "predeclared_roll_time": (
                "00:00_UTC_FIVE_BUSINESS_DAYS_BEFORE_REPORTED_EXPIRATION"
            ),
            "minimum_overlap_trading_days": 3,
            "insufficient_overlap_action": "QUARANTINE_SERIES_AND_FAIL_QUALITY_GATE",
            "feature_level_rule": (
                "RETURNS_OR_WITHIN_CONTRACT_CHANGES_ONLY_UNTIL_CONTINUITY_AUDIT_PASSES"
            ),
            "outcome_information_may_not_choose_roll": True,
        },
        "chronology": {
            "requested_development_start": DEVELOPMENT_START,
            "development_end_exclusive": DEVELOPMENT_END_EXCLUSIVE,
            "minimum_complete_common_trading_days": MINIMUM_COMMON_TRADING_DAYS,
            "minimum_required_source_coverage": MINIMUM_REQUIRED_COVERAGE,
            "post_cutoff_context_role": "PROSPECTIVE_CONTEXT_ONLY_OUTCOMES_SEALED",
            "fold_assignment_allowed": False,
            "next_gate_before_fold_assignment": "CROSS_ASSET_RAW_QUALITY_AND_ROLL_AUDIT",
        },
        "quality_gate": {
            "required_symbols_must_pass": list(REQUIRED_SYMBOLS.values()),
            "required_checks": [
                "HASH_VERIFIED_IMMUTABLE_CHUNKS",
                "STRICTLY_INCREASING_UNIQUE_M1_TIMESTAMPS",
                "UTC_MINUTE_ALIGNMENT",
                "OHLC_INVARIANTS",
                "NO_FUTURE_ASOF_JOIN",
                "SESSION_AWARE_MISSINGNESS",
                "COMMON_OVERLAP_AT_LEAST_252_TRADING_DAYS",
                "EACH_REQUIRED_SOURCE_COVERAGE_AT_LEAST_90_PERCENT",
                "FUTURES_CONTRACT_CONTINUITY_AUDITED",
            ],
            "failure_action": "STOP_BEFORE_FEATURE_JOIN_OR_MODEL_TRAINING",
            "threshold_relaxation_after_result_allowed": False,
        },
        "future_research_contract": {
            "comparison": "SAME_CHECKPOINT_XAUUSD_ONLY_VS_CROSS_ASSET_ENRICHED",
            "same_rows_required": True,
            "cross_asset_model_training_allowed_now": False,
            "target_join_allowed_now": False,
            "profitability_claim_allowed_now": False,
        },
        "allowed_next_steps": [
            "EXTEND_SYMBOL_METADATA_WITH_START_AND_EXPIRATION_TIMES",
            "COLLECT_HASHED_RAW_M1_DEVELOPMENT_CHUNKS",
            "AUDIT_COMMON_OVERLAP_SESSIONS_GAPS_AND_FUTURES_ROLLS",
        ],
        "forbidden_until_quality_gate": [
            "JOIN_TARGETS_OR_OUTCOMES",
            "TRAIN_OR_SELECT_A_MODEL",
            "CALCULATE_PNL",
            "OPEN_TEST_HOLDOUT_OR_PROSPECTIVE_OUTCOMES",
            "SHADOW_DEMO_OR_LIVE_TRADING",
            "TRADE_CONTEXT_SYMBOLS",
            "BTCUSD_OR_ETHUSD_EXPANSION",
        ],
        **_SEALED_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_cross_asset_collection_protocol(protocol)
    return protocol


def validate_cross_asset_collection_protocol(protocol: Mapping[str, Any]) -> None:
    """Reject changed source choices, leakage rules, or safety boundaries."""

    if protocol.get("source") != "xauusd_cross_asset_collection_protocol":
        raise ValueError("unsupported cross-asset collection protocol")
    supplied_hash = protocol.get("protocol_sha256")
    unhashed = dict(protocol)
    unhashed.pop("protocol_sha256", None)
    if supplied_hash != _content_hash(unhashed):
        raise ValueError("cross-asset collection protocol content hash mismatch")
    if protocol.get("status") != "LOCKED_RAW_COLLECTION_ONLY_ROLL_AUDIT_REQUIRED":
        raise ValueError("cross-asset protocol has invalid status")
    scope = protocol.get("scope", {})
    if scope.get("only_trading_instrument") != "XAUUSD":
        raise ValueError("XAUUSD must remain the only trading instrument")
    if scope.get("context_symbols_are_never_tradeable") is not True:
        raise ValueError("cross-asset symbols must remain context-only")
    source_rows = protocol.get("sources", {}).get("required", [])
    selected = {row.get("category"): row.get("broker_symbol") for row in source_rows}
    if selected != REQUIRED_SYMBOLS:
        raise ValueError("required cross-asset source selection changed")
    if protocol.get("sources", {}).get("silent_substitution_allowed") is not False:
        raise ValueError("cross-asset source substitution must be explicit")
    raw = protocol.get("raw_collection", {})
    if raw.get("canonical_native_timeframe") != "M1":
        raise ValueError("cross-asset collection must use native M1 as canonical")
    alignment = protocol.get("alignment", {})
    if alignment.get("future_bar_access_allowed") is not False:
        raise ValueError("future bars must remain inaccessible")
    roll = protocol.get("futures_roll", {})
    if roll.get("price_level_splicing_allowed") is not False:
        raise ValueError("unaudited futures price-level splicing is forbidden")
    if roll.get("outcome_information_may_not_choose_roll") is not True:
        raise ValueError("futures roll may not use outcome information")
    if protocol.get("quality_gate", {}).get("failure_action") != (
        "STOP_BEFORE_FEATURE_JOIN_OR_MODEL_TRAINING"
    ):
        raise ValueError("cross-asset quality gate must fail closed")
    for key, expected in _SEALED_FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe cross-asset protocol flag: {key}")


def _validate_availability(
    inventory: Mapping[str, Any], candidates: Sequence[Mapping[str, Any]]
) -> None:
    if inventory.get("status") != "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED":
        raise ValueError("cross-asset availability did not pass feasibility")
    if inventory.get("probe_failures"):
        raise ValueError("cross-asset availability contains probe failures")
    if set(inventory.get("available_categories", [])) != set(REQUIRED_SYMBOLS):
        raise ValueError("cross-asset availability is missing a required category")
    by_symbol = {str(row.get("broker_symbol")): row for row in candidates}
    expected = set(REQUIRED_SYMBOLS.values()) | set(AUXILIARY_SYMBOLS.values())
    if not expected.issubset(by_symbol):
        raise ValueError("cross-asset availability is missing a locked symbol")
    for symbol in expected:
        history = by_symbol[symbol].get("history_availability", [])
        states = {str(row.get("timeframe")): row.get("state") for row in history}
        if states != {"M1": "AVAILABLE", "M5": "AVAILABLE", "M15": "AVAILABLE", "H1": "AVAILABLE"}:
            raise ValueError(f"cross-asset symbol lacks complete probe coverage: {symbol}")


def _source_contract(
    category: str, symbol: str, role: str, candidate: Mapping[str, Any]
) -> dict[str, Any]:
    return {
        "category": category,
        "broker_symbol": symbol,
        "role": role,
        "proxy_semantics": candidate["proxy_semantics"],
        "description": candidate.get("description"),
        "path": candidate.get("path"),
        "point": candidate.get("point"),
        "futures_contract": symbol in {"DXY_U6", "UST10Y_U6", "UST30Y_U6"},
        "availability_verified": True,
        "not_a_fallback_for_another_semantic_series": True,
    }


def _aware_utc(value: datetime, label: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware")
    return value.astimezone(UTC)


def _content_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
