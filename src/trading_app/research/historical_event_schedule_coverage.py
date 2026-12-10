"""Checkpoint coverage audit for reconstructed BLS and FOMC schedules."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any, Mapping, Sequence

from trading_app.event_data.historical_schedules import (
    BlsMonthlyEvidence,
    FomcAnnouncementEvidence,
    HistoricalScheduleEvent,
)
from trading_app.event_data.regimes import EventRegime, default_xauusd_event_policies

_PRIORITY = {
    EventRegime.NORMAL.value: 0,
    EventRegime.POST_EVENT_STABILIZATION.value: 1,
    EventRegime.PRE_EVENT_LOCKOUT.value: 2,
    EventRegime.EVENT_WINDOW.value: 3,
}


def audit_historical_schedule_coverage(
    *,
    annotation_rows: Sequence[Mapping[str, Any]],
    bls_months: Sequence[BlsMonthlyEvidence],
    fomc: FomcAnnouncementEvidence,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Measure strict coverage without using regime features or future targets."""

    if not annotation_rows:
        raise ValueError("historical schedule audit needs checkpoint annotations")
    month_map = {(item.year, item.month): item for item in bls_months}
    if len(month_map) != len(bls_months):
        raise ValueError("historical schedule audit has duplicate BLS months")
    timestamps = sorted(
        {_parse(str(row["feature_checkpoint_time"])) for row in annotation_rows}
    )
    required_months = {(item.year, item.month) for item in timestamps}
    missing_months = sorted(required_months - set(month_map))
    if missing_months:
        raise ValueError(f"historical schedule audit is missing BLS months: {missing_months}")

    all_events = [event for item in bls_months for event in item.events]
    all_events.extend(fomc.meetings)
    coverage_rows: list[dict[str, Any]] = []
    coverage_by_time: dict[datetime, dict[str, Any]] = {}
    for checkpoint in timestamps:
        month = month_map[(checkpoint.year, checkpoint.month)]
        bls_known = month.evidence_effective_from <= checkpoint
        fomc_known = fomc.official_published_at <= checkpoint
        strict_known = bls_known and fomc_known
        if strict_known:
            regime, active_ids = _regime_at(checkpoint, all_events)
            reason = (
                "STRICT_ASOF_NORMAL"
                if regime == EventRegime.NORMAL.value
                else "NO_TRADE_EVENT_LOCKOUT"
            )
        else:
            regime = None
            active_ids = []
            reason = "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
        value = {
            "schema_version": 1,
            "source": "xauusd_historical_event_schedule_checkpoint_coverage",
            "record_type": "HISTORICAL_EVENT_SCHEDULE_CHECKPOINT_COVERAGE",
            "feature_checkpoint_time": checkpoint.isoformat(),
            "bls_coverage": "KNOWN" if bls_known else "UNKNOWN",
            "fomc_coverage": "KNOWN" if fomc_known else "UNKNOWN",
            "strict_asof_coverage": "KNOWN" if strict_known else "UNKNOWN",
            "event_regime": regime,
            "active_event_ids": active_ids,
            "entry_context_eligible": reason == "STRICT_ASOF_NORMAL",
            "eligibility_reason": reason,
        }
        coverage_rows.append(value)
        coverage_by_time[checkpoint] = value

    in_fold = [
        row
        for row in annotation_rows
        if str(row["role"]) in {"FIT", "CALIBRATION", "VALIDATION"}
    ]
    annotation_counts = Counter()
    by_group: dict[str, Counter[str]] = defaultdict(Counter)
    by_month: dict[str, Counter[str]] = defaultdict(Counter)
    for row in in_fold:
        checkpoint = _parse(str(row["feature_checkpoint_time"]))
        coverage = coverage_by_time[checkpoint]
        reason = str(coverage["eligibility_reason"])
        annotation_counts[reason] += 1
        key = f"{row['fold']}|{row['horizon_minutes']}m"
        by_group[key][reason] += 1
        by_month[checkpoint.strftime("%Y-%m")][reason] += 1
    known = sum(
        count
        for reason, count in annotation_counts.items()
        if reason != "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
    )
    normal = annotation_counts["STRICT_ASOF_NORMAL"]
    unknown = annotation_counts["NO_TRADE_EVENT_CONTEXT_UNKNOWN"]
    lockout = annotation_counts["NO_TRADE_EVENT_LOCKOUT"]
    if known == len(in_fold):
        status = "COMPLETE_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE"
    elif known > 0:
        status = "PARTIAL_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE"
    else:
        status = "NO_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE"
    report = {
        "checkpoint_rows": len(coverage_rows),
        "in_fold_annotation_rows": len(in_fold),
        "strict_known_in_fold_annotations": known,
        "strict_normal_in_fold_annotations": normal,
        "event_lockout_in_fold_annotations": lockout,
        "strict_unknown_in_fold_annotations": unknown,
        "strict_known_fraction": _fraction(known, len(in_fold)),
        "strict_normal_fraction": _fraction(normal, len(in_fold)),
        "eligibility_reasons": dict(sorted(annotation_counts.items())),
        "by_fold_horizon": {
            key: dict(sorted(value.items())) for key, value in sorted(by_group.items())
        },
        "by_month": {
            key: dict(sorted(value.items())) for key, value in sorted(by_month.items())
        },
        "bls_month_evidence": [item.to_dict() for item in bls_months],
        "fomc_announcement_evidence": fomc.to_dict(),
        "interpretation": {
            "status": status,
            "what_is_proven": (
                "OFFICIAL_HISTORICAL_SCHEDULE_EVIDENCE_CAN_RECONSTRUCT_"
                "STRICT_CONTEXT_FOR_THE_REPORTED_CHECKPOINTS"
            ),
            "what_is_not_proven": (
                "NO_REGIME_SUPPORT_MODEL_PREDICTABILITY_PROFITABILITY_OR_"
                "TRADING_APPROVAL"
            ),
            "next_action": (
                "INTEGRATE_HASHED_EVIDENCE_WITH_REGIME_ADAPTER_AND_RERUN_"
                "ELIGIBILITY_WITHOUT_TRAINING"
                if normal > 0
                else "KEEP_REGIME_ADAPTER_BLOCKED"
            ),
        },
    }
    return coverage_rows, report


def _regime_at(
    checkpoint: datetime, events: Sequence[HistoricalScheduleEvent]
) -> tuple[str, list[str]]:
    policies = default_xauusd_event_policies()
    matches: list[tuple[str, str]] = []
    for event in events:
        if event.evidence_effective_from > checkpoint:
            continue
        policy = policies[event.event_family]
        scheduled = event.scheduled_at.astimezone(UTC)
        pre = scheduled - timedelta(seconds=policy.pre_event_seconds)
        event_end = scheduled + timedelta(seconds=policy.event_window_seconds)
        post_end = event_end + timedelta(seconds=policy.post_event_seconds)
        if pre <= checkpoint < scheduled:
            matches.append((EventRegime.PRE_EVENT_LOCKOUT.value, event.event_id))
        elif scheduled <= checkpoint < event_end:
            matches.append((EventRegime.EVENT_WINDOW.value, event.event_id))
        elif event_end <= checkpoint < post_end:
            matches.append((EventRegime.POST_EVENT_STABILIZATION.value, event.event_id))
    if not matches:
        return EventRegime.NORMAL.value, []
    regime = max((item[0] for item in matches), key=_PRIORITY.__getitem__)
    active = sorted(event_id for _, event_id in matches)
    return regime, active


def _parse(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("historical schedule checkpoint must be timezone-aware")
    return parsed.astimezone(UTC)


def _fraction(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 12) if denominator else 0.0
