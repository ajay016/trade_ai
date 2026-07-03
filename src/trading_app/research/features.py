"""Past-only feature rows for completed XAUUSD M1 checkpoints."""

from __future__ import annotations

from array import array
from collections import Counter, deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Iterable, Iterator

from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
from trading_app.research.broker_profiles import OffsetResolver
from trading_app.schemas import DataQualityState, MarketBar

DEFAULT_FEATURE_WINDOWS = (5, 15, 60, 240)
DEFAULT_FEATURE_VERSION = "m1_checkpoint_features_v1"


@dataclass(frozen=True, slots=True)
class M1FeatureSeries:
    """Compact M1 bar arrays used by the offline feature builder."""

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
    ) -> M1FeatureSeries:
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
                raise ValueError("feature rows require M1 bars only")
            current_identity = (row.canonical_symbol.value, row.broker_symbol)
            if identity is None:
                identity = current_identity
            elif current_identity != identity:
                raise ValueError("feature rows require one symbol")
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
            raise ValueError("feature rows require at least one M1 bar")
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


def feature_names(windows: Iterable[int] = DEFAULT_FEATURE_WINDOWS) -> tuple[str, ...]:
    """Return the stable feature-column order for the selected windows."""

    selected = _validated_windows(windows)
    names = [
        "close_price",
        "candle_body_return_1m",
        "high_low_range_1m",
        "upper_wick_ratio_1m",
        "lower_wick_ratio_1m",
        "spread_points",
        "tick_volume",
        "utc_hour",
        "utc_minute",
        "utc_day_of_week",
        "icmarkets_local_hour",
        "icmarkets_local_day_of_week",
        "session_asia",
        "session_london",
        "session_new_york",
    ]
    for window in selected:
        suffix = f"{window}m"
        names.extend(
            [
                f"return_{suffix}",
                f"sma_distance_{suffix}",
                f"range_position_{suffix}",
                f"distance_from_high_{suffix}",
                f"distance_from_low_{suffix}",
                f"avg_range_{suffix}",
                f"realized_abs_return_{suffix}",
                f"avg_spread_points_{suffix}",
                f"avg_tick_volume_{suffix}",
            ]
        )
    return tuple(names)


def generate_m1_feature_rows(
    series: M1FeatureSeries,
    *,
    windows: Iterable[int] = DEFAULT_FEATURE_WINDOWS,
    feature_version: str = DEFAULT_FEATURE_VERSION,
    local_offset_resolver: OffsetResolver = icmarkets_us_dst_history_offset,
) -> Iterator[dict[str, object]]:
    """Yield one past-only feature row per completed M1 bar."""

    selected = _validated_windows(windows)
    names = feature_names(selected)
    prefixes = _prefixes(series)
    maxima = {window: deque() for window in selected}
    minima = {window: deque() for window in selected}

    for index in range(len(series)):
        for window in selected:
            _append_window_extrema(series.highs, index, maxima[window], keep_high=True)
            _append_window_extrema(series.lows, index, minima[window], keep_high=False)
            window_start = index - window + 1
            while maxima[window] and maxima[window][0] < window_start:
                maxima[window].popleft()
            while minima[window] and minima[window][0] < window_start:
                minima[window].popleft()

        checkpoint_time = series.times[index] + 60
        values: dict[str, int | float | None] = {
            name: None
            for name in names
        }
        _add_single_bar_features(
            series,
            index,
            checkpoint_time,
            values,
            local_offset_resolver=local_offset_resolver,
        )
        missing_reasons: Counter[str] = Counter()
        for window in selected:
            _add_window_features(
                series,
                index=index,
                window=window,
                prefixes=prefixes,
                high_index=maxima[window][0],
                low_index=minima[window][0],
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
            "source": "xauusd_m1_checkpoint_features",
            "feature_version": feature_version,
            "canonical_symbol": series.canonical_symbol,
            "broker_symbol": series.broker_symbol,
            "checkpoint_time": _iso(checkpoint_time),
            "source_bar_start_time": _iso(series.times[index]),
            "quality_state": quality_state,
            "missing_feature_reasons": dict(sorted(missing_reasons.items())),
            "features": values,
        }


def _add_single_bar_features(
    series: M1FeatureSeries,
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
    values["candle_body_return_1m"] = _ratio(close_ticks - open_ticks, open_ticks)
    values["high_low_range_1m"] = _ratio(high_ticks - low_ticks, close_ticks)
    values["upper_wick_ratio_1m"] = _ratio(high_ticks - upper_base, close_ticks)
    values["lower_wick_ratio_1m"] = _ratio(lower_base - low_ticks, close_ticks)
    values["spread_points"] = int(series.spread_points[index])
    values["tick_volume"] = int(series.tick_volumes[index])
    values["utc_hour"] = checkpoint.hour
    values["utc_minute"] = checkpoint.minute
    values["utc_day_of_week"] = checkpoint.weekday()
    values["icmarkets_local_hour"] = local.hour
    values["icmarkets_local_day_of_week"] = local.weekday()
    values["session_asia"] = int(0 <= checkpoint.hour < 9)
    values["session_london"] = int(7 <= checkpoint.hour < 16)
    values["session_new_york"] = int(12 <= checkpoint.hour < 21)


def _add_window_features(
    series: M1FeatureSeries,
    *,
    index: int,
    window: int,
    prefixes: dict[str, array],
    high_index: int,
    low_index: int,
    values: dict[str, int | float | None],
    missing_reasons: Counter[str],
) -> None:
    suffix = f"{window}m"
    if index < window - 1 or not _has_contiguous_window(series, index, window):
        missing_reasons[f"{suffix}_contiguous_history_missing"] += 1
        return
    start = index - window + 1
    close_ticks = series.closes[index]
    high_ticks = series.highs[high_index]
    low_ticks = series.lows[low_index]
    average_close = _prefix_average(prefixes["close"], start, index)
    average_range = _prefix_average(prefixes["range"], start, index)
    average_spread = _prefix_average(prefixes["spread"], start, index)
    average_volume = _prefix_average(prefixes["volume"], start, index)
    realized_abs_return = _prefix_sum(prefixes["abs_return"], start + 1, index)

    if index >= window and _has_contiguous_window(series, index, window + 1):
        values[f"return_{suffix}"] = _ratio(
            close_ticks - series.closes[index - window],
            series.closes[index - window],
        )
    else:
        missing_reasons[f"{suffix}_return_anchor_missing"] += 1

    values[f"sma_distance_{suffix}"] = _ratio(close_ticks - average_close, close_ticks)
    values[f"range_position_{suffix}"] = (
        _ratio(close_ticks - low_ticks, high_ticks - low_ticks)
        if high_ticks > low_ticks
        else 0.5
    )
    values[f"distance_from_high_{suffix}"] = _ratio(high_ticks - close_ticks, close_ticks)
    values[f"distance_from_low_{suffix}"] = _ratio(close_ticks - low_ticks, close_ticks)
    values[f"avg_range_{suffix}"] = _ratio(average_range, close_ticks)
    values[f"realized_abs_return_{suffix}"] = _ratio(realized_abs_return, close_ticks)
    values[f"avg_spread_points_{suffix}"] = _rounded(average_spread)
    values[f"avg_tick_volume_{suffix}"] = _rounded(average_volume)


def _prefixes(series: M1FeatureSeries) -> dict[str, array]:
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


def _has_contiguous_window(series: M1FeatureSeries, index: int, window: int) -> bool:
    start = index - window + 1
    if start < 0:
        return False
    return series.times[index] - series.times[start] == (window - 1) * 60


def _validated_windows(windows: Iterable[int]) -> tuple[int, ...]:
    selected = tuple(dict.fromkeys(int(value) for value in windows))
    if not selected:
        raise ValueError("at least one feature window is required")
    if any(value <= 1 for value in selected):
        raise ValueError("feature windows must be greater than one minute")
    return tuple(sorted(selected))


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


def _iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()
