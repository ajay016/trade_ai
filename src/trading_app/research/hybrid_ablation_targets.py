"""Build shared M1 future-path targets for the locked hybrid ablation."""

from __future__ import annotations

import math
from collections import Counter, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Iterable, Iterator, Mapping, Sequence

from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
from trading_app.schemas import MarketBar


@dataclass(slots=True)
class HybridTargetStats:
    """Accumulate target quality without retaining target rows in memory."""

    counts: Counter[str] = field(default_factory=Counter)
    trading_dates: set[str] = field(default_factory=set)
    selected_months: Counter[str] = field(default_factory=Counter)
    selected_sessions: Counter[str] = field(default_factory=Counter)
    horizon_status: Counter[str] = field(default_factory=Counter)
    complete_months: Counter[str] = field(default_factory=Counter)
    complete_sessions: Counter[str] = field(default_factory=Counter)
    class_counts: Counter[str] = field(default_factory=Counter)
    fold_counts: Counter[str] = field(default_factory=Counter)


class M1PathCursor:
    """Expose bounded future M1 windows from one chronological bar stream."""

    def __init__(self, bars: Iterable[MarketBar]) -> None:
        self._bars = iter(bars)
        self._window: deque[MarketBar] = deque()
        self._next: MarketBar | None = None
        self._last_source_time: datetime | None = None
        self._advance()

    def window(self, checkpoint: datetime, minutes: int) -> tuple[MarketBar, ...]:
        end = checkpoint + timedelta(minutes=minutes)
        while self._window and self._window[0].start_time < checkpoint:
            self._window.popleft()
        while self._next is not None and self._next.start_time < checkpoint:
            self._advance()
        while self._next is not None and self._next.start_time < end:
            self._window.append(self._next)
            self._advance()
        return tuple(row for row in self._window if row.start_time < end)

    def _advance(self) -> None:
        try:
            value = next(self._bars)
        except StopIteration:
            self._next = None
            return
        if self._last_source_time is not None and value.start_time <= self._last_source_time:
            raise ValueError("M1 source rows are not strictly chronological")
        self._last_source_time = value.start_time
        self._next = value


def generate_hybrid_ablation_target_rows(
    *,
    feature_rows: Iterable[Mapping[str, Any]],
    bars: Iterable[MarketBar],
    protocol: Mapping[str, Any],
    tick_size: float,
    point: float,
    stats: HybridTargetStats,
) -> Iterator[dict[str, Any]]:
    """Create one shared LONG/SHORT target row for both ablation arms."""

    if tick_size <= 0 or point <= 0:
        raise ValueError("tick_size and point must be positive")
    contract = protocol["target_contract"]
    horizons = tuple(int(value) for value in contract["horizons_minutes"])
    if horizons != (15, 60, 240):
        raise ValueError("hybrid target horizons differ from the locked protocol")
    costs = contract["costs"]
    slippage = float(costs["slippage_ticks_per_side"])
    commission = float(costs["commission_per_lot_per_side"])
    if slippage != 1.0 or commission != 0.0:
        raise ValueError("hybrid target costs differ from the locked Standard assumptions")
    folds = tuple(protocol["chronology"]["folds"])
    cursor = M1PathCursor(bars)
    previous_checkpoint: datetime | None = None

    for feature_row in feature_rows:
        stats.counts["feature_rows_seen"] += 1
        checkpoint = _aware_datetime(feature_row["checkpoint_time"])
        if previous_checkpoint is not None and checkpoint <= previous_checkpoint:
            raise ValueError("feature checkpoints are not strictly chronological")
        previous_checkpoint = checkpoint
        if checkpoint.minute % 5 != 0:
            stats.counts["not_five_minute_checkpoint"] += 1
            continue
        if feature_row.get("base_quality_state") != "OK":
            stats.counts["base_quality_not_ok"] += 1
            continue
        control = feature_row.get("control_features")
        if not isinstance(control, Mapping):
            raise ValueError("paired feature row is missing control_features")

        stats.counts["selected_checkpoints"] += 1
        stats.trading_dates.add(checkpoint.date().isoformat())
        month = checkpoint.strftime("%Y-%m")
        session = _session(control)
        stats.selected_months[month] += 1
        stats.selected_sessions[session] += 1
        path = cursor.window(checkpoint, horizons[-1])
        indexed = {row.start_time: row for row in path}
        row_horizons: dict[str, Any] = {}
        for horizon in horizons:
            outcome, reason = _build_horizon_target(
                checkpoint=checkpoint,
                horizon=horizon,
                indexed=indexed,
                control=control,
                folds=folds,
                tick_size=tick_size,
                point=point,
                slippage=slippage,
            )
            key = str(horizon)
            if outcome is None:
                reason = reason or "UNKNOWN_CENSOR_REASON"
                stats.horizon_status[f"{key}:CENSORED:{reason}"] += 1
                row_horizons[key] = {
                    "quality_state": "CENSORED",
                    "censor_reason": reason,
                    "fold_roles": _fold_roles(checkpoint, horizon, folds),
                }
            else:
                stats.horizon_status[f"{key}:OK"] += 1
                stats.complete_months[f"{key}:{month}"] += 1
                stats.complete_sessions[f"{key}:{session}"] += 1
                _record_support(stats, outcome, horizon)
                row_horizons[key] = outcome
        yield {
            "schema_version": 1,
            "source": "xauusd_paired_m1_path_screening_targets",
            "checkpoint_time": checkpoint.isoformat(),
            "session": session,
            "shared_by_control_and_treatment": True,
            "horizons": row_horizons,
        }
        stats.counts["target_rows_written"] += 1


def _build_horizon_target(
    *,
    checkpoint: datetime,
    horizon: int,
    indexed: Mapping[datetime, MarketBar],
    control: Mapping[str, Any],
    folds: Sequence[Mapping[str, Any]],
    tick_size: float,
    point: float,
    slippage: float,
) -> tuple[dict[str, Any] | None, str | None]:
    end = checkpoint + timedelta(minutes=horizon)
    if _broker_local_date(checkpoint) != _broker_local_date(end):
        return None, "SCHEDULED_BROKER_DAY_CROSSING"
    path: list[MarketBar] = []
    for offset in range(horizon):
        minute = checkpoint + timedelta(minutes=offset)
        value = indexed.get(minute)
        if value is None:
            return None, "M1_PATH_MINUTE_MISSING"
        path.append(value)

    scale_name = f"avg_range_{horizon}m"
    try:
        close_price = float(control["close_price"])
        past_scale = float(control[scale_name]) * close_price / tick_size
    except (KeyError, TypeError, ValueError):
        return None, "PAST_SCALE_FEATURE_MISSING"
    if not math.isfinite(past_scale) or past_scale <= 0:
        return None, "PAST_SCALE_INVALID"

    entry = path[0]
    endpoint = path[-1]
    entry_spread = entry.spread_points * point / tick_size
    endpoint_spread = endpoint.spread_points * point / tick_size
    sides = {
        "LONG": _side_target(
            "LONG", path, tick_size=tick_size, point=point, slippage=slippage,
            past_scale=past_scale, estimated_cost=entry_spread + 2 * slippage,
        ),
        "SHORT": _side_target(
            "SHORT", path, tick_size=tick_size, point=point, slippage=slippage,
            past_scale=past_scale, estimated_cost=endpoint_spread + 2 * slippage,
        ),
    }
    return {
        "quality_state": "OK",
        "censor_reason": None,
        "entry_spread_ticks": _rounded(entry_spread),
        "endpoint_spread_ticks": _rounded(endpoint_spread),
        "past_scale_ticks_raw": _rounded(past_scale),
        "fold_roles": _fold_roles(checkpoint, horizon, folds),
        "long": sides["LONG"],
        "short": sides["SHORT"],
    }, None


def _side_target(
    side: str,
    path: Sequence[MarketBar],
    *,
    tick_size: float,
    point: float,
    slippage: float,
    past_scale: float,
    estimated_cost: float,
) -> dict[str, Any]:
    first = path[0]
    if side == "LONG":
        entry_fill = float(first.open) / tick_size + first.spread_points * point / tick_size + slippage
    else:
        entry_fill = float(first.open) / tick_size - slippage
    best = -math.inf
    worst = math.inf
    endpoint_net = 0.0
    for bar in path:
        spread = bar.spread_points * point / tick_size
        if side == "LONG":
            favourable = float(bar.high) / tick_size - slippage - entry_fill
            adverse = float(bar.low) / tick_size - slippage - entry_fill
            endpoint_net = float(bar.close) / tick_size - slippage - entry_fill
        else:
            favourable = entry_fill - (float(bar.low) / tick_size + spread + slippage)
            adverse = entry_fill - (float(bar.high) / tick_size + spread + slippage)
            endpoint_net = entry_fill - (float(bar.close) / tick_size + spread + slippage)
        best = max(best, favourable)
        worst = min(worst, adverse)
    mfe = max(0.0, best)
    mae = max(0.0, -worst)
    scale = max(past_scale, estimated_cost, 1.0)
    return {
        "estimated_round_trip_cost_ticks": _rounded(estimated_cost),
        "positive_endpoint": endpoint_net > 0,
        "meaningful_favorable_path": mfe >= 2 * estimated_cost and mfe > mae,
        "endpoint_net_ticks": _rounded(endpoint_net),
        "mfe_ticks": _rounded(mfe),
        "mae_ticks": _rounded(mae),
        "scale_floor_ticks": _rounded(scale),
        "endpoint_net_normalized": _rounded(endpoint_net / scale),
        "mfe_normalized": _rounded(mfe / scale),
        "mae_normalized": _rounded(mae / scale),
    }


def _fold_roles(
    checkpoint: datetime,
    horizon: int,
    folds: Sequence[Mapping[str, Any]],
) -> dict[str, str]:
    """Purge any label whose future path crosses a fold boundary."""

    label_end = checkpoint + timedelta(minutes=horizon)
    roles: dict[str, str] = {}
    for fold in folds:
        train_start = _aware_datetime(fold["train_start"])
        train_end = _aware_datetime(fold["train_end_exclusive"])
        validation_start = _aware_datetime(fold["validation_start"])
        validation_end = _aware_datetime(fold["validation_end_exclusive"])
        if checkpoint >= train_start and label_end <= train_end:
            role = "TRAIN"
        elif checkpoint >= validation_start and label_end <= validation_end:
            role = "VALIDATION"
        else:
            role = "EXCLUDED"
        roles[str(fold["fold_id"])] = role
    return roles


def _record_support(stats: HybridTargetStats, outcome: Mapping[str, Any], horizon: int) -> None:
    for side_key, side_name in (("long", "LONG"), ("short", "SHORT")):
        side = outcome[side_key]
        for target, field in (
            ("POSITIVE_ENDPOINT", "positive_endpoint"),
            ("MEANINGFUL_FAVORABLE_PATH", "meaningful_favorable_path"),
        ):
            value = "POSITIVE" if side[field] else "NEGATIVE"
            stats.class_counts[f"{side_name}:{horizon}:{target}:{value}"] += 1
            for fold_id, role in outcome["fold_roles"].items():
                stats.fold_counts[
                    f"{fold_id}:{side_name}:{horizon}:{target}:{role}:{value}"
                ] += 1


def _session(features: Mapping[str, Any]) -> str:
    london = int(features.get("session_london") or 0) == 1
    new_york = int(features.get("session_new_york") or 0) == 1
    if london and new_york:
        return "LONDON_NEW_YORK_OVERLAP"
    if london:
        return "LONDON"
    if new_york:
        return "NEW_YORK"
    if int(features.get("session_asia") or 0) == 1:
        return "ASIA"
    return "OTHER"


def _broker_local_date(value: datetime):
    utc = value.astimezone(UTC)
    return (utc + icmarkets_us_dst_history_offset(utc)).date()


def _aware_datetime(value: object) -> datetime:
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("target time must be timezone-aware")
    return parsed.astimezone(UTC)


def _rounded(value: float) -> float:
    return round(float(value), 8)
