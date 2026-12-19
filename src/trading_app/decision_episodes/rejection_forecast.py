"""O2: causal repeated-level features and one matched 60-minute comparison."""

from datetime import UTC, datetime, timedelta

import numpy as np

from . import sweep_forecast as study
from .chart_features import Bar, ChartState
from .strategy_shapes import EVENT_FIELDS, FAMILIES, STAGES, Levels, Side, scale

COLUMNS = study.BASIC + (
    "third_visit", "spacing_m15", "last_bounce", "bounce_change", "approach_speed",
    "high_change", "low_change", "breach", "contact_wick", "close_clearance", "delay_m5",
)
M5 = timedelta(minutes=5)
S04 = FAMILIES.index("S04")


def contact_features(m15, visits, side, past, bar, event):
    """Freeze all prior-visit measurements at first contact, not at the later trigger."""
    if len(visits) != event.visits or len(visits) < 2:
        raise ValueError("missing separated level visits")
    first = m15.ordinal + 1 - len(m15.bars)

    def strength(pivot):
        i = pivot.ordinal - first
        if i < 0 or i + 2 >= len(m15.bars) or m15.bars[i+2].end > bar.start:
            raise ValueError("pivot confirmation unavailable at touch")
        return max(side.s * (m15.bars[j].close - pivot.price)
                   for j in (i + 1, i + 2)) / pivot.confirmation_scale

    previous, latest = map(strength, visits[-2:])
    early, recent = past[-6:-3], past[-3:]
    v, sign = event.v, side.s
    # Reflect high/low first, then compare the two pre-contact blocks.
    high = max(map(side.high, recent)) - max(map(side.high, early))
    low = min(map(side.low, recent)) - min(map(side.low, early))
    approach = sign * (past[-4].close - past[-1].close) / (3 * v)
    wick = min(sign * bar.open, sign * bar.close) - side.low(bar)
    return (len(visits) == 2, event.spacing, latest, latest - previous,
            approach, high / v, low / v, wick / v)


def confirmed_features(past, bar, side, event, contact, current_scale):
    """The basic controls use confirmation time; the rejection distances use touch ATR."""
    sign, close = side.s, bar.close
    delay = event.age(int(bar.end.timestamp()))
    if delay not in (0, 1, 2):
        raise ValueError("invalid S04 confirmation delay")
    path = past[len(past)-delay:] + [bar]
    penetration = max(0, sign * event.level - min(map(side.low, path)))
    basic = (sign, np.log(current_scale), sign * (close - past[-3].close) / current_scale,
             sign * (close - past[-12].close) / current_scale,
             sign * (close - bar.open) / current_scale)
    return (*basic, *contact[:-1], penetration / event.v, contact[-1],
            sign * (close - event.level) / event.v, delay)


class RejectionStream:
    """Mirror Phase 1 using only completed M5 prices from the bound archive."""

    def __init__(self, tick):
        self.m5, self.m15 = ChartState(tick), ChartState(tick)
        self.levels = Levels()
        self.sides = (Side(1), Side(-1))
        self.contacts = {}

    def push(self, bar):
        if self.m5.bars and self.m5.bars[-1].end != bar.start:
            # A missing five-minute bucket also breaks any pending M15 touch.
            self.__init__(self.m5.tick_size)
        past, v = list(self.m5.bars), scale(self.m5)
        now = int(bar.end.timestamp())
        found = []
        if v is not None:
            for side, kind in zip(self.sides, ("LOW", "HIGH"), strict=True):
                level, visits = self.levels.nearest_with_visits(self.m15, kind, past[-1].close)
                side.step(bar, past, v, None, level)
                event = side.events.get("S04")
                if event is None:
                    continue
                if event.origin == now:
                    self.contacts[side.s] = contact_features(
                        self.m15, visits, side, past, bar, event)
                if event.stage == "CONFIRMED":
                    features = confirmed_features(past, bar, side, event, self.contacts[side.s], v)
                    hour = past[-11:] + [bar]
                    trailing = (0, max(p.high for p in hour) - bar.close,
                                bar.close - min(p.low for p in hour))
                    found.append((features, trailing, event))

        # A pivot confirmed by this very close cannot have been known at its open.
        self.m5.push(bar)
        if now % 900 == 0 and len(self.m5.bars) >= 3:
            a, b, c = list(self.m5.bars)[-3:]
            self.m15.push(Bar(a.start, c.end, a.open, max(a.high, b.high, c.high),
                              min(a.low, b.low, c.low), c.close, 0, 0))
            self.levels.update(self.m15)
        return found


def replay(data, tick):
    """Detector parity is a check, never an input or a price answer."""
    stream = RejectionStream(tick)
    times = data["time_utc_s"]
    events = []
    for i, (stamp, prices) in enumerate(zip(times, data["ohlc"], strict=True)):
        end = datetime.fromtimestamp(int(stamp), UTC)
        # Neither S04 nor our predictors consume volume or spread.
        for features, trailing, event in stream.push(Bar(end-M5, end, *map(float, prices), 0, 0)):
            events.append((i, features, trailing, event.origin, event.level, event.visits))

    expected = np.argwhere(data["tags"][:, :, S04] == STAGES.index("CONFIRMED"))
    actual = [(i, int(x[0] < 0)) for i, x, *_ in events]
    if not events or not np.array_equal(actual, expected):
        raise ValueError("S04 confirmation replay disagrees with archive")
    idx, x, trailing, origin, level, counts = map(np.asarray, zip(*events, strict=True))
    side = expected[:, 1]
    trace = data["trace"][idx, side, S04]
    visits = data["event_fields"][idx, side, EVENT_FIELDS.index("touch_prior_visits")]
    if (not np.array_equal(origin, trace[:, 0]) or not np.array_equal(level, trace[:, 1])
            or not np.array_equal(visits, counts) or not np.isfinite(x).all()):
        raise ValueError("S04 touch history mismatch")
    return dict(index=idx, time=times[idx], x=x, roles=data["roles"][idx],
                trailing=trailing, origin=origin, level=level, visits=counts)


def compare(events, kept, y, valid, reason):
    result, rows = study.evaluate(events, kept, y, valid, reason, columns=COLUMNS)
    if rows:
        selected = (kept == 3).any(axis=1) & valid
        third = events["visits"][selected] == 2
        # Report both strata, never select a model or change the gate on either.
        for name, mask in (("third", third), ("later", ~third)):
            if mask.any():
                result["groups"][name] = study.measures({k: v[mask] for k, v in rows.items()})
        rows.update({key: events[key][selected] for key in ("origin", "level", "visits", "x")})
    return result, rows
