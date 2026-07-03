"""Generate leakage-safe repeated XAUUSD position-state research rows."""

from __future__ import annotations

import math
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Iterator, Mapping

from trading_app.research.features import M1FeatureSeries


@dataclass(frozen=True, slots=True)
class FeatureCheckpoint:
    """Minimal feature metadata needed while lifecycle rows reference the source."""

    timestamp: int
    quality_state: str
    close_price: float | None
    average_range_60m: float | None


@dataclass(slots=True)
class LifecycleBuildStats:
    """Mutable counters populated during streaming generation and persisted later."""

    counts: Counter[str] = field(default_factory=Counter)
    label_counts: Counter[str] = field(default_factory=Counter)
    censor_counts: Counter[str] = field(default_factory=Counter)


@dataclass(frozen=True, slots=True)
class _PathSnapshot:
    checkpoint: int
    exit_fill_ticks: float
    net_ticks: float
    progress_ticks: float
    mfe_ticks: float
    mae_ticks: float
    distance_to_stop_ticks: float


@dataclass(frozen=True, slots=True)
class _Termination:
    checkpoint: int
    reason: str
    exit_fill_ticks: float | None = None
    net_ticks: float | None = None


def generate_position_lifecycle_rows(
    series: M1FeatureSeries,
    *,
    feature_checkpoints: Mapping[int, FeatureCheckpoint],
    protocol: Mapping[str, Any],
    boundaries: Mapping[str, int],
    stats: LifecycleBuildStats,
) -> Iterator[dict[str, object]]:
    """Yield entry-ordered state rows without reading or producing HOLDOUT rows."""

    entry_interval = int(protocol["entry_cohort"]["interval_minutes"])
    decision_interval = int(protocol["position_state"]["decision_interval_minutes"])
    maximum_hold = int(protocol["position_state"]["maximum_holding_minutes"])
    horizons = tuple(int(value) for value in protocol["label_specification"]["utility_horizons_minutes"])
    holdout_start = _epoch(str(protocol["holdout_start"]))
    tick_size = float(protocol["cost_assumptions"]["tick_size"])
    point = float(protocol["cost_assumptions"]["point"])
    slippage_ticks = (
        float(protocol["cost_assumptions"]["slippage_points_per_side"])
        * point
        / tick_size
    )
    commission_ticks = (
        float(protocol["cost_assumptions"]["commission_per_lot_per_side"])
        / float(protocol["cost_assumptions"]["tick_value_per_lot"])
    )
    margin = float(protocol["label_specification"]["indifference_margin_ticks"])
    sides = tuple(str(value) for value in protocol["entry_cohort"]["sides"])
    candidates = tuple(protocol["position_state"]["protective_stop_candidates"])

    for entry_time in sorted(feature_checkpoints):
        if entry_time >= holdout_start or (entry_time // 60) % entry_interval:
            continue
        stats.counts["entry_checkpoints_considered"] += 1
        entry_feature = feature_checkpoints[entry_time]
        if not _usable_feature(entry_feature):
            stats.counts["entry_feature_unusable"] += 1
            continue
        split, split_end = _split_for_time(entry_time, boundaries)
        if split not in {"TRAIN", "VALIDATION", "TEST"}:
            stats.counts["entry_outside_development"] += 1
            continue
        entry_index = bisect_left(series.times, entry_time)
        if (
            entry_index >= len(series)
            or series.times[entry_index] != entry_time
            or entry_index == 0
            or series.times[entry_index - 1] != entry_time - 60
        ):
            stats.counts["entry_bar_missing"] += 1
            continue
        average_range_ticks = (
            float(entry_feature.average_range_60m)
            * float(entry_feature.close_price)
            / tick_size
        )
        if not math.isfinite(average_range_ticks) or average_range_ticks <= 0:
            stats.counts["entry_range_invalid"] += 1
            continue
        stats.counts[f"entries:{split}"] += 1
        for candidate_value in candidates:
            candidate = dict(candidate_value)
            stop_distance = max(
                1,
                math.ceil(average_range_ticks * float(candidate["range_multiplier"])),
            )
            for side in sides:
                stats.counts["positions_considered"] += 1
                yield from _position_rows(
                    series,
                    feature_checkpoints=feature_checkpoints,
                    entry_time=entry_time,
                    entry_index=entry_index,
                    split=split,
                    split_end=split_end,
                    side=side,
                    candidate_id=str(candidate["candidate_id"]),
                    stop_distance_ticks=stop_distance,
                    decision_interval=decision_interval,
                    maximum_hold=maximum_hold,
                    horizons=horizons,
                    point_to_ticks=point / tick_size,
                    slippage_ticks=slippage_ticks,
                    commission_ticks=commission_ticks,
                    indifference_margin=margin,
                    stats=stats,
                )


def _position_rows(
    series: M1FeatureSeries,
    *,
    feature_checkpoints: Mapping[int, FeatureCheckpoint],
    entry_time: int,
    entry_index: int,
    split: str,
    split_end: int,
    side: str,
    candidate_id: str,
    stop_distance_ticks: int,
    decision_interval: int,
    maximum_hold: int,
    horizons: tuple[int, ...],
    point_to_ticks: float,
    slippage_ticks: float,
    commission_ticks: float,
    indifference_margin: float,
    stats: LifecycleBuildStats,
) -> Iterator[dict[str, object]]:
    entry_spread = float(series.spread_points[entry_index]) * point_to_ticks
    entry_open = float(series.opens[entry_index])
    entry_fill = (
        entry_open + entry_spread + slippage_ticks
        if side == "LONG"
        else entry_open - slippage_ticks
    )
    stop = (
        entry_fill - stop_distance_ticks
        if side == "LONG"
        else entry_fill + stop_distance_ticks
    )
    snapshots, termination = _scan_position_path(
        series,
        entry_time=entry_time,
        entry_index=entry_index,
        side=side,
        entry_fill=entry_fill,
        stop=stop,
        maximum_hold=maximum_hold,
        point_to_ticks=point_to_ticks,
        slippage_ticks=slippage_ticks,
        commission_ticks=commission_ticks,
    )
    if termination is not None:
        stats.counts[f"termination:{termination.reason}"] += 1
    position_id = f"{_iso(entry_time)}|{side}|{candidate_id}"
    for elapsed in range(decision_interval, maximum_hold, decision_interval):
        state_time = entry_time + elapsed * 60
        # A hypothetical position belongs wholly to its entry split; carrying it
        # across a boundary would leak an earlier split's state into the next one.
        if state_time >= split_end:
            break
        snapshot = snapshots.get(state_time)
        if snapshot is None:
            break
        state_feature = feature_checkpoints.get(state_time)
        if state_feature is None or not _usable_feature(state_feature):
            stats.counts["state_feature_unusable"] += 1
            continue
        labels = {
            str(horizon): _lifecycle_label(
                snapshots,
                termination=termination,
                state=snapshot,
                horizon_minutes=horizon,
                maximum_end=entry_time + maximum_hold * 60,
                split_end=split_end,
                indifference_margin=indifference_margin,
                stats=stats,
                split=split,
            )
            for horizon in horizons
        }
        stats.counts[f"state_rows:{split}"] += 1
        yield {
            "schema_version": 1,
            "source": "xauusd_position_lifecycle_dataset",
            "split": split,
            "position_id": position_id,
            "entry_time": _iso(entry_time),
            "state_checkpoint_time": _iso(state_time),
            "entry_feature_checkpoint_time": _iso(entry_time),
            "state_feature_checkpoint_time": _iso(state_time),
            "side": side,
            "stop_candidate_id": candidate_id,
            "elapsed_minutes": elapsed,
            "entry_fill_ticks": _round(entry_fill),
            "protective_stop_ticks": _round(stop),
            "stop_distance_ticks": stop_distance_ticks,
            "current_exit_fill_ticks": _round(snapshot.exit_fill_ticks),
            "unrealized_net_ticks": _round(snapshot.net_ticks),
            "progress_since_entry_ticks": _round(snapshot.progress_ticks),
            "observed_mfe_ticks": _round(snapshot.mfe_ticks),
            "observed_mae_ticks": _round(snapshot.mae_ticks),
            "distance_to_protective_stop_ticks": _round(
                snapshot.distance_to_stop_ticks
            ),
            "labels": labels,
            "orders_enabled": False,
            "ml_training_performed": False,
        }


def _scan_position_path(
    series: M1FeatureSeries,
    *,
    entry_time: int,
    entry_index: int,
    side: str,
    entry_fill: float,
    stop: float,
    maximum_hold: int,
    point_to_ticks: float,
    slippage_ticks: float,
    commission_ticks: float,
) -> tuple[dict[int, _PathSnapshot], _Termination | None]:
    snapshots: dict[int, _PathSnapshot] = {}
    mfe = 0.0
    mae = 0.0
    total_commission = 2 * commission_ticks
    expected_start = entry_time
    for index in range(entry_index, len(series)):
        start = int(series.times[index])
        if start >= entry_time + maximum_hold * 60:
            break
        if start != expected_start:
            return snapshots, _Termination(expected_start, "DATA_GAP")
        spread = float(series.spread_points[index]) * point_to_ticks
        open_bid = float(series.opens[index])
        high_bid = float(series.highs[index])
        low_bid = float(series.lows[index])
        close_bid = float(series.closes[index])
        if spread < 0:
            return snapshots, _Termination(start, "UNKNOWN_SPREAD")
        if side == "LONG":
            mfe = max(mfe, high_bid - entry_fill)
            mae = max(mae, entry_fill - low_bid)
            if low_bid <= stop:
                fill = open_bid - slippage_ticks if open_bid <= stop else stop - slippage_ticks
                net = fill - entry_fill - total_commission
                return snapshots, _Termination(start + 60, "PROTECTIVE_STOP", fill, net)
            exit_fill = close_bid - slippage_ticks
            progress = exit_fill - entry_fill
            distance = exit_fill - stop
        else:
            open_ask = open_bid + spread
            high_ask = high_bid + spread
            low_ask = low_bid + spread
            close_ask = close_bid + spread
            mfe = max(mfe, entry_fill - low_ask)
            mae = max(mae, high_ask - entry_fill)
            if high_ask >= stop:
                fill = open_ask + slippage_ticks if open_ask >= stop else stop + slippage_ticks
                net = entry_fill - fill - total_commission
                return snapshots, _Termination(start + 60, "PROTECTIVE_STOP", fill, net)
            exit_fill = close_ask + slippage_ticks
            progress = entry_fill - exit_fill
            distance = stop - exit_fill
        checkpoint = start + 60
        snapshots[checkpoint] = _PathSnapshot(
            checkpoint=checkpoint,
            exit_fill_ticks=exit_fill,
            net_ticks=progress - total_commission,
            progress_ticks=progress,
            mfe_ticks=mfe,
            mae_ticks=mae,
            distance_to_stop_ticks=distance,
        )
        expected_start += 60
    return snapshots, None


def _lifecycle_label(
    snapshots: Mapping[int, _PathSnapshot],
    *,
    termination: _Termination | None,
    state: _PathSnapshot,
    horizon_minutes: int,
    maximum_end: int,
    split_end: int,
    indifference_margin: float,
    stats: LifecycleBuildStats,
    split: str,
) -> dict[str, object]:
    horizon_end = state.checkpoint + horizon_minutes * 60
    censor_reason: str | None = None
    if horizon_end > maximum_end:
        censor_reason = "CROSSES_MAXIMUM_HOLD"
    elif horizon_end >= split_end:
        censor_reason = "CROSSES_SPLIT_BOUNDARY"
    elif termination is not None and termination.checkpoint <= horizon_end:
        if termination.reason == "PROTECTIVE_STOP":
            hold_net = float(termination.net_ticks)
            return _completed_label(
                state,
                hold_net=hold_net,
                horizon_minutes=horizon_minutes,
                exit_reason="PROTECTIVE_STOP",
                indifference_margin=indifference_margin,
                stats=stats,
                split=split,
            )
        censor_reason = termination.reason
    else:
        future = snapshots.get(horizon_end)
        if future is not None:
            return _completed_label(
                state,
                hold_net=future.net_ticks,
                horizon_minutes=horizon_minutes,
                exit_reason="FIXED_HORIZON_CLOSE",
                indifference_margin=indifference_margin,
                stats=stats,
                split=split,
            )
        censor_reason = "FUTURE_CHECKPOINT_MISSING"
    stats.label_counts[f"{split}:{horizon_minutes}:CENSORED"] += 1
    stats.censor_counts[str(censor_reason)] += 1
    return {
        "action": "CENSORED",
        "horizon_minutes": horizon_minutes,
        "censor_reason": censor_reason,
    }


def _completed_label(
    state: _PathSnapshot,
    *,
    hold_net: float,
    horizon_minutes: int,
    exit_reason: str,
    indifference_margin: float,
    stats: LifecycleBuildStats,
    split: str,
) -> dict[str, object]:
    comparison = hold_net - state.net_ticks
    if comparison > indifference_margin:
        action = "HOLD_BETTER"
    elif comparison < -indifference_margin:
        action = "CLOSE_BETTER"
    else:
        action = "INDIFFERENT"
    stats.label_counts[f"{split}:{horizon_minutes}:{action}"] += 1
    return {
        "action": action,
        "horizon_minutes": horizon_minutes,
        "close_now_net_ticks": _round(state.net_ticks),
        "hold_net_ticks": _round(hold_net),
        "comparison_ticks": _round(comparison),
        "hold_exit_reason": exit_reason,
        "censor_reason": None,
    }


def _split_for_time(timestamp: int, boundaries: Mapping[str, int]) -> tuple[str, int]:
    if timestamp < boundaries["validation_start"]:
        return "TRAIN", boundaries["validation_start"]
    if timestamp < boundaries["test_start"]:
        return "VALIDATION", boundaries["test_start"]
    if timestamp < boundaries["holdout_start"]:
        return "TEST", boundaries["holdout_start"]
    return "HOLDOUT", 2**63 - 1


def _usable_feature(value: FeatureCheckpoint) -> bool:
    return (
        value.quality_state == "OK"
        and value.close_price is not None
        and value.average_range_60m is not None
    )


def _epoch(value: str) -> int:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("lifecycle timestamp must be timezone-aware")
    return int(parsed.astimezone(UTC).timestamp())


def _iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()


def _round(value: float) -> float:
    return round(float(value), 6)
