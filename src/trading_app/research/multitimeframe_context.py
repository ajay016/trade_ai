"""Past-only multi-timeframe context rows for XAUUSD research."""

from __future__ import annotations

from array import array
from collections import Counter, deque
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Iterable, Iterator

from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
from trading_app.research.broker_profiles import OffsetResolver
from trading_app.schemas import DataQualityState, MarketBar

DEFAULT_CONTEXT_TIMEFRAMES = ("M5", "M15", "M30", "H1", "H4", "D1")
DEFAULT_CONTEXT_FEATURE_VERSION = "multitimeframe_context_v1"
TIMEFRAME_MINUTES = {
    "M5": 5,
    "M15": 15,
    "M30": 30,
    "H1": 60,
    "H4": 240,
    "D1": 1440,
}


@dataclass(frozen=True, slots=True)
class MultiTimeframeSeries:
    """Compact M1 arrays used to derive larger context without future bars."""

    canonical_symbol: str
    broker_symbol: str
    tick_size: Decimal
    point: Decimal
    times: array
    opens: array
    highs: array
    lows: array
    closes: array
    spread_points: array
    tick_volumes: array

    @classmethod
    def from_bars(
        cls,
        bars: Iterable[MarketBar],
        *,
        tick_size: Decimal,
        point: Decimal,
    ) -> MultiTimeframeSeries:
        if tick_size <= 0 or point <= 0:
            raise ValueError("tick_size and point must be positive")
        times = array("q")
        opens = array("q")
        highs = array("q")
        lows = array("q")
        closes = array("q")
        spreads = array("q")
        volumes = array("q")
        identity: tuple[str, str] | None = None
        previous_time: datetime | None = None
        for row in bars:
            if row.timeframe.upper() != "M1":
                raise ValueError("multi-timeframe context requires native M1 bars")
            current_identity = (row.canonical_symbol.value, row.broker_symbol)
            if identity is None:
                identity = current_identity
            elif current_identity != identity:
                raise ValueError("multi-timeframe context requires one symbol")
            current_time = row.start_time.astimezone(UTC)
            if previous_time is not None and current_time <= previous_time:
                raise ValueError("M1 bars must have unique increasing timestamps")
            times.append(int(current_time.timestamp()))
            opens.append(_price_ticks(row.open, tick_size))
            highs.append(_price_ticks(row.high, tick_size))
            lows.append(_price_ticks(row.low, tick_size))
            closes.append(_price_ticks(row.close, tick_size))
            spreads.append(row.spread_points)
            volumes.append(row.tick_volume)
            previous_time = current_time
        if identity is None:
            raise ValueError("multi-timeframe context requires at least one M1 bar")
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
            spread_points=spreads,
            tick_volumes=volumes,
        )

    def __len__(self) -> int:
        return len(self.times)


def context_feature_names(
    timeframes: Iterable[str] = DEFAULT_CONTEXT_TIMEFRAMES,
) -> tuple[str, ...]:
    selected = _validated_timeframes(timeframes)
    names = [
        "close_price",
        "m1_body_return",
        "m1_range_ticks",
        "m1_upper_wick_ratio",
        "m1_lower_wick_ratio",
        "spread_points",
        "tick_volume",
        "utc_hour",
        "utc_minute",
        "utc_day_of_week",
        "broker_local_hour",
        "broker_local_day_of_week",
        "session_asia",
        "session_london",
        "session_new_york",
    ]
    for timeframe in selected:
        suffix = timeframe.lower()
        names.extend(
            [
                f"{suffix}_return",
                f"{suffix}_trend_direction",
                f"{suffix}_efficiency_ratio",
                f"{suffix}_sma_distance",
                f"{suffix}_range_position",
                f"{suffix}_range_ticks",
                f"{suffix}_avg_m1_range_ticks",
                f"{suffix}_realized_abs_move_ticks",
                f"{suffix}_distance_from_high_ticks",
                f"{suffix}_distance_from_low_ticks",
                f"{suffix}_avg_spread_points",
                f"{suffix}_avg_tick_volume",
            ]
        )
    return tuple(names)


def generate_multitimeframe_context_rows(
    series: MultiTimeframeSeries,
    *,
    timeframes: Iterable[str] = DEFAULT_CONTEXT_TIMEFRAMES,
    feature_version: str = DEFAULT_CONTEXT_FEATURE_VERSION,
    local_offset_resolver: OffsetResolver = icmarkets_us_dst_history_offset,
) -> Iterator[dict[str, object]]:
    """Yield one context row after each completed M1 bar, using past bars only."""

    selected = _validated_timeframes(timeframes)
    names = context_feature_names(selected)
    windows = {timeframe: TIMEFRAME_MINUTES[timeframe] for timeframe in selected}
    prefixes = _prefixes(series)
    maxima = {timeframe: deque() for timeframe in selected}
    minima = {timeframe: deque() for timeframe in selected}

    for index in range(len(series)):
        for timeframe, window in windows.items():
            _append_window_extrema(series.highs, index, maxima[timeframe], keep_high=True)
            _append_window_extrema(series.lows, index, minima[timeframe], keep_high=False)
            window_start = index - window + 1
            while maxima[timeframe] and maxima[timeframe][0] < window_start:
                maxima[timeframe].popleft()
            while minima[timeframe] and minima[timeframe][0] < window_start:
                minima[timeframe].popleft()

        checkpoint_time = series.times[index] + 60
        values: dict[str, int | float | None] = {name: None for name in names}
        _add_m1_context(
            series,
            index,
            checkpoint_time,
            values,
            local_offset_resolver=local_offset_resolver,
        )
        missing_reasons: Counter[str] = Counter()
        for timeframe, window in windows.items():
            _add_timeframe_context(
                series,
                index=index,
                timeframe=timeframe,
                window=window,
                prefixes=prefixes,
                high_index=maxima[timeframe][0],
                low_index=minima[timeframe][0],
                values=values,
                missing_reasons=missing_reasons,
            )
        quality_state = (
            DataQualityState.OK.value
            if not missing_reasons
            else DataQualityState.DEGRADED.value
        )
        yield {
            "schema_version": 1,
            "source": "xauusd_multitimeframe_context",
            "feature_version": feature_version,
            "canonical_symbol": series.canonical_symbol,
            "broker_symbol": series.broker_symbol,
            "checkpoint_time": _iso(checkpoint_time),
            "source_bar_start_time": _iso(series.times[index]),
            "quality_state": quality_state,
            "missing_feature_reasons": dict(sorted(missing_reasons.items())),
            "features": values,
        }


def _add_m1_context(
    series: MultiTimeframeSeries,
    index: int,
    checkpoint_time: int,
    values: dict[str, int | float | None],
    *,
    local_offset_resolver: OffsetResolver,
) -> None:
    open_ticks = series.opens[index]
    high_ticks = series.highs[index]
    low_ticks = series.lows[index]
    close_ticks = series.closes[index]
    upper_base = max(open_ticks, close_ticks)
    lower_base = min(open_ticks, close_ticks)
    checkpoint = datetime.fromtimestamp(checkpoint_time, tz=UTC)
    local = checkpoint + local_offset_resolver(checkpoint)

    values["close_price"] = _price(close_ticks, series.tick_size)
    values["m1_body_return"] = _ratio(close_ticks - open_ticks, open_ticks)
    values["m1_range_ticks"] = high_ticks - low_ticks
    values["m1_upper_wick_ratio"] = _ratio(high_ticks - upper_base, high_ticks - low_ticks)
    values["m1_lower_wick_ratio"] = _ratio(lower_base - low_ticks, high_ticks - low_ticks)
    values["spread_points"] = int(series.spread_points[index])
    values["tick_volume"] = int(series.tick_volumes[index])
    values["utc_hour"] = checkpoint.hour
    values["utc_minute"] = checkpoint.minute
    values["utc_day_of_week"] = checkpoint.weekday()
    values["broker_local_hour"] = local.hour
    values["broker_local_day_of_week"] = local.weekday()
    values["session_asia"] = int(0 <= checkpoint.hour < 9)
    values["session_london"] = int(7 <= checkpoint.hour < 16)
    values["session_new_york"] = int(12 <= checkpoint.hour < 21)


def _add_timeframe_context(
    series: MultiTimeframeSeries,
    *,
    index: int,
    timeframe: str,
    window: int,
    prefixes: dict[str, array],
    high_index: int,
    low_index: int,
    values: dict[str, int | float | None],
    missing_reasons: Counter[str],
) -> None:
    suffix = timeframe.lower()
    if index < window - 1:
        missing_reasons[f"{suffix}_contiguous_history_missing"] += 1
        return
    if timeframe != "D1" and not _has_contiguous_window(series, index, window):
        missing_reasons[f"{suffix}_contiguous_history_missing"] += 1
        return

    start = index - window + 1
    open_ticks = series.opens[start]
    close_ticks = series.closes[index]
    high_ticks = series.highs[high_index]
    low_ticks = series.lows[low_index]
    net_move = close_ticks - open_ticks
    realized_abs_move = _prefix_sum(prefixes["abs_return"], start + 1, index)
    average_close = _prefix_average(prefixes["close"], start, index)
    average_range = _prefix_average(prefixes["range"], start, index)
    average_spread = _prefix_average(prefixes["spread"], start, index)
    average_volume = _prefix_average(prefixes["volume"], start, index)

    # D1 uses the last 1,440 active M1 bars. A strict wall-clock day would be
    # permanently missing because XAUUSD has daily and weekend trading breaks.
    # Intraday windows stay clock-contiguous so M1 entry/setup context is clean.
    values[f"{suffix}_return"] = _ratio(net_move, open_ticks)
    values[f"{suffix}_trend_direction"] = _sign(net_move)
    values[f"{suffix}_efficiency_ratio"] = _ratio(abs(net_move), realized_abs_move)
    values[f"{suffix}_sma_distance"] = _ratio(close_ticks - average_close, close_ticks)
    values[f"{suffix}_range_position"] = (
        _ratio(close_ticks - low_ticks, high_ticks - low_ticks)
        if high_ticks > low_ticks
        else 0.5
    )
    values[f"{suffix}_range_ticks"] = high_ticks - low_ticks
    values[f"{suffix}_avg_m1_range_ticks"] = _rounded(average_range)
    values[f"{suffix}_realized_abs_move_ticks"] = realized_abs_move
    values[f"{suffix}_distance_from_high_ticks"] = high_ticks - close_ticks
    values[f"{suffix}_distance_from_low_ticks"] = close_ticks - low_ticks
    values[f"{suffix}_avg_spread_points"] = _rounded(average_spread)
    values[f"{suffix}_avg_tick_volume"] = _rounded(average_volume)


def _prefixes(series: MultiTimeframeSeries) -> dict[str, array]:
    close = array("q", [0])
    ranges = array("q", [0])
    spread = array("q", [0])
    volume = array("q", [0])
    abs_return = array("q", [0])
    previous_close: int | None = None
    for index in range(len(series)):
        close.append(close[-1] + series.closes[index])
        ranges.append(ranges[-1] + series.highs[index] - series.lows[index])
        spread.append(spread[-1] + series.spread_points[index])
        volume.append(volume[-1] + series.tick_volumes[index])
        if previous_close is None:
            abs_return.append(abs_return[-1])
        else:
            abs_return.append(abs_return[-1] + abs(series.closes[index] - previous_close))
        previous_close = series.closes[index]
    return {
        "close": close,
        "range": ranges,
        "spread": spread,
        "volume": volume,
        "abs_return": abs_return,
    }


def _append_window_extrema(
    values: array,
    index: int,
    target: deque,
    *,
    keep_high: bool,
) -> None:
    if keep_high:
        while target and values[target[-1]] < values[index]:
            target.pop()
    else:
        while target and values[target[-1]] > values[index]:
            target.pop()
    target.append(index)


def _has_contiguous_window(series: MultiTimeframeSeries, index: int, window: int) -> bool:
    start = index - window + 1
    if start < 0:
        return False
    return series.times[index] - series.times[start] == (window - 1) * 60


def _validated_timeframes(timeframes: Iterable[str]) -> tuple[str, ...]:
    selected = tuple(dict.fromkeys(value.strip().upper() for value in timeframes))
    if not selected:
        raise ValueError("at least one context timeframe is required")
    unsupported = sorted(set(selected) - set(TIMEFRAME_MINUTES))
    if unsupported:
        raise ValueError(f"unsupported context timeframes: {', '.join(unsupported)}")
    return tuple(sorted(selected, key=lambda value: TIMEFRAME_MINUTES[value]))


def _price_ticks(value: Decimal, tick_size: Decimal) -> int:
    ticks = value / tick_size
    if ticks != ticks.to_integral_value():
        raise ValueError(f"price {value} is not aligned to tick size {tick_size}")
    return int(ticks)


def _prefix_sum(values: array, start: int, end: int) -> int:
    return int(values[end + 1] - values[start])


def _prefix_average(values: array, start: int, end: int) -> float:
    return _prefix_sum(values, start, end) / (end - start + 1)


def _price(ticks: int, tick_size: Decimal) -> float:
    return float(Decimal(ticks) * tick_size)


def _ratio(numerator: int | float, denominator: int | float) -> float:
    if denominator == 0:
        return 0.0
    return _rounded(numerator / denominator)


def _rounded(value: int | float) -> float:
    return round(float(value), 12)


def _sign(value: int) -> int:
    if value > 0:
        return 1
    if value < 0:
        return -1
    return 0


def _iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()
