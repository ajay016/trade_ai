"""R1b — replay the chart clocks visible in the examples, separately from M5."""
from bisect import bisect_left
from collections import defaultdict
from itertools import groupby
from statistics import median

import numpy as np

from . import source_entries as e, source_retest as study, source_quotes

HOUR, M15 = 60*e.MIN, 15*e.MIN
H4 = 4*HOUR
REPLACE = ("V15_hammer", "V16_engulf", "V17_star", "V17_engulf", "V18_inside",
           "V29_change", "V29_overlap", "V29_raid", "V11_context", "V22_second")
EXTRA = "V29_gap_then_block"
RULES = (*study.ALL, EXTRA)


def broker_h4(minutes):
    """Broker midnight, not UTC midnight. Don't fill the daily maintenance hour."""
    d = e.daily
    for bucket, stream in groupby(minutes, lambda m: d._local_bucket(m.start, "H4", d.offset)):
        rows = list(stream)
        a, b = d._expected_active_interval(bucket, "H4")
        start, end = (d._bucket_utc(v, rows[0].start, d.offset) for v in (a, b))
        if (rows[0].start < start or rows[-1].end > end
                or not 0 <= (end-start)//d.MINUTE-len(rows) <= 5):
            continue
        yield dict(e.timing.candle(rows, end), volume=sum(m.tick_volume for m in rows))


def sequences(rows):
    """Carry levels across scheduled closures, not across absent bars or missing weekdays."""
    seq = []
    for c in rows:
        if seq:
            last = seq[-1]["end"]
            gap = c["start"]-last
            # Only an end-of-day break (Fri 21 UTC to Sun 22 UTC in this archive).
            friday = (last//e.DAY + 3) % 7 == 4
            if gap and not (last % e.DAY == 21*HOUR and
                            gap == (49 if friday else 1)*HOUR):
                yield seq
                seq = []
        seq.append(c)
    if seq:
        yield seq


def inside(mother, baby, prior):
    if (mother["end"] == baby["start"] and
            mother["low"] < baby["low"] <= baby["high"] < mother["high"]):
        for side in e.SIGN:
            yield e.idea("V18_inside", baby, side, e.adverse(mother, side), pad=0,
                         wait="inside", wait_ms=H4, mother=mother, prior_delta=prior,
                         lower_activity=baby["volume"] < mother["volume"])


def levels(rows, edge):
    tol = sum(x["high"]-x["low"] for x in rows)//(10*len(rows))
    return e.levels(rows, edge, None, tol)


def hourly_revisit(name, side, hours, start, block, stop, **context):
    """An H1 touch is NOT a trigger. Wait for the close, then arm its extreme."""
    s = e.SIGN[side]
    near = max(s*block[k] for k in ("open", "close"))
    for i, b in enumerate(hours[:24]):
        if b["start"] != start+i*HOUR or s*(e.adverse(b, side)-stop) < 0:
            return
        if s*e.adverse(b, side) <= near:
            if s*e.favorable(b, side) >= min(s*block[k] for k in ("open","close")):
                yield e.idea(name, b, side, stop, wait="break", wait_ms=HOUR, block=block,
                             far=stop, armed=start, **context)
            return


def blocks(seq, i, hours, starts):
    p = seq[i]
    prev = seq[max(0, i-32):i]
    for side, s in e.SIGN.items():
        if not e.strong(p, side):
            continue
        block = next((b for b in reversed(prev[-5:]) if s*(b["close"]-b["open"]) < 0), None)
        if not block or s*(p["close"]-e.favorable(block, side)) <= 0:
            continue
        if any(s*(x["close"]-e.favorable(block, side)) > 0 for x in prev
               if x["start"] >= block["end"]):
            continue
        # Body anchors are known on completion of the H4 departure. Never
        # use an earlier H1 entry inside that as-yet incomplete H4 candle.
        near = max(s*block[k] for k in ("open", "close"))
        far = min(s*block[k] for k in ("open", "close"))
        offset = bisect_left(starts, p["end"])
        after = hours[offset:offset+24]
        beg = bisect_left(starts, p["start"])
        before = e.recent(hours, beg)
        peaks = e.pivots(before, "high" if side == e.BUY else "low")
        if (len(peaks) >= 2 and s*(peaks[-2]-peaks[-1]) > 0
                and s*(before[-1]["close"]-peaks[-1]) <= 0):
            for h in hours[beg:offset]+after:
                if h["start"] >= p["end"] and s*e.adverse(h, side) <= near:
                    break  # the fresh block already traded before confirmation
                if s*(h["close"]-peaks[-1]) > 0:
                    armed = max(h["end"], p["end"])
                    j = bisect_left(starts, armed)
                    if starts[beg:j] == list(range(p["start"], armed, HOUR)):
                        yield from hourly_revisit("V29_change", side, hours[j:offset+24],
                                                  armed, block, s*far, shift=h["end"])
                    break

        edge = "low" if side == e.BUY else "high"
        lines = levels(prev[:-3], edge)
        for raid in reversed(prev[-3:]):
            tip = e.adverse(raid, side)
            if any(n >= 2 and s*(tip-v) < 0 < s*(raid["close"]-v) for v,n in lines.items()):
                if s*tip <= far and all(s*(e.adverse(b, side)-tip) >= 0
                                       for b in prev[-3:]+[p] if b["start"] >= raid["end"]):
                    yield from hourly_revisit("V29_raid", side, after, p["end"], block,
                                              tip, raid=raid["end"])
                break

        if i+1 >= len(seq) or seq[i+1]["start"] != p["end"] or prev[-1]["end"] != p["start"]:
            continue
        third = seq[i+1]
        low, high = s*e.favorable(prev[-1], side), s*e.adverse(third, side)
        if high <= low or high <= near:
            continue  # no gap, or already touched before the H4 gap was known
        # Gap above demand (below supply for SHORT) is not strict overlap.
        name = "V29_overlap" if low < near else EXTRA
        j = bisect_left(starts, third["end"])
        yield from hourly_revisit(name, side, hours[j:j+24], third["end"], block,
                                  s*far, gap=[s*low, s*high])


def staircase(rows, i, prior):
    """V11: staircase into shift, a still untouched swing beyond it and a fresh gap."""
    if i+1 >= len(rows) or rows[i+1]["start"] != rows[i]["end"]:
        return
    a, b, c = rows[i-1:i+2]
    highs, lows = e.pivots(prior, "high"), e.pivots(prior, "low")
    if min(len(highs), len(lows)) < 2:
        return
    for side, s in e.SIGN.items():
        if not all(s*(v[-2]-v[-1]) > 0 for v in (highs, lows)):
            continue
        far, near = e.favorable(a, side), e.adverse(c, side)
        if s*(near-far) <= 0 or not e.strong(b, side):
            continue
        piv = highs if side == e.BUY else lows
        if not s*a["close"] <= s*piv[-1] < s*b["close"]:
            continue
        line = piv[-2]
        last = max(j for j,x in enumerate(prior) if e.favorable(x, side) == line
                   and 2 <= j < len(prior)-2 and
                   all(s*(line-e.favorable(t, side)) > 0
                       for t in prior[j-2:j]+prior[j+1:j+3]))
        if any(s*(e.favorable(x, side)-line) >= 0 for x in prior[last+1:]+[b,c]):
            continue
        for j in range(i+2, min(i+8,len(rows))):
            x = rows[j]
            if (x["start"] != rows[j-1]["end"] or s*(e.adverse(x, side)-far) < 0 or
                    s*(e.favorable(x, side)-line) >= 0):
                break
            if s*(e.adverse(x, side)-near) <= 0:
                if s*x["close"] > max(s*x["open"], s*near):
                    yield e.idea("V11_context", x, side, far, shift=b["end"], line=line)
                break


def scan(h4, hours, quarters):
    starts = [x["start"] for x in hours]
    for seq in sequences(h4):
        for i in range(5, len(seq)):
            prev = seq[max(0,i-32):i]
            if seq[i]["start"] == prev[-1]["end"]:
                for card in e.candle_videos(seq, i, levels(prev,"low"), levels(prev,"high")):
                    card["context"]["wait_ms"] = H4
                    yield card
                yield from inside(prev[-1], seq[i], prev[-2]["close"]-prev[-5]["close"])
            if i >= 8:
                yield from blocks(seq, i, hours, starts)
    for i in range(5, len(quarters)):
        prior = e.recent(quarters, i)
        if len(prior) < 5 or prior[-1]["end"] != quarters[i]["start"]:
            continue
        for card in e.second_raid(quarters, i, levels(prior,"low")):
            card["context"]["wait_ms"] = 6*M15
            yield card
        yield from staircase(quarters, i, prior)


def simulate(root, chunks, hashes, rules, pending, audits):
    # A broker H4 can straddle midnight UTC. Do not reset the pending
    # clock or lose the bar's opening bid at the UTC file boundary.
    pending = list(pending)
    for batch in study.weeks(chunks):
        start, end = batch[0][2], batch[-1][3]
        ready = [c for c in pending if start <= c["known"] < end]
        if not ready:
            continue
        pending = [c for c in pending if not start <= c["known"] < end]
        blocks = [source_quotes.read(root, c, hashes[c[2]]) for c in batch]
        q = source_quotes.QuoteWindow(*(np.concatenate([getattr(x,k) for _,x in blocks])
                                       for k in ("t","bid","ask")), coverage_end=end)
        rows = list(study.unique(study.resolve(ready, [], q, rules, audits), audits))
        del q
        yield from study.replay(rows, blocks, rules)
        blocks.clear()
    for c in pending:
        audits[c["rule"]]["NO_WINDOW"] += 1


def common(rows):
    # Same observations even across different TP1 distances. A settlement
    # at +4 does not imply a settlement at +6.
    matched = [x["chart"] for x in rows if x["chart"] and
               all(p["status"] == "SETTLED" for p in x["chart"].values())]
    return dict(count=len(matched), cents={
        f"{profile}_{pct}": sum(study.net(p[profile], pct) for p in matched) if matched else None
        for profile in study.PLANS for pct in (60,70)})


def exposure(records, profile):
    """Describe open risk without filling in missing outcomes as wins or losses."""
    paths = [r["chart"][profile] for r in records if r["chart"] and r["chart"][profile]["legs"]]
    settled = [p for p in paths if p["status"] == "SETTLED"]
    unknown = [p for p in paths if p["status"] != "SETTLED"]
    known = sum(p["group_net_cents"] for p in settled)
    stress = 0
    for p in unknown:
        for leg in p["legs"]:
            if leg["reason"]:
                stress += leg["net_cents"]
                continue
            # Scenario only: one tick adverse at the last provable stop.
            # Not a loss cap; a gap can skip straight past it.
            distance = 0 if leg["protected_ms"] else abs(leg["entry"]-leg["original_sl"])
            stress -= (distance+1)*leg["volume_100"]
    risks = [study.s05_stops.risk(p) for p in settled]
    return dict(settled=len(settled), unknown=len(unknown), known_net=known if settled else None,
                median_risk=median(risks) if risks else None,
                stress_total=known+stress if paths else None)


def inside_context(history, card):
    """V18 mentions location/activity/trend but does not quantify a pass rule."""
    mother = card["context"]["mother"]
    baby = card["formation"][-1]
    i = next(i for i,c in enumerate(history) if c["end"] == baby["end"])
    if i < 5 or history[i] != baby or history[i-1] != mother:
        raise ValueError("wrong H4 source candles")
    # Levels were available before the mother. Never use the entire
    # breakout candle's volume when the entry is inside it.
    prior = history[max(0,i-33):i-1]
    support = [v for v in e.pivots(prior,"low") if v <= baby["close"]]
    resistance = [v for v in e.pivots(prior,"high") if v >= baby["close"]]
    return dict(delta=card["context"]["prior_delta"],
                measurements=(mother["volume"],baby["volume"]),
                support=max(support, default=None), resistance=min(resistance, default=None))


def merge(original, replacements, previous_audits, new_audits):
    rows = [r for r in original if r["card"]["rule"] not in REPLACE]
    if any(r["card"]["rule"] not in (*REPLACE, EXTRA) for r in replacements):
        raise ValueError("unexpected replacement")
    rows.extend(replacements)
    audits = {k:v for k,v in previous_audits.items() if k not in REPLACE}
    audits.update(new_audits)
    results = study.summarize(rows, audits, RULES)
    grouped = defaultdict(list)
    for row in rows:
        for tag in row["card"]["tags"]:
            grouped[tag].append(row)
    for name in RULES:
        results[name]["all_settings"] = common(grouped[name])
    return results
