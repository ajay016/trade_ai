"""Pure feasibility analysis for zero-paid point-in-time event information."""

from __future__ import annotations

from collections import Counter
from typing import Any, Mapping, Sequence

from trading_app.event_data.schemas import (
    EventFieldRequirement,
    EventSourceDefinition,
    FieldAvailability,
)


def build_event_data_feasibility_report(
    *,
    audit_id: str,
    sources: Sequence[EventSourceDefinition],
    fields: Sequence[EventFieldRequirement],
    existing_macro_evidence: Mapping[str, Any],
) -> dict[str, Any]:
    """Classify event information without claiming that adapters already exist."""

    if not audit_id or not sources or not fields:
        raise ValueError("event feasibility audit inputs are incomplete")
    source_ids = [source.source_id for source in sources]
    if len(source_ids) != len(set(source_ids)):
        raise ValueError("event source IDs must be unique")
    known = set(source_ids)
    for field in fields:
        unknown = sorted(set(field.source_ids) - known)
        if unknown:
            raise ValueError(f"event field references unknown sources: {unknown}")

    availability_counts = Counter(field.availability.value for field in fields)
    historical_lockout_ready = any(
        source.historical_schedule_available for source in sources
    )
    prospective_collection_ready = all(
        source.prospective_polling_supported for source in sources
    )
    consensus_blocked = all(not source.consensus_available for source in sources)
    exact_historical_arrival_blocked = all(
        not source.exact_historical_publication_timestamp_available
        for source in sources
    )
    partial_actuals = any(
        source.historical_first_release_available for source in sources
    )

    status = (
        "ZERO_PAID_EVENT_COLLECTION_FEASIBLE_WITH_LIMITS"
        if historical_lockout_ready
        and prospective_collection_ready
        and consensus_blocked
        and exact_historical_arrival_blocked
        and partial_actuals
        else "EVENT_INFORMATION_NOT_READY"
    )
    return {
        "schema_version": 1,
        "source": "xauusd_event_data_feasibility_audit",
        "audit_id": audit_id,
        "source_register": [source.to_dict() for source in sources],
        "field_contract": [field.to_dict() for field in fields],
        "source_summary": {
            "source_count": len(sources),
            "all_zero_paid": all(source.free_access for source in sources),
            "all_authoritative": all(source.authoritative for source in sources),
            "historical_schedule_source_count": sum(
                source.historical_schedule_available for source in sources
            ),
            "historical_first_release_source_count": sum(
                source.historical_first_release_available for source in sources
            ),
            "exact_historical_publication_timestamp_source_count": sum(
                source.exact_historical_publication_timestamp_available
                for source in sources
            ),
            "prospective_polling_source_count": sum(
                source.prospective_polling_supported for source in sources
            ),
            "consensus_source_count": sum(
                source.consensus_available for source in sources
            ),
        },
        "field_availability_counts": dict(sorted(availability_counts.items())),
        "existing_macro_evidence": dict(existing_macro_evidence),
        "feasibility": {
            "historical_event_lockout": (
                "READY_FOR_RELEASE_SPECIFIC_ADAPTER_IMPLEMENTATION"
                if historical_lockout_ready
                else "BLOCKED"
            ),
            "historical_actual_and_prior": (
                "PARTIAL_REQUIRES_RELEASE_SPECIFIC_ARCHIVE_PARSERS"
                if partial_actuals
                else "BLOCKED"
            ),
            "historical_exact_system_arrival": (
                "NOT_RECONSTRUCTABLE_PROSPECTIVE_ONLY"
                if exact_historical_arrival_blocked
                else "SOURCE_DEPENDENT"
            ),
            "historical_consensus_surprise": (
                "BLOCKED_ZERO_PAID"
                if consensus_blocked
                else "SOURCE_DEPENDENT"
            ),
            "prospective_official_collection": (
                "FEASIBLE_ZERO_PAID"
                if prospective_collection_ready
                else "BLOCKED"
            ),
        },
        "priority_scope": [
            {
                "priority": 1,
                "source_id": "BLS_OFFICIAL",
                "events": ["CPI", "EMPLOYMENT_SITUATION", "PPI"],
            },
            {
                "priority": 2,
                "source_id": "FEDERAL_RESERVE_OFFICIAL",
                "events": ["FOMC_STATEMENT", "FOMC_MINUTES", "FOMC_SEP"],
            },
            {
                "priority": 3,
                "source_id": "BEA_OFFICIAL",
                "events": ["PERSONAL_INCOME_AND_OUTLAYS_PCE", "GDP"],
            },
            {
                "priority": 4,
                "source_id": "CENSUS_OFFICIAL",
                "events": ["RETAIL_SALES", "DURABLE_GOODS"],
            },
        ],
        "interpretation": {
            "status": status,
            "what_is_proven": (
                "OFFICIAL_ZERO_PAID_SCHEDULE_AND_FORWARD_RELEASE_COLLECTION_IS_FEASIBLE"
            ),
            "what_is_not_proven": (
                "NO_EVENT_ADAPTER_DATASET_PREDICTABILITY_PROFITABILITY_OR_TRADING_APPROVAL"
            ),
            "consensus_policy": "NULL_UNLESS_LAWFUL_POINT_IN_TIME_SOURCE_IS_ADDED",
            "historical_arrival_policy": (
                "NEVER_TREAT_SCHEDULED_OR_PAGE_DATE_AS_SYSTEM_RECEIVE_TIME"
            ),
            "next_action": (
                "IMPLEMENT_NORMALIZED_EVENT_SCHEMA_IMMUTABLE_STORAGE_AND_FAKE_FIRST_ADAPTER"
            ),
        },
        "network_requests_performed": False,
        "source_payloads_downloaded": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
