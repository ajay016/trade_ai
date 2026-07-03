"""Leakage-safe bar-path labels for completed XAUUSD M1 checkpoints."""

from __future__ import annotations

from array import array
from bisect import bisect_left
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Iterable, Iterator

from trading_app.research.broker_profiles import (
    GapClassifier,
    icmarkets_gap_classifier,
)
from trading_app.schemas import MarketBar

DEFAULT_LABEL_HORIZONS = (2, 5, 10, 15, 30, 60, 240, 1440)


class LabelCensorReason(StrEnum):
    COMPLETE = "COMPLETE"
    END_OF_DATA = "END_OF_DATA"
    MARKET_CLOSED = "MARKET_CLOSED"
    DATA_GAP = "DATA_GAP"


@dataclass(frozen=True, slots=True)
class LabelCostAssumptions:
    point: Decimal
    tick_size: Decimal
    tick_value_per_lot: Decimal
    slippage_points_per_side: Decimal = Decimal("1")
    commission_per_lot_per_side: Decimal = Decimal("3.50")

    def __post_init__(self) -> None:
        if min(self.point, self.tick_size, self.tick_value_per_lot) <= 0:
            raise ValueError("point, tick size, and tick value must be positive")
        if self.slippage_points_per_side < 0 or self.commission_per_lot_per_side < 0:
            raise ValueError("label cost assumptions must be non-negative")

    @property
    def slippage_ticks(self) -> Decimal:
        return self.slippage_points_per_side * self.point / self.tick_size

    @property
    def round_trip_commission_ticks(self) -> Decimal:
        return (
            Decimal("2")
            * self.commission_per_lot_per_side
            / self.tick_value_per_lot
        )


@dataclass(slots=True)
class M1BarSeries:
    """Compact integer-tick arrays suitable for a multi-year label build."""

    canonical_symbol: str
    broker_symbol: str
    tick_size: Decimal
    point: Decimal
    times: array
    opens: array
    highs: array
    lows: array
    closes: array
    spread_ticks: array
    scheduled_gap_prefix: array
    data_gap_prefix: array
    market_closed_prefix: array

    @classmethod
    def from_bars(
        cls,
        bars: Iterable[MarketBar],
        *,
        tick_size: Decimal,
        point: Decimal,
        gap_classifier: GapClassifier = icmarkets_gap_classifier,
    ) -> M1BarSeries:
        if tick_size <= 0 or point <= 0:
            raise ValueError("tick_size and point must be positive")
        times = array("q")
        opens = array("q")
        highs = array("q")
        lows = array("q")
        closes = array("q")
        spreads = array("q")
        scheduled = array("q", [0])
        data_gaps = array("q", [0])
        market_closed = array("q", [0])
        identity: tuple[str, str] | None = None
        previous_time: datetime | None = None
        for row in bars:
            if row.timeframe.upper() != "M1":
                raise ValueError("path labels require M1 bars only")
            current_identity = (row.canonical_symbol.value, row.broker_symbol)
            if identity is None:
                identity = current_identity
            elif current_identity != identity:
                raise ValueError("path labels require one symbol")
            current_time = row.start_time.astimezone(UTC)
            if previous_time is not None and current_time <= previous_time:
                raise ValueError("M1 bars must have unique increasing timestamps")
            gap_kind = gap_classifier(previous_time, current_time)
            if previous_time is not None:
                scheduled.append(scheduled[-1] + (gap_kind == "SCHEDULED_ROLLOVER"))
                data_gaps.append(data_gaps[-1] + (gap_kind == "DATA_GAP"))
                market_closed.append(
                    market_closed[-1] + (gap_kind == "MARKET_CLOSED")
                )
            times.append(int(current_time.timestamp()))
            opens.append(_price_ticks(row.open, tick_size))
            highs.append(_price_ticks(row.high, tick_size))
            lows.append(_price_ticks(row.low, tick_size))
            closes.append(_price_ticks(row.close, tick_size))
            spreads.append(_spread_ticks(row.spread_points, point, tick_size))
            previous_time = current_time
        if identity is None:
            raise ValueError("path labels require at least one M1 bar")
        return cls(
            canonical_symbol=identity[0],
            broker_symbol=identity[1],
            tick_size=tick_size,
            point=point,
            times=times,
            opens=opens,
            highs=highs,
            lows=lows,
            closes=closes,
            spread_ticks=spreads,
            scheduled_gap_prefix=scheduled,
            data_gap_prefix=data_gaps,
            market_closed_prefix=market_closed,
        )

    def __len__(self) -> int:
        return len(self.times)


def generate_horizon_path_labels(
    series: M1BarSeries,
    *,
    horizon_minutes: int,
    costs: LabelCostAssumptions,
) -> Iterator[dict[str, object]]:
    """Yield one long/short label row per completed M1 decision checkpoint."""

    if horizon_minutes not in DEFAULT_LABEL_HORIZONS:
        raise ValueError("unsupported path-label horizon")
    if costs.point != series.point or costs.tick_size != series.tick_size:
        raise ValueError("label costs do not match the M1 series specification")
    if len(series) < 2:
        return

    max_bid = deque()
    min_bid = deque()
    max_ask = deque()
    min_ask = deque()
    added_through = 0
    for checkpoint_index in range(len(series) - 1):
        decision_seconds = series.times[checkpoint_index] + 60
        target_start_seconds = series.times[checkpoint_index] + horizon_minutes * 60
        target_index = bisect_left(series.times, target_start_seconds)
        target_exact = (
            target_index < len(series)
            and series.times[target_index] == target_start_seconds
        )
        right = target_index if target_exact else target_index - 1
        while added_through < right:
            added_through += 1
            _append_extrema(series, added_through, max_bid, min_bid, max_ask, min_ask)
        window_start = checkpoint_index + 1
        for values in (max_bid, min_bid, max_ask, min_ask):
            while values and values[0] < window_start:
                values.popleft()

        entry_exact = (
            window_start < len(series)
            and series.times[window_start] == decision_seconds
        )
        censor = _censor_reason(
            series,
            checkpoint_index=checkpoint_index,
            target_index=target_index,
            target_exact=target_exact,
            entry_exact=entry_exact,
            target_start_seconds=target_start_seconds,
        )
        base = {
            "checkpoint_time": _iso(decision_seconds),
            "horizon_minutes": horizon_minutes,
            "label_source": "M1_BAR_EXECUTABLE_SIDE_APPROXIMATION",
            "censor_reason": censor.value,
        }
        if censor != LabelCensorReason.COMPLETE:
            yield {
                **base,
                "scheduled_rollover_count": None,
                "best_action": "DATA_INVALID",
                "long": None,
                "short": None,
            }
            continue

        scheduled_count = _prefix_difference(
            series.scheduled_gap_prefix,
            window_start,
            target_index,
        )
        long = _long_label(series, window_start, target_index, max_bid[0], min_bid[0], costs)
        short = _short_label(
            series,
            window_start,
            target_index,
            max_ask[0],
            min_ask[0],
            costs,
        )
        yield {
            **base,
            "scheduled_rollover_count": scheduled_count,
            "best_action": _best_action(long["net_price_ticks"], short["net_price_ticks"]),
            "long": long,
            "short": short,
        }


def _long_label(
    series: M1BarSeries,
    entry: int,
    exit_index: int,
    max_index: int,
    min_index: int,
    costs: LabelCostAssumptions,
) -> dict[str, object]:
    entry_ticks = Decimal(series.opens[entry] + series.spread_ticks[entry]) + costs.slippage_ticks
    exit_ticks = Decimal(series.closes[exit_index]) - costs.slippage_ticks
    net = exit_ticks - entry_ticks - costs.round_trip_commission_ticks
    return _side_record(
        entry_ticks=entry_ticks,
        exit_ticks=exit_ticks,
        net_ticks=net,
        mfe_ticks=max(Decimal("0"), Decimal(series.highs[max_index]) - entry_ticks),
        mae_ticks=max(Decimal("0"), entry_ticks - Decimal(series.lows[min_index])),
        mfe_minutes=_minutes_to_bar_close(series, entry, max_index),
        mae_minutes=_minutes_to_bar_close(series, entry, min_index),
    )


def _short_label(
    series: M1BarSeries,
    entry: int,
    exit_index: int,
    max_index: int,
    min_index: int,
    costs: LabelCostAssumptions,
) -> dict[str, object]:
    entry_ticks = Decimal(series.opens[entry]) - costs.slippage_ticks
    exit_ticks = (
        Decimal(series.closes[exit_index] + series.spread_ticks[exit_index])
        + costs.slippage_ticks
    )
    net = entry_ticks - exit_ticks - costs.round_trip_commission_ticks
    ask_high = Decimal(series.highs[max_index] + series.spread_ticks[max_index])
    ask_low = Decimal(series.lows[min_index] + series.spread_ticks[min_index])
    return _side_record(
        entry_ticks=entry_ticks,
        exit_ticks=exit_ticks,
        net_ticks=net,
        mfe_ticks=max(Decimal("0"), entry_ticks - ask_low),
        mae_ticks=max(Decimal("0"), ask_high - entry_ticks),
        mfe_minutes=_minutes_to_bar_close(series, entry, min_index),
        mae_minutes=_minutes_to_bar_close(series, entry, max_index),
    )


def _side_record(
    *,
    entry_ticks: Decimal,
    exit_ticks: Decimal,
    net_ticks: Decimal,
    mfe_ticks: Decimal,
    mae_ticks: Decimal,
    mfe_minutes: int,
    mae_minutes: int,
) -> dict[str, object]:
    return {
        "entry_price_ticks": _decimal(entry_ticks),
        "exit_price_ticks": _decimal(exit_ticks),
        "net_price_ticks": _decimal(net_ticks),
        "net_return": _decimal(net_ticks / entry_ticks),
        "mfe_ticks": _decimal(mfe_ticks),
        "mae_ticks": _decimal(mae_ticks),
        "mfe_time_minutes": mfe_minutes,
        "mae_time_minutes": mae_minutes,
        "positive_after_costs": net_ticks > 0,
    }


def _append_extrema(
    series: M1BarSeries,
    index: int,
    max_bid: deque,
    min_bid: deque,
    max_ask: deque,
    min_ask: deque,
) -> None:
    while max_bid and series.highs[max_bid[-1]] < series.highs[index]:
        max_bid.pop()
    max_bid.append(index)
    while min_bid and series.lows[min_bid[-1]] > series.lows[index]:
        min_bid.pop()
    min_bid.append(index)
    ask_high = series.highs[index] + series.spread_ticks[index]
    while max_ask and (
        series.highs[max_ask[-1]] + series.spread_ticks[max_ask[-1]] < ask_high
    ):
        max_ask.pop()
    max_ask.append(index)
    ask_low = series.lows[index] + series.spread_ticks[index]
    while min_ask and (
        series.lows[min_ask[-1]] + series.spread_ticks[min_ask[-1]] > ask_low
    ):
        min_ask.pop()
    min_ask.append(index)


def _censor_reason(
    series: M1BarSeries,
    *,
    checkpoint_index: int,
    target_index: int,
    target_exact: bool,
    entry_exact: bool,
    target_start_seconds: int,
) -> LabelCensorReason:
    if target_start_seconds > series.times[-1]:
        return LabelCensorReason.END_OF_DATA
    if not entry_exact:
        next_index = bisect_left(series.times, series.times[checkpoint_index] + 60)
        if next_index < len(series) and next_index > checkpoint_index:
            if _prefix_difference(
                series.market_closed_prefix,
                checkpoint_index,
                next_index,
            ):
                return LabelCensorReason.MARKET_CLOSED
        if next_index < len(series) and _prefix_difference(
            series.scheduled_gap_prefix,
            checkpoint_index,
            next_index,
        ):
            return LabelCensorReason.MARKET_CLOSED
        return LabelCensorReason.DATA_GAP
    if not target_exact:
        if target_index < len(series) and target_index > 0:
            if _prefix_difference(
                series.market_closed_prefix,
                target_index - 1,
                target_index,
            ):
                return LabelCensorReason.MARKET_CLOSED
        if target_index < len(series) and target_index > 0 and _prefix_difference(
            series.scheduled_gap_prefix,
            target_index - 1,
            target_index,
        ):
            return LabelCensorReason.MARKET_CLOSED
        return LabelCensorReason.DATA_GAP
    if _prefix_difference(
        series.market_closed_prefix,
        checkpoint_index,
        target_index,
    ):
        return LabelCensorReason.MARKET_CLOSED
    if _prefix_difference(series.data_gap_prefix, checkpoint_index, target_index):
        return LabelCensorReason.DATA_GAP
    return LabelCensorReason.COMPLETE


def _prefix_difference(values: array, start: int, end: int) -> int:
    return int(values[end] - values[start])


def _price_ticks(value: Decimal, tick_size: Decimal) -> int:
    ticks = value / tick_size
    if ticks != ticks.to_integral_value():
        raise ValueError(f"price {value} is not aligned to tick size {tick_size}")
    return int(ticks)


def _spread_ticks(spread_points: int, point: Decimal, tick_size: Decimal) -> int:
    ticks = Decimal(spread_points) * point / tick_size
    if ticks != ticks.to_integral_value():
        raise ValueError("spread points do not align to tick size")
    return int(ticks)


def _minutes_to_bar_close(series: M1BarSeries, entry: int, event: int) -> int:
    return int((series.times[event] + 60 - series.times[entry]) // 60)


def _best_action(long_ticks: str, short_ticks: str) -> str:
    long_value = Decimal(long_ticks)
    short_value = Decimal(short_ticks)
    if long_value <= 0 and short_value <= 0:
        return "NO_EDGE"
    return "GOOD_LONG" if long_value >= short_value else "GOOD_SHORT"


def _iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()


def _decimal(value: Decimal) -> str:
    return format(value, "f")
