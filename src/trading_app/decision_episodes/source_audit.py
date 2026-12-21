"""P1 R2: video clocks. Causal setup generation only; this module never scores outcomes."""
from bisect import bisect_left
from collections import Counter, defaultdict
from itertools import groupby

from . import source_books as books, source_entries as e, source_frames as tf, sweep_retest as sweep

L, S = e.BUY, e.SELL
F, Q, H = e.FIVE, tf.M15, tf.HOUR
V27 = tuple(f"V27_{a}_{b}" for a in ("H1", "M30") for b in ("M2", "M3", "M4", "M5"))
RULES = (
    "V01_stack", "V01_return", "V02_box", "V05_retest", "V06_gap", "V06_block", "V06_breaker",
    "V08_gap", "V09_pennant", "V10_block", "V10_zone", "V11_context", "V12_pin", "V13_line",
    "V15_hammer", "V16_engulf", "V16_close", "V17_star", "V17_engulf", "V18_inside", "V18_close",
    "V21_swing", "H4_swing", "V22_second", "V23_pocket", "V24_retest", "V24_wick",
    "V24_break", "V24_gap", "V26_open", *V27, "V29_change", "V29_overlap", "V29_gap_then_block",
    "V29_raid", "V29_bonus", "V34_gap", *books.BOOKS, "HUNT_equal", "HUNT_support",
    "HUNT_round", "HUNT_resistance", *books.SWING, "channel_touch", "channel_wait",
)


def range_sweep(q, bars):
    if (3*abs(q["close"]-q["open"]) > q["high"]-q["low"] or not
            q["low"] < min(q["open"], q["close"]) <= max(q["open"], q["close"]) < q["high"]):
        return
    line = q["high"]
    raid = None
    for j, b in enumerate(bars):
        if b["start"] != q["end"]+j*F or b["low"] < q["low"] or b["close"] > line:
            return
        if raid is None:
            if j >= 12:
                return
            if b["high"] > line > b["close"]:
                raid = b
        elif b["end"] > raid["end"]+6*F:
            return
        elif b["high"] >= line:
            red = b["close"] < b["open"]
            wick = b["high"] - max(b["open"], b["close"])
            rejection = b["close"] < line and wick >= max(1, abs(b["close"]-b["open"]))
            if red or rejection:
                yield e.idea("V05_retest", b, S, b["high"], line=line, sweep=raid["end"],
                             red=red, rejection=rejection, quarter=q["end"])
            return


def local_bars(rows, width):
    """V27 includes M2–4. Build genuine clock buckets, never pack across missing minutes."""
    for _, group in groupby(rows, lambda x: int(x.start.timestamp()//60)//width):
        chunk = list(group)
        if len(chunk) == width:
            yield e.timing.candle(chunk, chunk[-1].end)


def block_returns(day, bias):
    if bias not in e.SIGN:
        return
    s = e.SIGN[bias]
    # For the pictured LONG, this means yesterday closed back above the
    # preceding day's low. No knowledge of today's eventual D1 close.
    for a, width in (("H1", 60), ("M30", 30)):
        large = list(local_bars(day, width))
        for n in range(2, 6):
            small = list(local_bars(day, n))
            starts = [b["start"] for b in small]
            for prev, raid in zip(large, large[1:]):
                if prev["end"] != raid["start"] or e.timing.reclaim(prev, raid) != bias:
                    continue
                start = raid["end"]
                # M4 need not align to M30. Never use the partial straddling bar.
                step = n*e.MIN
                j = bisect_left(starts, start)
                ready = (start+step-1)//step*step
                sequence = []
                for b in small[j:j+width//n]:
                    if (b["start"] != ready+len(sequence)*step or b["end"] > start+width*e.MIN
                            or s*(e.adverse(b, bias)-e.adverse(raid, bias)) < 0):
                        break
                    if (len(sequence) >= 3 and s*(b["close"]-b["open"]) > 0 and
                            all(s*(b["close"]-e.favorable(x, bias)) > 0 for x in sequence[-3:])):
                        ob = next((x for x in reversed(sequence[-5:]) if s*(x["close"]-x["open"]) < 0), None)
                        if ob and s*(b["close"]-e.favorable(ob, bias)) > 0:
                            yield e.idea(f"V27_{a}_M{n}", b, bias, e.adverse(ob, bias),
                                         wait="return", near=e.favorable(ob, bias), wait_ms=6*step,
                                         block=ob, rejection=raid)
                        break
                    sequence.append(b)


def wick_zones(previous, today, prior):
    """V06: do not silently substitute a newly formed gap for yesterday's zone."""
    floor, ceiling = max(prior["close"], prior["open"]), prior["high"]
    zones = {}
    for i in range(2, len(previous)):
        a, b, c = previous[i-2:i+1]
        if c["end"]-a["start"] != 3*Q or b["close"] >= b["open"]:
            continue
        if c["high"] < a["low"]:
            zones["gap", i] = c["high"], a["low"]
        if a["close"] > a["open"] and b["close"] < a["low"]:
            zones["block", i] = a["low"], a["high"]
        # A failed demand block: bearish origin, bullish departure through
        # its high, then a later close below the original low.
        if i >= 3 and a["close"] > a["open"]:
            x = previous[i-3]
            if (x["end"] == a["start"] and x["open"] > x["close"] and
                    a["close"] > x["high"] and b["close"] < x["low"]):
                zones["breaker", i] = x["low"], x["high"]
    for (kind, i), (near, far) in zones.items():
        if not floor <= near < far <= ceiling or any(x["high"] >= near for x in previous[i+1:]):
            continue
        for j,b in enumerate(today):
            if j and today[j-1]["end"] != b["start"]:
                break
            if b["high"] >= near:
                if b["high"] <= far and b["close"] < min(near, b["open"]):
                    yield e.idea("V06_"+kind, b, S, far, near=near, formed=previous[i]["end"])
                break


def pennant(days):
    """Conservative D1 illustration: strong pole, three strictly contracting days, close break."""
    if len(days) < 5:
        return
    pole, a, b, c, d = days[-5:]
    if (e.strong(pole, L) and pole["close"]-pole["open"] > a["high"]-a["low"]
            and a["high"] > b["high"] > c["high"] and a["low"] < b["low"] < c["low"]
            and 2*d["close"] > 3*c["high"]-a["high"] > 3*c["low"]-a["low"]
            and d["close"] > d["open"]):
        yield e.idea("V09_pennant", d, L, a["low"], pole=pole, flag=[a,b,c])


def daily(minutes, reference, session, days):
    verified = {}
    d = e.daily
    for key, rows in groupby(minutes, lambda m: d._local_bucket(m.start, "D1", d.offset)):
        day, bars = key.date(), list(rows)
        if day.weekday() >= 5:
            continue
        prev = d.prior_weekday(day)
        if prev in verified:
            prior, old = verified[prev]
            earlier = verified.get(d.prior_weekday(prev), (None,))[0]
            session.update((e.timing.ms(m.start), prior) for m in bars)
            q = e.frames(bars, 15)
            today = list(map(e.bar, q))
            yield from e.daily_gap(q, prior)
            yield from (x for x in e.day_levels(today, prior, earlier) if x["rule"] == "V02_box")
            bias = e.timing.reclaim(earlier, prior)
            if bias == S:
                yield from wick_zones(old, today, prior)
            yield from block_returns(bars, bias)
        # Verification of this day cannot filter intraday decisions on it.
        _, ok = d.verify_day(key, bars, reference)
        if ok is not None:
            close = e.timing.candle(bars, ok + d.timedelta(days=1))
            verified[day] = close, list(map(e.bar, e.frames(bars, 15)))
            days.append(close)
            if all(d0 in verified for d0 in last_days(key.date(), 5)):
                yield from pennant(days)


def last_days(day, n):
    for _ in range(n):
        yield day
        day = e.daily.prior_weekday(day)


def second(rows, i, support):
    """V22: the old dashed high remains the hurdle, not the weak bounce's lower high."""
    first = rows[i]
    lines = [v for v,n in support.items() if n >= 2 and first["low"] < v < first["close"]]
    peaks = e.pivots(rows[max(0, i-32):i], "high")
    if not lines or not peaks or peaks[-1] <= first["high"]:
        return
    line, hurdle = max(lines), peaks[-1]
    for j in range(i+1, min(i+7, len(rows))):
        b = rows[j]
        if b["high"] >= hurdle or b["start"] != rows[j-1]["end"]:
            return
        if b["low"] >= first["low"]:
            continue
        if j == i+1:
            return
        low = b["low"]
        for k in range(j, min(j+7, len(rows))):
            c = rows[k]
            if c["start"] != rows[k-1]["end"]:
                return
            low = min(low, c["low"])
            if c["close"] > line:
                for x in rows[k:k+7]:
                    if x["low"] < low or x["close"] < line:
                        return
                    if x["close"] > hurdle:
                        if e.strong(x, L):
                            yield e.idea("V22_second", x, L, low, wait="return", near=hurdle,
                                         wait_ms=6*Q, first=first["end"], second=b["end"], line=line)
                        return
                return
        return


def m5_levels(rows, i):
    """V08/V10. A fresh M5 pivot with a prior sharp departure; no H1 gate."""
    past = rows[i-32:i]
    raid = rows[i]
    typical = sum(x["high"]-x["low"] for x in past[-12:])/12
    for side, s in e.SIGN.items():
        edge = "high" if side == L else "low"
        swings = e.pivots(past, edge)
        point = sweep.level(past, side)
        if not point or not swings:
            continue
        line, at, _ = point
        if not (s*e.adverse(raid, side) < s*line < min(s*raid["open"], s*raid["close"])):
            continue
        swing = swings[-1]
        if s*(swing-raid["close"]) <= 0 or any(s*(x["close"]-swing) > 0 for x in past[-2:]):
            continue
        zone = next(b for b in past if b["end"] == at)
        strong_zone = any(s*(b["close"]-line) >= typical for b in past if at < b["end"] <= at+2*F)
        tip = e.adverse(raid, side)
        for j in range(i+1, min(i+7, len(rows))):
            shift = rows[j]
            if s*(e.adverse(shift, side)-tip) < 0:
                break
            if s*(shift["close"]-swing) <= 0:
                continue
            if strong_zone and j+1 < len(rows):
                after = rows[j+1]
                near, far = e.adverse(after, side), e.favorable(rows[j-1], side)
                if s*(near-far) > 0 and s*(shift["close"]-shift["open"]) > 0:
                    yield e.idea("V08_gap", after, side, far, wait="return", near=near,
                                 line=line, raid=raid["end"], shift=shift["end"])
            # V10 requires displacement AFTER the shift. The last opposite
            # candle must predate the actual thrust, not its return.
            for k in range(j+1, min(j+4, len(rows))):
                push = rows[k]
                if s*(e.adverse(push, side)-tip) < 0 or s*(push["close"]-swing) <= 0:
                    break
                if s*(push["close"]-push["open"]) < typical:
                    continue
                ob = next((b for b in reversed(rows[i:k]) if s*(b["close"]-b["open"]) < 0), None)
                if ob and s*(push["close"]-e.favorable(ob, side)) > 0:
                    yield from reject(rows, k, side, "V10_block", e.adverse(ob, side),
                                      e.favorable(ob, side), raid, shift, ob)
                if strong_zone:
                    near = s*min(s*zone["open"], s*zone["close"])
                    yield from reject(rows, k, side, "V10_zone", line, near, raid, shift, zone)
                break
            break


def reject(rows, k, side, name, far, near, raid, shift, origin):
    s = e.SIGN[side]
    for b in rows[k+1:k+7]:
        if s*(e.adverse(b, side)-far) < 0:
            break
        if s*(e.adverse(b, side)-near) <= 0:
            if s*(b["close"]-b["open"]) > 0 and s*(b["close"]-near) > 0:
                yield e.idea(name, b, side, far, near=near, raid=raid["end"],
                             shift=shift["end"], push=rows[k]["end"], origin=origin)
                return

def h4_triggers(seq, i):
    b, p = seq[i], seq[i-1]
    prior = seq[max(0,i-32):i]
    if b["start"] != p["end"]:
        return
    for x in e.candle_videos(seq, i, tf.levels(prior, "low"), tf.levels(prior, "high")):
        x["context"]["wait_ms"] = tf.H4
        yield x
        if x["rule"] == "V16_engulf" and i+1 < len(seq):
            n = seq[i+1]
            if (n["start"] == b["end"] and n["low"] > x["stop"] and e.strong(n, L)
                    and n["close"] > b["close"]):
                yield e.idea("V16_close", n, L, x["anchor"], pad=0, pattern=b["end"])
    delta = seq[i-2]["close"]-seq[i-5]["close"]
    for x in tf.inside(p, b, delta):
        yield x
        if i+1 >= len(seq):
            continue
        n, side = seq[i+1], x["side"]
        s = e.SIGN[side]
        lines = tf.levels(prior[:-1], "low" if side == L else "high")
        if (n["start"] == b["end"] and s*delta > 0 and n["volume"] > b["volume"]
                and s*(e.adverse(n, side)-e.adverse(b, side)) >= 0
                and s*(n["close"]-e.favorable(b, side)) > 0
                and any(s*e.adverse(p, side) <= s*v <= s*b["close"] for v in lines)):
            yield e.idea("V18_close", n, side, x["anchor"], pad=0, mother=p, baby=b)


def block_triggers(seq, i, hours, starts):
    """V29: H4 body contact, but don't cancel simply because the retest wicked through it."""
    p = seq[i]
    before = seq[max(0,i-32):i]
    offset = bisect_left(starts, p["end"])
    beg = bisect_left(starts, p["start"])
    for side, s in e.SIGN.items():
        if not e.strong(p, side):
            continue
        ob = next((b for b in reversed(before[-5:]) if s*(b["close"]-b["open"]) < 0), None)
        if not ob or s*(p["close"]-e.favorable(ob, side)) <= 0:
            continue
        if any(s*(x["close"]-e.favorable(ob, side)) > 0 for x in before if x["start"] >= ob["end"]):
            continue
        near = max(s*ob["open"], s*ob["close"])
        stop = e.adverse(ob, side)
        # Every alternative must refer to this same H4 block and departure.
        prior = e.recent(hours, beg)
        peaks = e.pivots(prior, "high" if side == L else "low")
        shift = None
        if len(peaks) >= 2 and s*peaks[-2] > s*peaks[-1] >= s*prior[-1]["close"]:
            for j in range(beg, min(len(hours), offset+24)):
                h = hours[j]
                if (h["start"] != p["start"]+(j-beg)*H or
                        (j >= offset and s*e.adverse(h, side) <= near)):
                    break
                if s*h["close"] > s*peaks[-1]:
                    shift = max(h["end"], p["end"])
                    break
        levels = tf.levels(before[:-3], "low" if side == L else "high")
        raid = None
        for b in reversed(before[-3:]):
            tip = e.adverse(b, side)
            if (any(n >= 2 and s*tip < s*v < s*b["close"] for v,n in levels.items())
                    and s*tip <= s*stop and all(s*(e.adverse(t, side)-tip) >= 0 for t in before[-3:]+[p]
                                                if t["start"] >= b["end"])):
                raid = b
                break
        def revisit(name, armed, anchor, **info):
            j = bisect_left(starts, armed)
            for card in tf.hourly_revisit(name, side, hours[j:j+24], armed, ob, anchor,
                                          departure=p["end"], **info):
                # H1 retest must finish first. The clip does not say the next
                # bar MUST break it. Keep the same 24-hour search budget.
                wait = armed + 24*H - card["known"]
                if wait > 0:
                    card["context"]["wait_ms"] = wait
                    yield card

        if shift:
            yield from revisit("V29_change", shift, stop, shift=shift)
        if raid:
            yield from revisit("V29_raid", p["end"], e.adverse(raid, side), raid=raid["end"])
        if (i+1 >= len(seq) or seq[i+1]["start"] != p["end"] or before[-1]["end"] != p["start"]):
            continue
        last = seq[i+1]
        lo, hi = s*e.favorable(before[-1], side), s*e.adverse(last, side)
        if hi <= max(lo, near):
            continue
        gap = [s*lo, s*hi]
        name = "V29_overlap" if lo < near else tf.EXTRA
        yield from revisit(name, last["end"], stop, gap=gap)
        if raid and shift:
            yield from revisit("V29_bonus", max(last["end"], shift), e.adverse(raid, side),
                               shift=shift, gap=gap, raid=raid["end"])


def h1_zones(hours, fives):
    """V24: H1 map and trend. M5 execution. No imported M15 volatility screen."""
    by_start = {x["start"]: x for x in fives}
    seen = set()
    starts = [b["start"] for b in fives]
    for seq in tf.sequences(hours):
        for i in range(12, len(seq)+1):
            prior = seq[max(0, i-48):i]
            at = prior[-1]["end"]
            pivots = {}
            for edge, sign in (("low", 1), ("high", -1)):
                pivots[edge] = [j for j in range(2,len(prior)-2) if
                                all(sign*(prior[k][edge]-prior[j][edge]) > 0
                                    for k in (j-2,j-1,j+1,j+2))]
            if any(len(a) < 2 for a in pivots.values()):
                continue
            directions = [prior[x[-1]][k]-prior[x[-2]][k] for k,x in pivots.items()]
            if min(directions) <= 0 <= max(directions):
                continue
            side = L if directions[0] > 0 else S
            s = e.SIGN[side]
            scale = sum(x["high"]-x["low"] for x in prior[-12:])/12
            start = bisect_left(starts, at)
            if start < 12 or fives[start-12]["start"] != at-12*F:
                continue
            for role, edge in (("break", "high" if side == L else "low"),
                               ("touch", "low" if side == L else "high")):
                idx = pivots[edge]
                j = idx[-1]
                z = 1 if edge == "low" else -1
                tip = prior[j][edge]
                key = (role, side, prior[j]["end"])
                if key in seen:
                    continue
                band = [prior[k] for k in idx if abs(prior[k][edge]-tip) <= scale/2]
                # Draw from the extreme wick to the body at each rejection.
                far = min(z*b[edge] for b in band)
                near = max(min(z*b["open"], z*b["close"]) for b in band)
                clear = all(z*b["close"] >= far for b in prior[j+1:])
                major = min(z*(prior[k][edge]-tip) for k in (j-1,j+1)) >= scale/4
                reaction = max(z*(prior[k]["close"]-tip) for k in (j+1,j+2)) >= scale
                if sum((major, len(band) >= 2, clear, reaction)) < 2 or (role == "touch" and not clear):
                    continue
                lo, hi = (far, near) if z == s else (-near, -far)
                for k,b in enumerate(sweep.following(by_start, at, F, at+H), start):
                    prev = s*fives[k-1]["close"]
                    op, close = s*b["open"], s*b["close"]
                    if role == "break":
                        if not (prev <= hi and op <= hi < close and 5*(close-hi) >= 3*(close-op)):
                            continue
                    elif not s*e.adverse(b, side) <= hi < prev:
                        continue
                    seen.add(key)
                    yield from zone_entries(fives, k, side, role, lo, hi)
                    break


def zone_entries(bars, i, side, role, lo, hi):
    """Orient SHORT by sign. Do not let a later confirmation erase an earlier decision."""
    s = e.SIGN[side]
    peaks = e.pivots(bars[i-12:i], "high" if s == 1 else "low")
    peak = peaks[-1] if peaks else None
    info = dict(zone=[s*lo, s*hi], contact=bars[i]["end"])
    swept = shifted = False
    for j in range(i, min(i+7, len(bars))):
        b = bars[j]
        if b["end"] != bars[i]["end"]+(j-i)*F or s*b["close"] < lo:
            return
        tip = e.adverse(b, side)
        op, close = s*b["open"], s*b["close"]
        if role == "break":
            if j > i and s*tip <= hi and close > max(hi, op):
                yield e.idea("V24_retest", b, side, s*lo, **info)
                return
            continue
        if not swept and s*tip < lo < min(op, close) and min(op, close)-s*tip >= abs(close-op):
            yield e.idea("V24_wick", b, side, tip, pad=0, **info)
            yield e.idea("V24_break", b, side, tip, pad=0, wait="break", **info)
            swept = True
        if (not shifted and peak and close > op and s*bars[j-1]["close"] <= s*peak < close):
            shifted = True
            if j+1 < len(bars) and bars[j+1]["start"] == b["end"]:
                far = e.favorable(bars[j-1], side)
                near = e.adverse(bars[j+1], side)
                if s*(near-far) > 0 and s*bars[j+1]["close"] >= lo:
                    yield e.idea("V24_gap", bars[j+1], side, far, wait="return",
                                 near=near, shift=b["end"], **info)


def scan(minutes, reference):
    session, days = {}, []
    yield from daily(minutes, reference, session, days)
    fives, qs, hours = (list(map(e.bar, e.frames(minutes, n))) for n in (5, 15, 60))
    yield from books.timed({e.timing.ms(m.start):e.bar(m) for m in minutes}, fives)
    yield from h1_zones(hours, fives)
    yield from e.channels(minutes, {b["end"]: b for b in fives})
    for bars in tf.sequences(fives):
        yield from books.scan(bars, qs, session)
    for bars in tf.sequences(hours):
        for x in books.scan(bars, days, session, swing=True):
            yield dict(x, rule=x["rule"]+"_H1")
    for x in sweep.scan(minutes, defaultdict(Counter)):
        if x["rule"] in ("V01_stack", "V01_return", "V21_swing", "H4_swing"):
            yield x
    starts = [b["start"] for b in hours]
    for seq in tf.sequences(tf.broker_h4(minutes)):
        for i in range(5, len(seq)):
            yield from h4_triggers(seq, i)
            if i >= 8:
                yield from block_triggers(seq, i, hours, starts)
    by_end = {b["end"]:b for b in qs}
    for _, stream in groupby(enumerate(fives), lambda x: x[1]["start"]-x[0]*F):
        bars = [b for _, b in stream]
        for i,b in enumerate(bars):
            if b["start"] in by_end:
                yield from range_sweep(by_end[b["start"]], bars[i:i+18])
            if i >= 32:
                yield from m5_levels(bars, i)
    yield from e.pocket(qs)
    for _, stream in groupby(enumerate(qs), lambda x: x[1]["start"]-x[0]*Q):
        rows = [b for _, b in stream]
        for i in range(5, len(rows)):
            prior = rows[max(0,i-32):i]
            yield from second(rows, i, tf.levels(prior,"low"))
            for x in tf.staircase(rows, i, prior):
                trigger = x["formation"][-1]
                avg = sum(b["high"]-b["low"] for b in prior[-12:])/len(prior[-12:])
                if abs(x["context"]["line"]-trigger["close"]) <= 3*avg:
                    yield x
