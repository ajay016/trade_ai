"""The S05 channel experiment. All times are integer UTC minutes, not row numbers."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import median

import numpy as np

DESIGN = dict(protocol="c2dfd24", anchors_hours=48, tolerance=0.25, lookback=12,
              rejection_bars=3, break_bars=3, min_pairs=30, min_coverage=0.80,
              draws=2000, seed=505)
SIDES = ("LONG", "SHORT")
TRENDS = ("RISING", "FALLING")


def frames(times, prices, width):
    """End timestamps of complete, contiguous UTC buckets only. Equivalent to FrameAggregator."""
    if np.any(np.diff(times) <= 0) or prices.shape != (len(times), 4) or width not in (5, 15, 60):
        raise ValueError("invalid chart or aggregation width")
    i = np.flatnonzero(times % width == 0)
    i = i[i + width <= len(times)]
    i = i[times[i + width - 1] == times[i] + width - 1]
    # Work from starts, not sequential groups of N observed rows after a gap.
    ix = i[:, None] + np.arange(width)
    return times[i] + width, np.column_stack((
        prices[i, 0], prices[ix, 1].max(axis=1), prices[ix, 2].min(axis=1),
        prices[i + width - 1, 3]))


@dataclass(frozen=True)
class Line:
    a: int
    p: float
    b: int
    q: float

    def at(self, minute):
        return self.q + (self.q - self.p) * (minute - self.b) / (self.b - self.a)


@dataclass(frozen=True)
class Channel:
    lower: Line
    upper: Line

    @property
    def trend(self):
        return "RISING" if self.lower.q > self.lower.p else "FALLING"

    def inside(self, at, close):
        return self.lower.at(at) <= close <= self.upper.at(at)


def confirmed(hours, prices):
    """Delay each H1 swing by two real, closed right-hand hours. Gaps cannot confirm it."""
    for j in range(4, len(hours)):
        if hours[j] - hours[j-4] != 240:
            continue
        for kind, col, sign in (("lower", 2, -1), ("upper", 1, 1)):
            values = sign * prices[j-4:j+1, col]
            if values[2] > max(values[0], values[1], values[3], values[4]):
                yield int(hours[j]), kind, (int(hours[j-2]), float(prices[j-2, col]))


def project(points):
    if any(len(points[k]) < 2 for k in ("lower", "upper")):
        return None
    lower, upper = (Line(*points[k][-2], *points[k][-1]) for k in ("lower", "upper"))
    if (lower.q - lower.p) * (upper.q - upper.p) <= 0:
        return None
    earliest = min(lower.a, upper.a)
    if upper.at(earliest) <= lower.at(earliest):
        return None
    return Channel(lower, upper)


def contacts(quarters, prices, pivots):
    """Freeze each eligible map before the contact candle starts. Never redraw an old touch."""
    pivots = iter(pivots)
    pending = next(pivots, None)
    points = {"lower": [], "upper": []}
    seen = set()
    active = None
    n = DESIGN["lookback"]
    ranges = (np.maximum(prices[1:, 1], prices[:-1, 3])
              - np.minimum(prices[1:, 2], prices[:-1, 3]))
    for i, when in enumerate(quarters):
        t = int(when)
        while pending and pending[0] <= t - 15:
            _, kind, pivot = pending
            points[kind] = points[kind][-1:] + [pivot]
            active = project(points)
            pending = next(pivots, None)
        if active is None:
            continue
        lower, upper = active.lower, active.upper
        _, high, low, close = prices[i]
        if (t-min(lower.a, upper.a) > DESIGN["anchors_hours"]*60
                or not active.inside(t, close) or lower.at(t) >= upper.at(t)):
            active = None
            continue
        # V needs 12 completed ranges and their previous close, excluding this touch.
        if i < n+1 or quarters[i-n-1] != t-15*(n+1) or not active.inside(t-15, prices[i-1, 3]):
            continue
        v = float(ranges[i-n-1:i-1].mean())
        if v <= 0 or upper.at(t)-lower.at(t) <= v:
            continue
        bottom = low <= lower.at(t) + DESIGN["tolerance"]*v
        top = high >= upper.at(t) - DESIGN["tolerance"]*v
        if bottom == top:
            continue
        side, edge = ("LONG", lower) if bottom else ("SHORT", upper)
        if (side, edge) not in seen:
            seen.add((side, edge))
            yield t, side, active, v


def confirmation(t, side, channel, v, ends, candles):
    """Wait for a rejection, then a separate close past its extreme. Missing is not a pass."""
    start = int(np.searchsorted(ends, t, side="right"))
    long = side == "LONG"
    extreme = rejection = None
    limit = DESIGN["rejection_bars"]
    for step in range(1, limit + DESIGN["break_bars"] + 1):
        i = start + step - 1
        at = t + 5*step
        if i >= len(ends) or ends[i] != at:
            return "GAP", at, rejection
        op, high, low, close = candles[i]
        if not channel.inside(at, close):
            return "OUTSIDE", at, rejection
        if rejection is not None:
            if (close > extreme if long else close < extreme):
                return "CONFIRMED", at, rejection
            if at == rejection + 5*DESIGN["break_bars"]:
                return "NO_BREAK", at, rejection
        else:
            body = close-op if long else op-close
            wick = op-low if long else high-op
            distance = low-channel.lower.at(at) if long else channel.upper.at(at)-high
            if distance <= DESIGN["tolerance"]*v and 0 < body <= wick + 1e-10:
                rejection = at
                extreme = high if long else low
            elif step == limit:
                return "NO_REJECTION", at, None
    raise AssertionError("unreachable confirmation state")


def movement(times, prices, at, side, v):
    """First favorable vs adverse move. Never inspect later bars after a gap or a tie."""
    if v <= 0 or side not in SIDES:
        raise ValueError("invalid direction or scale")
    i = int(np.searchsorted(times, at))
    ref = None
    for j in range(i, len(times)):
        t = at + j-i
        if times[j] != t:
            return dict(score=None, end=t, reason="GAP", reference=ref)
        op, high, low, _ = prices[j]
        if ref is None:
            ref = float(op)
        # Open precedes either intraminute extreme. Do not infer the order of high and low.
        up, down = ref+v, ref-v
        if op >= up - 1e-10 or op <= down + 1e-10:
            rise = op >= up - 1e-10
        else:
            rise, fall = high >= up - 1e-10, low <= down + 1e-10
            if rise and fall:
                return dict(score=None, end=t+1, reason="AMBIGUOUS", reference=ref)
            if not rise and not fall:
                continue
        favorable = bool(rise) == (side == "LONG")
        return dict(score=1 if favorable else -1, end=t+1,
                    reason="FAVORABLE" if favorable else "ADVERSE", reference=ref)
    return dict(score=None, end=at+len(times)-i, reason="END", reference=ref)


def scan(times, prices):
    """One unchanging contact list for both decisions. Outcomes never supply a pivot."""
    h1 = frames(times, prices, 60)
    m15 = frames(times, prices, 15)
    m5 = frames(times, prices, 5)
    rows = []
    for t, side, channel, v in contacts(*m15, confirmed(*h1)):
        state, at, rejected = confirmation(t, side, channel, v, *m5)
        touch = movement(times, prices, t, side, v)
        if state == "CONFIRMED":
            wait = movement(times, prices, at, side, v)
        else:
            wait = dict(score=None if state == "GAP" else 0, end=at, reason=state, reference=None)
        rows.append(dict(start=t, end=max(touch["end"], wait["end"]), side=side,
                         trend=channel.trend, lower=vars(channel.lower), upper=vars(channel.upper),
                         low_at_contact=channel.lower.at(t), high_at_contact=channel.upper.at(t),
                         scale=v, rejected_at=rejected, decision_at=at, state=state,
                         touch=touch, wait=wait))
    return rows, dict(m1=len(times), m5=len(m5[0]), m15=len(m15[0]), h1=len(h1[0]))


def separated(rows):
    latest = -1
    for row in rows:
        if row["start"] > latest:
            yield row
        latest = max(latest, row["end"])


def joint(row):
    return row["touch"]["score"] is not None and row["wait"]["score"] is not None


def rate(scores):
    return sum(n > 0 for n in scores)/len(scores) if scores else None


def metrics(rows):
    common = [r for r in rows if joint(r)]
    confirmed_rows = [r for r in common if r["state"] == "CONFIRMED"]
    touch = [r["touch"]["score"] for r in common]
    wait = [r["wait"]["score"] for r in confirmed_rows]
    return dict(representatives=len(rows), paired=len(common), confirmed=len(wait),
                coverage=len(common)/len(rows) if rows else None,
                touch_rate=rate(touch), wait_rate=rate(wait), touch_score=sum(touch),
                wait_score=sum(wait), improvement=sum(wait)-sum(touch),
                mean_change=(sum(wait)-sum(touch))/len(common) if common else None,
                confirmed_sides=dict(Counter(r["side"] for r in confirmed_rows)),
                touch_on_confirmed=rate([r["touch"]["score"] for r in confirmed_rows]),
                median_v=median(r["scale"] for r in common) if common else None,
                median_wait_minutes=median(r["decision_at"]-r["start"] for r in confirmed_rows)
                if confirmed_rows else None)


def weekly_interval(rows):
    # Resample whole UTC weeks so multiple nearby contacts are not treated as iid.
    weeks = defaultdict(list)
    for r in rows:
        if joint(r):
            key = datetime.fromtimestamp(r["start"] * 60, UTC).strftime("%G-W%V")
            weeks[key].append(r["wait"]["score"] - r["touch"]["score"])
    if len(weeks) < 2:
        return dict(weeks=len(weeks), lower=None, upper=None)
    nums, counts = np.array([(sum(x), len(x)) for x in weeks.values()]).T
    rng = np.random.default_rng(DESIGN["seed"])
    samples = rng.integers(0, len(weeks), (DESIGN["draws"], len(weeks)))
    deltas = nums[samples].sum(axis=1)/counts[samples].sum(axis=1)
    low, high = np.quantile(deltas, [0.025, 0.975])
    return dict(weeks=len(weeks), lower=float(low), upper=float(high))


def summarize(rows):
    selected = list(separated(rows))
    return dict(raw=len(rows), raw_confirmed=sum(r["state"] == "CONFIRMED" for r in rows),
                overlap_removed=len(rows)-len(selected), **metrics(selected),
                states=dict(Counter(r["state"] for r in selected)),
                reasons={k: dict(Counter(r[k]["reason"] for r in selected)) for k in ("touch", "wait")},
                by_side={s: metrics([r for r in selected if r["side"] == s]) for s in SIDES},
                by_trend={s: metrics([r for r in selected if r["trend"] == s]) for s in TRENDS},
                interval=weekly_interval(selected))


def verdict(blocks, pooled):
    if any(b["confirmed"] < DESIGN["min_pairs"] or set(b["confirmed_sides"]) != set(SIDES)
           or (b["coverage"] or 0) < DESIGN["min_coverage"] for b in blocks):
        return "INSUFFICIENT_EVIDENCE"
    lower = pooled["interval"]["lower"]
    if lower is None or lower <= 0 or any(b["wait_score"] <= 0 or b["improvement"] <= 0
                                          for b in blocks):
        return "STOP_NO_STABLE_IMPROVEMENT"
    return "INDEPENDENT_RESEARCH_ONLY"
