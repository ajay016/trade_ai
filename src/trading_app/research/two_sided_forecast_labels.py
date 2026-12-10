"""Development-only LONG/SHORT path labels for independent opportunity models."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Mapping, Protocol, Sequence


class ExecutableMinute(Protocol):
    """The bid/ask minute fields required from verified tick aggregation."""

    bid_open: float
    bid_high: float
    bid_low: float
    bid_close: float
    ask_open: float
    ask_high: float
    ask_low: float
    ask_close: float


@dataclass(frozen=True, slots=True)
class WalkForwardFold:
    fold_id: str
    train_end_exclusive: datetime
    validation_start: datetime
    validation_end_exclusive: datetime


@dataclass(frozen=True, slots=True)
class ForecastLabelConfig:
    tick_size: float
    slippage_ticks_per_side: float
    commission_ticks_per_side: float
    horizons_minutes: tuple[int, ...] = (15, 60, 240)
    stop_range_multipliers: tuple[float, ...] = (1.5, 2.0)

    def __post_init__(self) -> None:
        if self.tick_size <= 0:
            raise ValueError("tick_size must be positive")
        if self.slippage_ticks_per_side < 0 or self.commission_ticks_per_side < 0:
            raise ValueError("cost assumptions cannot be negative")
        if not self.horizons_minutes or any(value <= 0 for value in self.horizons_minutes):
            raise ValueError("forecast horizons must be positive")
        if tuple(sorted(set(self.horizons_minutes))) != self.horizons_minutes:
            raise ValueError("forecast horizons must be unique and increasing")
        if not self.stop_range_multipliers or any(
            value <= 0 for value in self.stop_range_multipliers
        ):
            raise ValueError("stop multipliers must be positive")


def build_two_sided_forecast_row(
    feature_row: Mapping[str, Any],
    *,
    quotes: Mapping[str, ExecutableMinute],
    config: ForecastLabelConfig,
    folds: Sequence[WalkForwardFold],
) -> tuple[dict[str, Any] | None, str | None]:
    """Join one past-only feature checkpoint to future executable path labels.

    LONG and SHORT are measured independently. The function never chooses a
    direction; it creates the two supervised-learning targets that a later
    model and the deterministic arbiter will consume.
    """

    checkpoint = datetime.fromisoformat(str(feature_row["checkpoint_time"]))
    if feature_row.get("quality_state") != "OK":
        return None, "FEATURE_QUALITY_NOT_OK"
    entry_quote = quotes.get(checkpoint.isoformat())
    if entry_quote is None:
        return None, "ENTRY_TICK_MINUTE_MISSING"

    maximum_horizon = config.horizons_minutes[-1]
    path: list[ExecutableMinute] = []
    for offset in range(maximum_horizon):
        minute = checkpoint + timedelta(minutes=offset)
        quote = quotes.get(minute.isoformat())
        if quote is None:
            # A missing executable minute makes future utility unknowable. It
            # is censored instead of filled from candle prices or interpolation.
            return None, "EXECUTABLE_PATH_MINUTE_MISSING"
        path.append(quote)

    values = feature_row.get("features")
    if not isinstance(values, Mapping):
        return None, "FEATURE_MAPPING_MISSING"
    average_range = values.get("h1_avg_m1_range_ticks")
    if average_range is None or not math.isfinite(float(average_range)):
        return None, "H1_RANGE_FEATURE_MISSING"
    stop_distances = tuple(
        max(1, math.ceil(float(average_range) * multiplier))
        for multiplier in config.stop_range_multipliers
    )

    entry_spread_ticks = (
        entry_quote.ask_open - entry_quote.bid_open
    ) / config.tick_size
    round_trip_cost = (
        entry_spread_ticks
        + 2 * config.slippage_ticks_per_side
        + 2 * config.commission_ticks_per_side
    )
    long = _side_labels(
        "LONG", path=path, config=config, stop_distances=stop_distances
    )
    short = _side_labels(
        "SHORT", path=path, config=config, stop_distances=stop_distances
    )
    return {
        "schema_version": 1,
        "source": "xauusd_two_sided_tick_forecast_label",
        "checkpoint_time": checkpoint.isoformat(),
        "quality_state": "OK",
        "feature_source_checkpoint_time": checkpoint.isoformat(),
        "features": dict(values),
        "entry_spread_ticks": _round(entry_spread_ticks),
        "estimated_round_trip_cost_ticks": _round(round_trip_cost),
        "long": long,
        "short": short,
        "fold_roles": {
            str(horizon): _fold_roles(checkpoint, horizon, folds)
            for horizon in config.horizons_minutes
        },
    }, None


def _side_labels(
    side: str,
    *,
    path: Sequence[ExecutableMinute],
    config: ForecastLabelConfig,
    stop_distances: Sequence[int],
) -> dict[str, Any]:
    first = path[0]
    if side == "LONG":
        entry_reference = first.bid_open / config.tick_size
        entry_fill = first.ask_open / config.tick_size + config.slippage_ticks_per_side
    else:
        entry_reference = first.ask_open / config.tick_size
        entry_fill = first.bid_open / config.tick_size - config.slippage_ticks_per_side

    first_stop_touch: dict[int, int | None] = {distance: None for distance in stop_distances}
    best_net = -math.inf
    worst_net = math.inf
    horizons: dict[str, dict[str, Any]] = {}
    horizon_set = set(config.horizons_minutes)
    commission = 2 * config.commission_ticks_per_side
    for offset, quote in enumerate(path, start=1):
        if side == "LONG":
            best_exit = quote.bid_high / config.tick_size - config.slippage_ticks_per_side
            worst_exit = quote.bid_low / config.tick_size - config.slippage_ticks_per_side
            close_exit = quote.bid_close / config.tick_size - config.slippage_ticks_per_side
            best_current = best_exit - entry_fill - commission
            worst_current = worst_exit - entry_fill - commission
            close_net = close_exit - entry_fill - commission
            gross = quote.bid_close / config.tick_size - entry_reference
            for distance in stop_distances:
                if first_stop_touch[distance] is None and quote.bid_low / config.tick_size <= entry_fill - distance:
                    first_stop_touch[distance] = offset
        else:
            best_exit = quote.ask_low / config.tick_size + config.slippage_ticks_per_side
            worst_exit = quote.ask_high / config.tick_size + config.slippage_ticks_per_side
            close_exit = quote.ask_close / config.tick_size + config.slippage_ticks_per_side
            best_current = entry_fill - best_exit - commission
            worst_current = entry_fill - worst_exit - commission
            close_net = entry_fill - close_exit - commission
            gross = entry_reference - quote.ask_close / config.tick_size
            for distance in stop_distances:
                if first_stop_touch[distance] is None and quote.ask_high / config.tick_size >= entry_fill + distance:
                    first_stop_touch[distance] = offset
        best_net = max(best_net, best_current)
        worst_net = min(worst_net, worst_current)
        if offset in horizon_set:
            horizons[str(offset)] = {
                "gross_directional_move_ticks": _round(gross),
                "horizon_close_net_ticks": _round(close_net),
                "best_exit_net_ticks": _round(best_net),
                "worst_exit_net_ticks": _round(worst_net),
                "mfe_ticks": _round(max(0.0, best_net)),
                "mae_ticks": _round(max(0.0, -worst_net)),
                "positive_after_cost": close_net > 0,
                "protective_stop_paths": [
                    {
                        "distance_ticks": distance,
                        "touched": (
                            first_stop_touch[distance] is not None
                            and first_stop_touch[distance] <= offset
                        ),
                        # Do not expose a later touch inside a shorter-horizon
                        # target; that would leak future path information.
                        "first_touch_minutes": (
                            first_stop_touch[distance]
                            if first_stop_touch[distance] is not None
                            and first_stop_touch[distance] <= offset
                            else None
                        ),
                    }
                    for distance in stop_distances
                ],
            }
    return {
        "entry_fill_ticks": _round(entry_fill),
        "horizons": horizons,
    }


def _fold_roles(
    checkpoint: datetime,
    horizon_minutes: int,
    folds: Sequence[WalkForwardFold],
) -> dict[str, str]:
    """Exclude labels that cross a train/validation boundary (purge rule)."""

    label_end = checkpoint + timedelta(minutes=horizon_minutes)
    roles: dict[str, str] = {}
    for fold in folds:
        if label_end <= fold.train_end_exclusive:
            role = "TRAIN"
        elif checkpoint >= fold.validation_start and label_end <= fold.validation_end_exclusive:
            role = "VALIDATION"
        else:
            role = "EXCLUDED"
        roles[fold.fold_id] = role
    return roles


def _round(value: float) -> float:
    return round(float(value), 6)
