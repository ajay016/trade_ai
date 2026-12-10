"""Frozen hybrid source decision after broker futures history failed."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any, Mapping, Sequence

REQUIRED_FRED = ("DTWEXBGS", "DGS10")
AUXILIARY_FRED = ("DGS2", "DFII10")
REQUIRED_MT5 = ("XAGUSD", "US500")
AUXILIARY_MT5 = ("US30",)
REJECTED_MT5_FUTURES = ("DXY_U6", "UST10Y_U6", "UST30Y_U6")
DEVELOPMENT_START = "2024-09-10T00:00:00+00:00"
DEVELOPMENT_END_EXCLUSIVE = "2026-06-30T00:00:00+00:00"

_SEALED = {
    "source_price_values_opened": False,
    "macro_observation_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "network_accessed": False,
    "orders_enabled": False,
}


def build_hybrid_context_protocol(
    *,
    protocol_id: str,
    created_at: datetime,
    contract_inventory: Mapping[str, Any],
    mt5_availability: Mapping[str, Any],
    mt5_candidates: Sequence[Mapping[str, Any]],
    fred_snapshot: Mapping[str, Any],
) -> dict[str, Any]:
    """Replace unusable dated futures with point-in-time official macro data."""

    created = _aware_utc(created_at)
    _validate_contract_inventory(contract_inventory)
    _validate_mt5_availability(mt5_availability, mt5_candidates)
    _validate_fred_snapshot(fred_snapshot)
    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_cross_asset_hybrid_context_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_HYBRID_COLLECTION_ONLY_QUALITY_AUDIT_REQUIRED",
        "created_at": created.isoformat(),
        "scope": {
            "only_trading_instrument": "XAUUSD",
            "context_symbols_are_never_tradeable": True,
            "paid_data_required": False,
            "purpose": "PAIRED_XAUUSD_ONLY_VS_HYBRID_CONTEXT_ABLATION",
        },
        "superseded_futures_route": {
            "symbols": list(REJECTED_MT5_FUTURES),
            "decision": "DO_NOT_COLLECT_FOR_HISTORICAL_CONTEXT",
            "reason": "BROKER_CATALOG_HAS_NO_HISTORICAL_CONTRACT_CHAIN_OR_DATES",
            "price_level_splicing_allowed": False,
            "inventory_evidence": dict(contract_inventory),
        },
        "sources": {
            "required": [
                _fred_source("DTWEXBGS", "USD_REGIME", "REQUIRED"),
                _fred_source("DGS10", "NOMINAL_YIELD_REGIME", "REQUIRED"),
                _mt5_source("XAGUSD", "SILVER_INTRADAY", "REQUIRED"),
                _mt5_source("US500", "EQUITY_RISK_INTRADAY", "REQUIRED"),
            ],
            "auxiliary": [
                _fred_source("DGS2", "YIELD_CURVE", "AUXILIARY"),
                _fred_source("DFII10", "REAL_YIELD_REGIME", "AUXILIARY"),
                _mt5_source("US30", "EQUITY_RISK_CONFIRMATION", "AUXILIARY"),
            ],
            "silent_substitution_allowed": False,
        },
        "evidence": {
            "mt5_availability": dict(mt5_availability),
            "fred_snapshot": dict(fred_snapshot),
        },
        "chronology": {
            "development_start": DEVELOPMENT_START,
            "development_end_exclusive": DEVELOPMENT_END_EXCLUSIVE,
            "completed_mt5_bars_only": True,
            "mt5_join": "BACKWARD_ASOF_UTC",
            "fred_join": "LATEST_AVAILABLE_VERSION_AT_OR_BEFORE_CHECKPOINT",
            "future_access_allowed": False,
        },
        "frequency_contract": {
            "mt5_native": "M1",
            "mt5_derive": ["M5", "M15", "H1"],
            "fred_native": "DAILY",
            "fred_role": "SLOW_REGIME_CONTEXT_NOT_INTRADAY_TRIGGER",
            "fred_availability": "FRED_REALTIME_DATE_NEXT_DAY",
            "maximum_fred_age_days": 8,
            "store_source_age_and_missingness": True,
        },
        "quality_gate": {
            "required_mt5_sources": list(REQUIRED_MT5),
            "required_fred_series": list(REQUIRED_FRED),
            "minimum_common_trading_days": 252,
            "minimum_mt5_required_coverage": 0.90,
            "fred_strict_asof_coverage_required": 1.0,
            "failure_action": "STOP_BEFORE_FEATURE_JOIN_OR_MODEL_TRAINING",
            "threshold_relaxation_after_result_allowed": False,
        },
        "allowed_next_steps": [
            "COLLECT_XAGUSD_US500_US30_HASHED_M1_CHUNKS",
            "REUSE_HASH_VERIFIED_FRED_VINTAGES_WITHOUT_OPENING_OUTCOMES",
            "AUDIT_HYBRID_ASOF_COVERAGE_AGES_SESSIONS_AND_GAPS",
        ],
        "forbidden_until_quality_gate": [
            "JOIN_TARGETS_OR_OUTCOMES",
            "TRAIN_OR_SELECT_MODEL",
            "OPEN_TEST_HOLDOUT_OR_PROSPECTIVE_OUTCOMES",
            "CALCULATE_PNL",
            "SHADOW_DEMO_OR_LIVE_TRADING",
            "TRADE_CONTEXT_SYMBOLS",
        ],
        "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
        **_SEALED,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_hybrid_context_protocol(protocol)
    return protocol


def validate_hybrid_context_protocol(protocol: Mapping[str, Any]) -> None:
    if protocol.get("source") != "xauusd_cross_asset_hybrid_context_protocol":
        raise ValueError("unsupported hybrid context protocol")
    supplied = protocol.get("protocol_sha256")
    unhashed = dict(protocol)
    unhashed.pop("protocol_sha256", None)
    if supplied != _content_hash(unhashed):
        raise ValueError("hybrid context protocol content hash mismatch")
    if protocol.get("status") != "LOCKED_HYBRID_COLLECTION_ONLY_QUALITY_AUDIT_REQUIRED":
        raise ValueError("hybrid context protocol status changed")
    if protocol.get("scope", {}).get("only_trading_instrument") != "XAUUSD":
        raise ValueError("XAUUSD must remain the only trading instrument")
    if protocol.get("superseded_futures_route", {}).get("symbols") != list(
        REJECTED_MT5_FUTURES
    ):
        raise ValueError("rejected futures route changed")
    if protocol.get("superseded_futures_route", {}).get(
        "price_level_splicing_allowed"
    ) is not False:
        raise ValueError("futures price-level splicing is forbidden")
    required = {
        (row.get("provider"), row.get("series_or_symbol"))
        for row in protocol.get("sources", {}).get("required", [])
    }
    expected = {
        ("FRED_ALFRED", "DTWEXBGS"),
        ("FRED_ALFRED", "DGS10"),
        ("ICMARKETS_MT5", "XAGUSD"),
        ("ICMARKETS_MT5", "US500"),
    }
    if required != expected:
        raise ValueError("required hybrid context sources changed")
    if protocol.get("chronology", {}).get("future_access_allowed") is not False:
        raise ValueError("future context access must remain forbidden")
    if protocol.get("frequency_contract", {}).get("fred_role") != (
        "SLOW_REGIME_CONTEXT_NOT_INTRADAY_TRIGGER"
    ):
        raise ValueError("FRED data cannot be promoted to an intraday trigger")
    if protocol.get("quality_gate", {}).get("failure_action") != (
        "STOP_BEFORE_FEATURE_JOIN_OR_MODEL_TRAINING"
    ):
        raise ValueError("hybrid quality gate must fail closed")
    for key, expected_value in _SEALED.items():
        if protocol.get(key) is not expected_value:
            raise ValueError(f"unsafe hybrid protocol flag: {key}")


def _validate_contract_inventory(value: Mapping[str, Any]) -> None:
    if value.get("status") != "HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED":
        raise ValueError("hybrid route requires rejected broker futures chain evidence")
    if value.get("missing_locked_symbols") not in ([], ()):
        raise ValueError("contract inventory is missing a locked symbol")
    if value.get("actual_bar_history_verified") is not False:
        raise ValueError("contract inventory bar-history flag is unsafe")


def _validate_mt5_availability(
    evidence: Mapping[str, Any], candidates: Sequence[Mapping[str, Any]]
) -> None:
    if evidence.get("status") != "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED":
        raise ValueError("MT5 context availability evidence is not usable")
    by_symbol = {str(row.get("broker_symbol")): row for row in candidates}
    for symbol in (*REQUIRED_MT5, *AUXILIARY_MT5):
        row = by_symbol.get(symbol)
        if row is None:
            raise ValueError(f"MT5 availability is missing {symbol}")
        m1 = [
            item
            for item in row.get("history_availability", [])
            if item.get("timeframe") == "M1"
        ]
        if len(m1) != 1 or m1[0].get("state") != "AVAILABLE":
            raise ValueError(f"MT5 M1 availability did not pass for {symbol}")


def _validate_fred_snapshot(value: Mapping[str, Any]) -> None:
    counts = value.get("series_counts", {})
    first_dates = value.get("first_observation_dates", {})
    last_dates = value.get("last_observation_dates", {})
    start = datetime.fromisoformat(DEVELOPMENT_START).date()
    end = datetime.fromisoformat(DEVELOPMENT_END_EXCLUSIVE).date()
    for series in (*REQUIRED_FRED, *AUXILIARY_FRED):
        if int(counts.get(series, 0)) <= 0:
            raise ValueError(f"FRED snapshot is missing {series}")
        if datetime.fromisoformat(str(first_dates[series])).date() > start:
            raise ValueError(f"FRED {series} starts after development")
        if datetime.fromisoformat(str(last_dates[series])).date() < end - timedelta(days=8):
            raise ValueError(f"FRED {series} ends too early for development")
    if value.get("availability_bases") != ["FRED_REALTIME_DATE_NEXT_DAY"]:
        raise ValueError("FRED availability basis is not point-in-time safe")
    if value.get("api_key_persisted") is not False:
        raise ValueError("FRED evidence must not persist its API key")


def _fred_source(series: str, role: str, requirement: str) -> dict[str, Any]:
    return {
        "provider": "FRED_ALFRED",
        "series_or_symbol": series,
        "role": role,
        "requirement": requirement,
        "frequency": "DAILY",
        "tradeable": False,
    }


def _mt5_source(symbol: str, role: str, requirement: str) -> dict[str, Any]:
    return {
        "provider": "ICMARKETS_MT5",
        "series_or_symbol": symbol,
        "role": role,
        "requirement": requirement,
        "frequency": "M1",
        "tradeable": False,
    }


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("protocol created_at must be timezone-aware")
    return value.astimezone(UTC)


def _content_hash(value: Mapping[str, Any]) -> str:
    payload = dict(value)
    payload.pop("protocol_sha256", None)
    encoded = json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
