"""S05.2: reconstruct a tradable *clock* from closed candles, separately from outcomes."""

from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass

import numpy as np

from . import s05_channels as base

RULES = ("sweep", "gap", "block", "gap_context", "retest")
DESIGN = dict(protocol="f461f8c", lookback=12, steps=6, min_checks=2, body_fraction=0.60,
              zone_cap=0.5, zone_floor=0.1, proximity=3, seed=502, draws=5000,
              hours=48, min_signals=30, min_coverage=0.80, tail=0.005)
SIGN = {"LONG": 1, "SHORT": -1}


def orient(ohlc, sign):
    # Reflect SHORT prices, swapping the extremes, so both directions have identical rules.
    return ohlc if sign == 1 else -ohlc[..., [0, 2, 1, 3]]


def bounds(low, high, sign):
    return [low, high] if sign == 1 else [-high, -low]


@dataclass(frozen=True)
class Zone:
    low: float
    high: float
    anchors: list
    checks: dict

    def eligible(self):
        return sum(self.checks.values()) >= DESIGN["min_checks"]


def grade(hours, prices, indices, kind, v, now, *, edge=None):
    """Only use reactions visible at the map time. Indices are already confirmed pivots."""
    if not indices or v <= 0 or any(i < 2 or i+2 >= len(hours)
                                    or hours[i+2] > now for i in indices):
        raise ValueError("unconfirmed zone anchor")
    sign = 1 if kind == "lower" else -1
    # Work with the support analogue, including when grading resistance.
    def candle(j):
        return orient(prices[j], sign)

    i = indices[-1]
    pivot = float(candle(i)[2])
    if edge is None:
        indices = [j for j in indices if abs(candle(j)[2]-pivot) <= DESIGN["zone_cap"]*v]
    tips, widths = [], []
    for j in indices:
        op, _, lo, cl = candle(j)
        tips.append(float(lo))
        widths.append(float(min(max(min(op, cl)-lo, DESIGN["zone_floor"]*v),
                                DESIGN["zone_cap"]*v)))
    if edge is not None:
        low = sign * edge
        high = low + sum(widths)/len(widths)
    else:
        low = min(tips)
        high = max(a+b for a, b in zip(tips, widths, strict=True))
    after = bisect_right(hours, now)
    closes = sign * prices[i+1:after, 3]
    checks = dict(major=bool(min(candle(i-1)[2], candle(i+1)[2])-pivot >= 0.25*v),
                  repeated=len(indices) >= 2, clear=bool(np.all(closes >= min(tips))),
                  reaction=bool(max(closes[:2])-pivot >= v))
    return Zone(*bounds(low, high, sign), [int(hours[j]) for j in indices], checks)


def levels(bars, v):
    """M5 highs confirmed before touch; do not call the wick of the trigger a swing."""
    peaks = [(j, float(bars[j, 1])) for j in range(2, len(bars)-2)
             if bars[j, 1] > max(bars[j-2:j, 1]) and bars[j, 1] > max(bars[j+1:j+3, 1])]
    intact = [(j, p) for j, p in peaks if p > max(bars[j+1:, 1])]
    stair = len(peaks) >= 2 and peaks[-2][1] > peaks[-1][1]
    approach = "STAIR" if stair else "SHARP" if bars[0, 0]-bars[-1, 3] >= v else "OTHER"
    return approach, intact


def event(reason, at, **extra):
    return dict(reason=reason, at=at, **extra)


def decisive(op, close, top):
    return bool(op <= top < close and close-top >= DESIGN["body_fraction"]*(close-op))


def decisions(t, side, role, zone, v, ends, prices, i):
    """Freeze every reference before looking for the next event. No path labels here."""
    sign = SIGN[side]
    low, high = bounds(zone.low, zone.high, sign)
    steps = DESIGN["steps"]
    n = DESIGN["lookback"]
    if i < n or ends[i] != t or ends[i-n] != t-5*n:
        raise ValueError("incomplete pre-touch M5 history")
    bars = orient(prices[i-n:i+2*steps+1], sign)
    approach, peaks = levels(bars[:n], v)
    anchor = peaks[-1] if peaks else None
    context = dict(approach=approach, swing=sign*anchor[1] if anchor else None,
                   swing_at=t+(anchor[0]-n)*5 if anchor else None)

    def bar(k):
        if i+k >= len(ends) or ends[i+k] != t+5*k:
            return None
        return bars[n+k]

    def revisit(k, near, far, style):
        # A third FVG candle, or the breakout itself, may never be its own retest.
        mark = dict(formed=t+5*k, area=bounds(float(far), float(near), sign))
        for j in range(k+1, k+steps+1):
            at = t+5*j
            b = bar(j)
            if b is None:
                return event("GAP", at, **mark)
            op, hi, lo, close = b
            if close < far or close < low:
                return event("INVALIDATED", at, **mark)
            if lo <= near and hi >= far:
                if style == "gap" or (close > op and close > near):
                    return event("ENTER", at, **mark)
                return event("NO_REJECTION", at, **mark)
        return event("NO_RETURN", at, **mark)

    def find(test):
        for k in range(steps):
            at = t+5*k
            b = bar(k)
            if b is None:
                return event("GAP", at)
            op, hi, lo, close = b
            if close < low:
                return event("INVALIDATED", at)
            if test == "sweep":
                wick = min(op, close)-lo
                if lo < low < close and wick > 0 and wick >= abs(op-close):
                    return event("ENTER", at, wick_extreme=float(sign*lo))
            elif close > anchor[1] >= bars[n+k-1, 3]:
                return event("SHIFT", at, k=k)
        return event("NO_"+test.upper(), t+5*(steps-1))

    signals = {"immediate": event("ENTER", t)}
    if role == "break":
        signals["retest"] = revisit(0, high, low, "retest")
        return context, signals

    signals["sweep"] = find("sweep")
    shift = find("shift") if anchor else event("NO_SWING", t)
    if shift["reason"] != "SHIFT":
        signals.update(gap=shift, block=shift, gap_context=shift)
        return context, signals

    k = shift["k"]
    context["shift_at"] = t+5*k
    prev, push = bars[n+k-1:n+k+1]
    after = bar(k+1)
    formed = t+5*(k+1)
    if push[3] <= push[0]:
        signals["gap"] = signals["block"] = event("NO_PUSH", t+5*k)
    else:
        if after is None:
            signals["gap"] = event("GAP", formed)
        elif after[3] < low:
            signals["gap"] = event("INVALIDATED", formed)
        elif after[2] > prev[1]:
            signals["gap"] = revisit(k+1, after[2], prev[1], "gap")
        else:
            signals["gap"] = event("NO_FVG", formed)
        opposite = next((j for j in range(k-1, k-steps-1, -1)
                         if bars[n+j, 3] < bars[n+j, 0]), None)
        if opposite is None:
            signals["block"] = event("NO_BLOCK", t+5*k)
        else:
            b = bars[n+opposite]
            signals["block"] = (revisit(k, b[1], b[2], "block") if push[3] > b[1]
                                else event("NO_DEPARTURE", t+5*k))
            signals["block"]["origin"] = t+5*opposite

    gap = signals["gap"]
    signals["gap_context"] = gap
    if gap["reason"] == "ENTER":
        last = n+(gap["at"]-t)//5
        # Retest cannot use a high already consumed by the move that created the gap.
        remaining = [p for _, p in peaks if p > max(bars[n:last+1, 1])]
        distance = (min(remaining)-bars[last, 3])/v if remaining else None
        context["distance_v"] = float(distance) if remaining else None
        if approach != "STAIR" or distance is None or distance > DESIGN["proximity"]:
            signals["gap_context"] = event("NO_CONTEXT", gap["at"])
    return context, signals


def horizontal(h1, m15, m5, *, trend_comparison=False):
    """S05.3 observes the same trend clock, but needs neither touch nor later retest."""
    hours, hp = h1
    quarters, qp = m15
    ends, prices = m5
    indices = {int(t): i for i, t in enumerate(hours)}
    pivots = iter(base.confirmed(hours, hp))
    pending = next(pivots, None)
    history = {"lower": [], "upper": []}
    seen = set()
    n = DESIGN["lookback"]
    tr = np.maximum(qp[1:, 1], qp[:-1, 3])-np.minimum(qp[1:, 2], qp[:-1, 3])
    # V must have been known at the OPEN of the approach, even at a quarter boundary.
    last_q = np.searchsorted(quarters, ends-5, side="right")-1
    scale = np.zeros(len(quarters))
    if len(tr) >= n:
        scale[n:] = np.convolve(tr, np.ones(n)/n, mode="valid")
    for i in range(n, len(ends)):
        t = int(ends[i])
        now = t-5
        while pending and pending[0] <= now:
            _, kind, (at, _) = pending
            history[kind].append(indices[at])
            pending = next(pivots, None)
        q = last_q[i]
        if (q < n or quarters[q] != now//15*15 or quarters[q]-quarters[q-n] != n*15
                or ends[i-n] != t-5*n or scale[q] <= 0):
            continue
        if any(len(a) < 2 or hours[a[-2]] < now-60*DESIGN["hours"] for a in history.values()):
            continue
        a, b = history["lower"][-2:]
        c, d = history["upper"][-2:]
        if hp[b, 2] > hp[a, 2] and hp[d, 1] > hp[c, 1]:
            side = "LONG"
        elif hp[b, 2] < hp[a, 2] and hp[d, 1] < hp[c, 1]:
            side = "SHORT"
        else:
            continue
        sign = SIGN[side]
        v = float(scale[q])
        roles = (("touch", "lower" if sign == 1 else "upper"),
                 ("break", "upper" if sign == 1 else "lower"))
        for role, kind in (roles[1:] if trend_comparison else roles):
            key = (kind, history[kind][-1], role)
            if not trend_comparison and key in seen:
                continue
            first = bisect_left(hours, now-60*DESIGN["hours"])
            anchors = history[kind][bisect_left(history[kind], first):]
            zone = grade(hours, hp, anchors, kind, v, now)
            _, top = bounds(zone.low, zone.high, sign)
            op, _, lo, close = orient(prices[i], sign)
            prev = sign*prices[i-1, 3]
            is_break = zone.eligible() and prev <= top and decisive(op, close, top)
            if trend_comparison:
                # A repeated decisive break is neither a fresh event nor a trend-only control.
                if is_break and key in seen:
                    continue
                if is_break:
                    seen.add(key)
                yield dict(start=t, side=side, scale=v, previous=float(prices[i-1, 3]),
                           role="break" if is_break else "trend", zone=asdict(zone),
                           h1=[int(hours[j]) for j in (a, b, c, d)], candle=prices[i].tolist())
                continue
            if not zone.eligible() or (role == "touch" and not zone.checks["clear"]):
                continue
            if role == "touch":
                if not lo <= top < prev:
                    continue
            elif not is_break:
                continue
            seen.add(key)
            context, signals = decisions(t, side, role, zone, v, ends, prices, i)
            yield dict(start=t, side=side, role=role, scale=v, zone=asdict(zone),
                       h1=[int(hours[j]) for j in (a, b, c, d)], context=context, signals=signals)


def bridge(h1, m15, m5):
    hours, hp = h1
    ends, prices = m5
    for t, side, channel, v in base.contacts(*m15, base.confirmed(hours, hp)):
        aligned = (side == "LONG") == (channel.trend == "RISING")
        state, at, _ = base.confirmation(t, side, channel, v, *m5)
        signals = dict(immediate=event("ENTER", t),
                       old_wait=event("ENTER" if state == "CONFIRMED" else state, at))
        row = dict(start=t, side=side, role="channel", scale=v, aligned=aligned,
                   trend=channel.trend, signals=signals)
        if aligned:
            kind = "lower" if side == "LONG" else "upper"
            line = getattr(channel, kind)
            anchors = np.searchsorted(hours, (line.a, line.b)).tolist()
            zone = grade(hours, hp, anchors, kind, v, t-15, edge=line.at(t))
            i = int(np.searchsorted(ends, t))
            context, clocks = decisions(t, side, "touch", zone, v, ends, prices, i)
            row.update(zone=asdict(zone), context=context)
            if zone.eligible():
                signals.update(clocks)
            else:
                signals.update({k: event("LOW_QUALITY", t) for k in RULES[:-1]})
        yield row


def scan(times, prices, *, channels=True):
    h1, m15, m5 = (base.frames(times, prices, width) for width in (60, 15, 5))
    rows = list(horizontal(h1, m15, m5))
    if channels:
        rows.extend(bridge(h1, m15, m5))
    rows.sort(key=lambda row: row["start"])
    return rows, m5
