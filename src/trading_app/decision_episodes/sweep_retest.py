"""R1c: distinguish a sweep of an earlier pivot from a previous-bar sweep."""
from collections import defaultdict

from . import source_entries as e, source_frames as tf, source_retest as study

CONTROLS = ("V05_retest", "V21_high", "V01_stack")
RULES = (*CONTROLS, "V21_first", "previous_level", "V21_swing", "H4_swing",
         "combo_reject", "combo_push", "combo_return", "V01_return")
PAIRS = (("V21_first", "previous_level"), ("previous_level", "V21_swing"),
         ("V21_swing", "combo_reject"), ("combo_reject", "combo_return"),
         ("combo_push", "combo_return"), ("V01_stack", "V01_return"))


def level(prior, side, previous=False):
    """Only use bars completed before the sweep started. A touch spends a level."""
    if previous:
        return (e.adverse(prior[-1], side), prior[-1]["end"], prior[-1]["end"]) if prior else None
    bars = prior[-32:]
    sign = e.SIGN[side]
    prices = [sign * e.adverse(c, side) for c in bars]
    for i in range(len(bars)-3, 1, -1):
        # Strictly beyond both left neighbours and ALL later bars, including
        # the two needed to confirm the pivot. Mirror high/low using sign.
        if prices[i] < min(prices[i-2:i] + prices[i+1:]):
            return sign * prices[i], bars[i]["end"], bars[i+2]["end"]
    return None


def sweeps(bars, previous=False):
    for sequence in tf.sequences(bars):
        for i, c in enumerate(sequence):
            hits = []
            for side, sign in e.SIGN.items():
                point = level(sequence[max(0, i-32):i], side, previous)
                if point is None:
                    continue
                line, pivot, confirmed = point
                tip = e.adverse(c, side)
                if (sign*(c["open"]-line) > 0 and sign*(tip-line) < 0
                        and sign*(c["close"]-line) > 0):
                    hits.append((side, dict(hour=c["end"], pivot=pivot, confirmed=confirmed,
                                            line=line, extreme=tip)))
            if len(hits) == 1:
                yield hits[0]


def following(by_start, start, width, deadline):
    for at in range(start, deadline, width):
        c = by_start.get(at)
        if not c or c["end"] != at+width or c["end"] > deadline:
            break
        yield c


def rejection(name, bars, side, context):
    sign, line = e.SIGN[side], context["line"]
    for c in bars:
        if (sign*(e.adverse(c, side)-line) <= 0 and sign*(c["close"]-line) > 0
                and sign*(c["close"]-c["open"]) > 0):
            yield e.idea(name, c, side, e.adverse(c, side), **context)
            return


def returns(name, push, block, deadline):
    """Arm on push close. Actual return/cancellation is resolved in bid order."""
    start, side = push["known"], push["side"]
    closing = start//e.DAY*e.DAY + 21*tf.HOUR
    if start > closing:
        closing += e.DAY
    wait = min(deadline, closing, start+6*e.FIVE) - start
    if wait > 0:
        yield e.idea(name, push["formation"][-1], side, push["anchor"], wait="return",
                     near=e.favorable(block, side), cancel=push["anchor"], wait_ms=wait,
                     **push["context"])


def combinations(bars, quarters, side, context):
    """Stop consuming M5s on invalidation, without discarding earlier decisions."""
    start, sign = context["hour"], e.SIGN[side]
    deadline = start + tf.HOUR
    confirmed = None
    after = []
    for c in bars:
        if sign*(e.adverse(c, side)-context["extreme"]) < 0:
            break
        if confirmed is None:
            at = c["end"]
            if (at-start) % tf.M15 == 0:
                q = quarters.get(at)
                if not q:
                    break
                if e.timing.reclaim(quarters.get(q["start"]), q) == side:
                    confirmed = at
        else:
            after.append(c)
    if confirmed is None:
        return
    ctx = dict(context, quarter=confirmed)
    yield from rejection("combo_reject", after, side, ctx)
    push, _ = e.timing.first_push(after, confirmed, sign)
    if push:
        history, block = push
        card = e.idea("combo_push", history[-1], side, e.adverse(block, side),
                      block=block["end"], **ctx)
        yield card
        # The entire block was formed inside the sweep extreme. Any jump
        # past that extreme must also jump past the block's cancel edge.
        yield from returns("combo_return", card, block, deadline)


def controls(fives, quarters, hours):
    by_end = {x["end"]: x for x in fives}
    seen = set()
    for c in e.stacked(fives, quarters, hours):
        yield c
        ctx = c["context"]
        if c["rule"] == "V21_high" and ctx["hour"] not in seen:
            seen.add(ctx["hour"])
            yield dict(c, rule="V21_first")
        elif c["rule"] == "V01_stack":
            yield from returns("V01_return", c, by_end[ctx["block"]], c["known"]+6*e.FIVE)


def scan(minutes, counts):
    fives, qs, hours = (list(map(e.bar, e.frames(minutes, w))) for w in (5, 15, 60))
    quarters = {x["end"]: x for x in qs}
    yield from controls(fives, quarters, {x["end"]: x for x in hours})
    small = {x["start"]: x for x in fives}
    for name, bars, width, lower, step in (
            ("previous_level", hours, tf.HOUR, small, e.FIVE),
            ("V21_swing", hours, tf.HOUR, small, e.FIVE),
            ("H4_swing", tf.broker_h4(minutes), tf.H4, {x["start"]: x for x in qs}, tf.M15)):
        for side, ctx in sweeps(bars, previous=name == "previous_level"):
            counts[name][side] += 1
            at = ctx["hour"]
            window = list(following(lower, at, step, at+width))
            yield from rejection(name, window, side, ctx)
            if name == "V21_swing":
                yield from combinations(window, quarters, side, ctx)


def settled(row):
    return row["chart"] and all(row["chart"][f"{n}_5"]["status"] == "SETTLED" for n in (2, 3))


def totals(rows):
    """Same groups settled with BOTH target arrangements, in cents and initial risk."""
    result = {"count": len(rows)}
    for n in ("2", "3"):
        paths = [r["chart"][n+"_5"] for r in rows]
        result[n] = dict(cents=sum(study.net(p, 60) for p in paths) if paths else None,
                         mean_r=sum(study.net(p, 60)/study.s05_stops.risk(p)
                                    for p in paths)/len(paths) if paths else None)
    return result


def parent_time(card):
    if card["rule"].startswith("V01_"):
        return card["known"]
    return card["context"]["hour"]


def match(left, right):
    """Align by opportunity, never by outcomes or nearest entry timestamp."""
    def index(rows):
        result = {}
        for row in rows:
            c = row["card"]
            at = parent_time(c)
            key = (at, c["side"])
            if key in result:
                raise ValueError("repeated parent in single-entry comparison")
            result[key] = row
        return result

    a, b = index(left), index(right)
    common = sorted(a.keys() & b.keys())
    done = [k for k in common if settled(a[k]) and settled(b[k])]
    return dict(left_only=len(a)-len(common), right_only=len(b)-len(common),
                common=len(common), completed=len(done),
                sufficient=len(done) >= 30 and 5*len(done) >= 4*len(common),
                left=totals([a[k] for k in done]), right=totals([b[k] for k in done]))


def results(records, audits):
    checked = study.summarize(records, audits, rules=RULES)
    samples = defaultdict(list)
    for row in records:
        card = row["card"]
        samples[card["rule"], card["side"]].append(row)
    split = study.entry_coverage.BOUNDARY
    sides, pairs = {}, {}
    for side in e.SIGN:
        sides[side], pairs[side] = {}, {}
        for name in RULES:
            sample = samples[name, side]
            if not sample:
                continue
            sides[side][name] = dict(
                signals=len(sample), joint=totals([x for x in sample if settled(x)]),
                stress={n: tf.exposure(sample, n+"_5") for n in ("2", "3")},
                common_grid=tf.common(sample),
                profiles={f"{t}_{p}": study.comparison(sample, t, p)
                          for t in (4, 5, 6) for p in (60, 70)})
        for left, right in PAIRS:
            a, b = samples[left, side], samples[right, side]
            if not a and not b:
                continue
            result = {"all": match(a, b)}
            for period in ("early", "later"):
                def part(rows):
                    return [r for r in rows if (parent_time(r["card"]) < split) == (period == "early")]
                result[period] = match(part(a), part(b))
            result["supported"] = all(result[k]["sufficient"] for k in ("early", "later"))
            pairs[side][left+"__"+right] = result
    return dict(by_side=sides, comparisons=pairs,
                signals={name: stats["signals"] for name, stats in checked.items()})
