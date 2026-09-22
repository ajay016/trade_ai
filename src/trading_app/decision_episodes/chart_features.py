"""Streaming, past-only chart measurements for the P1 episode builder.

This is a feature component, NOT the complete episode dataset or a trading rule.
Missing minutes reset technical windows: without a bound trading calendar we
cannot decide that a missing observation was a harmless scheduled closure.
"""

from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite, sqrt
from statistics import median

MINUTE = timedelta(minutes=1)
FRAMES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60}
VERSION = "graph_chart_component_v1"


def utc(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.utcoffset() != timedelta(0):
        raise ValueError("timestamps must explicitly use UTC")
    return result.astimezone(UTC)


@dataclass(frozen=True)
class Bar:
    start: datetime
    end: datetime
    open: float
    high: float
    low: float
    close: float
    spread: float
    tick_volume: int

    def __post_init__(self) -> None:
        if self.start.utcoffset() != timedelta(0) or self.end.utcoffset() != timedelta(0):
            raise ValueError("bar timestamps must be UTC")
        if self.start.second or self.start.microsecond or self.end <= self.start:
            raise ValueError("invalid bar interval")
        if not all(isfinite(x) for x in (self.open, self.high, self.low, self.close, self.spread)):
            raise ValueError("nonfinite bar value")
        if min(self.open, self.high, self.low, self.close) <= 0:
            raise ValueError("nonpositive price")
        if self.low > min(self.open, self.close) or self.high < max(self.open, self.close):
            raise ValueError("impossible OHLC")
        if self.spread < 0 or type(self.tick_volume) is not int or self.tick_volume < 0:
            raise ValueError("invalid spread/activity")


class FrameAggregator:
    """Emit only complete UTC-aligned buckets; never invent missing candles."""

    def __init__(self, minutes: int):
        if minutes not in FRAMES.values():
            raise ValueError("unsupported UTC frame")
        self.minutes = minutes
        self.pending: list[Bar] = []

    def push(self, bar: Bar) -> Bar | None:
        if bar.end - bar.start != MINUTE:
            raise ValueError("aggregator accepts M1 only")
        ordinal = int(bar.start.timestamp() // 60)
        if ordinal % self.minutes == 0:
            self.pending = [bar]
        elif self.pending and self.pending[-1].end == bar.start:
            self.pending.append(bar)
        else:
            self.pending = []
        if len(self.pending) != self.minutes:
            return None
        items = self.pending
        self.pending = []
        # Spread here describes the final recorded minute, not a historical
        # executable ask OHLC. Labels must later use their own source spreads.
        return Bar(items[0].start, bar.end, items[0].open,
                   max(x.high for x in items), min(x.low for x in items),
                   bar.close, bar.spread, sum(x.tick_volume for x in items))


@dataclass(frozen=True)
class Pivot:
    kind: str
    ordinal: int
    price: float
    pivot_at: str
    available_at: str
    rsi_at_pivot: float | None


def _slope(points: list[Pivot]) -> tuple[float, float]:
    """OLS with centred ordinals avoids subtracting large timestamp squares."""
    x = sum(p.ordinal for p in points) / len(points)
    y = sum(p.price for p in points) / len(points)
    slope = sum((p.ordinal - x) * (p.price - y) for p in points) / sum(
        (p.ordinal - x) ** 2 for p in points
    )
    return slope, y - slope * x


class ChartState:
    """Incremental indicators, delayed pivots and channel/structure measurements."""

    def __init__(self, tick_size: float):
        if not isfinite(tick_size) or tick_size <= 0:
            raise ValueError("tick size must be positive")
        self.tick_size = tick_size
        self.gap_resets = 0
        self._reset()

    def _reset(self) -> None:
        self.bars: deque[Bar] = deque(maxlen=61)
        self.tr: deque[float] = deque(maxlen=20)
        self.ema: dict[int, float | None] = {20: None, 60: None}
        self.previous_ema = dict(self.ema)
        self.rsi: float | None = None
        self.previous_rsi: float | None = None
        self.changes: deque[float] = deque(maxlen=14)
        self.average_gain: float | None = None
        self.average_loss: float | None = None
        self.rsi_history: deque[float | None] = deque(maxlen=11)
        self.ordinal = -1
        self.pivots = {(k, kind): deque(maxlen=20) for k in (2, 5) for kind in ("HIGH", "LOW")}

    def push(self, bar: Bar) -> None:
        if self.bars and bar.start < self.bars[-1].end:
            raise ValueError("duplicate or unordered frame")
        if self.bars and bar.start != self.bars[-1].end:
            self.gap_resets += 1
            self._reset()
        previous = self.bars[-1] if self.bars else None
        self.ordinal += 1
        self.previous_ema = dict(self.ema)
        self.previous_rsi = self.rsi
        if previous is not None:
            self.tr.append(max(bar.high - bar.low, abs(bar.high - previous.close),
                               abs(bar.low - previous.close)))
            change = bar.close - previous.close
            self.changes.append(change)
            if self.average_gain is None and len(self.changes) == 14:
                self.average_gain = sum(max(x, 0) for x in self.changes) / 14
                self.average_loss = sum(max(-x, 0) for x in self.changes) / 14
            elif self.average_gain is not None:
                self.average_gain = (13 * self.average_gain + max(change, 0)) / 14
                self.average_loss = (13 * self.average_loss + max(-change, 0)) / 14
            if self.average_gain is not None:
                total = self.average_gain + self.average_loss
                self.rsi = 50.0 if total == 0 else 100 * self.average_gain / total
        self.bars.append(bar)
        self.rsi_history.append(self.rsi)
        for n in self.ema:
            if self.ema[n] is None and len(self.bars) >= n:
                self.ema[n] = sum(x.close for x in list(self.bars)[-n:]) / n
            elif self.ema[n] is not None:
                self.ema[n] += 2 / (n + 1) * (bar.close - self.ema[n])
        bars = list(self.bars)
        for k in (2, 5):
            if len(bars) < 2 * k + 1:
                continue
            window = bars[-(2 * k + 1):]
            pivot = window[k]
            others = window[:k] + window[k + 1:]
            for kind, valid, price in (
                ("HIGH", all(pivot.high > x.high for x in others), pivot.high),
                ("LOW", all(pivot.low < x.low for x in others), pivot.low),
            ):
                if valid:
                    # The middle bar is NOT usable as a swing until the right
                    # k candles have closed. Keep both times in every pivot.
                    self.pivots[k, kind].append(Pivot(
                        kind, self.ordinal - k, price, pivot.end.isoformat(),
                        bar.end.isoformat(), list(self.rsi_history)[-k - 1],
                    ))

    def snapshot(self) -> dict:
        if not self.bars:
            return {"available_at": None, "input_end": None, "values": None,
                    "missing_reason": "NO_COMPLETE_BUCKET"}
        bars = list(self.bars)
        b = bars[-1]
        closes = [x.close for x in bars]
        values: dict = {}
        missing: dict = {}

        def put(key: str, value, reason: str = "WARMUP") -> None:
            values[key] = value
            if value is None:
                missing[key] = reason

        atr = sum(self.tr) / 20 if len(self.tr) == 20 else None
        scale = max(atr, median(x.spread for x in bars[-20:]), self.tick_size) if atr is not None else None
        put("atr20", atr)
        put("V", scale)
        body, width = b.close - b.open, b.high - b.low
        raw = {"open": b.open, "high": b.high, "low": b.low, "close": b.close,
               "body": body, "range": width, "upper_wick": b.high - max(b.open, b.close),
               "lower_wick": min(b.open, b.close) - b.low,
               "gap": b.open - bars[-2].close if len(bars) >= 2 else None}
        for key, value in raw.items():
            put(key, value)
            if key not in ("open", "high", "low", "close"):
                put(key + "_V", value / scale if value is not None and scale is not None else None)
        for n in (1, 3, 5, 20, 60):
            change = b.close - bars[-n - 1].close if len(bars) > n else None
            put(f"change_{n}", change)
            put(f"return_{n}", change / bars[-n - 1].close if change is not None else None)
            if n in (5, 20, 60):
                denominator = sum(abs(closes[i] - closes[i - 1]) for i in range(len(closes) - n, len(closes))) if change is not None else None
                put(f"efficiency_{n}", abs(change) / denominator if denominator else None,
                    "ZERO_DENOMINATOR" if denominator == 0 else "WARMUP")
        put("deceleration", values["return_1"] - values["return_3"] / 3 if values["return_3"] is not None else None)
        for key in ("body", "upper_wick", "lower_wick"):
            put(key + "_fraction", raw[key] / width if width else None, "ZERO_RANGE")
        prior20 = bars[-21:-1] if len(bars) >= 21 else []
        high = max(x.high for x in prior20) if prior20 else None
        low = min(x.low for x in prior20) if prior20 else None
        put("prior20_high", high)
        put("prior20_low", low)
        for key, value in (("distance_prior20_high_V", b.close - high if high is not None else None),
                           ("distance_prior20_low_V", b.close - low if low is not None else None)):
            put(key, value / scale if value is not None and scale is not None else None)
        put("donchian_position", (b.close - low) / (high - low) if high is not None and high > low else None,
            "ZERO_RANGE" if high is not None else "WARMUP")
        range60 = max(x.high for x in bars[-61:-1]) - min(x.low for x in bars[-61:-1]) if len(bars) == 61 else None
        put("compression20_60", (high - low) / range60 if range60 else None,
            "ZERO_RANGE" if range60 == 0 else "WARMUP")
        put("expansion", self.tr[-1] / atr if atr else None, "ZERO_ATR" if atr == 0 else "WARMUP")
        put("range_break_up", b.close > high + 0.1 * scale if scale is not None else None)
        put("range_break_down", b.close < low - 0.1 * scale if scale is not None else None)
        for n in (20, 60):
            sma = sum(closes[-n:]) / n if len(closes) >= n else None
            previous_sma = sum(closes[-n - 1:-1]) / n if len(closes) > n else None
            for name, current, previous in ((f"sma{n}", sma, previous_sma),
                                             (f"ema{n}", self.ema[n], self.previous_ema[n])):
                put(name, current)
                put(name + "_distance_V", (b.close - current) / scale if current is not None and scale is not None else None)
                put(name + "_slope_V", (current - previous) / scale if previous is not None and scale is not None else None)
        put("rsi14", self.rsi)
        put("rsi14_slope", self.rsi - self.previous_rsi if self.previous_rsi is not None else None)
        sd = sqrt(sum((x - values["sma20"]) ** 2 for x in closes[-20:]) / 20) if len(bars) >= 20 else None
        put("bollinger_width_V", 4 * sd / scale if sd is not None and scale is not None else None)
        put("bollinger_position", (b.close - (values["sma20"] - 2 * sd)) / (4 * sd) if sd else None,
            "ZERO_SD" if sd == 0 else "WARMUP")
        values["spread_price"] = b.spread
        values["tick_volume"] = b.tick_volume
        put("spread_V", b.spread / scale if scale is not None else None)
        put("spread_mean20", sum(x.spread for x in bars[-20:]) / 20 if len(bars) >= 20 else None)
        put("spread_max20", max(x.spread for x in bars[-20:]) if len(bars) >= 20 else None)
        for k in (2, 5):
            prefix = f"k{k}_"
            highs, lows = list(self.pivots[k, "HIGH"]), list(self.pivots[k, "LOW"])
            for kind, points in (("high", highs), ("low", lows)):
                values[prefix + kind + "_count"] = len(points)
                p = points[-1] if points else None
                put(prefix + kind + "_price", p.price if p else None, "NO_CONFIRMED_PIVOT")
                put(prefix + kind + "_confirmed_at", p.available_at if p else None, "NO_CONFIRMED_PIVOT")
                put(prefix + kind + "_pivot_at", p.pivot_at if p else None, "NO_CONFIRMED_PIVOT")
                put(prefix + kind + "_age_bars", self.ordinal - p.ordinal - k if p else None, "NO_CONFIRMED_PIVOT")
                put(prefix + kind + "_spacing", points[-1].ordinal - points[-2].ordinal if len(points) >= 2 else None, "NEED_TWO_PIVOTS")
                divergence = None
                if len(points) >= 2 and all(x.rsi_at_pivot is not None for x in points[-2:]):
                    a, z = points[-2:]
                    divergence = (z.price > a.price and z.rsi_at_pivot < a.rsi_at_pivot) if kind == "high" else (z.price < a.price and z.rsi_at_pivot > a.rsi_at_pivot)
                put(prefix + kind + "_rsi_divergence", divergence, "NEED_TWO_PIVOTS_WITH_RSI")
            structure = None
            if len(highs) >= 2 and len(lows) >= 2 and scale is not None:
                dh, dl = highs[-1].price - highs[-2].price, lows[-1].price - lows[-2].price
                hs = "HH" if dh > 0.1 * scale else "LH" if dh < -0.1 * scale else "EQUAL"
                ls = "HL" if dl > 0.1 * scale else "LL" if dl < -0.1 * scale else "EQUAL"
                values[prefix + "high_sequence"], values[prefix + "low_sequence"] = hs, ls
                structure = "UP" if (hs, ls) == ("HH", "HL") else "DOWN" if (hs, ls) == ("LH", "LL") else "MIXED"
            else:
                put(prefix + "high_sequence", None, "NEED_TWO_PIVOTS_AND_SCALE")
                put(prefix + "low_sequence", None, "NEED_TWO_PIVOTS_AND_SCALE")
            put(prefix + "structure", structure, "NEED_TWO_PIVOTS_AND_SCALE")
            put(prefix + "break_up", b.close > highs[-1].price + 0.1 * scale if highs and scale is not None else None, "NEED_PIVOT_AND_SCALE")
            put(prefix + "break_down", b.close < lows[-1].price - 0.1 * scale if lows and scale is not None else None, "NEED_PIVOT_AND_SCALE")
            channel = None
            channel_reason = "NEED_THREE_PIVOTS_EACH_AND_SCALE"
            if len(highs) >= 3 and len(lows) >= 3 and scale is not None:
                sh, ih = _slope(highs[-3:])
                sl, il = _slope(lows[-3:])
                top, bottom = sh * self.ordinal + ih, sl * self.ordinal + il
                previous_width = sh * (self.ordinal - 1) + ih - sl * (self.ordinal - 1) - il
                if top > bottom and previous_width > 0:
                    channel = {"upper": top, "lower": bottom, "width": top - bottom,
                               "previous_width": previous_width, "upper_slope_V": sh / scale,
                               "lower_slope_V": sl / scale, "upper_distance_V": (top - b.close) / scale,
                               "lower_distance_V": (b.close - bottom) / scale,
                               "upper_contact": abs(top - b.high) <= 0.25 * scale,
                               "lower_contact": abs(b.low - bottom) <= 0.25 * scale}
                else:
                    channel_reason = "NONPOSITIVE_CHANNEL_WIDTH"
            put(prefix + "channel", channel, channel_reason)
        return {"available_at": b.end.isoformat(), "input_end": b.end.isoformat(),
                "values": values, "missing_reason": None, "missing_fields": missing,
                "contiguous_bars_retained": len(bars), "gap_resets": self.gap_resets}


class GraphFeatureStream:
    """Produce broad M5 checkpoint snapshots; no target/label argument exists."""

    def __init__(self, tick_size: float):
        self.frames = {name: FrameAggregator(n) for name, n in FRAMES.items()}
        self.states = {name: ChartState(tick_size) for name in FRAMES}
        self.cached: dict[str, dict] = {}
        self.previous_end: datetime | None = None

    def push(self, bar: Bar) -> dict | None:
        if self.previous_end is not None and bar.start < self.previous_end:
            raise ValueError("duplicate or unordered M1 input")
        self.previous_end = bar.end
        complete_m5 = False
        for name, aggregator in self.frames.items():
            aggregate = aggregator.push(bar)
            if aggregate is not None:
                self.states[name].push(aggregate)
                self.cached.pop(name, None)
                if name == "M5":
                    complete_m5 = True
        if not complete_m5:
            return None
        result = {}
        for name, minutes in FRAMES.items():
            # If the latest expected bucket was incomplete, do not silently
            # reuse a stale higher-frame snapshot from before the gap.
            expected = int(bar.end.timestamp()) // (minutes * 60) * (minutes * 60)
            state = self.states[name]
            if not state.bars or int(state.bars[-1].end.timestamp()) != expected:
                result[name] = {"available_at": None, "input_end": None, "values": None,
                                "missing_reason": "NO_COMPLETE_EXPECTED_BUCKET"}
            else:
                if name not in self.cached:
                    self.cached[name] = state.snapshot()
                result[name] = self.cached[name]
        for name in ("H4", "D1"):
            result[name] = {"available_at": None, "input_end": None, "values": None,
                            "missing_reason": "UNBOUND_TRADING_CALENDAR"}
        return result
