"""Phase 4.3: pre-outcome capacity and synchronization for the S01 extension."""

from collections import Counter
from datetime import UTC, datetime

import numpy as np

from . import s01_comparison as study
from .tick_outcomes import ms

START = ms(datetime(2024, 1, 1, tzinfo=UTC))
SPLIT = ms(datetime(2025, 1, 1, tzinfo=UTC))
END = ms(datetime(2025, 12, 29, tzinfo=UTC))
DAY = 86_400_000
MINUTE = 60_000
ARMS = ("A", "B", "D")
PERIODS = {"2024": (START, SPLIT), "2025": (SPLIT, END)}
DESIGN = dict(version="S01-EXT-01", registered="1bf9677", start=START, split=SPLIT, end=END,
              arms=list(ARMS), minimum=study.MIN_PAIRS, settlement=study.MIN_COVERAGE,
              match_percent=99, confirmation_minutes=5, pricing="ICMarkets_STANDARD_XAUUSD")


def day(t):
    return datetime.fromtimestamp(t / 1000, UTC).date()


def opportunities(data):
    """Keep the 4.1 decision clock, not its split or its old tick windows."""
    events = study.scan(data, [(None, None, START, END)])
    return select(events)


def select(events):
    selected = {}
    excluded = Counter()
    for kind in ("breakouts", "setups"):
        rows = []
        for row in events[kind]:
            at = row["start"]
            if not START <= at < END:
                raise ValueError("outside extension dates")
            if day(at).weekday() >= 5:
                excluded[kind + "_weekend"] += 1
            elif kind == "setups" and row["origin_ms"] < (SPLIT if at >= SPLIT else START):
                excluded["setups_crossing"] += 1
            else:
                rows.append(row)
        selected[kind] = rows
    return dict(**selected, excluded=dict(excluded))


def capacity(events, calendar):
    """A necessary ceiling, not a prediction of fills, settlement or profit."""
    counts, failed = {}, []
    seen = set()
    for r in events["setups"]:
        key = (r["start"], r["side"])
        if key in seen or day(r["start"]).isoformat() not in calendar:
            raise ValueError("duplicate decision or missing M1 date")
        seen.add(key)

    for name, (left, right) in PERIODS.items():
        def within(rows):
            return [r for r in rows if left <= r["start"] < right]

        origins = within(events["breakouts"])
        rows = within(events["setups"])
        dates = [d for d in calendar if day(left).isoformat() <= d < day(right).isoformat()]
        part = dict(breakouts=study._count(origins), days=len(dates),
                    bars=sum(calendar[d] for d in dates),
                    trend=dict(Counter(r["trend"] for r in rows)))
        if len(origins) < study.MIN_PAIRS or {r["side"] for r in origins} != set(study.SIDES):
            failed.append(name + "_breakouts")
        for sample, pool in (("all", rows), ("repeated", [r for r in rows if r["visits"] >= 2])):
            arms = {}
            for arm in ARMS:
                taken = [r for r in pool if study.accepts(r, arm)]
                skipped = len(pool) - len(taken)
                arms[arm] = dict(**study._count(taken), skipped_vs_a=skipped)
                prefix = f"{name}_{sample}_{arm}"
                if len(taken) < study.MIN_PAIRS:
                    failed.append(prefix + "_too_few")
                if {r["side"] for r in taken} != set(study.SIDES):
                    failed.append(prefix + "_missing_side")
                if arm != "A" and skipped < study.MIN_PAIRS:
                    failed.append(prefix + "_too_few_skips")
            part[sample] = dict(arms=arms, b_only=arms["B"]["total"] - arms["D"]["total"])
        counts[name] = part
    return dict(periods=counts, excluded=events["excluded"], failed=failed,
                decision="STOP_AT_COUNTS" if failed else "REQUIRES_SEPARATE_QUOTES")


def index_bars(bars, start, end):
    """UTC weekdays only. Keep OHLC on the original 0.01 grid, never infer an exit."""
    indexed = {}
    for bar in bars:
        at = ms(bar.start)
        if not start <= at < end or bar.start.weekday() >= 5:
            continue
        values = (bar.open, bar.high, bar.low, bar.close)
        ticks = tuple(round(v * 100) for v in values)
        if any(abs(n - 100*v) >= 1e-6 for n, v in zip(ticks, values)):
            raise ValueError("off-grid M1 price")
        indexed.setdefault(bar.start.date().isoformat(), {})[at] = ticks
    if not indexed:
        raise ValueError("empty M1 calendar")
    return indexed


def mandatory_minutes(setups):
    # At midnight the five completed minutes belong to the previous UTC date.
    required = {}
    for r in setups:
        for i in range(1, DESIGN["confirmation_minutes"] + 1):
            t = r["start"] - i * MINUTE
            required.setdefault(day(t).isoformat(), set()).add(t)
    return required


def alignment(bars, quotes, required):
    """Reject bad two-sided quotes. Compare minute candles, not tick path outcomes."""
    if not len(quotes.t) or not bars:
        raise ValueError("empty synchronization input")
    for prices in (quotes.bid, quotes.ask):
        if (not np.all(np.isfinite(prices)) or np.any(prices <= 0)
                or np.any(np.abs(prices*100 - np.rint(prices*100)) >= 1e-6)):
            raise ValueError("invalid or off-grid price")
    if np.any(quotes.ask < quotes.bid):
        raise ValueError("crossed quote")
    # Compare the union: dropping minutes from either feed cannot improve coverage.
    # Same-ms rows stay in source order for this OHLC check only, never for exits.
    minutes = (quotes.t // MINUTE) * MINUTE
    first = np.r_[0, np.flatnonzero(np.diff(minutes)) + 1]
    last = np.r_[first[1:] - 1, len(minutes) - 1]
    bid = np.rint(quotes.bid*100).astype(np.int64)
    candles = np.column_stack((bid[first], np.maximum.reduceat(bid, first),
                               np.minimum.reduceat(bid, first), bid[last]))
    actual = {int(t): tuple(row) for t, row in zip(minutes[first], candles, strict=True)}
    matched = {t for t in bars.keys() & actual.keys() if bars[t] == actual[t]}
    union = len(bars.keys() | actual.keys())
    missing = sorted(required - matched)
    return dict(quotes=len(quotes.t), bars=len(bars), tick_minutes=len(actual),
                union=union, matched=len(matched), required=len(required),
                failed_required=missing, missing=len(bars.keys() - actual.keys()),
                extra=len(actual.keys() - bars.keys()),
                passed=not missing and len(matched)*100 >= DESIGN["match_percent"]*union)


def representatives(rows):
    """Same transitive grouping as 4.1, but purge across the new year boundary."""
    groups, crossing = [], 0
    latest = first = None
    for row in sorted(rows, key=lambda r: (r["start"], r["id"])):
        if not START <= row["start"] <= row["end"] <= END:
            raise ValueError("invalid evidence bounds")
        if latest is None or row["start"] > latest:
            groups.append(row)
            first = row
        latest = max(latest or 0, row["end"])
        # An excluded member can extend the interval; never replace the first
        # decision with a later one just because it settled or qualified for D.
        if first is not None and first["start"] < SPLIT <= latest:
            groups.pop()
            first = None
            crossing += 1
    return groups, dict(representatives=len(groups), crossing_groups_removed=crossing,
                        overlap_removed=len(rows)-len(groups)-crossing)


def compare(events, calendar, observations):
    if capacity(events, calendar)["failed"]:
        raise ValueError("cannot compare after failed capacity")
    setups = events["setups"]
    by_id = {r["id"]: r for r in observations}
    if (len(observations) != len(by_id) or len(by_id) != len(setups)
            or set(by_id) != {r["id"] for r in setups}):
        raise ValueError("S01 observations do not reconcile")
    rows, overlap = representatives([dict(r, **by_id[r["id"]]) for r in setups])
    results, checks = {}, {arm: {} for arm in ARMS}
    for name, (left, right) in PERIODS.items():
        part = [r for r in rows if left <= r["start"] < right]
        for sample, pool in (("all", part), ("repeated", [r for r in part if r["visits"] >= 2])):
            key = name + "_" + sample
            arms = {arm: study._measure(pool, arm) for arm in ARMS}
            for arm in ARMS:
                checks[arm][key] = study._failures(arms[arm], arm)
            # Only B decisions rejected by D affect the difference. Shared
            # unobserved outcomes cancel here, not in either absolute net.
            versus_b = study._measure([r for r in pool if study.accepts(r, "B")], "D")
            results[key] = dict(arms=arms, d_vs_b=versus_b)
    verdicts = {}
    for arm, tests in checks.items():
        if any(t["support"] for t in tests.values()):
            verdicts[arm] = "INSUFFICIENT_EVIDENCE"
        elif any(t["performance"] for t in tests.values()):
            verdicts[arm] = "STOP_NON_IMPROVEMENT"
        else:
            verdicts[arm] = "REPLICATION_ONLY"
    return dict(results=results, overlap=overlap, checks=checks, verdicts=verdicts)
