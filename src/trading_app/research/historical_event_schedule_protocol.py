"""Frozen rules for reconstructing historical scheduled-event knowledge."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime
from typing import Any, Mapping

_SOURCE_RULES = {
    "BLS_OFFICIAL": {
        "required_families": ["CPI", "PPI", "EMPLOYMENT_SITUATION"],
        "authoritative_host": "www.bls.gov",
        "historical_page_template": "https://www.bls.gov/schedule/{year}/{month:02d}_sched.htm",
        "annual_page_template": "https://www.bls.gov/schedule/{year}/home.htm",
        "admissible_evidence": "OFFICIAL_MONTHLY_CALENDAR_WITH_VISIBLE_LAST_MODIFIED_DATE",
        "coverage_rule": (
            "PAGE_CONTENT_AND_LAST_MODIFIED_DATE_MUST_PROVE_THE_COMPLETE_"
            "SELECTED_FAMILY_SCHEDULE_BEFORE_THE_CHECKPOINT"
        ),
        "event_rule": (
            "EVENT_DATE_TIME_FAMILY_AND_PERIOD_MUST_BE_PRESENT_ON_THE_"
            "SAME_OFFICIAL_PAGE"
        ),
        "pre_event_rule": (
            "LAST_MODIFIED_MUST_PRECEDE_THE_PRE_EVENT_LOCKOUT_START"
        ),
        "release_archive_role": (
            "MAY_CONFIRM_ACTUAL_PUBLICATION_TIME_BUT_CANNOT_PROVE_PRE_EVENT_"
            "SCHEDULE_KNOWLEDGE"
        ),
        "current_ics_retrieval_role": (
            "PROSPECTIVE_FROM_LOCAL_RECEIPT_ONLY_NOT_HISTORICAL_PROOF"
        ),
    },
    "FEDERAL_RESERVE_OFFICIAL": {
        "required_families": ["FOMC_STATEMENT"],
        "authoritative_host": "www.federalreserve.gov",
        "schedule_announcement_url": (
            "https://www.federalreserve.gov/newsevents/pressreleases/"
            "monetary20240809a.htm"
        ),
        "official_published_at": "2024-08-09T17:30:00+00:00",
        "announced_years": [2025, 2026],
        "announced_statement_time": "14:00:00 America/New_York",
        "admissible_evidence": "DATED_OFFICIAL_TENTATIVE_SCHEDULE_PRESS_RELEASE",
        "coverage_rule": (
            "ANNOUNCEMENT_MUST_LIST_THE_MEETING_AND_STANDARD_STATEMENT_TIME_"
            "BEFORE_THE_CHECKPOINT"
        ),
        "revision_rule": (
            "A_LATER_CHANGE_REQUIRES_A_SEPARATELY_DATED_OFFICIAL_NOTICE_AND_"
            "APPLIES_ONLY_AFTER_ITS_PUBLICATION"
        ),
        "current_calendar_retrieval_role": (
            "CONFIRMATION_ONLY_UNLESS_ITS_OWN_ASOF_PUBLICATION_IS_PROVEN"
        ),
    },
}

_TIME_SEMANTICS = {
    "retrieved_at": "LOCAL_SYSTEM_TIME_WHEN_PAYLOAD_IS_DOWNLOADED_NOW",
    "official_published_at": (
        "PROVIDER_AUTHORED_PUBLICATION_OR_LAST_MODIFIED_TIME_FROM_THE_"
        "SAME_OFFICIAL_ARTIFACT"
    ),
    "effective_from": (
        "MAX_OF_OFFICIAL_PUBLICATION_AND_ANY_LATER_OFFICIAL_REVISION_TIME"
    ),
    "scheduled_at": "EVENT_WALL_CLOCK_CONVERTED_TO_UTC_WITH_IANA_TIMEZONE",
    "asof_eligibility": "EFFECTIVE_FROM_MUST_BE_NO_LATER_THAN_CHECKPOINT",
    "retrieval_rule": (
        "RETRIEVAL_NOW_IS_NEVER_BACKDATED_AND_IS_STORED_SEPARATELY"
    ),
}

_COVERAGE_RULES = {
    "strict_mode": "STRICT_ASOF_SCHEDULE_COVERAGE",
    "strict_training_requirement": (
        "BLS_AND_FEDERAL_RESERVE_COVERAGE_MUST_BOTH_BE_KNOWN_AT_CHECKPOINT"
    ),
    "normal_classification_requirement": (
        "COMPLETE_SELECTED_EVENT_FAMILY_COVERAGE_IS_REQUIRED_TO_ASSERT_NORMAL"
    ),
    "unknown_action": "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
    "non_normal_action": "NO_TRADE_EVENT_LOCKOUT",
    "conflict_action": "NO_TRADE_EVENT_CONTEXT_CONFLICT",
    "missing_month_action": "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
    "tentative_event_policy": "TREAT_AS_SCHEDULED_UNTIL_OFFICIAL_CHANGE_IS_EFFECTIVE",
    "cancelled_event_policy": "CANCEL_ONLY_AFTER_DATED_OFFICIAL_NOTICE",
}

_RESEARCH_MODES = {
    "STRICT_ASOF": {
        "may_authorize_model_rows": True,
        "requires_all_coverage_rules": True,
        "may_support_model_promotion_later": True,
    },
    "RETROSPECTIVE_SAFETY_MASK": {
        "may_authorize_model_rows": False,
        "requires_all_coverage_rules": False,
        "may_support_model_promotion_later": False,
        "purpose": (
            "DIAGNOSTIC_SENSITIVITY_ONLY_USING_EVENTUAL_OFFICIAL_EVENT_TIMES"
        ),
    },
}

_PROHIBITIONS = [
    "DO_NOT_BACKDATE_LOCAL_RETRIEVAL_TIME",
    "DO_NOT_TREAT_AN_EVENT_DAY_RELEASE_AS_PRE_EVENT_SCHEDULE_PROOF",
    "DO_NOT_USE_ACTUAL_CONSENSUS_SURPRISE_OR_REVISED_VALUES",
    "DO_NOT_USE_PRICE_OUTCOMES_TO_ACCEPT_OR_REJECT_SCHEDULE_EVIDENCE",
    "DO_NOT_USE_MODEL_METRICS_TO_CHANGE_COVERAGE_RULES",
    "DO_NOT_OPEN_TEST_HOLDOUT_OR_PROSPECTIVE_OUTCOMES",
    "DO_NOT_TRAIN_OR_SELECT_A_MODEL_IN_THIS_PROTOCOL_GATE",
    "DO_NOT_ENABLE_SHADOW_MT5_OR_ORDERS",
]

_SAFE_FLAGS = {
    "network_called": False,
    "historical_payloads_downloaded": False,
    "price_data_opened": False,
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


def build_historical_event_schedule_protocol(
    *,
    protocol_id: str,
    reviewed_on: str,
    regime_protocol: str,
    regime_protocol_manifest_sha256: str,
    regime_protocol_sha256: str,
    blocked_adapter: str,
    blocked_adapter_manifest_sha256: str,
    blocked_adapter_quality_sha256: str,
    source_first_time: str,
    source_last_time: str,
    usable_chronology_annotations: int,
    event_context_unknown_annotations: int,
) -> dict[str, Any]:
    """Freeze admissible historical evidence before collecting any payload."""

    if not protocol_id:
        raise ValueError("historical schedule protocol ID is required")
    _aware(reviewed_on)
    first = _aware(source_first_time)
    last = _aware(source_last_time)
    if first >= last:
        raise ValueError("historical schedule source range is invalid")
    if usable_chronology_annotations <= 0:
        raise ValueError("historical schedule protocol needs in-fold checkpoints")
    if event_context_unknown_annotations != usable_chronology_annotations:
        raise ValueError(
            "historical schedule protocol requires the reviewed all-unknown adapter"
        )

    protocol: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_historical_event_schedule_reconstruction_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_HISTORICAL_SCHEDULE_DOWNLOAD_OR_ADAPTER_RERUN",
        "reviewed_on": reviewed_on,
        "canonical_symbol": "XAUUSD",
        "regime_protocol": regime_protocol,
        "regime_protocol_manifest_sha256": regime_protocol_manifest_sha256,
        "regime_protocol_sha256": regime_protocol_sha256,
        "blocked_adapter": blocked_adapter,
        "blocked_adapter_manifest_sha256": blocked_adapter_manifest_sha256,
        "blocked_adapter_quality_sha256": blocked_adapter_quality_sha256,
        "source_first_time": source_first_time,
        "source_last_time": source_last_time,
        "blocked_counts": {
            "usable_chronology_annotations": usable_chronology_annotations,
            "event_context_unknown_annotations": event_context_unknown_annotations,
        },
        "source_evidence_rules": deepcopy(_SOURCE_RULES),
        "time_semantics": deepcopy(_TIME_SEMANTICS),
        "coverage_rules": deepcopy(_COVERAGE_RULES),
        "research_modes": deepcopy(_RESEARCH_MODES),
        "prohibitions": list(_PROHIBITIONS),
        "source_readiness": {
            "FEDERAL_RESERVE_OFFICIAL": (
                "STRICT_EVIDENCE_SOURCE_IDENTIFIED_READY_FOR_ADAPTER"
            ),
            "BLS_OFFICIAL": (
                "CONDITIONAL_REQUIRES_MONTHLY_PAGE_EVIDENCE_AUDIT"
            ),
        },
        "required_next_artifact": (
            "HISTORICAL_EVENT_SCHEDULE_EVIDENCE_COLLECTOR_AND_COVERAGE_AUDIT"
        ),
        "interpretation": {
            "status": "HISTORICAL_EVENT_SCHEDULE_RECONSTRUCTION_RULES_LOCKED",
            "what_is_proven": (
                "ADMISSIBLE_ASOF_EVIDENCE_AND_FAIL_CLOSED_RULES_ARE_FIXED_"
                "BEFORE_DOWNLOAD_OR_MODEL_RESULTS"
            ),
            "what_is_not_proven": (
                "NO_HISTORICAL_COVERAGE_MODEL_PREDICTABILITY_PROFITABILITY_"
                "OR_TRADING_APPROVAL"
            ),
            "next_action": (
                "COLLECT_HASHED_OFFICIAL_FOMC_ANNOUNCEMENT_AND_BLS_MONTHLY_"
                "CALENDARS_THEN_AUDIT_CHECKPOINT_COVERAGE"
            ),
        },
        **_SAFE_FLAGS,
    }
    protocol["protocol_sha256"] = _content_hash(protocol)
    validate_historical_event_schedule_protocol(protocol)
    return protocol


def validate_historical_event_schedule_protocol(
    protocol: Mapping[str, Any],
) -> None:
    """Reject rule weakening even if a modified document is rehashed."""

    if protocol.get("source") != (
        "xauusd_historical_event_schedule_reconstruction_protocol"
    ):
        raise ValueError("historical schedule protocol source is invalid")
    if protocol.get("status") != (
        "LOCKED_BEFORE_HISTORICAL_SCHEDULE_DOWNLOAD_OR_ADAPTER_RERUN"
    ):
        raise ValueError("historical schedule protocol status is invalid")
    fixed = {
        "source_evidence_rules": _SOURCE_RULES,
        "time_semantics": _TIME_SEMANTICS,
        "coverage_rules": _COVERAGE_RULES,
        "research_modes": _RESEARCH_MODES,
        "prohibitions": _PROHIBITIONS,
    }
    for key, expected in fixed.items():
        if protocol.get(key) != expected:
            raise ValueError(f"historical schedule protocol changed frozen {key}")
    blocked = protocol.get("blocked_counts", {})
    usable = int(blocked.get("usable_chronology_annotations", 0))
    unknown = int(blocked.get("event_context_unknown_annotations", -1))
    if usable <= 0 or unknown != usable:
        raise ValueError("historical schedule protocol blocked counts are invalid")
    _aware(str(protocol.get("reviewed_on")))
    if _aware(str(protocol.get("source_first_time"))) >= _aware(
        str(protocol.get("source_last_time"))
    ):
        raise ValueError("historical schedule protocol range is invalid")
    for key, expected in _SAFE_FLAGS.items():
        if protocol.get(key) is not expected:
            raise ValueError(f"unsafe historical schedule protocol flag: {key}")
    content = dict(protocol)
    declared = str(content.pop("protocol_sha256", ""))
    if declared != _content_hash(content):
        raise ValueError("historical schedule protocol internal hash mismatch")


def _aware(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("historical schedule timestamp must include a UTC offset")
    return parsed


def _content_hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
