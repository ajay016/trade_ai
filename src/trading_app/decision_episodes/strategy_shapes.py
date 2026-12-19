"""Batch 1: causal chart measurements and separate, fallible review tags.

No future bar or outcome input. Reflect the price axis for SHORT so that up
always means favorable inside the state machines. Output prices remain native.
"""

from collections import deque
from dataclasses import dataclass
from math import nan

from .chart_features import FRAMES, Bar, ChartState, FrameAggregator
from .setup_states import ConfirmedLevel, cluster_levels

FAMILIES = ("S01", "S02", "S03", "S04")
SIDES = ("LONG", "SHORT")
STAGES = ("UNKNOWN", "ABSENT", "FORMING", "RETEST", "CONFIRMED", "FAILED", "EXPIRED")
END = {"CONFIRMED", "FAILED", "EXPIRED"}
FRAME_FIELDS = (
    "body_atr", "upper_wick_atr", "lower_wick_atr", "wick_body_upper", "wick_body_lower",
    "move3_atr", "tick_ratio", "high_dist_atr", "low_dist_atr", "high_age", "low_age",
    "high_spacing", "low_spacing", "high_slope_atr", "low_slope_atr",
    "observed_tr_count", "body_fraction", "move3_fraction",
)
COMMON = tuple(f"{f}.{key}" for f in FRAMES for key in FRAME_FIELDS)
UNGATED = (
    "rolling12_breach_atr", "rolling12_close_atr", "rolling3_break_atr",
    "three_bar_clearance_atr", "opposite_distance_atr", "opposite_age",
    "resistance_atr", "support_atr", "resistance_visits", "support_visits",
    "rejection_wick_atr",
)
# These measurements depend on the heuristic episode boundaries. Keep
# them out of the recognition matrix, including their missingness masks.
EVENT_FIELDS = (
    "breach_atr", "recovery_atr", "recovery_bars",
    "shift_distance_atr", "shift_body_atr", "shift_delay",
    "break_body_atr", "break_tick_ratio", "retest_depth_atr", "retest_tick_ratio",
    "trigger_tick_ratio", "break_prior_visits", "touch_prior_visits", "touch_spacing",
    "touch_distance_atr", "gap_separation_atr", "block_body_atr",
) + tuple(f"{kind}_{k}" for kind in ("gap", "block")
          for k in ("width_atr", "distance_atr", "age", "fill"))
MEASURES = UNGATED + EVENT_FIELDS
TRACE = ("origin_utc_s", "level", "zone_low", "zone_high", "zone_known_utc_s")


def scale(chart):
    """Average observed true range. Missing warmup stays missing."""
    return max(sum(chart.tr) / 20, chart.tick_size) if len(chart.tr) == 20 else None


def describe(chart):
    bars = list(chart.bars)
    b = bars[-1]
    body = b.close - b.open
    wick = (b.high - max(b.open, b.close), min(b.open, b.close) - b.low)
    v = scale(chart)
    total = sum(x.tick_volume for x in bars[-21:-1]) if v else 0
    out = [x / v if v else nan for x in (body, *wick)]
    out += [x / max(abs(body), chart.tick_size) for x in wick]
    out += [(b.close - bars[-4].close) / v if v else nan,
            20 * b.tick_volume / total if total else nan]
    # ChartState only emits a pivot after the two right-hand candles close.
    points = [chart.pivots[2, kind] for kind in ("HIGH", "LOW")]
    out += [(p[-1].price - b.close) / v if p and v else nan for p in points]
    out += [chart.ordinal - p[-1].ordinal if p else nan for p in points]
    out += [p[-1].ordinal - p[-2].ordinal if len(p) >= 2 else nan for p in points]
    out += [(p[-1].price - p[-3].price) / (p[-1].ordinal - p[-3].ordinal) / v
            if len(p) >= 3 and v else nan for p in points]
    # Short sessions can lack 20 contiguous H1 bars. Keep real shorter
    # context without substituting an unannounced shorter ATR.
    out += [len(chart.tr), body / b.open,
            b.close / bars[-4].close - 1 if len(bars) >= 4 else nan]
    return out


@dataclass(frozen=True)
class Level:
    price: float
    visits: int
    spacing: int
    departed: bool


class Levels:
    """Confirmed turning points only, with distinct visits and no retroactive pivots."""

    def __init__(self):
        self.points = {"HIGH": deque(maxlen=20), "LOW": deque(maxlen=20)}

    def update(self, chart):
        v = scale(chart)
        for kind, items in self.points.items():
            pivots = chart.pivots[2, kind]
            if v and pivots and pivots[-1].ordinal == chart.ordinal - 2:
                p = pivots[-1]
                items.append(ConfirmedLevel(p.ordinal, p.price, v))
            while items and items[0].ordinal < chart.ordinal - 60:
                items.popleft()

    def nearest(self, chart, kind, price):
        return self.nearest_with_visits(chart, kind, price)[0]

    def nearest_with_visits(self, chart, kind, price):
        """Return the original level and the exact separated pivots it counted."""
        points = self.points[kind]
        if not points:
            return None, ()
        zones = cluster_levels(list(points))
        center = min(zones, key=lambda z: abs(z["center"] - price))["center"]
        # For a new touch, the market must have left the level on a previous
        # completed candle. A string of candles sitting there counts only once.
        direction = 1 if kind == "LOW" else -1
        visits, last = [], None
        bars = list(chart.bars)

        first = chart.ordinal + 1 - len(bars)

        def departed(a, b):
            return any(direction * (bars[i - first].close - center)
                       >= 0.75 * a.confirmation_scale for i in range(a.ordinal + 1, b))

        for p in points:
            if abs(center - p.price) > 0.25 * p.confirmation_scale:
                continue
            if last is None or (p.ordinal - last.ordinal >= 3 and departed(last, p.ordinal)):
                visits.append(p)
                last = p
        if last is None:
            return None, ()
        spacing = chart.ordinal + 1 - last.ordinal
        left = spacing >= 3 and departed(last, chart.ordinal + 1)
        return Level(center, len(visits), spacing, left), tuple(visits)


@dataclass
class Event:
    origin: int
    level: float
    v: float
    stage: str = "FORMING"
    zone: tuple | None = None
    known: int = 0
    fill: float = 0.0
    tested: bool = False
    visits: int = 0
    spacing: int = 0
    body: float = nan
    activity: float = nan
    retest_activity: float = nan
    depth: float = nan

    def age(self, now):
        return (now - self.origin) // 300


class Side:
    """One independent path per family. S02 and S03 share a sweep, not a vote."""

    def __init__(self, sign):
        self.s = sign
        self.events = {}
        self.reclaimed = self.shifted = None
        self.breach = self.edge = self.shift_body = nan
        self.touch_lock = None

    def low(self, b):
        return b.low if self.s == 1 else -b.high

    def high(self, b):
        return b.high if self.s == 1 else -b.low

    def _breakout(self, now, b, prev, level, v, ratio, x):
        e = self.events.get("S01")
        close = self.s * b.close
        if e is None and level and self.s * prev.close <= self.s * level.price < close:
            e = Event(now, level.price, v, visits=level.visits, activity=ratio,
                      body=self.s * (b.close - b.open) / v)
            self.events["S01"] = e
        if e is None:
            return
        if e.age(now):
            offset = self.low(b) - self.s * e.level
            e.depth = offset / e.v
            if e.age(now) > 6:
                e.stage = "EXPIRED"
            elif close < self.s * e.level:
                e.stage = "FAILED"
            elif offset <= 0.25 * e.v or e.tested:
                if not e.tested:
                    e.tested, e.retest_activity = True, ratio
                e.stage = "RETEST"
                if close > max(self.s * e.level, self.s * b.open):
                    e.stage = "CONFIRMED"
                    x["trigger_tick_ratio"] = ratio
        x.update(break_body_atr=e.body, break_tick_ratio=e.activity,
                 break_prior_visits=e.visits, retest_depth_atr=e.depth,
                 retest_tick_ratio=e.retest_activity)

    def _touch(self, now, b, level, v, x):
        e = self.events.get("S04")
        if self.touch_lock:
            stamp, locked, unit = self.touch_lock
            if level and abs(level.price - locked) > max(unit, v):
                self.touch_lock = None
            elif now - stamp >= 3 * 300 and self.s * (b.close - locked) >= 0.75 * unit:
                # Release only for the next candle, not this same departure.
                self.touch_lock = None
                if e is None:
                    return
        if e is None and level:
            distance = (self.low(b) - self.s * level.price) / v
            x.update(touch_prior_visits=level.visits, touch_spacing=level.spacing,
                     touch_distance_atr=distance)
            if (not self.touch_lock and level.departed and level.visits >= 2
                    and abs(distance) <= 0.5
                    and self.high(b) >= self.s * level.price - 0.25 * v):
                e = Event(now, level.price, v, visits=level.visits, spacing=level.spacing)
                self.events["S04"] = e
                self.touch_lock = (now, level.price, v)
        if e is None:
            return
        close, base = self.s * b.close, self.s * e.level
        x.update(touch_prior_visits=e.visits, touch_spacing=e.spacing,
                 touch_distance_atr=(self.low(b) - base) / e.v)
        if close < base - 0.5 * e.v:
            e.stage = "FAILED"
        elif close > max(self.s * b.open, base):
            e.stage = "CONFIRMED"
        elif e.age(now) >= 2:
            e.stage = "EXPIRED"

    def _return(self, e, now, b, name, x):
        lo, hi = e.zone
        close = self.s * b.close
        # The creation candle cannot retest a zone it has just defined.
        if now > e.known:
            e.fill = max(e.fill, min(1.0, (hi - self.low(b)) / (hi - lo)))
            if close < lo:
                e.stage = "FAILED"
            elif self.low(b) <= hi and self.high(b) >= lo:
                e.tested = True
                e.stage = "RETEST"
            if e.stage != "FAILED" and e.tested and close > max(hi, self.s * b.open):
                e.stage = "CONFIRMED"
            elif e.stage not in END and now - e.known >= 6 * 300:
                e.stage = "EXPIRED"
        x.update({name + "_width_atr": (hi - lo) / e.v,
                  name + "_distance_atr": (close - hi) / e.v,
                  name + "_age": (now - e.known) // 300, name + "_fill": e.fill})

    def _sweep(self, now, b, past, v, x):
        events = self.events
        close = self.s * b.close
        if "S02" not in events and "S03" not in events:
            support = min(self.low(p) for p in past[-12:])
            x["breach_atr"] = max(0, support - self.low(b)) / v
            x["recovery_atr"] = (close - support) / v
            if self.low(b) >= support:
                return
            self.reclaimed = self.shifted = None
            self.shift_body = nan
            self.breach = 0.0
            self.edge = max(self.high(p) for p in past[-3:])
            for family in ("S02", "S03"):
                events[family] = Event(now, self.s * support, v)
        seed = events.get("S02") or events["S03"]
        level, v = self.s * seed.level, seed.v
        if self.reclaimed is None:
            self.breach = max(self.breach, (level - self.low(b)) / v)
            if close > level:
                self.reclaimed = now
        if self.reclaimed is not None:
            x["recovery_bars"] = seed.age(self.reclaimed)
            if (self.shifted is None and now > self.reclaimed
                    and self.s * past[-1].close <= self.edge < close
                    and close > self.s * b.open):
                self.shifted = now
                self.shift_body = (close - self.s * b.open) / v
                # Freeze the last opposite candle BEFORE the observed shift.
                opposite = next((p for p in reversed(past[-5:])
                                 if self.s * (p.close - p.open) < 0), None)
                block = events["S03"]
                if opposite:
                    x["block_body_atr"] = abs(opposite.close - opposite.open) / v
                    block.zone = (self.low(opposite), self.high(opposite))
                    block.known = now
                else:
                    block.stage = "FAILED"
        x.update(breach_atr=self.breach, recovery_atr=(close - level) / v,
                 shift_distance_atr=(close - self.edge) / v, shift_body_atr=self.shift_body)
        if self.shifted is not None:
            x["shift_delay"] = (self.shifted - self.reclaimed) // 300
        for family, name in (("S02", "gap"), ("S03", "block")):
            e = events.get(family)
            if not e:
                continue
            if self.reclaimed is None and e.age(now) >= 3:
                e.stage = "EXPIRED"
            elif self.reclaimed is not None and close < level:
                e.stage = "FAILED"
            elif (self.shifted is None and self.reclaimed is not None
                  and now - self.reclaimed >= 5 * 300):
                e.stage = "EXPIRED"
            elif family == "S02" and self.shifted is not None and now == self.shifted + 300:
                # The third candle must close before its low is observable.
                lo, hi = self.high(past[-2]), self.low(b)
                x["gap_separation_atr"] = (hi - lo) / v
                if hi > lo:
                    e.zone, e.known = (lo, hi), now
                else:
                    e.stage = "FAILED"
            if e.zone and e.stage not in END:
                self._return(e, now, b, name, x)

    def step(self, b, past, v, resistance, support):
        now = int(b.end.timestamp())
        self.events = {k: e for k, e in self.events.items() if e.stage not in END}
        x = dict.fromkeys(MEASURES, nan)
        if v is None:
            return x, ["UNKNOWN"] * 4, [[0, nan, nan, nan, 0]] * 4
        total = sum(p.tick_volume for p in past[-20:])
        ratio = 20 * b.tick_volume / total if total else nan
        # Ungated geometry survives even when the review rules miss a setup.
        # Negative clearance is overlap, not a missing value or a failed trade.
        edge = min(self.low(p) for p in past[-12:])
        x.update(rolling12_breach_atr=(edge - self.low(b)) / v,
                 rolling12_close_atr=(self.s * b.close - edge) / v,
                 rolling3_break_atr=(self.s * b.close - max(map(self.high, past[-3:]))) / v,
                 three_bar_clearance_atr=(self.low(b) - self.high(past[-2])) / v)
        for age, other in enumerate(reversed(past[-5:]), 1):
            if self.s * (other.close - other.open) < 0:
                x.update(opposite_distance_atr=(self.s * b.close - self.high(other)) / v,
                         opposite_age=age)
                break
        x["rejection_wick_atr"] = (min(self.s * b.close, self.s * b.open) - self.low(b)) / v
        if resistance:
            x.update(resistance_atr=(self.s * resistance.price - self.s * b.close) / v,
                     resistance_visits=resistance.visits)
        if support:
            x.update(support_atr=(self.s * b.close - self.s * support.price) / v,
                     support_visits=support.visits)
        self._breakout(now, b, past[-1], resistance, v, ratio, x)
        self._touch(now, b, support, v, x)
        self._sweep(now, b, past, v, x)
        tags, trace = [], []
        for family, context in zip(FAMILIES, (resistance, True, True, support), strict=True):
            e = self.events.get(family)
            if e is None:
                tags.append("ABSENT" if context else "UNKNOWN")
                trace.append([0, nan, nan, nan, 0])
            else:
                tags.append(e.stage)
                zone = sorted(self.s * z for z in e.zone) if e.zone else (nan, nan)
                trace.append([e.origin, e.level, *zone, e.known])
        return x, tags, trace


class ShapeStream:
    """One example per completed M5, with separate directional tracks.

    A level tested on this M5 must have been known at its *open*. Context
    measurements, on the other hand, may include candles closing now.
    """

    def __init__(self, tick):
        self.charts = {name: ChartState(tick) for name in FRAMES}
        self.frames = {name: FrameAggregator(n) for name, n in FRAMES.items()}
        self.levels = Levels()
        self.sides = [Side(1), Side(-1)]
        self.previous = None

    def push(self, minute: Bar):
        if self.previous and minute.start < self.previous:
            raise ValueError("duplicate or unordered input")
        if self.previous and self.previous != minute.start:
            # Never bridge a missing minute or mistake a session jump for a gap pattern.
            self.__init__(self.charts["M5"].tick_size)
        self.previous = minute.end
        complete = {k: a.push(minute) for k, a in self.frames.items()}
        b = complete["M5"]
        if b:
            m5, m15 = self.charts["M5"], self.charts["M15"]
            past = list(m5.bars)
            v = scale(m5)
            high = self.levels.nearest(m15, "HIGH", past[-1].close) if past else None
            low = self.levels.nearest(m15, "LOW", past[-1].close) if past else None
            sides = [self.sides[0].step(b, past, v, high, low),
                     self.sides[1].step(b, past, v, low, high)]
        for name, candle in complete.items():
            if candle:
                self.charts[name].push(candle)
                if name == "M15":
                    self.levels.update(self.charts[name])
        if not b:
            return None
        features, ends = [], []
        for chart in self.charts.values():
            if chart.bars:
                ends.append(int(chart.bars[-1].end.timestamp()))
                features.extend(describe(chart))
            else:
                ends.append(0)
                features.extend([nan] * len(FRAME_FIELDS))
        return (int(b.end.timestamp()), [b.open, b.high, b.low, b.close], ends,
                features, [[x[k] for k in UNGATED] for x, _, _ in sides],
                [[x[k] for k in EVENT_FIELDS] for x, _, _ in sides],
                [[STAGES.index(tag) for tag in tags] for _, tags, _ in sides],
                [trace for _, _, trace in sides])
