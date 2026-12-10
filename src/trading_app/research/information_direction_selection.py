"""Select a materially different XAUUSD research direction without outcomes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

MINIMUM_EVENT_MICROSTRUCTURE_DAYS = 180
MINIMUM_STRICT_EVENT_COVERAGE = 0.95
MINIMUM_EVENT_MICROSTRUCTURE_ROWS = 25_000


def evaluate_information_directions(evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Compare new information families and choose only a data-ready next action."""

    _validate_evidence(evidence)
    tick = evidence["tick_microstructure"]
    event = evidence["historical_event_coverage"]
    prospective = evidence["prospective_execution"]
    bars = evidence["two_year_bars"]
    macro = evidence["two_year_macro"]
    prior = evidence["prior_research"]
    cross_asset = evidence["cross_asset_intraday"]

    tick_days = _coverage_days(tick["first_time"], tick["last_time"])
    event_micro_failures: list[str] = []
    if tick_days < MINIMUM_EVENT_MICROSTRUCTURE_DAYS:
        event_micro_failures.append("LESS_THAN_180_DAYS_OF_TICK_MICROSTRUCTURE")
    if float(event["strict_known_fraction"]) < MINIMUM_STRICT_EVENT_COVERAGE:
        event_micro_failures.append("STRICT_EVENT_COVERAGE_BELOW_95_PERCENT")
    if int(tick["row_count"]) < MINIMUM_EVENT_MICROSTRUCTURE_ROWS:
        event_micro_failures.append("FEWER_THAN_25000_MICROSTRUCTURE_CHECKPOINTS")
    event_micro_ready = not event_micro_failures

    safe_windows = int(prospective["safe_windows"])
    required_windows = int(prospective["minimum_required_windows"])
    prospective_ready = safe_windows >= required_windows
    prospective_failures = [] if prospective_ready else [
        "PROSPECTIVE_SAFE_WINDOWS_BELOW_LOCKED_MINIMUM"
    ]

    prior_price_count = int(prior["price_microstructure_rejected_branch_count"])
    prior_macro_rejected = bool(prior["macro_branch_rejected"])
    reused_information = prior_price_count > 0 and prior_macro_rejected
    reuse_failures = (
        ["PRICE_MICROSTRUCTURE_AND_MACRO_FAMILIES_ALREADY_TESTED_AND_REJECTED"]
        if reused_information else []
    )

    cross_asset_count = int(cross_asset["artifact_count"])
    directions = [
        {
            "direction_id": "LONGER_POINT_IN_TIME_EVENT_MICROSTRUCTURE",
            "materially_different": True,
            "model_branch_ready": event_micro_ready,
            "status": "READY_FOR_NEW_PROTOCOL" if event_micro_ready else "NOT_READY",
            "requirements": {
                "minimum_coverage_days": MINIMUM_EVENT_MICROSTRUCTURE_DAYS,
                "minimum_strict_event_coverage": MINIMUM_STRICT_EVENT_COVERAGE,
                "minimum_microstructure_rows": MINIMUM_EVENT_MICROSTRUCTURE_ROWS,
            },
            "observed": {
                "coverage_days": tick_days,
                "strict_event_coverage": float(event["strict_known_fraction"]),
                "microstructure_rows": int(tick["row_count"]),
            },
            "failure_reasons": event_micro_failures,
        },
        {
            "direction_id": "PROSPECTIVE_EXECUTION_PATH_EVIDENCE",
            "materially_different": True,
            "model_branch_ready": prospective_ready,
            "status": "READY_FOR_NEW_PROTOCOL" if prospective_ready else "NOT_READY",
            "requirements": {"minimum_safe_windows": required_windows},
            "observed": {
                "safe_windows": safe_windows,
                "remaining_safe_windows": max(0, required_windows - safe_windows),
                "last_tick_time": prospective["last_tick_time"],
            },
            "failure_reasons": prospective_failures,
        },
        {
            "direction_id": "REUSE_TWO_YEAR_PRICE_AND_MACRO_INFORMATION",
            "materially_different": not reused_information,
            "model_branch_ready": False,
            "status": "INELIGIBLE_NOT_MATERIALLY_DIFFERENT",
            "requirements": {"must_not_repeat_rejected_information_family": True},
            "observed": {
                "bar_rows": int(bars["row_count"]),
                "bar_coverage_days": _coverage_days(
                    bars["first_time"], bars["last_time"]
                ),
                "macro_rows": int(macro["row_count"]),
                "prior_price_microstructure_rejected_branches": prior_price_count,
                "prior_macro_branch_rejected": prior_macro_rejected,
            },
            "failure_reasons": reuse_failures,
        },
        {
            "direction_id": "INTRADAY_CROSS_ASSET_CONTEXT",
            "materially_different": True,
            "model_branch_ready": False,
            "status": (
                "EVIDENCE_PRESENT_REQUIRES_SEPARATE_QUALITY_AUDIT"
                if cross_asset_count else "READ_ONLY_AVAILABILITY_PROBE_REQUIRED"
            ),
            "requirements": {
                "broker_aligned_point_in_time_symbols": [
                    "USD_OR_DXY_PROXY",
                    "US_YIELD_OR_REAL_YIELD_PROXY",
                    "XAGUSD",
                    "EQUITY_RISK_PROXY",
                ],
                "read_only_probe_before_collection": True,
            },
            "observed": {"existing_artifact_count": cross_asset_count},
            "failure_reasons": (
                [] if cross_asset_count else ["NO_INTRADAY_CROSS_ASSET_ARTIFACT"]
            ),
        },
    ]
    ready = [item for item in directions if item["model_branch_ready"]]
    if ready:
        status = "NEW_INFORMATION_BRANCH_READY_FOR_PROTOCOL"
        selected_direction = ready[0]["direction_id"]
        next_action = f"LOCK_{selected_direction}_PROTOCOL_BEFORE_TARGETS"
    else:
        status = "NO_NEW_MODEL_BRANCH_READY_CROSS_ASSET_PROBE_SELECTED"
        selected_direction = "INTRADAY_CROSS_ASSET_CONTEXT"
        next_action = "BUILD_READ_ONLY_MT5_CROSS_ASSET_AVAILABILITY_PROBE"
    return {
        "status": status,
        "selected_direction": selected_direction,
        "selected_scope": "FEASIBILITY_PROBE_ONLY" if not ready else "PROTOCOL_LOCK",
        "directions": directions,
        "decision": {
            "new_model_branch_ready": bool(ready),
            "new_model_training_allowed": False,
            "next_action": next_action,
            "current_trading_model_status": "NO_MODEL_APPROVED_FOR_TRADING",
            "reason": (
                "NO_UNTESTED_INFORMATION_FAMILY_HAS_SUFFICIENT_POINT_IN_TIME_EVIDENCE"
                if not ready else "ONE_MATERIALLY_DIFFERENT_INFORMATION_FAMILY_IS_READY"
            ),
        },
        "interpretation": {
            "what_is_proven": (
                "CURRENT_INFORMATION_COVERAGE_AND_PRIOR_USE_SUPPORT_THE_RECORDED_SELECTION"
            ),
            "what_is_not_proven": (
                "NO_PREDICTABILITY_ACCURACY_UTILITY_PROFITABILITY_OR_TRADING_APPROVAL"
            ),
            "cross_asset_probe_is_not_model_training": True,
        },
    }


def _validate_evidence(evidence: Mapping[str, Any]) -> None:
    required = {
        "closed_weekly_branch",
        "tick_microstructure",
        "historical_event_coverage",
        "prospective_execution",
        "two_year_bars",
        "two_year_macro",
        "prior_research",
        "cross_asset_intraday",
    }
    if set(evidence) != required:
        raise ValueError("information-direction evidence set is incomplete")
    if evidence["closed_weekly_branch"].get("status") != "WEEKLY_ROLLING_BRANCH_CLOSED":
        raise ValueError("weekly branch must be formally closed before reselection")
    prospective = evidence["prospective_execution"]
    if prospective.get("future_outcomes_opened") is not False:
        raise ValueError("prospective outcomes must remain sealed during direction selection")
    if prospective.get("all_chunk_hashes_verified") is not True:
        raise ValueError("prospective tick evidence is not hash verified")
    if evidence["prior_research"].get("inventory_opened_outcomes") is not False:
        raise ValueError("prior research inventory opened outcomes")


def _coverage_days(first: str, last: str) -> int:
    start = datetime.fromisoformat(first)
    end = datetime.fromisoformat(last)
    if start.tzinfo is None or end.tzinfo is None or end < start:
        raise ValueError("information-direction coverage timestamps are invalid")
    return (end.date() - start.date()).days + 1
