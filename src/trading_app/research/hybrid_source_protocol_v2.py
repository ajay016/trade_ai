"""Hybrid source protocol v2 after the v1 weekly-dollar cadence failure."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Mapping

_SEALED = {
    "market_price_values_opened": False,
    "macro_observation_values_opened": False,
    "feature_values_built": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def build_hybrid_source_protocol_v2(
    *,
    protocol_id: str,
    created_at: datetime,
    v1_protocol: Mapping[str, Any],
    mt5_quality: Mapping[str, Any],
    fred_asof_audit: Mapping[str, Any],
    evidence_hashes: Mapping[str, str],
) -> dict[str, Any]:
    """Lock a source-only v2 without rewriting v1 or relaxing freshness."""

    _validate_evidence(v1_protocol, mt5_quality, fred_asof_audit)
    created = _aware_utc(created_at)
    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_hybrid_source_protocol_v2",
        "protocol_id": protocol_id,
        "status": "LOCKED_V2_SOURCE_QUALITY_PASSED_FEATURE_BUILD_ONLY",
        "created_at": created.isoformat(),
        "supersedes_for_future_work": str(v1_protocol["protocol_id"]),
        "v1_result_preserved": {
            "status": fred_asof_audit["status"],
            "decision": "FAILED_ON_REQUIRED_DTWEXBGS_FRESHNESS",
            "v1_protocol_mutated": False,
            "freshness_threshold_relaxed": False,
        },
        "scope": {
            "only_trading_instrument": "XAUUSD",
            "context_symbols_are_never_tradeable": True,
            "paid_data_required": False,
            "purpose": "DEVELOPMENT_ONLY_PAIRED_CONTEXT_FEATURE_ABLATION",
        },
        "evidence": {
            "v1_protocol_id": v1_protocol["protocol_id"],
            "v1_protocol_sha256": v1_protocol["protocol_sha256"],
            "mt5_quality_status": mt5_quality["status"],
            "mt5_common_trading_days": mt5_quality[
                "required_common_trading_day_count"
            ],
            "fred_v1_audit_id": fred_asof_audit["audit_id"],
            "fred_v1_status": fred_asof_audit["status"],
            "artifact_hashes": dict(evidence_hashes),
        },
        "sources": {
            "required": [
                _mt5("XAGUSD", "SILVER_INTRADAY"),
                _mt5("US500", "EQUITY_RISK_INTRADAY"),
                _fred("DGS10", "NOMINAL_YIELD_DAILY"),
            ],
            "auxiliary": [
                _mt5("US30", "EQUITY_RISK_CONFIRMATION"),
                _fred("DGS2", "YIELD_CURVE_DAILY"),
                _fred("DFII10", "REAL_YIELD_DAILY"),
                {
                    **_fred("DTWEXBGS", "USD_WEEKLY_REGIME_OPTIONAL"),
                    "frequency_semantics": "OBSERVED_WEEKLY_IN_LOCKED_SNAPSHOT",
                },
            ],
            "silent_substitution_allowed": False,
        },
        "dtwexbgs_contract": {
            "requirement": "AUXILIARY",
            "role": "SLOW_WEEKLY_REGIME_CONTEXT_NOT_INTRADAY_TRIGGER",
            # Keep the original threshold. V2 handles older values honestly as
            # missing instead of moving the threshold after observing v1.
            "maximum_eligible_age_days": 8,
            "when_older_than_limit": "SET_VALUE_MISSING_AND_STALE_FLAG_TRUE",
            "forward_fill_stale_value_allowed": False,
            "same_minute_trigger_allowed": False,
            "persist_fields": [
                "dtwexbgs_available",
                "dtwexbgs_age_days",
                "dtwexbgs_stale",
            ],
        },
        "chronology": {
            "development_start": v1_protocol["chronology"]["development_start"],
            "development_end_exclusive": v1_protocol["chronology"][
                "development_end_exclusive"
            ],
            "mt5_join": "BACKWARD_ASOF_UTC_COMPLETED_BARS_ONLY",
            "fred_join": "LATEST_AVAILABLE_VERSION_AT_OR_BEFORE_CHECKPOINT",
            "future_access_allowed": False,
        },
        "source_quality_decision": {
            "status": "PASSED_FOR_FEATURE_BUILD_ONLY",
            "mt5_required_coverage": 1.0,
            "mt5_common_trading_days": mt5_quality[
                "required_common_trading_day_count"
            ],
            "dgs10_strict_coverage": _series(fred_asof_audit, "DGS10")[
                "strict_coverage_fraction"
            ],
            "dgs10_fresh_coverage": _series(fred_asof_audit, "DGS10")[
                "fresh_coverage_fraction"
            ],
            "dtwexbgs_optional_fresh_coverage": _series(
                fred_asof_audit, "DTWEXBGS"
            )["fresh_coverage_fraction"],
            "outcome_information_used_for_source_roles": False,
        },
        "paired_feature_ablation": {
            "control": "XAUUSD_PRICE_TIME_AND_COST_FEATURES_ONLY",
            "treatment": "CONTROL_PLUS_V2_HYBRID_CONTEXT",
            "same_checkpoints_required": True,
            "same_chronological_splits_required": True,
            "same_targets_required_later": True,
            "same_model_family_and_budget_required_later": True,
            "feature_values_may_be_built_now": True,
            "labels_or_outcomes_may_be_opened_now": False,
        },
        "allowed_next_steps": [
            "BUILD_HASH_VERIFIED_ASOF_HYBRID_FEATURE_DATASET",
            "AUDIT_FEATURE_MISSINGNESS_AND_CHRONOLOGY_WITHOUT_OUTCOMES",
            "LOCK_PAIRED_ABLATION_EVALUATION_PROTOCOL_AFTER_FEATURE_QUALITY",
        ],
        "forbidden_now": [
            "OPEN_TARGETS_LABELS_OR_OUTCOMES",
            "OPEN_TEST_HOLDOUT_OR_PROSPECTIVE_OUTCOMES",
            "TRAIN_OR_SELECT_MODEL",
            "CALCULATE_PNL",
            "SHADOW_DEMO_OR_LIVE_TRADING",
            "TRADE_CONTEXT_SYMBOLS",
        ],
        "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
        **_SEALED,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_hybrid_source_protocol_v2(protocol)
    return protocol


def validate_hybrid_source_protocol_v2(protocol: Mapping[str, Any]) -> None:
    if protocol.get("source") != "xauusd_hybrid_source_protocol_v2":
        raise ValueError("unsupported hybrid source protocol v2")
    supplied = protocol.get("protocol_sha256")
    unhashed = dict(protocol)
    unhashed.pop("protocol_sha256", None)
    if supplied != _content_hash(unhashed):
        raise ValueError("hybrid source protocol v2 content hash mismatch")
    if protocol.get("status") != "LOCKED_V2_SOURCE_QUALITY_PASSED_FEATURE_BUILD_ONLY":
        raise ValueError("hybrid source protocol v2 status changed")
    if protocol.get("v1_result_preserved", {}).get("v1_protocol_mutated") is not False:
        raise ValueError("v1 protocol must remain immutable")
    if protocol.get("v1_result_preserved", {}).get("freshness_threshold_relaxed") is not False:
        raise ValueError("v1 freshness threshold must not be relaxed")
    dtw = protocol.get("dtwexbgs_contract", {})
    if dtw.get("maximum_eligible_age_days") != 8:
        raise ValueError("DTWEXBGS eight-day eligibility limit changed")
    if dtw.get("forward_fill_stale_value_allowed") is not False:
        raise ValueError("stale DTWEXBGS forward filling is forbidden")
    if dtw.get("same_minute_trigger_allowed") is not False:
        raise ValueError("DTWEXBGS cannot be an intraday trigger")
    required = {
        (row.get("provider"), row.get("series_or_symbol"))
        for row in protocol.get("sources", {}).get("required", [])
    }
    if required != {
        ("ICMARKETS_MT5", "XAGUSD"),
        ("ICMARKETS_MT5", "US500"),
        ("FRED_ALFRED", "DGS10"),
    }:
        raise ValueError("hybrid source protocol v2 required sources changed")
    if protocol.get("paired_feature_ablation", {}).get(
        "labels_or_outcomes_may_be_opened_now"
    ) is not False:
        raise ValueError("v2 feature build cannot open labels or outcomes")
    for key, expected in _SEALED.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe hybrid source protocol v2 flag: {key}")


def _validate_evidence(
    v1: Mapping[str, Any], mt5: Mapping[str, Any], fred: Mapping[str, Any]
) -> None:
    if v1.get("status") != "LOCKED_HYBRID_COLLECTION_ONLY_QUALITY_AUDIT_REQUIRED":
        raise ValueError("v2 requires the locked hybrid v1 protocol")
    if mt5.get("status") != "MT5_QUALITY_GATE_PASSED_FRED_ASOF_AUDIT_REQUIRED":
        raise ValueError("v2 requires passed full MT5 quality")
    if int(mt5.get("required_common_trading_day_count", 0)) < 252:
        raise ValueError("v2 requires at least 252 common MT5 trading days")
    if fred.get("status") != "FRED_ASOF_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN":
        raise ValueError("v2 requires the preserved v1 FRED failure")
    result = fred.get("result", {})
    if result.get("all_required_strict_coverage_fraction") != 1.0:
        raise ValueError("v2 requires complete strict FRED availability")
    dgs10 = _series(fred, "DGS10")
    dtw = _series(fred, "DTWEXBGS")
    if dgs10.get("fresh_coverage_fraction") != 1.0:
        raise ValueError("DGS10 must pass frozen freshness before v2")
    if not 0 < float(dtw.get("fresh_coverage_fraction", 0)) < 1:
        raise ValueError("v2 requires the measured partial DTWEXBGS freshness")
    if int(dtw.get("selected_unique_observation_date_count", 0)) >= int(
        result.get("checkpoint_count", 0)
    ):
        raise ValueError("v2 requires evidence of slower DTWEXBGS cadence")


def _series(audit: Mapping[str, Any], series: str) -> Mapping[str, Any]:
    try:
        value = audit["result"]["per_series"][series]
    except (KeyError, TypeError) as error:
        raise ValueError(f"v1 FRED audit is missing {series}") from error
    if not isinstance(value, Mapping):
        raise ValueError(f"invalid v1 FRED series report: {series}")
    return value


def _mt5(symbol: str, role: str) -> dict[str, Any]:
    return {
        "provider": "ICMARKETS_MT5",
        "series_or_symbol": symbol,
        "role": role,
        "frequency": "M1_NATIVE_DERIVE_M5_M15_H1",
        "tradeable": False,
    }


def _fred(series: str, role: str) -> dict[str, Any]:
    return {
        "provider": "FRED_ALFRED",
        "series_or_symbol": series,
        "role": role,
        "availability": "LATEST_AVAILABLE_VERSION_ASOF_CHECKPOINT",
        "tradeable": False,
    }


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("v2 protocol created_at must be timezone-aware")
    return value.astimezone(UTC)


def _content_hash(value: Mapping[str, Any]) -> str:
    payload = dict(value)
    payload.pop("protocol_sha256", None)
    encoded = json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
