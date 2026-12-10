"""Timestamp-only capacity analysis for the XAUUSD decision-episode contract."""

from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any, Iterable, Mapping, Sequence

from trading_app.research.broker_profiles import icmarkets_gap_classifier

_START_TIME = re.compile(r'"start_time"\s*:\s*"([^"]+)"')

CAPACITY_GATES = {
    "minimum_m5_checkpoints": 100_000,
    "minimum_hourly_episode_seeds": 8_000,
    "minimum_completed_months": 24,
    "minimum_walk_forward_folds": 6,
    "minimum_tick_covered_m5_checkpoints": 10_000,
    "minimum_completion_pct_by_horizon": {
        "2": 99.0,
        "5": 99.0,
        "10": 98.5,
        "15": 98.0,
        "30": 96.0,
        "60": 94.0,
        "240": 78.0,
    },
    "horizon_1440_is_capacity_diagnostic_not_gate": True,
}


def extract_bar_start_time(line: str) -> datetime:
    """Extract only the timestamp token; OHLC/spread fields are never decoded."""

    match = _START_TIME.search(line)
    if match is None:
        raise ValueError("M1 source line is missing start_time")
    value = datetime.fromisoformat(match.group(1))
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("M1 source timestamp must be timezone-aware")
    if value.second or value.microsecond:
        raise ValueError("M1 source timestamp is not minute-aligned")
    return value.astimezone(UTC)


def analyze_timestamp_capacity(
    *,
    timestamps: Iterable[datetime],
    tick_intervals: Sequence[tuple[datetime, datetime]],
    cutoff: datetime,
) -> dict[str, Any]:
    """Count contract rows and horizon availability without price-derived labels."""

    minutes = sorted({_epoch_minute(value) for value in timestamps if value < cutoff})
    if not minutes:
        raise ValueError("capacity audit requires at least one pre-cutoff M1 timestamp")
    if len(minutes) != len(set(minutes)):
        raise ValueError("capacity audit M1 timestamps are duplicated")
    minute_set = set(minutes)
    forward_run, censor_class = _forward_runs(minutes)

    # A valid M5 decision requires the entry minute and 20 uninterrupted past
    # minutes so every frozen structure/volatility input is actually available.
    checkpoints = [
        minute
        for minute in minutes
        if minute % 5 == 0
        and all((minute - offset) in minute_set for offset in range(0, 21))
    ]
    if not checkpoints:
        raise ValueError("capacity audit found no eligible M5 checkpoints")
    hourly = [minute for minute in checkpoints if minute % 60 == 0]

    merged_tick_intervals = _merge_intervals(tick_intervals)
    tick_starts = [start for start, _ in merged_tick_intervals]
    tick_covered = sum(
        _inside_intervals(_from_epoch_minute(value), merged_tick_intervals, tick_starts)
        for value in checkpoints
    )

    horizons: dict[str, Any] = {}
    for horizon in (2, 5, 10, 15, 30, 60, 240, 1440):
        complete = sum(forward_run[value] >= horizon for value in checkpoints)
        reasons: Counter[str] = Counter()
        for value in checkpoints:
            if forward_run[value] < horizon:
                reasons[censor_class[value]] += 1
        horizons[str(horizon)] = {
            "eligible_checkpoints": len(checkpoints),
            "complete_timestamp_paths": complete,
            "censored_timestamp_paths": len(checkpoints) - complete,
            "completion_pct": round(100.0 * complete / len(checkpoints), 6),
            "censor_class_counts": dict(sorted(reasons.items())),
        }

    month_counts: dict[str, int] = defaultdict(int)
    for value in checkpoints:
        month_counts[_from_epoch_minute(value).strftime("%Y-%m")] += 1
    ordered_months = sorted(month_counts)
    # The first and last observed months can be partial source windows. Exclude
    # them from fold capacity rather than pretending they are complete months.
    completed_months = ordered_months[1:-1] if len(ordered_months) > 2 else []
    fold_count = max(0, len(completed_months) - 13)
    supervision_upper_bound = 2 * sum(
        min(forward_run[value], 240) for value in hourly
    )

    gate_checks: dict[str, bool] = {
        "m5_checkpoint_capacity": len(checkpoints) >= CAPACITY_GATES["minimum_m5_checkpoints"],
        "hourly_seed_capacity": len(hourly) >= CAPACITY_GATES["minimum_hourly_episode_seeds"],
        "completed_month_capacity": len(completed_months) >= CAPACITY_GATES["minimum_completed_months"],
        "walk_forward_fold_capacity": fold_count >= CAPACITY_GATES["minimum_walk_forward_folds"],
        "tick_overlap_capacity": tick_covered >= CAPACITY_GATES["minimum_tick_covered_m5_checkpoints"],
    }
    minimums = CAPACITY_GATES["minimum_completion_pct_by_horizon"]
    for horizon, minimum in minimums.items():
        gate_checks[f"horizon_{horizon}_completion"] = (
            horizons[horizon]["completion_pct"] >= minimum
        )

    return {
        "m1_timestamp_count": len(minutes),
        "first_m1_timestamp": _from_epoch_minute(minutes[0]).isoformat(),
        "last_m1_timestamp": _from_epoch_minute(minutes[-1]).isoformat(),
        "eligible_m5_checkpoint_count": len(checkpoints),
        "hourly_episode_seed_count": len(hourly),
        "supervision_row_upper_bound_both_sides": supervision_upper_bound,
        "tick_covered_m5_checkpoint_count": tick_covered,
        "m1_proxy_only_m5_checkpoint_count": len(checkpoints) - tick_covered,
        "tick_coverage_pct": round(100.0 * tick_covered / len(checkpoints), 6),
        "month_checkpoint_counts": dict(sorted(month_counts.items())),
        "completed_months_for_fold_capacity": completed_months,
        "completed_month_count": len(completed_months),
        "walk_forward_fold_count": fold_count,
        "horizon_capacity": horizons,
        "capacity_gates": CAPACITY_GATES,
        "gate_checks": gate_checks,
        "all_capacity_gates_passed": all(gate_checks.values()),
    }


def _forward_runs(minutes: Sequence[int]) -> tuple[dict[int, int], dict[int, str]]:
    runs: dict[int, int] = {}
    classes: dict[int, str] = {}
    index = len(minutes) - 1
    while index >= 0:
        end = index
        while index > 0 and minutes[index] - minutes[index - 1] == 1:
            index -= 1
        start = index
        next_value = minutes[end + 1] if end + 1 < len(minutes) else None
        if next_value is None:
            classification = "SOURCE_END"
        else:
            classification = icmarkets_gap_classifier(
                _from_epoch_minute(minutes[end]),
                _from_epoch_minute(next_value),
            )
        for position in range(start, end + 1):
            runs[minutes[position]] = end - position + 1
            classes[minutes[position]] = classification
        index -= 1
    return runs, classes


def _merge_intervals(
    intervals: Sequence[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    normalized = sorted(
        (start.astimezone(UTC), end.astimezone(UTC))
        for start, end in intervals
        if end > start
    )
    merged: list[tuple[datetime, datetime]] = []
    for start, end in normalized:
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    return merged


def _inside_intervals(
    value: datetime,
    intervals: Sequence[tuple[datetime, datetime]],
    starts: Sequence[datetime],
) -> bool:
    position = bisect_right(starts, value) - 1
    return position >= 0 and value < intervals[position][1]


def _epoch_minute(value: datetime) -> int:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("capacity timestamp must be timezone-aware")
    value = value.astimezone(UTC)
    if value.second or value.microsecond:
        raise ValueError("capacity timestamp must be minute-aligned")
    return int(value.timestamp() // 60)


def _from_epoch_minute(value: int) -> datetime:
    return datetime.fromtimestamp(value * 60, tz=UTC)
