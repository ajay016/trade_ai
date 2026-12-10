"""Real, development-only entry and continuation targets for XAUUSD."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Mapping, Protocol, Sequence

from trading_app.research.two_sided_dynamic_targets import Side
from trading_app.research.two_sided_forecast_labels import WalkForwardFold
from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset


class ExecutableMinute(Protocol):
    """Tick-derived bid/ask OHLC fields required by the label builder."""

    bid_open: float
    bid_high: float
    bid_low: float
    bid_close: float
    ask_open: float
    ask_high: float
    ask_low: float
    ask_close: float


@dataclass(frozen=True, slots=True)
class RiskBoundaryProbe:
    probe_id: str
    volatility_multiple: float
    risk_scale_field: str = "h1_avg_m1_range_ticks"
    maximum_horizon_minutes: int | None = None

    def __post_init__(self) -> None:
        if (
            not self.probe_id
            or self.volatility_multiple <= 0
            or not self.risk_scale_field
            or (
                self.maximum_horizon_minutes is not None
                and self.maximum_horizon_minutes <= 0
            )
        ):
            raise ValueError("risk-boundary probe is invalid")


@dataclass(frozen=True, slots=True)
class DevelopmentTargetConfig:
    tick_size: float
    slippage_ticks_per_side: float
    commission_ticks_per_side: float
    maximum_horizon_minutes: int = 240
    continuation_interval_minutes: int = 5
    favorable_probe_volatility_multiple: float = 1.0
    adverse_probe_volatility_multiple: float = 1.0
    favorable_probe_cost_multiple: float = 2.0
    minimum_hard_stop_ticks: float = 1.0
    risk_boundary_probes: tuple[RiskBoundaryProbe, ...] = (
        RiskBoundaryProbe("h1_avg_m1_range_x1.5", 1.5),
        RiskBoundaryProbe("h1_avg_m1_range_x2", 2.0),
    )

    def __post_init__(self) -> None:
        positive = (
            self.tick_size,
            self.maximum_horizon_minutes,
            self.continuation_interval_minutes,
            self.favorable_probe_volatility_multiple,
            self.adverse_probe_volatility_multiple,
            self.favorable_probe_cost_multiple,
            self.minimum_hard_stop_ticks,
        )
        if any(value <= 0 for value in positive):
            raise ValueError("dynamic development target settings must be positive")
        if self.slippage_ticks_per_side < 0 or self.commission_ticks_per_side < 0:
            raise ValueError("dynamic development target costs cannot be negative")
        if self.maximum_horizon_minutes % self.continuation_interval_minutes:
            raise ValueError("continuation interval must divide the maximum horizon")
        ids = tuple(probe.probe_id for probe in self.risk_boundary_probes)
        if not ids or len(ids) != len(set(ids)):
            raise ValueError("risk-boundary probe IDs must be nonempty and unique")


@dataclass(frozen=True, slots=True)
class DynamicTargetBundle:
    entry_rows: tuple[dict[str, Any], ...]
    continuation_rows: tuple[dict[str, Any], ...]
    skipped_continuation_features: int


def build_dynamic_target_records(
    feature_row: Mapping[str, Any],
    *,
    features_by_checkpoint: Mapping[str, Mapping[str, Any]],
    quotes: Mapping[str, ExecutableMinute],
    config: DevelopmentTargetConfig,
    folds: Sequence[WalkForwardFold],
) -> tuple[DynamicTargetBundle | None, str | None]:
    """Build independent LONG/SHORT targets without choosing a direction.

    Future quotes are used only as offline labels. Every feature reference is
    point-in-time at the entry or continuation checkpoint. Fold roles use the
    full declared horizon, even when a probe stops early, which conservatively
    purges all rows that could cross a chronology boundary.
    """

    if feature_row.get("quality_state") != "OK":
        return None, "ENTRY_FEATURE_QUALITY_NOT_OK"
    checkpoint = datetime.fromisoformat(str(feature_row["checkpoint_time"]))
    values = feature_row.get("features")
    if not isinstance(values, Mapping):
        return None, "ENTRY_FEATURE_MAPPING_MISSING"
    entry_quote = quotes.get(checkpoint.isoformat())
    if entry_quote is None:
        return None, "ENTRY_EXECUTABLE_MINUTE_MISSING"
    if not _valid_quote(entry_quote):
        return None, "ENTRY_EXECUTABLE_MINUTE_INVALID"

    path: list[ExecutableMinute] = []
    for offset in range(1, config.maximum_horizon_minutes + 1):
        quote = quotes.get((checkpoint + timedelta(minutes=offset)).isoformat())
        if quote is None:
            return None, "EXECUTABLE_PATH_MINUTE_MISSING"
        if not _valid_quote(quote):
            return None, "EXECUTABLE_PATH_MINUTE_INVALID"
        path.append(quote)

    entries: list[dict[str, Any]] = []
    continuations: list[dict[str, Any]] = []
    skipped_features = 0
    for probe in config.risk_boundary_probes:
        risk_scale = _finite_positive(values.get(probe.risk_scale_field))
        if risk_scale is None:
            return None, f"RISK_SCALE_MISSING:{probe.risk_scale_field}"
        horizon = probe.maximum_horizon_minutes or config.maximum_horizon_minutes
        if horizon > config.maximum_horizon_minutes:
            raise ValueError("probe horizon exceeds the loaded maximum horizon")
        roles = _fold_roles(
            checkpoint, checkpoint + timedelta(minutes=horizon), folds
        )
        for side in (Side.LONG, Side.SHORT):
            entry_target, continuation_targets = _side_targets(
                side,
                entry_quote=entry_quote,
                path=path[:horizon],
                volatility=risk_scale,
                probe=probe,
                config=config,
            )
            entry_id = f"{checkpoint.isoformat()}|{side.value}|{probe.probe_id}"
            entries.append(
                {
                    "schema_version": 2,
                    "source": "xauusd_dynamic_entry_target_v2",
                    "record_type": "ENTRY_TARGET",
                    "entry_id": entry_id,
                    "entry_time": checkpoint.isoformat(),
                    "feature_checkpoint_time": checkpoint.isoformat(),
                    "side": side.value,
                    "risk_boundary_probe_id": probe.probe_id,
                    "risk_scale_field": probe.risk_scale_field,
                    "maximum_horizon_minutes": horizon,
                    "fold_roles": roles,
                    "target": entry_target,
                }
            )
            for target in continuation_targets:
                current = checkpoint + timedelta(
                    minutes=int(target["checkpoint_minutes"])
                )
                current_feature = features_by_checkpoint.get(current.isoformat())
                if current_feature is None or current_feature.get("quality_state") != "OK":
                    skipped_features += 1
                    continue
                continuations.append(
                    {
                        "schema_version": 2,
                        "source": "xauusd_dynamic_continuation_target_v2",
                        "record_type": "CONTINUATION_TARGET",
                        "entry_id": entry_id,
                        "entry_time": checkpoint.isoformat(),
                        "checkpoint_time": current.isoformat(),
                        "feature_checkpoint_time": current.isoformat(),
                        "side": side.value,
                        "risk_boundary_probe_id": probe.probe_id,
                        "risk_scale_field": probe.risk_scale_field,
                        "maximum_horizon_minutes": horizon,
                        "fold_roles": roles,
                        "target": target,
                    }
                )
    continuations.sort(
        key=lambda row: (
            str(row["checkpoint_time"]),
            str(row["risk_boundary_probe_id"]),
            str(row["side"]),
        )
    )
    return DynamicTargetBundle(tuple(entries), tuple(continuations), skipped_features), None


def icmarkets_same_trading_date_eligible(
    checkpoint: datetime, maximum_horizon_minutes: int
) -> bool:
    """Reject an entry if its declared window reaches broker-local midnight.

    ICMarkets XAUUSD has a daily rollover closure around broker midnight.  This
    check uses only the checkpoint, the predeclared horizon, and the known
    broker clock; it never looks at future quote availability or price outcomes.
    Weekend crossings are rejected by the same local-date invariant.
    """

    if checkpoint.tzinfo is None or checkpoint.utcoffset() is None:
        raise ValueError("entry eligibility requires a timezone-aware checkpoint")
    if maximum_horizon_minutes <= 0:
        raise ValueError("entry eligibility horizon must be positive")
    end = checkpoint + timedelta(minutes=maximum_horizon_minutes)
    checkpoint_local = checkpoint + icmarkets_us_dst_history_offset(checkpoint)
    end_local = end + icmarkets_us_dst_history_offset(end)
    return checkpoint_local.date() == end_local.date()


def _side_targets(
    side: Side,
    *,
    entry_quote: ExecutableMinute,
    path: Sequence[ExecutableMinute],
    volatility: float,
    probe: RiskBoundaryProbe,
    config: DevelopmentTargetConfig,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    entry_fill = _entry_fill(side, entry_quote, config)
    cost = _round_trip_cost(entry_quote, config)
    hard_stop = max(
        volatility * probe.volatility_multiple, config.minimum_hard_stop_ticks
    )
    favorable_probe = max(
        volatility * config.favorable_probe_volatility_multiple,
        cost * config.favorable_probe_cost_multiple,
    )
    adverse_probe = volatility * config.adverse_probe_volatility_multiple
    best, worst, close = _path_values(side, entry_fill, path, config)
    stop_index = next((index for index, value in enumerate(worst) if value <= -hard_stop), None)
    if stop_index is None:
        end_index = len(path) - 1
        end_reason = "MAXIMUM_HORIZON"
        usable_best = best
        usable_worst = worst
    else:
        end_index = stop_index
        end_reason = "HARD_STOP"
        # Minute OHLC does not reveal whether its high occurred before or after
        # the stop. Excluding the stop-minute favorable extreme prevents a
        # recovery after the stop from improving the offline label.
        usable_best = best[:stop_index]
        usable_worst = [*worst[:stop_index], -hard_stop]

    mfe, time_to_mfe = _maximum_excursion(usable_best, favorable=True)
    mae, time_to_mae = _maximum_excursion(usable_worst, favorable=False)
    favorable_time = _first_crossing(usable_best, favorable_probe, greater=True)
    adverse_time = _first_crossing(usable_worst, -adverse_probe, greater=False)
    entry_target = {
        "entry_fill_ticks": _round(entry_fill),
        "estimated_round_trip_cost_ticks": _round(cost),
        "pre_entry_volatility_ticks": _round(volatility),
        "hard_stop_distance_ticks": _round(hard_stop),
        "favorable_probe_distance_ticks": _round(favorable_probe),
        "adverse_probe_distance_ticks": _round(adverse_probe),
        "mfe_ticks": _round(mfe),
        "mae_ticks": _round(mae),
        "normalized_mfe": _round(mfe / volatility),
        "normalized_mae": _round(mae / volatility),
        "time_to_mfe_minutes": time_to_mfe,
        "time_to_mae_minutes": time_to_mae,
        "first_favorable_probe_minutes": favorable_time,
        "first_adverse_probe_minutes": adverse_time,
        "probe_order": _probe_order(favorable_time, adverse_time),
        "path_end_minutes": end_index + 1,
        "path_end_reason": end_reason,
        "hard_stop_touched": stop_index is not None,
        "stop_minute_favorable_extreme_excluded": stop_index is not None,
        "fixed_horizon_close_net_ticks": (
            _round(close[-1]) if stop_index is None else None
        ),
        "fixed_horizon_forces_exit": False,
    }
    continuation = _continuation_targets(
        current_close=close,
        best=best,
        worst=worst,
        volatility=volatility,
        favorable_probe=favorable_probe,
        adverse_probe=adverse_probe,
        hard_stop=hard_stop,
        end_index=end_index,
        stopped=stop_index is not None,
        config=config,
    )
    return entry_target, continuation


def _continuation_targets(
    *,
    current_close: Sequence[float],
    best: Sequence[float],
    worst: Sequence[float],
    volatility: float,
    favorable_probe: float,
    adverse_probe: float,
    hard_stop: float,
    end_index: int,
    stopped: bool,
    config: DevelopmentTargetConfig,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    end_minutes = end_index + 1
    for minute in range(
        config.continuation_interval_minutes,
        end_minutes,
        config.continuation_interval_minutes,
    ):
        current = current_close[minute - 1]
        future_start = minute
        future_best = list(best[future_start : end_index + 1])
        future_worst = list(worst[future_start : end_index + 1])
        if stopped:
            # The final minute contains the stop, so its favorable extreme is
            # unsafe but the deterministic stop loss remains observable.
            if end_index >= future_start:
                future_best = list(best[future_start:end_index])
                future_worst = [*worst[future_start:end_index], -hard_stop]
        max_value, max_delay = _relative_extreme(current, future_best, maximum=True)
        min_value, min_delay = _relative_extreme(current, future_worst, maximum=False)
        favorable_values = [value - current for value in future_best]
        adverse_values = [value - current for value in future_worst]
        favorable_time = _first_crossing(
            favorable_values, favorable_probe, greater=True
        )
        adverse_time = _first_crossing(
            adverse_values, -adverse_probe, greater=False
        )
        rows.append(
            {
                "checkpoint_minutes": minute,
                "immediate_executable_close_net_ticks": _round(current),
                "remaining_max_net_ticks": _round(max_value),
                "remaining_min_net_ticks": _round(min_value),
                "remaining_favorable_from_now_ticks": _round(max(0.0, max_value - current)),
                "remaining_adverse_from_now_ticks": _round(max(0.0, current - min_value)),
                "normalized_remaining_favorable": _round(
                    max(0.0, max_value - current) / volatility
                ),
                "normalized_remaining_adverse": _round(
                    max(0.0, current - min_value) / volatility
                ),
                "time_to_remaining_max_minutes": max_delay,
                "time_to_remaining_min_minutes": min_delay,
                "first_remaining_favorable_probe_minutes": favorable_time,
                "first_remaining_adverse_probe_minutes": adverse_time,
                "remaining_probe_order": _probe_order(favorable_time, adverse_time),
                "hard_stop_headroom_ticks": _round(max(0.0, current + hard_stop)),
                "path_censor_reason": "HARD_STOP" if stopped else "MAXIMUM_HORIZON",
                "recommended_action": None,
                "best_exit_minute_label": None,
            }
        )
    return rows


def _path_values(
    side: Side,
    entry_fill: float,
    path: Sequence[ExecutableMinute],
    config: DevelopmentTargetConfig,
) -> tuple[list[float], list[float], list[float]]:
    commission = 2 * config.commission_ticks_per_side
    best: list[float] = []
    worst: list[float] = []
    close: list[float] = []
    for quote in path:
        if side is Side.LONG:
            best.append(
                quote.bid_high / config.tick_size
                - config.slippage_ticks_per_side
                - entry_fill
                - commission
            )
            worst.append(
                quote.bid_low / config.tick_size
                - config.slippage_ticks_per_side
                - entry_fill
                - commission
            )
            close.append(
                quote.bid_close / config.tick_size
                - config.slippage_ticks_per_side
                - entry_fill
                - commission
            )
        else:
            best.append(
                entry_fill
                - quote.ask_low / config.tick_size
                - config.slippage_ticks_per_side
                - commission
            )
            worst.append(
                entry_fill
                - quote.ask_high / config.tick_size
                - config.slippage_ticks_per_side
                - commission
            )
            close.append(
                entry_fill
                - quote.ask_close / config.tick_size
                - config.slippage_ticks_per_side
                - commission
            )
    return best, worst, close


def _fold_roles(
    entry: datetime, label_end: datetime, folds: Sequence[WalkForwardFold]
) -> dict[str, str]:
    roles: dict[str, str] = {}
    for fold in folds:
        if label_end <= fold.train_end_exclusive:
            role = "TRAIN"
        elif entry >= fold.validation_start and label_end <= fold.validation_end_exclusive:
            role = "VALIDATION"
        else:
            role = "EXCLUDED"
        roles[fold.fold_id] = role
    return roles


def _entry_fill(
    side: Side, quote: ExecutableMinute, config: DevelopmentTargetConfig
) -> float:
    if side is Side.LONG:
        return quote.ask_open / config.tick_size + config.slippage_ticks_per_side
    return quote.bid_open / config.tick_size - config.slippage_ticks_per_side


def _round_trip_cost(
    quote: ExecutableMinute, config: DevelopmentTargetConfig
) -> float:
    return (
        (quote.ask_open - quote.bid_open) / config.tick_size
        + 2 * config.slippage_ticks_per_side
        + 2 * config.commission_ticks_per_side
    )


def _maximum_excursion(
    values: Sequence[float], *, favorable: bool
) -> tuple[float, int | None]:
    if not values:
        return 0.0, None
    index = max(range(len(values)), key=values.__getitem__) if favorable else min(
        range(len(values)), key=values.__getitem__
    )
    excursion = max(0.0, values[index]) if favorable else max(0.0, -values[index])
    return excursion, index + 1 if excursion > 0 else None


def _relative_extreme(
    current: float, future: Sequence[float], *, maximum: bool
) -> tuple[float, int]:
    values = [current, *future]
    index = max(range(len(values)), key=values.__getitem__) if maximum else min(
        range(len(values)), key=values.__getitem__
    )
    return values[index], index


def _first_crossing(
    values: Sequence[float], threshold: float, *, greater: bool
) -> int | None:
    for index, value in enumerate(values, start=1):
        if value >= threshold if greater else value <= threshold:
            return index
    return None


def _probe_order(favorable: int | None, adverse: int | None) -> str:
    if favorable is not None and adverse is not None:
        if favorable == adverse:
            return "SAME_MINUTE_AMBIGUOUS"
        return "FAVORABLE_FIRST" if favorable < adverse else "ADVERSE_FIRST"
    if favorable is not None:
        return "FAVORABLE_ONLY"
    if adverse is not None:
        return "ADVERSE_ONLY"
    return "NEITHER"


def _valid_quote(quote: ExecutableMinute) -> bool:
    values = (
        quote.bid_open,
        quote.bid_high,
        quote.bid_low,
        quote.bid_close,
        quote.ask_open,
        quote.ask_high,
        quote.ask_low,
        quote.ask_close,
    )
    if any(not math.isfinite(value) or value <= 0 for value in values):
        return False
    if not (
        quote.bid_low <= min(quote.bid_open, quote.bid_close)
        and max(quote.bid_open, quote.bid_close) <= quote.bid_high
    ):
        return False
    if not (
        quote.ask_low <= min(quote.ask_open, quote.ask_close)
        and max(quote.ask_open, quote.ask_close) <= quote.ask_high
    ):
        return False
    return all(
        bid <= ask
        for bid, ask in (
            (quote.bid_open, quote.ask_open),
            (quote.bid_high, quote.ask_high),
            (quote.bid_low, quote.ask_low),
            (quote.bid_close, quote.ask_close),
        )
    )


def _finite_positive(value: object) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) and parsed > 0 else None


def _round(value: float) -> float:
    return round(float(value), 6)
