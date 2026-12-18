"""Offline XAUUSD hypotheses. Reference levels are not orders or fills."""

from dataclasses import dataclass
from datetime import datetime
from math import ceil, isfinite

from .chart_features import Bar, MINUTE

M5 = 5 * MINUTE


@dataclass(frozen=True)
class Setup:
    family: str
    sign: int
    confirmed: datetime
    boundary: float
    stop: float
    active: bool  # also qualifies for the narrower tick-activity comparison
    structural_target: float | None = None


@dataclass(frozen=True)
class Reference:
    setup: Setup
    entry: float
    target: float


def reference(signal: Setup, at: datetime, opening: float) -> Reference | None:
    """Only the immediately following open can instantiate a paper reference."""
    if at != signal.confirmed or not isfinite(opening) or opening <= 0:
        return None
    risk = signal.sign * (opening - signal.stop)
    if risk <= 0 or signal.sign * (opening - signal.boundary) <= 0:
        return None
    multiple = 3 if signal.family == "SNIPER" else 2
    target = signal.structural_target
    if target is None:
        target = opening + signal.sign * risk * multiple
    if not isfinite(target) or signal.sign * (target - opening) <= 0:
        return None
    if min(target, signal.stop) <= 0:
        return None
    return Reference(signal, opening, round(target, 8))


def _spike(bar: Bar, prior: list[Bar]) -> bool:
    total = sum(x.tick_volume for x in prior)
    return total > 0 and bar.tick_volume * len(prior) >= 1.5 * total


def _sniper(bars: list[Bar], trend: int, tick: float) -> Setup | None:
    now = bars[-1]
    # Most recent qualifying inside pair owns the first closing breakout.
    for lag in range(1, 4):
        i = len(bars) - lag - 2
        mother, baby = bars[i:i + 2]
        size = mother.high - mother.low
        if not (mother.low < baby.low and baby.high < mother.high and size > 0):
            continue
        if abs(mother.close - mother.open) < 0.6 * size:
            continue
        if size > 2 * sum(x.high - x.low for x in bars[i-10:i]) / 10:
            continue
        if any(not mother.low <= x.close <= mother.high for x in bars[i+2:-1]):
            continue
        sign = int(now.close > mother.high) - int(now.close < mother.low)
        if sign and sign == trend:
            active = baby.tick_volume < mother.tick_volume and _spike(now, bars[-11:-1])
            return Setup("SNIPER", sign, now.end, mother.high if sign > 0 else mother.low,
                         round(baby.low - tick if sign > 0 else baby.high + tick, 8), active)
    return None


def _rejection(bars: list[Bar], levels: list[Bar], tick: float) -> Setup | None:
    pin, confirm = bars[-2:]
    bottom, top = sorted((pin.open, pin.close))
    body, width = top - bottom, pin.high - pin.low
    if body == 0:
        return None
    low, high = min(x.low for x in levels), max(x.high for x in levels)
    # The entire body must return inside. A confirmation bar crossing
    # both extremes has unknown intrabar order; reject it either way.
    if (pin.low < low < bottom and bottom - pin.low >= max(3 * body, 2 * width / 3)
            and confirm.close > pin.high and confirm.low > pin.low):
        sign = 1
    elif (pin.high > high > top and pin.high - top >= max(3 * body, 2 * width / 3)
          and confirm.close < pin.low and confirm.high < pin.high):
        sign = -1
    else:
        return None
    # Simple 14-bar true-range mean ending BEFORE the rejection; round out.
    atr = sum(max(b.high, a.close) - min(b.low, a.close)
              for a, b in zip(bars[-17:-3], bars[-16:-2])) / 14
    buffer = max(1, ceil(0.25 * atr / tick)) * tick
    stop = pin.low - buffer if sign > 0 else pin.high + buffer
    return Setup("HUNT_PIN", sign, confirm.end, pin.high if sign > 0 else pin.low,
                 round(stop, 8), _spike(pin, bars[-22:-2]))


def detect(bars: list[Bar], levels: list[Bar], tick: float) -> list[Setup]:
    """Use only consecutive closed M5s and M15s known before the pin started."""
    if len(bars) < 22 or len(levels) < 20:
        return []
    if not isfinite(tick) or tick <= 0:
        raise ValueError("invalid price tick")
    levels = levels[-20:]
    bars = bars[-22:]
    for history, step in ((bars, M5), (levels, 3 * M5)):
        if any(b.end != b.start + step or b.start.minute % (step // MINUTE)
               for b in history):
            raise ValueError("wrong candle interval")
        if any(a.end != b.start for a, b in zip(history, history[1:])):
            return []
    age = bars[-2].start - levels[-1].end
    if not 0 * MINUTE <= age < 3 * M5:
        raise ValueError("future or stale M15 context")
    # Fixed 20-close EMA proxy, seeded at the oldest available close.
    ema = levels[0].close
    for b in levels[1:]:
        ema += 2 / 21 * (b.close - ema)
    trend = int(levels[-1].close > ema) - int(levels[-1].close < ema)
    signals = [s for s in (_sniper(bars, trend, tick), _rejection(bars, levels, tick)) if s]
    # Never resolve conflicting forecasts using later price action.
    return signals if len({s.sign for s in signals}) <= 1 else []


def structure_retest(history: list[Bar], tick: float) -> Setup | None:
    """Separate video study: sweep -> displaced break -> gap -> first retest.

    Caller supplies 22 complete, consecutive M5s. No pivot is backdated.
    Reflect price for shorts so that both directions use exactly the same rules.
    """
    if len(history) != 22 or any(b.end - b.start != M5 for b in history):
        return None
    if any(a.end != b.start for a, b in zip(history, history[1:])):
        return None
    now = history[-1]
    # Find the most recent eligible breach, not the best-looking historical gap.
    for i in range(18, 11, -1):
        prior, sweep = history[i-12:i], history[i]
        low, high = min(x.low for x in prior), max(x.high for x in prior)
        below, above = sweep.low < low, sweep.high > high
        if not below and not above:
            continue
        if below == above or not low < sweep.close < high:
            return None
        sign = 1 if below else -1
        target = high if below else low
        edge = max(b.high if below else -b.low for b in prior[-3:])
        typical = sum(b.high - b.low for b in prior) / 12
        for j in range(i + 1, min(i + 4, 20)):
            push = history[j]
            if sign * push.close <= edge:
                continue
            if sign * (push.close - push.open) < typical:
                return None
            # The gap becomes known only after the third candle has closed.
            left, right = history[j-1], history[j+1]
            far = left.high if below else -left.low
            near = right.low if below else -right.high
            if near <= far or not 1 <= 20 - j <= 5:
                return None
            if any((b.low if below else -b.high) <= near for b in history[j+2:-1]):
                return None  # not the first return
            if any((b.high if below else -b.low) >= sign * target for b in history[i:]):
                return None  # opposing level already reached
            if any((b.low <= sweep.low if below else b.high >= sweep.high)
                   for b in history[i+1:]):
                return None
            if far <= (now.low if below else -now.high) <= near and sign * now.close > near:
                return Setup("SWEEP_SHIFT_GAP", sign, now.end, sign * near,
                             round(sign * (far - tick), 8), False, target)
            return None
        return None
    return None
