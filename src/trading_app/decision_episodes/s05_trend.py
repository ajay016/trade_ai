"""P1 S05.3. Match closed-candle decisions before any movement measurement."""
from collections import Counter, defaultdict, deque
from datetime import UTC, datetime
from functools import lru_cache
from statistics import mean, median

import numpy as np

from . import s05_channels as charts, s05_structure as zones

DAY = 1440
PERIODS = {"2010-11": (2010, 2012), "2012-13": (2012, 2014), "2014-15": (2014, 2016)}
CAPACITY = {"2010-11": (729793, 92, 62), "2012-13": (714474, 65, 68),
            "2014-15": (705823, 53, 76)}
DESIGN = dict(lock="2c65f47", days=14, tolerance=0.20, minimum=30, coverage=0.8,
              draws=20000, seed=503, tail=0.005, span=4)


def minute(year):
    return int(datetime(year, 1, 1, tzinfo=UTC).timestamp()//60)


@lru_cache(maxsize=256)
def clocks(utc_hour):
    """2010–15 only. Use UTC transition instants, including US/UK mismatch weeks."""
    dt = datetime.fromtimestamp(utc_hour*3600, UTC)
    y = dt.year
    if not 2010 <= y <= 2015:
        raise ValueError("outside S05.3 clock calendar")

    def sunday(month, day, hour):
        d = datetime(y, month, day, hour, tzinfo=UTC)
        return d.replace(day=day+(6-d.weekday()) % 7)

    uk = int(sunday(3, 25, 1) <= dt < sunday(10, 25, 1))
    us = -5 + int(sunday(3, 8, 7) <= dt < sunday(11, 1, 6))
    return dt.hour, uk, us


def session(at):
    h, uk, us = clocks(at//60)
    london, ny = 8 <= (h+uk) % 24 < 17, 8 <= (h+us) % 24 < 17
    if london and ny:
        return "OVERLAP"
    return "LONDON" if london else "NY" if ny else "OTHER"


def relative(c):
    return c["scale"]/c["previous"]


def compatible(signal, control):
    t, a = signal["start"], control["start"]
    return (signal["role"] == "break" and control["role"] == "trend"
            and signal["side"] == control["side"] and clocks(t//60) == clocks(a//60)
            and 1 <= t//DAY-a//DAY <= DESIGN["days"]
            and abs(relative(control)/relative(signal)-1) <= DESIGN["tolerance"]+1e-12)


def bind(candidates):
    """Newest fit first. Match once even if later evidence is missing or overlaps."""
    pools, last = defaultdict(deque), -1
    for c in candidates:
        t = c["start"]
        if t <= last or c["scale"] <= 0 or c["previous"] <= 0:
            raise ValueError("bad trend chronology or scale")
        last = t
        pool = pools[c["side"], clocks(t//60)]
        while pool and t//DAY-pool[0]["start"]//DAY > DESIGN["days"]:
            pool.popleft()
        if c["role"] == "trend":
            pool.append(c)
            continue
        if c["role"] != "break":
            raise ValueError("unknown candidate")
        other = next((x for x in reversed(pool) if compatible(c, x)), None)
        if other is not None:
            pool.remove(other)
        yield dict(signal=c, control=other)


def setup(times, prices):
    h, q, f = (charts.frames(times, prices, width) for width in (60, 15, 5))
    return list(bind(zones.horizontal(h, q, f, trend_comparison=True)))


def path(c, times, prices):
    t, v = c["start"], c["scale"]
    p = charts.movement(times, prices, t, c["side"], v)
    # A resolution bar may contain a later reversal. Its extrema do not
    # establish what was reachable BEFORE resolution. Exclude that bar.
    if p["score"] is None:
        return dict(p, minutes=None, favorable_v=None, adverse_v=None)
    duration = p["end"]-t
    first = int(np.searchsorted(times, t))
    prior = prices[first:first+duration-1]
    up = down = 0.
    if len(prior):
        up = float((max(prior[:, 1])-p["reference"])/v)
        down = float((p["reference"]-min(prior[:, 2]))/v)
    if c["side"] == "SHORT":
        up, down = down, up
    return dict(p, minutes=duration, favorable_v=up, adverse_v=down)


def score(pairs, times, prices):
    for pair in pairs:
        yield {k: dict(c, path=path(c, times, prices)) if c else None for k, c in pair.items()}


def representatives(rows):
    """Join pairs by any touching path, including transitive and cross-arm overlaps."""
    parents = list(range(len(rows)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    intervals = sorted((arm["start"], arm["path"]["end"], i)
                       for i, r in enumerate(rows) for arm in r.values() if arm)
    latest, owner = -1, None
    for start, end, i in intervals:
        if start <= latest:
            a, b = root(owner), root(i)
            parents[max(a, b)] = min(a, b)
        if end > latest:
            latest, owner = end, i
    return [r for i, r in enumerate(rows) if root(i) == i]


def usable(r):
    return r["control"] is not None and r["control"]["path"]["end"] < r["signal"]["start"]


def known(r):
    return usable(r) and all(c["path"]["score"] is not None for c in r.values())


def outcome(rows):
    a = [r["signal"]["path"]["score"] for r in rows]
    b = [r["control"]["path"]["score"] for r in rows]
    net = sum(a)-sum(b)
    return dict(n=len(rows), wins=a.count(1), control_wins=b.count(1),
                score=sum(a), baseline=sum(b), change=net,
                better=sum(x > y for x, y in zip(a, b, strict=True)),
                worse=sum(x < y for x, y in zip(a, b, strict=True)),
                mean_score=mean(a) if a else None, lift_pp=50*net/len(a) if a else None)


def diagnostic(c):
    v = relative(c)*10000
    age = c["start"]-5-c["zone"]["anchors"][-1]
    return dict(side=c["side"], session=session(c["start"]),
                volatility="low" if v < 10 else "middle" if v < 20 else "high",
                age="young" if age < 720 else "middle" if age < 1440 else "old")


def describe(raw, reps):
    matched = [r for r in reps if usable(r)]
    common = [r for r in matched if known(r)]
    groups = defaultdict(lambda: defaultdict(list))
    for r in common:
        for k, value in diagnostic(r["signal"]).items():
            groups[k][value].append(r)
    arms = {}
    for k, missing in (("signal", -1), ("control", 1)):
        paths = [r[k]["path"] for r in matched]
        arms[k] = dict(reasons=dict(Counter(p["reason"] for p in paths)),
                       worst_for_break=sum(p["score"] if p["score"] is not None else missing
                                           for p in paths),
                       medians={x: median(r[k]["path"][x] for r in common) if common else None
                                for x in ("minutes", "favorable_v", "adverse_v")})
    ratios = [relative(r["control"])/relative(r["signal"]) for r in matched]
    days = [r["signal"]["start"]//DAY-r["control"]["start"]//DAY for r in matched]
    return dict(raw=len(raw), raw_unmatched=sum(r["control"] is None for r in raw),
                representatives=len(reps), overlaps=len(raw)-len(reps),
                unmatched=sum(r["control"] is None for r in reps),
                internal_overlap=sum(r["control"] is not None and not usable(r) for r in reps),
                matched=len(matched), unknown=len(matched)-len(common),
                match_rate=len(matched)/len(reps) if reps else 0.,
                coverage=len(common)/len(matched) if matched else 0.,
                median_days=median(days) if days else None,
                mean_scale_ratio=mean(ratios) if ratios else None,
                max_scale_difference=max((abs(v-1) for v in ratios), default=None),
                **outcome(common), arms=arms,
                groups={k: {v: outcome(g) for v, g in values.items()} for k, values in groups.items()})


def week(t):
    # Monday boundaries relative to the Thursday Unix epoch.
    return (t//DAY+3)//7


def bounds(by_period):
    """Resample intact signal/control pairs in four-week runs, including empty weeks."""
    rng = np.random.default_rng(DESIGN["seed"])
    draws, span = DESIGN["draws"], DESIGN["span"]
    total = np.zeros((draws, 3), dtype=np.int64)
    for label, (start, end) in PERIODS.items():
        first = week(minute(start))
        n = week(minute(end)-1)-first+1
        weeks = np.zeros((n, 3), dtype=np.int64)
        for r in by_period[label]:
            if known(r):
                a, b = r["signal"], r["control"]
                x, y = a["path"]["score"], b["path"]["score"]
                weeks[week(a["start"])-first] += (x, x-y, 1)
        # Sum runs by prefix differences so no draws × weeks × arms cube is needed.
        prefix = np.vstack((np.zeros(3, dtype=np.int64), weeks.cumsum(axis=0)))
        starts = rng.integers(n-span+1, size=(draws, (n+span-1)//span))
        lengths = np.minimum(span, n-np.arange(0, n, span))
        total += (prefix[starts+lengths]-prefix[starts]).sum(axis=1)
    valid = total[:, 2] > 0
    if not valid.all():
        return None
    a, delta = np.quantile(total[:, :2]/total[:, 2:], DESIGN["tail"], axis=0)
    return dict(mean_score=float(a), lift_pp=float(delta*50))


def verdict(periods, lower):
    if any(p["n"] < DESIGN["minimum"] or len(p["groups"].get("side", {})) != 2
           or min(p["match_rate"], p["coverage"]) < DESIGN["coverage"] for p in periods):
        return "PARK_INSUFFICIENT_COVERAGE"
    if any(min(p["score"], p["change"]) <= 0 for p in periods):
        return "STOP_NO_STABLE_GAIN"
    if not lower or min(lower.values()) <= 0:
        return "PARK_IMPRECISE"
    return "INDEPENDENT_RESEARCH_ONLY"


def evaluate(events):
    representatives_by_period = {k: representatives(events[k]) for k in PERIODS}
    periods = {k: describe(events[k], reps) for k, reps in representatives_by_period.items()}
    raw = [r for k in PERIODS for r in events[k]]
    reps = [r for k in PERIODS for r in representatives_by_period[k]]
    lower = bounds(representatives_by_period)
    return dict(periods=periods, pooled=describe(raw, reps), lower=lower,
                decision=verdict(periods.values(), lower))
