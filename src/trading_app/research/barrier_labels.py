"""Past-defined stop/target first-barrier labels for XAUUSD M1 bars."""

from __future__ import annotations

from array import array
from bisect import bisect_left
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, ROUND_CEILING
from enum import StrEnum
from typing import Iterable, Iterator

from trading_app.research.path_labels import LabelCostAssumptions, M1BarSeries


class BarrierCensorReason(StrEnum):
    COMPLETE = "COMPLETE"
    PAST_WINDOW_MISSING = "PAST_WINDOW_MISSING"
    ENTRY_MISSING = "ENTRY_MISSING"
    FUTURE_DATA_GAP = "FUTURE_DATA_GAP"
    MARKET_CLOSED = "MARKET_CLOSED"
    END_OF_DATA = "END_OF_DATA"


class BarrierOutcome(StrEnum):
    TARGET_FIRST = "TARGET_FIRST"
    STOP_FIRST = "STOP_FIRST"
    TIMEOUT = "TIMEOUT"
    AMBIGUOUS_SAME_BAR = "AMBIGUOUS_SAME_BAR"
    DATA_INVALID = "DATA_INVALID"


@dataclass(frozen=True, slots=True)
class BarrierCandidate:
    """One predeclared stop/target geometry built from past M1 range."""

    candidate_id: str
    lookback_minutes: int
    stop_range_multiplier: Decimal
    target_range_multiplier: Decimal
    max_horizon_minutes: int
    minimum_distance_ticks: int = 1

    def __post_init__(self) -> None:
        if not self.candidate_id.strip():
            raise ValueError("candidate_id must not be empty")
        if self.lookback_minutes <= 1:
            raise ValueError("lookback_minutes must be greater than one")
        if self.max_horizon_minutes <= 0:
            raise ValueError("max_horizon_minutes must be positive")
        if self.stop_range_multiplier <= 0 or self.target_range_multiplier <= 0:
            raise ValueError("barrier multipliers must be positive")
        if self.minimum_distance_ticks <= 0:
            raise ValueError("minimum_distance_ticks must be positive")


DEFAULT_BARRIER_CANDIDATES = (
    BarrierCandidate(
        candidate_id="volatility_15m_stop1_target15_h60",
        lookback_minutes=15,
        stop_range_multiplier=Decimal("1"),
        target_range_multiplier=Decimal("1.5"),
        max_horizon_minutes=60,
    ),
    BarrierCandidate(
        candidate_id="volatility_60m_stop1_target2_h240",
        lookback_minutes=60,
        stop_range_multiplier=Decimal("1"),
        target_range_multiplier=Decimal("2"),
        max_horizon_minutes=240,
    ),
)


def generate_barrier_label_rows(
    series: M1BarSeries,
    *,
    costs: LabelCostAssumptions,
    candidates: Iterable[BarrierCandidate] = DEFAULT_BARRIER_CANDIDATES,
) -> Iterator[dict[str, object]]:
    """Yield long/short first-barrier outcomes from past-defined geometry."""

    if costs.point != series.point or costs.tick_size != series.tick_size:
        raise ValueError("barrier-label costs do not match the M1 series specification")
    selected = tuple(candidates)
    if not selected:
        raise ValueError("at least one barrier candidate is required")
    ranges = _range_prefix(series)
    for checkpoint_index in range(len(series) - 1):
        for candidate in selected:
            yield _candidate_row(
                series,
                checkpoint_index=checkpoint_index,
                candidate=candidate,
                costs=costs,
                ranges=ranges,
            )


def _candidate_row(
    series: M1BarSeries,
    *,
    checkpoint_index: int,
    candidate: BarrierCandidate,
    costs: LabelCostAssumptions,
    ranges: array,
) -> dict[str, object]:
    checkpoint_time = series.times[checkpoint_index] + 60
    base = {
        "checkpoint_time": _iso(checkpoint_time),
        "candidate_id": candidate.candidate_id,
        "label_source": "M1_BAR_FIRST_BARRIER_APPROXIMATION",
        "lookback_minutes": candidate.lookback_minutes,
        "max_horizon_minutes": candidate.max_horizon_minutes,
        "stop_range_multiplier": _decimal(candidate.stop_range_multiplier),
        "target_range_multiplier": _decimal(candidate.target_range_multiplier),
    }
    if not _has_contiguous_history(
        series,
        checkpoint_index,
        candidate.lookback_minutes,
    ):
        return _invalid_row(base, BarrierCensorReason.PAST_WINDOW_MISSING)

    entry_index = checkpoint_index + 1
    if entry_index >= len(series) or series.times[entry_index] != checkpoint_time:
        return _invalid_row(base, BarrierCensorReason.ENTRY_MISSING)

    future = _future_window(series, entry_index, candidate.max_horizon_minutes)
    if future[0] != BarrierCensorReason.COMPLETE:
        return _invalid_row(base, future[0])

    average_range = _prefix_average(
        ranges,
        checkpoint_index - candidate.lookback_minutes + 1,
        checkpoint_index,
    )
    stop_distance = _distance_ticks(
        average_range,
        candidate.stop_range_multiplier,
        candidate.minimum_distance_ticks,
    )
    target_distance = _distance_ticks(
        average_range,
        candidate.target_range_multiplier,
        candidate.minimum_distance_ticks,
    )
    right_index = future[1]
    long = _side_outcome(
        series,
        side="LONG",
        entry_index=entry_index,
        right_index=right_index,
        stop_distance_ticks=stop_distance,
        target_distance_ticks=target_distance,
        costs=costs,
    )
    short = _side_outcome(
        series,
        side="SHORT",
        entry_index=entry_index,
        right_index=right_index,
        stop_distance_ticks=stop_distance,
        target_distance_ticks=target_distance,
        costs=costs,
    )
    return {
        **base,
        "censor_reason": BarrierCensorReason.COMPLETE.value,
        "stop_distance_ticks": stop_distance,
        "target_distance_ticks": target_distance,
        "best_action": _best_action(long, short),
        "long": long,
        "short": short,
    }


def _side_outcome(
    series: M1BarSeries,
    *,
    side: str,
    entry_index: int,
    right_index: int,
    stop_distance_ticks: int,
    target_distance_ticks: int,
    costs: LabelCostAssumptions,
) -> dict[str, object]:
    if side == "LONG":
        entry = Decimal(series.opens[entry_index] + series.spread_ticks[entry_index])
        entry += costs.slippage_ticks
        target = entry + Decimal(target_distance_ticks)
        stop = entry - Decimal(stop_distance_ticks)
        for index in range(entry_index, right_index + 1):
            target_hit = Decimal(series.highs[index]) >= target
            stop_hit = Decimal(series.lows[index]) <= stop
            if target_hit and stop_hit:
                return _ambiguous(series, entry_index, index, entry, target, stop)
            if target_hit:
                exit_ticks = target - costs.slippage_ticks
                net = exit_ticks - entry - costs.round_trip_commission_ticks
                return _record(
                    series,
                    entry_index=entry_index,
                    event_index=index,
                    entry=entry,
                    exit_ticks=exit_ticks,
                    target=target,
                    stop=stop,
                    outcome=BarrierOutcome.TARGET_FIRST,
                    net_ticks=net,
                )
            if stop_hit:
                exit_ticks = stop - costs.slippage_ticks
                net = exit_ticks - entry - costs.round_trip_commission_ticks
                return _record(
                    series,
                    entry_index=entry_index,
                    event_index=index,
                    entry=entry,
                    exit_ticks=exit_ticks,
                    target=target,
                    stop=stop,
                    outcome=BarrierOutcome.STOP_FIRST,
                    net_ticks=net,
                )
        exit_ticks = Decimal(series.closes[right_index]) - costs.slippage_ticks
        net = exit_ticks - entry - costs.round_trip_commission_ticks
        return _record(
            series,
            entry_index=entry_index,
            event_index=right_index,
            entry=entry,
            exit_ticks=exit_ticks,
            target=target,
            stop=stop,
            outcome=BarrierOutcome.TIMEOUT,
            net_ticks=net,
        )

    entry = Decimal(series.opens[entry_index]) - costs.slippage_ticks
    target = entry - Decimal(target_distance_ticks)
    stop = entry + Decimal(stop_distance_ticks)
    for index in range(entry_index, right_index + 1):
        ask_high = Decimal(series.highs[index] + series.spread_ticks[index])
        ask_low = Decimal(series.lows[index] + series.spread_ticks[index])
        target_hit = ask_low <= target
        stop_hit = ask_high >= stop
        if target_hit and stop_hit:
            return _ambiguous(series, entry_index, index, entry, target, stop)
        if target_hit:
            exit_ticks = target + costs.slippage_ticks
            net = entry - exit_ticks - costs.round_trip_commission_ticks
            return _record(
                series,
                entry_index=entry_index,
                event_index=index,
                entry=entry,
                exit_ticks=exit_ticks,
                target=target,
                stop=stop,
                outcome=BarrierOutcome.TARGET_FIRST,
                net_ticks=net,
            )
        if stop_hit:
            exit_ticks = stop + costs.slippage_ticks
            net = entry - exit_ticks - costs.round_trip_commission_ticks
            return _record(
                series,
                entry_index=entry_index,
                event_index=index,
                entry=entry,
                exit_ticks=exit_ticks,
                target=target,
                stop=stop,
                outcome=BarrierOutcome.STOP_FIRST,
                net_ticks=net,
            )
    exit_ticks = Decimal(series.closes[right_index] + series.spread_ticks[right_index])
    exit_ticks += costs.slippage_ticks
    net = entry - exit_ticks - costs.round_trip_commission_ticks
    return _record(
        series,
        entry_index=entry_index,
        event_index=right_index,
        entry=entry,
        exit_ticks=exit_ticks,
        target=target,
        stop=stop,
        outcome=BarrierOutcome.TIMEOUT,
        net_ticks=net,
    )


def _ambiguous(
    series: M1BarSeries,
    entry_index: int,
    event_index: int,
    entry: Decimal,
    target: Decimal,
    stop: Decimal,
) -> dict[str, object]:
    minutes = _minutes_to_bar_close(series, entry_index, event_index)
    return {
        "outcome": BarrierOutcome.AMBIGUOUS_SAME_BAR.value,
        "entry_price_ticks": _decimal(entry),
        "exit_price_ticks": None,
        "net_price_ticks": None,
        "target_price_ticks": _decimal(target),
        "stop_price_ticks": _decimal(stop),
        "event_time_minutes": minutes,
    }


def _record(
    series: M1BarSeries,
    *,
    entry_index: int,
    event_index: int,
    entry: Decimal,
    exit_ticks: Decimal,
    target: Decimal,
    stop: Decimal,
    outcome: BarrierOutcome,
    net_ticks: Decimal,
) -> dict[str, object]:
    minutes = _minutes_to_bar_close(series, entry_index, event_index)
    return {
        "outcome": outcome.value,
        "entry_price_ticks": _decimal(entry),
        "exit_price_ticks": _decimal(exit_ticks),
        "net_price_ticks": _decimal(net_ticks),
        "target_price_ticks": _decimal(target),
        "stop_price_ticks": _decimal(stop),
        "event_time_minutes": minutes,
    }


def _invalid_row(
    base: dict[str, object],
    reason: BarrierCensorReason,
) -> dict[str, object]:
    return {
        **base,
        "censor_reason": reason.value,
        "stop_distance_ticks": None,
        "target_distance_ticks": None,
        "best_action": "DATA_INVALID",
        "long": {"outcome": BarrierOutcome.DATA_INVALID.value},
        "short": {"outcome": BarrierOutcome.DATA_INVALID.value},
    }


def _best_action(long: dict[str, object], short: dict[str, object]) -> str:
    long_net = _net_value(long)
    short_net = _net_value(short)
    if long_net is None and short_net is None:
        return "AMBIGUOUS"
    if (long_net or Decimal("0")) <= 0 and (short_net or Decimal("0")) <= 0:
        return "NO_EDGE"
    if short_net is None or (long_net is not None and long_net >= short_net):
        return "GOOD_LONG"
    return "GOOD_SHORT"


def _net_value(value: dict[str, object]) -> Decimal | None:
    raw = value.get("net_price_ticks")
    if raw is None:
        return None
    return Decimal(str(raw))


def _future_window(
    series: M1BarSeries,
    entry_index: int,
    horizon: int,
) -> tuple[BarrierCensorReason, int]:
    right = entry_index + horizon - 1
    if right >= len(series):
        return BarrierCensorReason.END_OF_DATA, len(series) - 1
    expected_right_time = series.times[entry_index] + (horizon - 1) * 60
    if series.times[right] == expected_right_time:
        return BarrierCensorReason.COMPLETE, right
    target_time = series.times[entry_index] + (horizon - 1) * 60
    target_index = bisect_left(series.times, target_time)
    if target_index >= len(series):
        return BarrierCensorReason.END_OF_DATA, len(series) - 1
    if _prefix_difference(series.market_closed_prefix, entry_index, target_index):
        return BarrierCensorReason.MARKET_CLOSED, target_index - 1
    return BarrierCensorReason.FUTURE_DATA_GAP, target_index - 1


def _has_contiguous_history(
    series: M1BarSeries,
    index: int,
    lookback: int,
) -> bool:
    start = index - lookback + 1
    if start < 0:
        return False
    return series.times[index] - series.times[start] == (lookback - 1) * 60


def _range_prefix(series: M1BarSeries) -> array:
    values = array("q", [0])
    for index in range(len(series)):
        values.append(values[-1] + series.highs[index] - series.lows[index])
    return values


def _prefix_average(values: array, start: int, end: int) -> Decimal:
    total = values[end + 1] - values[start]
    return Decimal(total) / Decimal(end - start + 1)


def _distance_ticks(
    average_range: Decimal,
    multiplier: Decimal,
    minimum_distance_ticks: int,
) -> int:
    value = (average_range * multiplier).to_integral_value(rounding=ROUND_CEILING)
    return max(int(value), minimum_distance_ticks)


def _prefix_difference(values: array, start: int, end: int) -> int:
    return int(values[end] - values[start])


def _minutes_to_bar_close(series: M1BarSeries, entry: int, event: int) -> int:
    return int((series.times[event] + 60 - series.times[entry]) // 60)


def _iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()


def _decimal(value: Decimal) -> str:
    return format(value, "f")
