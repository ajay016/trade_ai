"""P1 3.3a: freeze block opportunities before any return, then compare two clocks.

All event times are UTC milliseconds. Chart prices and simulator prices in the
artifact are integer XAUUSD points (.01); quoted bid, not midpoint, sets triggers.
"""

from collections import Counter
from datetime import timedelta
from itertools import groupby, islice

import numpy as np

from trading_app.research.session_resampling import _bucket_utc, _local_bucket
from trading_app.simulator.trade_groups import MAX_GAP_MS, PLANS

from . import daily_sweep as daily
from . import trade_group_labels as groups
from .chart_features import FrameAggregator
from .tick_outcomes import QuoteWindow, iso, ms

FIVE = 300_000
HOUR = 12 * FIVE
DIRECTIONS = {"LONG": 1, "SHORT": -1}
PROFILE = {"two": PLANS["two"]}


def points(price):
    value = round(price * 100)
    if abs(price * 100 - value) >= 1e-6:
        raise ValueError("bar price off XAUUSD point grid")
    return value


def candle(bars, end):
    return dict(start=ms(bars[0].start), end=ms(end), open=points(bars[0].open),
                high=points(max(b.high for b in bars)), low=points(min(b.low for b in bars)),
                close=points(bars[-1].close))


def reclaim(prior, current):
    if prior is None or current is None:
        return "UNVERIFIED"
    up, down = current["high"] > prior["high"], current["low"] < prior["low"]
    if up and down:
        return "DOUBLE"
    if prior["low"] < current["close"] < prior["high"]:
        if down:
            return "LONG"
        if up:
            return "SHORT"
    return "NONE"


def first_push(bars, armed, sign):
    """Never wait for a second, nicer push if the first has no usable block."""
    for i, b in enumerate(bars):
        if b["start"] != armed + i * FIVE:
            return None, "MISSING_M5"
        if i < 3 or sign * (b["close"] - b["open"]) <= 0:
            continue
        edge = "high" if sign == 1 else "low"
        if sign * b["close"] <= max(sign * x[edge] for x in bars[i-3:i]):
            continue
        block = next((x for x in reversed(bars[max(0, i-5):i])
                      if sign * (x["close"] - x["open"]) < 0), None)
        if not block:
            return None, "NO_OPPOSITE"
        if sign * (b["close"] - block[edge]) <= 0:
            return None, "BLOCK_NOT_CLEARED"
        return (bars[:i+1], block), "PUSH"
    return None, "NO_PUSH" if len(bars) == 12 else "INCOMPLETE_HOUR"


def swings(bars, sign):
    """Only M5 extremes with two closed neighbours on each side, this session."""
    edge = "high" if sign == 1 else "low"
    prices = [sign * x[edge] for x in bars]
    return [bars[i][edge] for i in range(2, len(bars)-2)
            if bars[i+2]["end"] - bars[i-2]["start"] == 5 * FIVE
            and prices[i] > max(prices[i-2:i] + prices[i+1:i+3])]


def scan(minutes, reference, ranges):
    """One forward scan. Today's completeness can only affect a later day."""
    verified, checks, biases, parents = {}, Counter(), Counter(), []
    stages = {name: {s: Counter() for s in DIRECTIONS} for name in ("archive", "tick_dates")}
    total = 0

    for bucket, items in groupby(minutes, lambda b: _local_bucket(b.start, "D1", daily.offset)):
        rows = list(items)
        total += len(rows)
        day = bucket.date()
        if day.weekday() >= 5:
            checks["weekend"] += 1
            continue
        prior = daily.prior_weekday(day)
        days = [verified.get(daily.prior_weekday(prior)), verified.get(prior)]
        bias = reclaim(*days)
        biases[bias] += 1
        midnight = _bucket_utc(bucket, rows[0].start, daily.offset)
        end = ms(midnight + timedelta(days=1))
        hours, fives = {}, []
        for width, frame in ((60, FrameAggregator(60)), (5, FrameAggregator(5))):
            for minute in rows:
                bar = frame.push(minute)
                if bar:
                    record = candle([bar], bar.end)
                    if width == 60:
                        hours[record["end"]] = record
                    else:
                        fives.append(record)

        for armed, batch in groupby(fives, lambda b: b["start"] // HOUR * HOUR):
            bars = list(batch)
            h1 = [hours.get(armed-HOUR), hours.get(armed)]
            hourly = reclaim(*h1)
            for side, sign in DIRECTIONS.items():
                push, why = first_push(bars, armed, sign)
                # Hours without a push are attributed to their start for the funnel.
                timestamp = push[0][-1]["end"] if push else armed
                covered = any(a <= timestamp < b for a, b in ranges)
                counters = [stages["archive"][side]]
                if covered:
                    counters.append(stages["tick_dates"][side])
                for c in counters:
                    c["hours"] += 1
                    c[why] += 1
                    if hourly == side:
                        c["h1_reclaim"] += 1
                        if bias == side:
                            c["aligned_hours"] += 1
                            c["aligned_" + why] += 1
                if not push or hourly != side:
                    continue
                history, block = push
                adverse = "low" if sign == 1 else "high"
                lost = any(sign * (b[adverse] - h1[1][adverse]) < 0 for b in history)
                for c in counters:
                    c["h1_lost" if lost else "h1_blocks"] += 1
                    if not lost:
                        c["after_h1_" + bias] += 1
                    if bias == side and lost:
                        c["aligned_lost"] += 1
                if lost or bias != side:
                    continue
                for c in counters:
                    c["parents"] += 1
                past = [b for b in fives if b["end"] <= timestamp]
                parents.append(dict(
                    id=f"{armed}-{side}-{block['start']}", side=side, day=str(day),
                    d1=days, h1=h1, armed_ms=armed, known_ms=timestamp,
                    session_end_ms=end, block=block, formation=history,
                    swings=swings(past, sign), tick_covered=covered,
                ))

        status, start = daily.verify_day(bucket, rows, reference)
        checks[status] += 1
        if start is not None:
            verified[day] = candle(rows, midnight + timedelta(days=1))

    return parents, dict(m1_count=total, daily_checks=checks, daily_context=biases, **stages)


def aligned(parent, quotes):
    """Cross-check completed push candles against raw bids before taking any signal."""
    for b in parent["formation"]:
        i, j = np.searchsorted(quotes.t, [b["start"], b["end"]])
        if i == j:
            return False
        bids = quotes.bid[i:j]
        if not np.isfinite(bids).all():
            return False
        observed = [points(float(x)) for x in (bids[0], bids.max(), bids.min(), bids[-1])]
        if observed != [b[k] for k in ("open", "high", "low", "close")]:
            return False
    return True


def clocks(parent, q):
    """A sees only the first return. B waits for a strictly later candle.

    Never look up the high of the full retest ahead of time. In particular
    its extreme can occur BEFORE the first touch. Include that prefix in B.
    """
    known = parent["known_ms"]
    sign = DIRECTIONS[parent["side"]]
    block = parent["block"]
    near, far = ("high", "low") if sign == 1 else ("low", "high")
    adverse = max(sign * block[far], sign * parent["h1"][1][far])
    deadline = min(parent["session_end_ms"], known + 6 * FIVE)
    touch = retest_end = extreme = None
    detail = dict(break_level=None, retest_end_ms=None, trigger_bid=None, touch_bid=None)

    def finish(reason, end, *, unknown=False, confirmed=False):
        def arm(at):
            return dict(status="TRIGGER" if at is not None else "UNKNOWN" if unknown else "SKIP",
                        reason=None if at is not None else reason,
                        decision_ms=at, end_ms=end if at is None else at)

        return dict(A=arm(touch), B=arm(end if confirmed else None), **detail)

    if not aligned(parent, q):
        return finish("BID_MISMATCH", known, unknown=True)
    last = q.reference(known)
    if last is None:
        return finish("NO_FRESH_REFERENCE", known, unknown=True)
    previous = int(q.t[last])
    bar_start = None
    for i in range(last+1, len(q.t)):
        at = int(q.t[i])
        if at >= deadline:
            break
        if at - previous > MAX_GAP_MS:
            return finish("QUOTE_GAP", previous + MAX_GAP_MS, unknown=True)
        if not q.valid[i]:
            return finish("INVALID_OR_UNORDERED", at, unknown=True)
        previous = at
        price = sign * points(float(q.bid[i]))
        if price < adverse:
            return finish("INVALIDATED" if touch is not None else "JUMP_THROUGH", at)
        if touch is not None and at >= retest_end:
            detail["break_level"] = sign * extreme
            if price > extreme:
                detail["trigger_bid"] = sign * price
                return finish(None, at, confirmed=True)
            continue
        bucket = at // FIVE * FIVE
        if bucket != bar_start:
            bar_start, extreme = bucket, price
        extreme = max(extreme, price)
        if touch is None and price <= sign * block[near]:
            touch, retest_end = at, bucket + FIVE
            detail.update(touch_bid=sign * price, retest_end_ms=retest_end)
            deadline = min(parent["session_end_ms"], retest_end + FIVE)

    if previous + MAX_GAP_MS < min(deadline, q.coverage_end):
        return finish("QUOTE_GAP", previous + MAX_GAP_MS, unknown=True)
    if deadline > q.coverage_end:
        return finish("SOURCE_END", q.coverage_end, unknown=True)
    if deadline == parent["session_end_ms"]:
        return finish("SESSION_END", deadline)
    return finish("NO_RETURN" if touch is None else "NO_BREAK", deadline)


def geometry(parent, leg):
    sign = DIRECTIONS[parent["side"]]
    near, far = ("high", "low") if sign == 1 else ("low", "high")
    entry = leg["entry"]
    hourly = sign * (parent["h1"][0][near] - entry)
    distance = sign * (entry - parent["block"][far])
    return dict(to_far_edge=distance, hourly_room=hourly,
                swing_room=min((sign * (p-entry) for p in parent["swings"]
                                if sign * (p-entry) > 0), default=None),
                stop_inside_block=(parent["block"]["low"] <= leg["original_sl"]
                                   <= parent["block"]["high"]),
                stop_not_beyond_block=distance >= PROFILE["two"].stop,
                tp_beyond_hourly=[t > hourly for t in PROFILE["two"].targets])


def compare(parent, q, rules, following=()):
    """Use the unchanged 02 engine, including its handling of non-event ties."""
    row = dict(parent=parent, **clocks(parent, q))
    seeds = []
    for arm in ("A", "B"):
        item = row[arm]
        item["net_cents"] = 0 if item["status"] == "SKIP" else None
        if item["status"] == "TRIGGER":
            seeds.append(dict(arm=arm, side=parent["side"], decision_ms=item["decision_ms"]))

    def blocks():
        yield int(q.t[0]), q
        yield from following

    # Stop decoding only once both policies settle or lose evidence, never at
    # a candle or file boundary. A missing interval is not a zero cash result.
    paths = groups.replay(seeds, blocks(), rules, PROFILE, inert_ties=True)
    for seed, _, result in islice(paths, len(seeds)):
        item = row[seed["arm"]]
        item.update(status=result["status"], reason=result["reason"], result=result,
                    end_ms=result["evidence_end_ms"], net_cents=result["group_net_cents"])
        if result["legs"]:
            item["geometry"] = geometry(parent, result["legs"][0])
    if any(row[k]["status"] == "TRIGGER" for k in ("A", "B")):
        raise ValueError("missing arm result")
    return row


def study(parents, chunks, rules, progress=None):
    """Hash all bound chunks upstream; decode relevant days and continuations on demand."""
    cache = {}
    starts = [c[2] for c in chunks]

    def window(i):
        if i not in cache:
            if progress:
                progress("Reading " + iso(starts[i])[:10])
            cache[i] = QuoteWindow(*groups.read_tick_chunk(chunks[i]), coverage_end=chunks[i][3])
        return cache[i]

    def contiguous(i):
        return i + 1 < len(chunks) and chunks[i][3] == starts[i+1]

    def following(i):
        while contiguous(i):
            i += 1
            yield starts[i], window(i)

    for parent in parents:
        if not parent["tick_covered"]:
            continue
        known = parent["known_ms"]
        i = int(np.searchsorted(starts, known, side="right")) - 1
        if i < 0 or known >= chunks[i][3]:
            raise ValueError("outside bound quote ranges")
        for old in list(cache):
            if old < i-1:
                del cache[old]
        first = i
        if i and parent["armed_ms"] < starts[i] and contiguous(i-1):
            first -= 1
        if known + 7 * FIVE > chunks[i][3] and contiguous(i):
            i += 1
        if first == i:
            q = window(i)
        else:
            pieces = [window(k) for k in range(first, i+1)]
            q = QuoteWindow(*(np.concatenate([getattr(w, key) for w in pieces])
                              for key in ("t", "bid", "ask")), coverage_end=chunks[i][3])
        yield compare(parent, q, rules, following(i)), q
