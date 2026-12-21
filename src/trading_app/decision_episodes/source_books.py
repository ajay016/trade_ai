"""R2. Playbook clocks on closed gold bars. See docs/p1_source_audit.md for adaptations."""
from bisect import bisect_right
from itertools import groupby
from math import ceil

from . import source_entries as e, source_frames as tf

BOOKS = (*sorted(e.BOOKS), "HUNT_close", "TRAP_line")
SWING = tuple(k + "_H1" for k in BOOKS if k != "BOX")


def allowed(name, at, swing):
    return swing or e.window(name, at)


def atr_pads(bars):
    """Quarter Wilder ATR(14) in integer points, rounded away from sweep."""
    value = 0
    for i, (a, b) in enumerate(zip(bars, bars[1:]), 1):
        tr = max(b["high"], a["close"]) - min(b["low"], a["close"])
        value = value + tr if i <= 14 else (13 * value + tr) / 14
        if i == 14:
            value /= 14
        if i >= 14:
            yield b["end"], max(1, ceil(value / 4))


def ema_signs(bars):
    """Seed once, then carry the EMA rather than restarting at every mother."""
    if len(bars) < 20:
        return
    mean = sum(x["close"] for x in bars[:20]) / 20
    for i, b in enumerate(bars[19:]):
        if i:
            mean += (b["close"] - mean) * 2 / 21
        yield b["end"], (b["close"] > mean) - (b["close"] < mean)


def sniper(bars, i, trend, swing=False):
    mother, baby = bars[i-1:i+1]
    if not (trend and allowed("SNIPER", mother["start"], swing)
            and mother["low"] < baby["low"] <= baby["high"] < mother["high"]
            and baby["volume"] < mother["volume"]
            and (e.strong(mother, e.BUY) or e.strong(mother, e.SELL))
            and 5*(mother["high"]-mother["low"]) <=
            sum(b["high"]-b["low"] for b in bars[i-11:i-1])):
        return
    side = e.side_of(trend)
    for j in range(i+1, len(bars)):
        b = bars[j]
        if b["start"] != bars[j-1]["end"] or not allowed("SNIPER", b["end"], swing):
            return
        if mother["low"] <= b["close"] <= mother["high"]:
            continue
        # The first outside close spends the setup even if volume is poor.
        if (trend*(b["close"]-e.favorable(mother, side)) > 0 and e.strong(b, side)
                and e.active(b, bars[j-10:j])):
            yield e.idea("SNIPER", b, side, e.adverse(baby, side), mother=mother,
                         baby=baby, trend=trend)
        return


def retest(bars, i, resistance, swing=False):
    b = bars[i]
    lines = [v for v, n in resistance.items()
             if n in (2, 3) and bars[i-1]["close"] <= v < b["close"]]
    if not lines or not e.strong(b, e.BUY):
        return
    line = max(lines)
    book = allowed("TRAP", b["start"], swing) and e.active(b, bars[i-20:i])
    video = not swing
    for j in range(i+1, len(bars)):
        c, prev = bars[j], bars[j-1]
        if c["start"] != prev["end"] or c["close"] < line:
            return
        book = book and allowed("TRAP", c["end"], swing)
        if not (book or video):
            return
        if c["low"] > line:
            continue
        if c["close"] > line and 0 < c["close"]-c["open"] <= c["open"]-c["low"]:
            info = dict(line=line, breakout=b["end"], visits=resistance[line])
            if video:
                yield e.idea("V13_line", c, e.BUY, line, **info)
                video = False
            if (book and j > i+1 and prev["volume"] < b["volume"]
                    and c["volume"] > prev["volume"]):
                for name, anchor in (("TRAP", c["low"]), ("TRAP_line", line)):
                    yield e.idea(name, c, e.BUY, anchor, **info)
                return


def reversals(bars, i, support, resistance, pad, swing):
    c, prev = bars[i], bars[i-1]
    o, h, l, close = (c[k] for k in ("open", "high", "low", "close"))
    if l == h:
        return
    nxt = bars[i+1] if i+1 < len(bars) and bars[i+1]["start"] == c["end"] else None
    wait = tf.HOUR if swing else e.FIVE
    active = e.active(c, bars[i-20:i])
    lower, body = min(o, close)-l, abs(close-o)
    lines = [v for v in support if l < v < close and prev["close"] >= v]
    if lines and lower >= 3*body and body and 3*lower >= 2*(h-l):
        if not swing:
            yield e.idea("V12_pin", c, e.BUY, l, wait="high", line=max(lines))
        if active and allowed("PIN", c["start"], swing):
            yield e.idea("PIN", c, e.BUY, l, wait="high", wait_ms=wait, line=max(lines))
    swept = [v for v in lines if v < o]
    if (swept and active and 5*lower >= 3*(h-l) and allowed("HUNT_ATR", c["start"], swing)):
        info = dict(line=max(swept), pad=pad, sweep=c["end"])
        yield e.idea("HUNT_ATR", c, e.BUY, l, wait="green_high", wait_ms=wait, **info)
        if nxt and nxt["low"] >= l and nxt["close"] > max(h, nxt["open"]):
            yield e.idea("HUNT_close", nxt, e.BUY, l, **info)
    red = prev["open"]-prev["close"]
    hit = [v for v in support if min(l, prev["low"]) <= v < close]
    if (hit and 0 < 2*red <= close-o and o <= prev["close"] and close >= prev["open"]
            and prev["close"] < bars[i-4]["close"] and active and allowed("KING", c["start"], swing)):
        yield e.idea("KING", c, e.BUY, l, wait="high", wait_ms=wait, line=max(hit), red=prev["end"])
    if swing:
        return
    # The separate four-pattern book never specifies the activity/clock filters above.
    equal = [v for v in lines if support[v] >= 2]
    if equal:
        yield e.idea("HUNT_equal", c, e.BUY, l, line=max(equal))
    level = prev["close"]//5000*5000
    if l < level < close:
        yield e.idea("HUNT_round", c, e.BUY, l, pad=2 if (l-1) % 100 == 0 else 1, line=level)
    if not nxt:
        return
    for side, levels, rule in ((e.BUY, support, "HUNT_support"), (e.SELL, resistance, "HUNT_resistance")):
        s = e.SIGN[side]
        tip = e.adverse(c, side)
        wick = min(s*o, s*close) - s*tip
        matches = [v for v, n in levels.items() if n >= 2 and s*(prev["close"]-v) >= 0
                   and s*(v-tip) > 0 and s*(nxt["close"]-v) > 0 and (side == e.BUY or close < v)]
        # p3 requires a green follow-up. p6 says another close below, not necessarily red.
        if (matches and wick >= max(1, body) and s*(e.adverse(nxt, side)-tip) >= 0
                and (side == e.SELL or nxt["close"] > nxt["open"])):
            yield e.idea(rule, nxt, side, tip, line=max(matches, key=lambda v: s*v), sweep=c["end"])


def scan(bars, higher, daily, *, swing=False):
    """Use only levels already confirmed before the trigger and trend before mother."""
    ends = [x["end"] for x in higher]
    trends = dict(ema_signs(higher))
    pads = dict(atr_pads(bars))
    for i in range(20, len(bars)):
        t = bars[i]["start"]
        j = bisect_right(ends, t)
        prior = higher[max(0, j-32):j] if swing else e.recent(higher, j)
        if not prior:
            continue
        day = daily.get(t)
        # Never reuse a stale daily snapshot if yesterday failed verification.
        if (swing and prior[-1] != day) or (not swing and ends[j-1] != t//tf.M15*tf.M15):
            continue
        tolerance = sum(x["high"]-x["low"] for x in bars[i-20:i])//200
        lower, upper = (e.levels(prior, k, day, tolerance) for k in ("low", "high"))
        k = bisect_right(ends, bars[i-1]["start"])
        trend = trends.get(ends[k-1]) if k else None
        if bars[i-1]["end"] == t and (swing or ends[k-1] == bars[i-1]["start"]//tf.M15*tf.M15):
            yield from sniper(bars, i, trend, swing)
        if bars[i-1]["end"] == t:
            yield from retest(bars, i, upper, swing)
            yield from reversals(bars, i, lower, upper, pads[bars[i]["end"]], swing)


def opening(first, after):
    """V26: don't spend the valid gap on an unconfirmed first touch."""
    gap = None
    touch = None
    for i, c in enumerate(after):
        if not c:
            return
        if gap is None:
            if i < 2:
                continue
            a, b = after[i-2:i]
            for side, s in e.SIGN.items():
                far, near = e.favorable(a, side), e.adverse(c, side)
                edge = e.favorable(first, side)
                if (s*(a["close"]-edge) <= 0 < s*(b["close"]-edge)
                        and s*(near-far) > 0 and s*(b["close"]-b["open"]) > 0):
                    gap = side, s, far, near, c["end"]
                    break
            continue
        side, s, far, near, formed = gap
        if s*(c["close"]-far) < 0:
            return
        contact = s*(e.adverse(c, side)-near) <= 0 <= s*(e.favorable(c, side)-far)
        if not contact:
            if touch:
                return
            continue
        touch = touch or c["end"]
        prev = after[i-1]
        if (s*(prev["open"]-prev["close"]) > 0 and s*(c["open"]-prev["close"]) <= 0
                and s*(c["close"]-prev["open"]) >= 0 and s*(c["close"]-c["open"]) > 0):
            yield e.idea("V26_open", c, side, e.adverse(c, side), gap=[far, near],
                         touch=touch, formed=formed, opening=first["end"])
            return


def timed(minutes, fives):
    for _, rows in groupby(fives, lambda b: (b["start"]+330*e.MIN)//e.DAY):
        by_start = {e.india(c["start"]): c for c in rows}
        if 555 in by_start:
            first = by_start[555]
            yield from opening(first, [minutes.get(first["end"]+k*e.MIN) for k in range(370)])
        if not all(m in by_start for m in range(750, 860, 5)):
            continue
        box = [by_start[m] for m in range(750, 855, 5)]
        low, high = min(c["low"] for c in box), max(c["high"] for c in box)
        if high-low >= 1500 or not low <= by_start[855]["close"] <= high:
            continue
        side = None
        for m in range(860, 900, 5):
            c = by_start.get(m)
            if not c:
                break
            if not side:
                if low <= c["close"] <= high:
                    continue
                side = e.BUY if c["close"] > high else e.SELL
                history = [by_start[t] for t in range(m-100, m, 5)]
                if not e.strong(c, side) or not e.active(c, history):
                    break
                line, broken = (high if side == e.BUY else low), c["end"]
            elif e.SIGN[side]*(c["close"]-line) < 0:
                break
            elif (e.SIGN[side]*(e.adverse(c, side)-line) <= 0 < e.SIGN[side]*(c["close"]-line)
                  and e.SIGN[side]*(c["close"]-c["open"]) > 0 and e.window("BOX", c["end"])):
                yield e.idea("BOX", c, side, line, breakout=broken)
                break
