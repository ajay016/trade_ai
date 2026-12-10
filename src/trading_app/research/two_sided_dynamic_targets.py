"""Version-two synthetic contract for entry opportunity and continuation labels."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Sequence

import numpy as np


class Side(StrEnum):
    LONG = "LONG"
    SHORT = "SHORT"


class PathEndReason(StrEnum):
    MAXIMUM_HORIZON = "MAXIMUM_HORIZON"
    HARD_STOP = "HARD_STOP"


class ProbeOrder(StrEnum):
    FAVORABLE_FIRST = "FAVORABLE_FIRST"
    ADVERSE_FIRST = "ADVERSE_FIRST"
    FAVORABLE_ONLY = "FAVORABLE_ONLY"
    ADVERSE_ONLY = "ADVERSE_ONLY"
    NEITHER = "NEITHER"


@dataclass(frozen=True, slots=True)
class ExecutableQuote:
    minute: int
    bid: float
    ask: float

    def __post_init__(self) -> None:
        if self.minute < 0 or not np.isfinite(self.bid) or not np.isfinite(self.ask):
            raise ValueError("synthetic executable quote is invalid")
        if self.bid <= 0 or self.ask <= 0 or self.bid > self.ask:
            raise ValueError("synthetic executable quote is crossed or nonpositive")


@dataclass(frozen=True, slots=True)
class DynamicTargetConfig:
    """Diagnostic probe settings, explicitly not approved trading thresholds."""

    tick_size: float = 0.01
    slippage_ticks_per_side: float = 1.0
    commission_ticks_per_side: float = 0.0
    maximum_horizon_minutes: int = 240
    continuation_interval_minutes: int = 5
    favorable_probe_volatility_multiple: float = 1.0
    adverse_probe_volatility_multiple: float = 1.0
    hard_stop_volatility_multiple: float = 2.0
    minimum_hard_stop_ticks: float = 1.0
    favorable_probe_cost_multiple: float = 2.0

    def __post_init__(self) -> None:
        positive = (
            self.tick_size,
            self.maximum_horizon_minutes,
            self.continuation_interval_minutes,
            self.favorable_probe_volatility_multiple,
            self.adverse_probe_volatility_multiple,
            self.hard_stop_volatility_multiple,
            self.minimum_hard_stop_ticks,
            self.favorable_probe_cost_multiple,
        )
        if any(value <= 0 for value in positive):
            raise ValueError("dynamic target probe settings must be positive")
        if self.slippage_ticks_per_side < 0 or self.commission_ticks_per_side < 0:
            raise ValueError("dynamic target costs cannot be negative")
        if self.maximum_horizon_minutes % self.continuation_interval_minutes:
            raise ValueError("continuation interval must divide the maximum horizon")


def build_dynamic_target_contract(
    side: Side,
    quotes: Sequence[ExecutableQuote],
    *,
    pre_entry_volatility_ticks: float,
    config: DynamicTargetConfig,
) -> dict[str, Any]:
    """Build continuous entry and continuation labels from one synthetic path.

    Future quotes are allowed because these are offline labels. A later model
    must only receive features available at each checkpoint. The label builder
    censors the path at the deterministic hard stop and never uses recovery
    after that safety event.
    """

    _validate_path(quotes, pre_entry_volatility_ticks, config)
    entry = quotes[0]
    entry_fill = _entry_fill_ticks(side, entry, config)
    cost_ticks = _round_trip_cost_ticks(entry, config)
    hard_stop_distance = max(
        pre_entry_volatility_ticks * config.hard_stop_volatility_multiple,
        config.minimum_hard_stop_ticks,
    )
    favorable_probe = max(
        pre_entry_volatility_ticks * config.favorable_probe_volatility_multiple,
        cost_ticks * config.favorable_probe_cost_multiple,
    )
    adverse_probe = (
        pre_entry_volatility_ticks * config.adverse_probe_volatility_multiple
    )
    full_net = np.asarray(
        [_exit_net_ticks(side, entry_fill, quote, config) for quote in quotes[1:]],
        dtype=np.float64,
    )
    hard_stop_indexes = np.flatnonzero(full_net <= -hard_stop_distance)
    if len(hard_stop_indexes):
        effective_count = int(hard_stop_indexes[0]) + 1
        end_reason = PathEndReason.HARD_STOP
    else:
        effective_count = len(full_net)
        end_reason = PathEndReason.MAXIMUM_HORIZON
    net = full_net[:effective_count]
    effective_quotes = quotes[1 : effective_count + 1]
    favorable_time = _first_crossing(net, favorable_probe, greater=True)
    adverse_time = _first_crossing(net, -adverse_probe, greater=False)
    mfe_index = int(np.argmax(net))
    mae_index = int(np.argmin(net))
    fixed_horizon_net = float(full_net[-1]) if end_reason is PathEndReason.MAXIMUM_HORIZON else None
    entry_target = {
        "side": side.value,
        "entry_fill_ticks": _round(entry_fill),
        "estimated_round_trip_cost_ticks": _round(cost_ticks),
        "pre_entry_volatility_ticks": _round(pre_entry_volatility_ticks),
        "hard_stop_distance_ticks": _round(hard_stop_distance),
        "favorable_probe_distance_ticks": _round(favorable_probe),
        "adverse_probe_distance_ticks": _round(adverse_probe),
        "mfe_ticks": _round(max(0.0, net[mfe_index])),
        "mae_ticks": _round(max(0.0, -net[mae_index])),
        "normalized_mfe": _round(max(0.0, net[mfe_index]) / pre_entry_volatility_ticks),
        "normalized_mae": _round(max(0.0, -net[mae_index]) / pre_entry_volatility_ticks),
        "time_to_mfe_minutes": effective_quotes[mfe_index].minute,
        "time_to_mae_minutes": effective_quotes[mae_index].minute,
        "first_favorable_probe_minutes": favorable_time,
        "first_adverse_probe_minutes": adverse_time,
        "probe_order": _probe_order(favorable_time, adverse_time).value,
        "path_end_minutes": effective_quotes[-1].minute,
        "path_end_reason": end_reason.value,
        "hard_stop_touched": end_reason is PathEndReason.HARD_STOP,
        # A fixed-horizon close remains a diagnostic only. Hard-stop paths are
        # censored and may not inspect a later recovery to populate this field.
        "fixed_horizon_close_net_ticks": (
            _round(fixed_horizon_net) if fixed_horizon_net is not None else None
        ),
        "fixed_horizon_forces_exit": False,
    }
    continuation = _continuation_targets(
        side,
        entry_fill=entry_fill,
        quotes=effective_quotes,
        net=net,
        favorable_probe=favorable_probe,
        adverse_probe=adverse_probe,
        hard_stop_distance=hard_stop_distance,
        end_reason=end_reason,
        config=config,
    )
    return {
        "schema_version": 2,
        "source": "xauusd_two_sided_dynamic_target_contract",
        "entry_opportunity": entry_target,
        "continuation_checkpoints": continuation,
        "contract_guards": {
            "entry_and_continuation_are_separate": True,
            "long_and_short_are_independent": True,
            "fixed_horizon_forces_exit": False,
            "best_exit_action_label_present": False,
            "hard_stop_censors_later_path": True,
            "model_action_label_present": False,
            "orders_enabled": False,
        },
    }


def _continuation_targets(
    side: Side,
    *,
    entry_fill: float,
    quotes: Sequence[ExecutableQuote],
    net: np.ndarray,
    favorable_probe: float,
    adverse_probe: float,
    hard_stop_distance: float,
    end_reason: PathEndReason,
    config: DynamicTargetConfig,
) -> list[dict[str, Any]]:
    checkpoints: list[dict[str, Any]] = []
    for index, (quote, current_net) in enumerate(zip(quotes, net)):
        if quote.minute % config.continuation_interval_minutes:
            continue
        remaining = net[index:]
        best_index = int(np.argmax(remaining))
        worst_index = int(np.argmin(remaining))
        favorable_time = _first_crossing(
            remaining - current_net, favorable_probe, greater=True
        )
        adverse_time = _first_crossing(
            remaining - current_net, -adverse_probe, greater=False
        )
        checkpoints.append(
            {
                "checkpoint_minutes": quote.minute,
                "side": side.value,
                "immediate_executable_close_net_ticks": _round(current_net),
                "remaining_max_net_ticks": _round(remaining[best_index]),
                "remaining_min_net_ticks": _round(remaining[worst_index]),
                "remaining_favorable_from_now_ticks": _round(
                    max(0.0, remaining[best_index] - current_net)
                ),
                "remaining_adverse_from_now_ticks": _round(
                    max(0.0, current_net - remaining[worst_index])
                ),
                "time_to_remaining_max_minutes": (
                    quotes[index + best_index].minute - quote.minute
                ),
                "time_to_remaining_min_minutes": (
                    quotes[index + worst_index].minute - quote.minute
                ),
                "first_remaining_favorable_probe_minutes": favorable_time,
                "first_remaining_adverse_probe_minutes": adverse_time,
                "remaining_probe_order": _probe_order(
                    favorable_time, adverse_time
                ).value,
                "hard_stop_headroom_ticks": _round(
                    max(0.0, current_net + hard_stop_distance)
                ),
                "path_censor_reason": end_reason.value,
                # These are continuous/time-to-event labels. A future policy,
                # not this label builder, decides HOLD, REDUCE, or EXIT.
                "recommended_action": None,
                "best_exit_minute_label": None,
                "entry_fill_ticks_for_audit": _round(entry_fill),
            }
        )
    return checkpoints


def _validate_path(
    quotes: Sequence[ExecutableQuote],
    volatility: float,
    config: DynamicTargetConfig,
) -> None:
    if not np.isfinite(volatility) or volatility <= 0:
        raise ValueError("pre-entry volatility must be positive and finite")
    if len(quotes) != config.maximum_horizon_minutes + 1:
        raise ValueError("synthetic path must contain entry plus every horizon minute")
    expected = list(range(config.maximum_horizon_minutes + 1))
    if [quote.minute for quote in quotes] != expected:
        raise ValueError("synthetic path minutes must be complete and chronological")


def _entry_fill_ticks(
    side: Side, quote: ExecutableQuote, config: DynamicTargetConfig
) -> float:
    if side is Side.LONG:
        return quote.ask / config.tick_size + config.slippage_ticks_per_side
    return quote.bid / config.tick_size - config.slippage_ticks_per_side


def _exit_net_ticks(
    side: Side,
    entry_fill: float,
    quote: ExecutableQuote,
    config: DynamicTargetConfig,
) -> float:
    commission = 2 * config.commission_ticks_per_side
    if side is Side.LONG:
        exit_fill = quote.bid / config.tick_size - config.slippage_ticks_per_side
        return exit_fill - entry_fill - commission
    exit_fill = quote.ask / config.tick_size + config.slippage_ticks_per_side
    return entry_fill - exit_fill - commission


def _round_trip_cost_ticks(
    quote: ExecutableQuote, config: DynamicTargetConfig
) -> float:
    return (
        (quote.ask - quote.bid) / config.tick_size
        + 2 * config.slippage_ticks_per_side
        + 2 * config.commission_ticks_per_side
    )


def _first_crossing(
    values: np.ndarray, threshold: float, *, greater: bool
) -> int | None:
    indexes = np.flatnonzero(values >= threshold if greater else values <= threshold)
    return int(indexes[0]) + 1 if len(indexes) else None


def _probe_order(favorable: int | None, adverse: int | None) -> ProbeOrder:
    if favorable is not None and adverse is not None:
        return (
            ProbeOrder.FAVORABLE_FIRST
            if favorable <= adverse
            else ProbeOrder.ADVERSE_FIRST
        )
    if favorable is not None:
        return ProbeOrder.FAVORABLE_ONLY
    if adverse is not None:
        return ProbeOrder.ADVERSE_ONLY
    return ProbeOrder.NEITHER


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)
