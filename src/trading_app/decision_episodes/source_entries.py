"""P1 source cards. Closed, integer .01 bid candles; never use a bar's future extreme."""

from bisect import bisect_right
from itertools import groupby

import numpy as np

from . import daily_sweep as daily, entry_timing as timing, playbook, s05_channels, s05_stops
from .chart_features import FrameAggregator

MIN = 60_000
FIVE = 5 * MIN
DAY = 1440 * MIN
BUY, SELL = "LONG", "SHORT"
SIGN = timing.DIRECTIONS
RULES = (
    "TRAP", "V13_line", "PIN", "V12_pin", "HUNT_ATR", "KING", "SNIPER", "V18_inside",
    "HUNT_support", "HUNT_resistance", "HUNT_equal", "HUNT_round", "BOX", "V26_open",
    "V05_retest", "V21_high", "V01_stack", "V34_gap", "V27_return", "V27_V29_break",
    "V29_change", "V29_overlap", "V29_raid", "V24_retest", "V24_wick", "V24_gap",
    "V08_gap", "V10_block", "V11_context", "channel_touch", "channel_wait",
    "old_SNIPER", "old_HUNT_PIN", "old_SWEEP_SHIFT_GAP", "V02_box", "V06_wick_gap",
    "V15_hammer", "V16_engulf", "V17_star", "V17_engulf", "V22_second", "V23_pocket",
)
BOOKS = {"TRAP", "PIN", "HUNT_ATR", "KING", "SNIPER", "BOX"}


def bar(x):
    return dict(timing.candle([x], x.end), volume=x.tick_volume)


def frames(minutes, width):
    frame = FrameAggregator(width)
    return [b for m in minutes if (b := frame.push(m))]


def side_of(sign):
    return BUY if sign == 1 else SELL


def adverse(c, side):
    return c["low" if side == BUY else "high"]


def favorable(c, side):
    return c["high" if side == BUY else "low"]


def idea(rule, c, side, anchor, *, pad=1, wait=None, **context):
    # Store the reason for the price as well as the actual pre-fill stop.
    return dict(rule=rule, side=side, known=c["end"], formation=[c],
                anchor=anchor, pad=pad, stop=anchor-SIGN[side]*pad, wait=wait, context=context)


def india(at):
    return (at // MIN + 330) % 1440


def window(rule, at):
    m = india(at)
    if rule == "BOX":
        return 860 <= m < 900
    after = (840, 905) if rule == "HUNT_ATR" else (855, 900)
    return 570 <= m < 690 or after[0] <= m < after[1]


def strong(c, side):
    size = c["high"] - c["low"]
    return size > 0 and SIGN[side]*(c["close"]-c["open"])*5 >= 3*size


def active(c, prior):
    total = sum(b["volume"] for b in prior)
    return total > 0 and 2*len(prior)*c["volume"] >= 3*total


def pivots(rows, edge):
    sign = 1 if edge == "high" else -1
    return [c[edge] for i, c in enumerate(rows) if 2 <= i < len(rows)-2
            and all(sign*(c[edge]-p[edge]) > 0 for p in rows[i-2:i]+rows[i+1:i+3])]


def levels(rows, edge, previous, tolerance):
    # Each visit must be a separate confirmed pivot, not an adjacent wick.
    low = edge == "low"
    sign = 1 if low else -1
    swings = pivots(rows, edge)
    values = list(swings)
    if previous:
        values.append(previous[edge])
    return {v: sum(abs(v-u) <= tolerance for u in swings)
            for v in values if sign*(rows[-1]["close"]-v) >= 0}


def traps(bars, i, resistance):
    b = bars[i]
    if not strong(b, BUY):
        return
    # V13 itself does not give the volume setting. Keep its line stop
    # separate from the PDF's permitted wick stop and stricter filters.
    lines = [v for v, visits in resistance.items() if visits in (2, 3)
             and bars[i-1]["close"] <= v < b["close"]]
    if not lines:
        return
    line = max(lines)
    for j in range(i+1, min(len(bars), i+7)):
        c, prev = bars[j], bars[j-1]
        if prev["end"] != c["start"] or c["close"] < line:
            return

        if c["low"] > line:
            continue
        if c["close"] > line and 0 < c["close"]-c["open"] <= c["open"]-c["low"]:
            info = dict(line=line, breakout=b["end"], visits=resistance[line])
            yield idea("V13_line", c, BUY, line, **info)
            if (j > i+1 and active(b, bars[i-20:i]) and prev["volume"] < b["volume"]
                    and c["volume"] > prev["volume"] and window("TRAP", b["start"])
                    and window("TRAP", c["end"])):
                yield idea("TRAP", c, BUY, c["low"], **info)
        return


def reversal_cards(bars, i, support, resistance):
    c, prev = bars[i], bars[i-1]
    o, h, l, close = (c[k] for k in ("open", "high", "low", "close"))
    width, body, lower = h-l, abs(close-o), min(o, close)-l
    if not width:
        return
    swept = [v for v in support if l < v < close and prev["close"] >= v]
    if swept:
        line = max(swept)
        if body and lower >= 3*body and 3*lower >= 2*width:
            yield idea("V12_pin", c, BUY, l, wait="high", line=line)
            if active(c, bars[i-20:i]) and window("PIN", c["start"]):
                yield idea("PIN", c, BUY, l, wait="high", line=line)
        if (min(o, close) > line and 5*lower >= 3*width and active(c, bars[i-20:i])
                and window("HUNT_ATR", c["start"])):
            # HUNT p6: after a sweep, quarter ATR beyond the WICK, not
            # the different pre-sweep support buffer on p7.
            total = sum(max(b["high"], a["close"])-min(b["low"], a["close"])
                        for a, b in zip(bars[i-14:i], bars[i-13:i+1], strict=True))
            yield idea("HUNT_ATR", c, BUY, l, pad=max(1, (total+55)//56),
                       wait="green_high", line=line, tr14_sum=total)
        repeated = [v for v in swept if support[v] >= 2]
        if repeated:
            yield idea("HUNT_equal", c, BUY, l, line=max(repeated))
    round_level = prev["close"]//5000*5000
    if l < round_level < close:
        yield idea("HUNT_round", c, BUY, l, pad=2 if (l-1) % 100 == 0 else 1, line=round_level)
    red = prev["open"]-prev["close"]
    locations = [v for v in support if min(l, prev["low"]) <= v < close]
    if (locations and 0 < 2*red <= close-o and o <= prev["close"] and close >= prev["open"]
            and 3*(h-close) <= width and prev["close"] < bars[i-4]["close"]
            and active(c, bars[i-20:i]) and window("KING", c["start"])):
        yield idea("KING", c, BUY, l, wait="high", line=max(locations), red=prev["end"])
    if i+1 >= len(bars) or bars[i+1]["start"] != c["end"]:
        return
    nxt = bars[i+1]
    for side, lines, name in ((BUY, support, "HUNT_support"), (SELL, resistance, "HUNT_resistance")):
        s = SIGN[side]
        extreme = adverse(c, side)
        wick = min(o*s, close*s)-s*extreme
        matches = [v for v, count in lines.items() if count >= 2 and s*(prev["close"]-v) >= 0
                   and s*(v-extreme) > 0 and s*(nxt["close"]-v) > 0
                   and (side == BUY or close < v)]
        if (matches and wick >= max(1, body) and s*(nxt["close"]-nxt["open"]) > 0
                and s*(adverse(nxt, side)-extreme) >= 0):
            yield idea(name, nxt, side, extreme, line=max(matches, key=lambda v: s*v),
                       sweep=c["end"])


def compression(bars, i, trend):
    mother, baby = bars[i-1:i+1]
    if not mother["low"] < baby["low"] <= baby["high"] < mother["high"]:
        return
    if trend:
        side = side_of(trend)
        yield idea("V18_inside", baby, side, adverse(mother, side), wait="inside",
                   mother=mother["end"])
    if (not trend or not window("SNIPER", mother["start"]) or not (strong(mother, BUY)
            or strong(mother, SELL)) or baby["volume"] >= mother["volume"]
            or 5*(mother["high"]-mother["low"]) >
            sum(b["high"]-b["low"] for b in bars[i-11:i-1])):
        return
    for j in range(i+1, min(i+4, len(bars))):
        b = bars[j]
        if b["start"] != bars[j-1]["end"] or not window("SNIPER", b["end"]):
            return
        if mother["low"] <= b["close"] <= mother["high"]:
            continue
        side = side_of(trend)
        if (trend*(b["close"]-favorable(mother, side)) > 0 and strong(b, side)
                and active(b, bars[j-10:j])):
            yield idea("SNIPER", b, side, adverse(baby, side), mother=mother["end"],
                       baby=baby["end"], line=favorable(mother, side))
        return


def fixed_hours(minutes, fives):
    """Two different India clocks. The opening range is never its own gap."""
    for _, rows in groupby(fives, lambda b: (b["start"]+330*MIN)//DAY):
        by_start = {india(c["start"]): c for c in rows}
        if 555 in by_start:
            first = by_start[555]
            after = [minutes.get(first["end"]+k*MIN) for k in range(370)]
            yield from opening(first, after)
        if not all(m in by_start for m in range(750, 855, 5)):
            continue
        box = [by_start[m] for m in range(750, 855, 5)]
        low, high = min(c["low"] for c in box), max(c["high"] for c in box)
        if high-low >= 1500:
            continue
        side = None
        for m in range(860, 900, 5):
            c = by_start.get(m)
            if c is None:
                break
            if side is None:
                if low <= c["close"] <= high:
                    continue
                side = BUY if c["close"] > high else SELL
                if not strong(c, side) or not active(c, box[-20:]):
                    break
                line = high if side == BUY else low
                broken = c["end"]
            elif SIGN[side]*(adverse(c, side)-line) <= 0:
                if (SIGN[side]*(c["close"]-line) > 0 and SIGN[side]*(c["close"]-c["open"]) > 0
                        and window("BOX", c["end"])):
                    yield idea("BOX", c, side, line, breakout=broken)
                break


def opening(first, after):
    gap = None
    for i, c in enumerate(after):
        if not c:
            return
        if gap is None:
            if i < 2:
                continue
            a, b = after[i-2:i]
            for side, s in SIGN.items():
                edge = favorable(first, side)
                far, near = favorable(a, side), adverse(c, side)
                if (s*(a["close"]-edge) <= 0 < s*(b["close"]-edge)
                        and s*(near-far) > 0 and s*(b["close"]-b["open"]) > 0):
                    gap = (side, s, far, near, c["end"])
                    break
            continue
        side, s, far, near, formed = gap
        if s*(c["close"]-far) < 0:
            return
        if s*(adverse(c, side)-near) <= 0:
            prev = after[i-1]
            if (s*(prev["open"]-prev["close"]) > 0 and s*(c["open"]-prev["close"]) <= 0
                    and s*(c["close"]-prev["open"]) >= 0 and s*(c["close"]-c["open"]) > 0
                    and s*(favorable(c, side)-far) >= 0):
                yield idea("V26_open", c, side, adverse(c, side), gap=[far, near],
                           formed=formed, opening=first["end"])
            return


def broker_days(minutes, reference):
    """Expose yesterday's level only after that day's session verification."""
    verified = {}
    for key, rows in groupby(minutes, lambda b: daily._local_bucket(b.start, "D1", daily.offset)):
        day = key.date()
        bars = list(rows)
        if day.weekday() >= 5:
            continue
        prior = verified.get(daily.prior_weekday(day))
        if prior:
            yield bars, prior, verified.get(daily.prior_weekday(daily.prior_weekday(day)))
        _, stamp = daily.verify_day(key, bars, reference)
        if stamp is not None:
            verified[day] = timing.candle(bars, bars[-1].end)


def daily_gap(bars, prior):
    for side, sign in SIGN.items():
        level = adverse(prior, side)
        marks = daily.sequence(bars, level/100, sign)
        if "engulf" not in marks:
            continue
        candles = {int(b.end.timestamp()): bar(b) for b in bars}
        c = candles[marks["engulf"]]
        far = favorable(candles[marks["break"]-900], side)
        near = adverse(candles[marks["gap"]], side)
        # An engulf after leaving the gap completely is not a reaction in it.
        if sign*(adverse(c, side)-near) <= 0 <= sign*(favorable(c, side)-far):
            yield idea("V34_gap", c, side, far, level=level, near=near, marks=marks)


def stacked(fives, quarters, hours):
    """Frozen R1 controls. V21_high is NOT the earlier-pivot version; see sweep_retest.sweeps."""
    for i, c in enumerate(fives):
        at = c["start"]
        hr = hours.get(at//timing.HOUR*timing.HOUR)
        old = hours.get(hr["start"]) if hr else None
        hourly = timing.reclaim(old, hr)
        if (hourly == SELL and c["high"] >= old["high"] > c["close"]
                and c["close"] < c["open"]):
            yield idea("V21_high", c, SELL, c["high"], line=old["high"], hour=hr["end"])
        q = quarters.get(at)
        if not q:
            continue
        prev = quarters.get(q["start"])
        if 3*abs(q["close"]-q["open"]) <= q["high"]-q["low"] and (
                q["low"] < min(q["open"], q["close"]) <= max(q["open"], q["close"]) < q["high"]):
            # V05 shows a small body with two wicks. The return is not
            # necessarily in the very next quarter; the video shows many M5s.
            for j in range(i, min(i+12, len(fives))):
                raid = fives[j]
                if raid["start"] != at+(j-i)*FIVE or raid["low"] < q["low"] or raid["close"] > q["high"]:
                    break
                if raid["high"] > q["high"] > raid["close"]:
                    for b in fives[j+1:j+7]:
                        if b["start"] != raid["end"] or b["close"] > q["high"] or b["low"] < q["low"]:
                            break
                        if b["high"] >= q["high"]:
                            if b["close"] < min(q["high"], b["open"]):
                                yield idea("V05_retest", b, SELL, b["high"],
                                           line=q["high"], sweep=fives[j]["end"])
                            break
                        raid = b
                    break
        if hourly not in SIGN or q["start"] < hr["end"] or timing.reclaim(prev, q) != hourly:
            continue
        push, _ = timing.first_push(fives[i:i+12], at, SIGN[hourly])
        if push:
            history, block = push
            if all(SIGN[hourly]*(adverse(x, hourly)-adverse(hr, hourly)) >= 0 for x in history):
                yield idea("V01_stack", history[-1], hourly, adverse(block, hourly),
                           hour=hr["end"], quarter=q["end"], block=block["end"])


def order_blocks(rows, i, support, resistance):
    """V29's three alternative reasons for trading an OB. Never enter on the touch."""
    push = rows[i]
    for side, s in SIGN.items():
        if not strong(push, side):
            continue
        before = rows[i-20:i]
        block = next((b for b in reversed(before[-5:]) if s*(b["close"]-b["open"]) < 0), None)
        if not block or s*(push["close"]-favorable(block, side)) <= 0:
            continue
        far, near = adverse(block, side), favorable(block, side)
        if any(s*(x["close"]-near) > 0 for x in before if x["start"] >= block["end"]):
            continue
        marks = {}
        peaks = pivots(before, "high" if side == BUY else "low")
        if (len(peaks) > 1 and s*(peaks[-2]-peaks[-1]) > 0
                and s*(before[-1]["close"]-peaks[-1]) <= 0 < s*(push["close"]-peaks[-1])):
            marks["V29_change"] = far
        lines = support if side == BUY else resistance
        for x in reversed(before[-3:]):
            tip = adverse(x, side)
            if any(n >= 2 and s*(tip-v) < 0 < s*(x["close"]-v) for v, n in lines.items()):
                marks["V29_raid"] = tip
                break
        if i+1 >= len(rows) or rows[i+1]["start"] != push["end"]:
            continue
        gap_far, gap_near = favorable(before[-1], side), adverse(rows[i+1], side)
        if s*(gap_near-gap_far) > 0:
            inside = (max(s*gap_far, s*far), min(s*gap_near, s*near))
            if inside[0] < inside[1]:
                marks["V29_overlap"] = far
        if not marks:
            continue
        for j in range(i+1, min(i+7, len(rows))):
            c = rows[j]
            if c["start"] != rows[j-1]["end"] or s*(adverse(c, side)-far) < 0:
                break
            if s*(adverse(c, side)-near) > 0:
                continue
            for name, stop in marks.items():
                if name == "V29_overlap" and (j == i+1 or s*adverse(c, side) > inside[1]
                                               or s*favorable(c, side) < inside[0]):
                    continue
                if any(s*(adverse(x, side)-stop) < 0 for x in rows[i:j+1]):
                    continue
                yield idea(name, c, side, stop, wait="break", block=block["end"],
                           push=push["end"], far=far, near=near)
            break


def horizontal(maps, fives):
    for row in maps:
        side, signals = row["side"], row["signals"]
        sweep = signals.get("sweep", {})
        if sweep.get("reason") == "ENTER":
            c = fives[sweep["at"]*MIN]
            yield idea("V24_wick", c, side, adverse(c, side), pad=0, zone=row["start"])
        if signals.get("retest", {}).get("reason") == "ENTER":
            c = fives[signals["retest"]["at"]*MIN]
            edge = row["zone"]["low" if side == BUY else "high"]
            anchor = s05_stops.level(edge, side)+SIGN[side]
            yield idea("V24_retest", c, side, anchor, zone=row["start"])
        shift = row["context"].get("shift_at")
        if not shift:
            continue
        b, a, after = (fives.get((shift+k)*MIN) for k in (0, -5, 5))
        if not b or not a or not after or SIGN[side]*(b["close"]-b["open"]) <= 0:
            continue
        far, near = favorable(a, side), adverse(after, side)
        limit = row["zone"]["low" if side == BUY else "high"]
        if SIGN[side]*(near-far) <= 0 or SIGN[side]*(after["close"]/100-limit) < 0:
            continue
        for name in ("V24_gap", "V08_gap", "V11_context"):
            if name == "V08_gap" and (sweep.get("reason") != "ENTER" or sweep["at"] >= shift):
                continue
            if name == "V11_context":
                if signals.get("gap_context", {}).get("reason") != "ENTER":
                    continue
                c = fives[signals["gap_context"]["at"]*MIN]
                if any(SIGN[side]*(c["close"]-v) <= 0 for v in (near, c["open"])):
                    continue
                yield idea(name, c, side, far, shift=shift)
            else:
                if SIGN[side]*(after["close"]-far) >= 0:
                    yield idea(name, after, side, far, wait="return", near=near, shift=shift)


def chart_cards(minutes, maps, reference):
    f = frames(minutes, 5)
    q = frames(minutes, 15)
    fives, quarters = list(map(bar, f)), list(map(bar, q))
    ends = [b["end"] for b in quarters]
    hours = {b["end"]: b for b in map(bar, frames(minutes, 60))}
    yield from stacked(fives, dict(zip(ends, quarters)), hours)
    yield from fixed_hours({timing.ms(m.start): bar(m) for m in minutes}, fives)
    yield from horizontal(maps, {c["end"]: c for c in fives})
    yield from channels(minutes, {c["end"]: c for c in fives})
    previous = {}
    yield from pocket(quarters)
    for rows, prior, earlier in broker_days(minutes, reference):
        previous.update((timing.ms(x.start), prior) for x in rows)
        qday = frames(rows, 15)
        yield from daily_gap(qday, prior)
        yield from day_levels(list(map(bar, qday)), prior, earlier)
    for i in range(21, len(fives)):
        c = fives[i]
        if c["end"] - fives[i-21]["start"] != 22*FIVE:
            continue
        t = c["start"]
        j = bisect_right(ends, t)
        if j < 5 or ends[j-1] != t//(3*FIVE)*(3*FIVE):
            continue
        seq = recent(quarters, j)
        if len(seq) < 5:
            continue
        width = sum(x["high"]-x["low"] for x in fives[i-20:i])//200
        support, resistance = (levels(seq, edge, previous.get(t), width) for edge in ("low", "high"))
        yield from traps(fives, i, resistance)
        yield from reversal_cards(fives, i, support, resistance)
        yield from candle_videos(fives, i, support, resistance)
        yield from second_raid(fives, i, support)
        # The equal lows/highs must predate the earliest possible raid.
        pre = fives[i-3]["start"]
        history = recent(quarters, bisect_right(ends, pre))
        if len(history) >= 5:
            pre_width = sum(x["high"]-x["low"] for x in fives[i-21:i-3])//180
            lines = [levels(history, edge, None, pre_width) for edge in ("low", "high")]
            yield from order_blocks(fives, i, *lines)
        yield from displacement(fives, i)
        # M15 trend must predate even the mother, not merely the breakout.
        k = bisect_right(ends, fives[i-1]["start"])
        if k >= 20 and ends[k-1]-ends[k-20] == 19*3*FIVE:
            ema = quarters[k-20]["close"]
            for p in quarters[k-19:k]:
                ema += 2*(p["close"]-ema)/21
            diff = quarters[k-1]["close"]-ema
            yield from compression(fives, i, (diff > 0)-(diff < 0))
        # Retain the old blended screen as a comparator, not a PDF implementation.
        history = f[i-21:i+1]
        end = bisect_right(ends, fives[i-1]["start"])
        setups = playbook.detect(history, q[max(0, end-20):end], .01)
        gap = playbook.structure_retest(history, .01)
        for setup in setups + ([gap] if gap else []):
            stop = timing.points(setup.stop)
            yield idea("old_"+setup.family, c, side_of(setup.sign), stop+setup.sign)


def displacement(rows, i):
    """V10: pierce a clear high/low, shift, displace, return and reject at block."""
    raid = rows[i]
    past = rows[i-12:i]
    typical = sum(b["high"]-b["low"] for b in past)/12
    for side, s in SIGN.items():
        line = min(s*adverse(x, side) for x in past)
        if not s*adverse(raid, side) < line < min(s*raid["open"], s*raid["close"]):
            continue
        swing = max(s*favorable(x, side) for x in past[-3:])
        for j in range(i+1, min(i+4, len(rows))):
            push = rows[j]
            if (push["start"] != rows[j-1]["end"]
                    or s*(adverse(push, side)-adverse(raid, side)) < 0):
                break
            if s*push["close"] <= swing:
                continue
            if s*(push["close"]-push["open"]) < typical:
                break
            block = next((x for x in reversed(rows[i:j]) if s*(x["close"]-x["open"]) < 0), None)
            if not block or s*(push["close"]-favorable(block, side)) <= 0:
                break
            for k in range(j+1, min(j+7, len(rows))):
                b = rows[k]
                if b["start"] != rows[k-1]["end"] or s*(adverse(b, side)-adverse(block, side)) < 0:
                    break
                if s*(adverse(b, side)-favorable(block, side)) <= 0:
                    if s*(b["close"]-b["open"]) > 0 and s*(b["close"]-favorable(block, side)) > 0:
                        yield idea("V10_block", b, side, adverse(block, side),
                                   sweep=raid["end"], push=push["end"], block=block["end"])
                    break
            break


def channels(minutes, fives):
    t = np.array([int(b.start.timestamp()//60) for b in minutes])
    p = np.array([(b.open, b.high, b.low, b.close) for b in minutes])
    h, q, five = (s05_channels.frames(t, p, w) for w in (60, 15, 5))
    for at, side, line, v in s05_channels.contacts(*q, s05_channels.confirmed(*h)):
        c = fives[at*MIN]
        edge = line.lower if side == BUY else line.upper
        anchor = s05_stops.level(edge.at(at), side)+SIGN[side]
        yield idea("channel_touch", c, side, anchor, contact=at)
        status, when, rejection = s05_channels.confirmation(at, side, line, v, *five)
        if status == "CONFIRMED":
            yield idea("channel_wait", fives[when*MIN], side,
                       adverse(fives[rejection*MIN], side), rejection=rejection)


def trigger(card, q):
    """Resolve an armed rule from timestamped bids. No OHLC guess when both sides break."""
    start, wait = card["known"], card["wait"]
    side, c = card["side"], card["formation"][-1]
    s = SIGN[side]
    if not timing.aligned(card, q):
        return None, "BID_MISMATCH"
    if wait is None:
        return start, "CLOSE"
    # Pending break expiry is one bar on the source chart, not always M5.
    end = start + card["context"].get("wait_ms", FIVE)
    i = q.reference(start)
    if i is None:
        return None, "NO_REFERENCE"
    if wait == "return":
        line, cancel = card["context"]["near"], card["context"].get("cancel", card["anchor"])
        end = start + card["context"].get("wait_ms", 6*FIVE)
    else:
        line = favorable(c, side)
        cancel = card["context"].get("far", adverse(c, side))
        if wait == "break":
            cancel = s*max(s*cancel, s*card["anchor"])
    previous = int(q.t[i])
    opening = None
    i += 1
    while i < len(q.t) and q.t[i] < end:
        at = int(q.t[i])
        if at-previous > timing.MAX_GAP_MS:
            return None, "GAP"
        if not q.valid[i]:
            # A conflict is immaterial only if ALL quotes are non-events.
            j = int(np.searchsorted(q.t, at, side="right"))
            quotes = timing.groups._tie_quotes(q, i, j)
            if (opening is None or not quotes or
                    any(s*(bid-cancel) <= 0 or s*(bid-line)*(1 if wait == "return" else -1) <= 0
                        for bid, _ in quotes)):
                return None, "AMBIGUOUS"
            previous, i = at, j
            continue
        price = timing.points(float(q.bid[i]))
        if opening is None:
            opening = price
        if s*(price-cancel) < 0 or (card["pad"] == 0 and s*(price-card["stop"]) <= 0):
            return None, "INVALIDATED"
        if wait == "return":
            if s*(price-line) <= 0:
                return at, "RETURN"
        elif s*(price-line) > 0 and (wait != "green_high" or price > opening):
            return at, "BREAK"
        previous, i = at, i+1
    if end > q.coverage_end or end-previous > timing.MAX_GAP_MS:
        return None, "INCOMPLETE"
    return None, "EXPIRED"


def recent(quarters, j):
    start = j
    while start > max(0, j-32) and (start == j or quarters[start-1]["end"] == quarters[start]["start"]):
        start -= 1
    return quarters[start:j]


def day_levels(rows, prior, earlier):
    mid2 = prior["high"]+prior["low"]
    for b in rows:
        for side, s in SIGN.items():
            edge, tip = adverse(prior, side), adverse(b, side)
            wick = min(s*b["open"], s*b["close"])-s*tip
            if (s*(tip-edge) <= 0 < s*(b["close"]-edge) and s*(2*b["close"]-mid2) < 0
                    and wick >= 2*max(1, abs(b["open"]-b["close"]))):
                yield idea("V02_box", b, side, tip, line=edge)
    if timing.reclaim(earlier, prior) != SELL:
        return
    base = max(prior["open"], prior["close"])
    for i in range(2, len(rows)):
        a, b, c = rows[i-2:i+1]
        if c["end"]-a["start"] != 9*FIVE:
            continue
        if not base <= c["high"] < a["low"] <= prior["high"] or b["close"] >= b["open"]:
            continue
        for j in range(i+1, len(rows)):
            x = rows[j]
            if x["start"] != rows[j-1]["end"] or x["high"] > a["low"]:
                break
            if x["high"] >= c["high"]:
                if x["close"] < min(x["open"], c["high"]):
                    yield idea("V06_wick_gap", x, SELL, a["low"], formed=c["end"])
                break


def candle_videos(rows, i, support, resistance):
    c, p = rows[i], rows[i-1]
    body = abs(c["close"]-c["open"])
    if not body:
        return
    for side, s in SIGN.items():
        lines = support if side == BUY else resistance
        if s*(p["close"]-rows[i-4]["close"]) >= 0:
            continue
        tip = adverse(c, side)
        price = s*tip
        wick = min(s*c["open"], s*c["close"])-price
        tail = s*favorable(c, side)-max(s*c["open"], s*c["close"])
        if (wick >= 2*body and tail <= body and
                any(price <= s*v < s*c["close"] for v in lines)):
            yield idea("V15_hammer" if side == BUY else "V17_star", c, side, tip, pad=0, wait="break")
        extreme = min(price, s*adverse(p, side))
        if (s*(p["open"]-p["close"]) > 0 and s*(c["open"]-p["close"]) <= 0
                and s*(c["close"]-p["open"]) >= 0 and any(extreme <= s*v < s*c["close"] for v in lines)):
            if side == BUY:
                yield idea("V16_engulf", c, side, extreme, pad=0, wait="break")
            elif i+1 < len(rows):
                nxt = rows[i+1]
                if (nxt["start"] == c["end"] and nxt["high"] < -extreme
                        and nxt["close"] < min(c["low"], nxt["open"])):
                    yield idea("V17_engulf", nxt, side, -extreme, pad=0, pattern=c["end"])


def second_raid(rows, i, support):
    a = rows[i]
    lines = [v for v, n in support.items() if n >= 2 and a["low"] < v < a["close"]]
    if not lines:
        return
    last_high = max(b["high"] for b in rows[i-3:i])
    for j in range(i+1, min(i+7, len(rows))):
        b = rows[j]
        if b["start"] != rows[j-1]["end"] or b["high"] >= last_high:
            return
        if b["low"] >= a["low"]:
            continue
        if j == i+1 or b["close"] <= max(lines):
            return
        peak = max(x["high"] for x in rows[i+1:j])
        for k in range(j+1, min(j+7, len(rows))):
            c = rows[k]
            if c["start"] != rows[k-1]["end"] or c["low"] < b["low"]:
                return
            if c["close"] > peak:
                if strong(c, BUY):
                    yield idea("V22_second", c, BUY, b["low"], wait="return", near=peak,
                               first=a["end"], second=b["end"])
                return
        return


def pocket(rows):
    """V23, M15. Freeze the high only AFTER its two confirmation bars."""
    for j in range(11, len(rows)):
        prior = recent(rows, j+1)
        if len(prior) < 12:
            continue
        top = prior[-3]["high"]
        if any(x["high"] >= top for x in prior[-5:-3]+prior[-2:]):
            continue
        lows = [i for i in range(2, len(prior)-5)
                if prior[i]["low"] < min(x["low"] for x in prior[i-2:i]+prior[i+1:i+3])]
        if not lows:
            continue
        i = lows[-1]
        base = prior[i]["low"]
        peaks = pivots(prior[:i+1], "high")
        if (not peaks or not base < peaks[-1] < top or max(x["high"] for x in prior[i:-3]) >= top
                or not any(x["close"] > peaks[-1] for x in prior[i:-2])):
            continue
        for k in range(len(prior)-3, i+1, -1):
            far, near = prior[k-2]["high"], prior[k]["low"]
            # Integer bounds prevent rounding the retracement outside the gap.
            lo = max(far, top-(top-base)*650//1000)
            hi = min(near, top-((top-base)*618+999)//1000)
            if (near > far and lo <= hi and prior[k-1]["close"] > prior[k-1]["open"]
                    and min(x["low"] for x in prior[k+1:]) > hi):
                yield idea("V23_pocket", prior[-1], BUY, far, wait="return", cancel=lo,
                           near=hi, wait_ms=6*3*FIVE, base=base, top=top, gap=[far, near])
                break
