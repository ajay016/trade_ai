"""Phase 3.3b: observation limits, not an entry policy or a model dataset."""

from collections import Counter, defaultdict
from copy import copy
from datetime import UTC, datetime
from itertools import groupby
from math import isfinite

import numpy as np

from . import entry_timing as timing
from . import trade_group_labels as groups
from .entry_timing_report import ARMS, SPLIT
from .strategy_shapes import COMMON
from .tick_outcomes import QuoteWindow, iso, ms

BOUNDARY = ms(datetime.fromisoformat(SPLIT).replace(tzinfo=UTC))
MINUTE = 60_000
MIN_PAIRS = 30
MIN_COVERAGE = 0.8


def _week(at):
    return datetime.fromtimestamp(at/1000, UTC).strftime("%G-W%V")


def _period(at):
    return "early" if at < BOUNDARY else "later"


def _buckets(rows, key, describe):
    parts = defaultdict(list)
    for row in rows:
        parts[row[key]].append(row)
    return {k: describe(v) for k, v in sorted(parts.items())}


def separated(rows):
    """Merge transitive overlaps globally before looking at side or evidence quality."""
    selected = []
    purged = groups_seen = 0
    latest = first = None
    for row in sorted(rows, key=lambda r: (r["start"], r["id"])):
        if row["end"] < row["start"]:
            raise ValueError("negative observation interval")
        if latest is None or row["start"] > latest:
            first = row
            selected.append(first)
            latest = row["end"]
            groups_seen += 1
        latest = max(row["end"], latest)
        if first is not None and first["start"] < BOUNDARY <= latest:
            selected.pop()
            purged += 1
            first = None
    return selected, dict(groups=groups_seen, crossing_groups_removed=purged,
                          representatives=len(selected))


def capacity(rows):
    """No counterfactual P&L. Counts of paired settlement and both TP1 classes only."""
    picked, overlap = separated(rows)
    result = {}
    for period in ("early", "later"):
        raw = [r for r in rows if _period(r["start"]) == period]
        observed = [r for r in raw if r["touched"]]
        complete = [r for r in observed if r["complete"]]
        coverage = len(complete)/len(observed) if observed else None
        informative = [r for r in picked if _period(r["start"]) == period
                       and r["complete"] and r["filled"]]
        directions = Counter(r["side"] for r in informative)
        classes = {k: Counter(r[k]["first"] for r in informative if r[k]["first"])
                   for k in ARMS}
        failures = []
        if len(informative) < MIN_PAIRS:
            failures.append("TOO_FEW_PAIRS")
        if coverage is None or coverage < MIN_COVERAGE:
            failures.append("LOW_OR_UNKNOWN_COVERAGE")
        if len(directions) != 2:
            failures.append("MISSING_DIRECTION")
        for k in ARMS:
            if set(classes[k]) != {"TARGET", "ORIGINAL_SL"}:
                failures.append(k+"_MISSING_CLASS")
        result[period] = dict(parents=len(raw), observed_touches=len(observed),
                              complete_touched=len(complete), touched_coverage=coverage,
                              informative=len(informative), sides=directions, first=classes,
                              failed=failures)
    return dict(overlap=overlap, periods=result)


def _arm(item):
    legs = item.get("result", {}).get("legs", [])
    return dict(status=item["status"], reason=item["reason"], end=item["end_ms"],
                decision=item["decision_ms"], filled=bool(legs),
                first=legs[0]["reason"] if legs else None)


def observation(parent, a, b):
    return dict(id=parent["id"], start=parent["known_ms"], side=parent["side"],
                week=_week(parent["known_ms"]), end=max(a["end"], b["end"]),
                A=a, B=b, touched=a["decision"] is not None,
                filled=a["filled"] or b["filled"],
                complete=all(x["status"] in ("SKIP", "SETTLED") for x in (a, b)))


def tie_kind(parent, q, clocks):
    """Only permit buckets which cannot cause ANY pending decision in any order.

    Before contact all bids must stay outside the block. During the touch
    candle only its running extreme matters, and max/min commutes. After
    that candle, every price must avoid both the break and cancellation.
    """
    at = clocks["B"]["end_ms"]
    i, j = np.searchsorted(q.t, [at, at+1])
    values = groups._tie_quotes(q, i, j)
    if not values or len(set(values)) < 2:
        return "BAD_QUOTE"
    sign = timing.DIRECTIONS[parent["side"]]
    near, far = ("high", "low") if sign == 1 else ("low", "high")
    prices = [sign*b for b, _ in values]
    if clocks["A"]["decision_ms"] is None:
        return "MAY_TOUCH_OR_CANCEL" if min(prices) <= sign*parent["block"][near] else "INERT"
    limit = max(sign*x[far] for x in (parent["block"], parent["h1"][1]))
    if min(prices) < limit:
        return "MAY_CANCEL"
    end = clocks["retest_end_ms"]
    if at >= end:
        left, right = np.searchsorted(q.t, [end-timing.FIVE, end])
        peak = max(sign*timing.points(float(b)) for b in q.bid[left:right])
        if max(prices) > peak:
            return "MAY_TRIGGER"
    return "INERT"


def _prefix(parent, q, reverse):
    # Work on a private slice, never changing the original pre-fill or execution quotes.
    lo, hi = np.searchsorted(q.t, [parent["armed_ms"], parent["known_ms"]+7*timing.FIVE])
    view = copy(q)
    for key in ("t", "bid", "ask", "valid"):
        setattr(view, key, getattr(q, key)[lo:hi].copy())
    if reverse:
        # Reverse conflicting buckets only *during the wait*, not the OHLC reference.
        for stamp in np.unique(view.t[~view.valid & (view.t >= parent["known_ms"])]):
            a, b = np.searchsorted(view.t, [stamp, stamp+1])
            view.bid[a:b] = view.bid[a:b][::-1]
            view.ask[a:b] = view.ask[a:b][::-1]
    trace = []
    while True:
        clocks = timing.clocks(parent, view)
        if clocks["B"]["reason"] != "INVALID_OR_UNORDERED":
            break
        at = clocks["B"]["end_ms"]
        kind = tie_kind(parent, view, clocks)
        trace.append(dict(at=at, kind=kind))
        if kind != "INERT":
            break
        i, j = np.searchsorted(view.t, [at, at+1])
        view.valid[i:j] = True
    return clocks, trace


def diagnose(row, q, rules):
    """Diagnostic-only: continue waiting past demonstrable non-events, never a gap."""
    parent = row["parent"]
    strict = timing.compare(parent, q, rules)
    if strict != row:
        raise ValueError("canonical pair does not reproduce")
    clocks, trace = _prefix(parent, q, False)
    if (clocks, trace) != _prefix(parent, q, True):
        raise ValueError("order-dependent diagnostic")
    arms = {k: _arm(clocks[k]) for k in ARMS}
    seeds = [dict(side=parent["side"], arm=k, decision_ms=x["decision"])
             for k, x in arms.items() if x["decision"] is not None]
    # Use the original QuoteWindow here. A tie immediately before the trigger
    # still cannot supply the simulator's required fresh, unambiguous reference.
    for seed, _, result in groups.replay(seeds, [(int(q.t[0]), q)], rules, timing.PROFILE,
                                          inert_ties=True):
        k = seed["arm"]
        arms[k] = _arm(dict(status=result["status"], reason=result["reason"], result=result,
                            decision_ms=seed["decision_ms"], end_ms=result["evidence_end_ms"]))
    for k in ARMS:
        if arms[k]["status"] == "TRIGGER":
            raise ValueError("missing replay result")
        if row[k]["status"] != "UNKNOWN" and arms[k] != _arm(row[k]):
            raise ValueError("diagnostic changed prior evidence")
    return dict(original=observation(parent, _arm(row["A"]), _arm(row["B"])),
                diagnostic=observation(parent, arms["A"], arms["B"]), ties=trace)


def diagnostics(pairs, chunks, rules, progress=None):
    """Each frozen 02 pair and its full evidence interval fits one bound UTC day."""
    visited = set()
    for chunk in chunks:
        _, _, start, end = chunk
        day = [r for r in pairs if start <= r["parent"]["known_ms"] < end]
        if not day:
            continue
        if progress:
            progress("Checking " + iso(start)[:10])
        q = QuoteWindow(*groups.read_tick_chunk(chunk), coverage_end=end)
        for row in day:
            p = row["parent"]
            if (p["armed_ms"] < start or p["known_ms"]+7*timing.FIVE > end
                    or max(row[k]["end_ms"] for k in ARMS) >= end):
                raise ValueError("unsupported cross-chunk evidence")
            record = diagnose(row, q, rules)
            if any(record["diagnostic"][k]["reason"] == "SOURCE_END" for k in ARMS):
                raise ValueError("diagnostic requires further source coverage")
            yield record
            visited.add(p["id"])
    if len(visited) != len(pairs):
        raise ValueError("missing bound pair")


def _counts(rows):
    return dict(parents=len(rows), touched=sum(r["touched"] for r in rows),
                informative=sum(r["filled"] and r["complete"] for r in rows),
                complete=sum(r["complete"] for r in rows),
                reasons={k: Counter(r[k]["reason"] or r[k]["status"] for r in rows)
                         for k in ARMS})


def summary(records):
    result = {}
    for key in ("original", "diagnostic"):
        rows = [r[key] for r in records]
        result[key] = dict(**_counts(rows), **capacity(rows),
                           weeks=_buckets(rows, "week", _counts),
                           sides=_buckets(rows, "side", _counts))
    result["first_ties"] = Counter(r["ties"][0]["kind"] for r in records if r["ties"])
    result["all_ties"] = Counter(t["kind"] for r in records for t in r["ties"])
    return result


def sensitivity(pairs):
    """How little unknown B-minus-A cash could flip the frozen comparison's sign?"""
    known = [r["B"]["net_cents"]-r["A"]["net_cents"] for r in pairs
             if all(r[k]["net_cents"] is not None for k in ARMS)]
    missing = len(pairs)-len(known)
    total = sum(known)
    return dict(observed_delta_cents=total, missing=missing,
                missing_total_to_tie_cents=-total if missing else None,
                mean_to_tie_cents=-total/missing if missing else None)


def _minute_screen(parent, minutes):
    """Inventory only. OHLC can rule out contact, never certify a tick or a fill."""
    sign = timing.DIRECTIONS[parent["side"]]
    near, far = ("high", "low") if sign == 1 else ("low", "high")
    level = sign*parent["block"][near]
    limit = max(sign*x[far] for x in (parent["block"], parent["h1"][1]))
    start = parent["known_ms"]
    deadline = min(parent["session_end_ms"], start+6*timing.FIVE)
    for at in range(start, deadline, MINUTE):
        bar = minutes.get(at)
        if not bar:
            return "INCOMPLETE_MINUTES", at
        if sign*timing.points(bar.open) < limit:
            return "OPEN_BEYOND_INVALIDATION", at
        extreme = sign*timing.points(getattr(bar, far))
        if extreme <= level:
            return ("RANGE_ALSO_CROSSES_INVALIDATION" if extreme < limit else "RANGE_RETURNS"), at
    return "NO_RETURN_IN_BARS", None


def inventory(parents, bars, probe):
    """List every uncovered block before using minute ranges to prioritize acquisition."""
    missing = [p for p in parents if not p["tick_covered"]]
    needed = {t for p in missing for t in range(
        p["known_ms"], min(p["session_end_ms"], p["known_ms"]+6*timing.FIVE), MINUTE)}
    minutes, count = {}, 0
    for bar in bars:
        count += 1
        stamp = ms(bar.start)
        if stamp in needed:
            minutes[stamp] = bar
    samples = [w for chunk in probe["chunks_detail"] for w in chunk["windows"]]
    rows = []
    for p in missing:
        start = p["known_ms"]
        end = min(p["session_end_ms"], start+7*timing.FIVE)
        stage, at = _minute_screen(p, minutes)
        sample_windows = [w["status"] for w in samples
                          if w["start"] < iso(end) and w["end"] > iso(start)]
        rows.append(dict(id=p["id"], side=p["side"], broker_day=p["day"],
                         utc_date=iso(start)[:10], armed_utc=iso(p["armed_ms"]),
                         block_utc=iso(start), latest_trigger_exclusive_utc=iso(end),
                         minute_screen=stage, first_relevant_utc=iso(at) if at else None,
                         overlapping_probe_windows=sample_windows))
    return rows, count


def inventory_summary(rows):
    def describe(selection):
        return dict(blocks=len(selection), utc_dates=len({r["utc_date"] for r in selection}),
                    sides=Counter(r["side"] for r in selection))
    possible = [r for r in rows if r["minute_screen"].startswith("RANGE_")]
    return dict(**describe(rows), stages=Counter(r["minute_screen"] for r in rows),
                range_candidates=describe(possible),
                candidate_dates=sorted({r["utc_date"] for r in possible}),
                overlap_with_probe=Counter(s for r in rows for s in r["overlapping_probe_windows"]))


def legacy_rows(paths, shapes):
    """One TP1 observation per old decision/side. A second exit split is not new data."""
    seen = {}
    for path in paths:
        seed, result = path["candidate"], path["result"]
        at = seed["decision_ms"]
        key = (at, seed["side"])
        index = seed["shape_row"]
        if not 0 <= index < len(shapes["time_utc_s"]) or shapes["time_utc_s"][index]*1000 != at:
            raise ValueError("legacy decision timestamp mismatch")
        ratio = float(shapes["common"][index, COMMON.index("M5.tick_ratio")])
        activity = ("UNAVAILABLE" if not isfinite(ratio) else "BELOW_PRIOR_20"
                    if ratio < 1 else "AT_OR_ABOVE_PRIOR_20")
        leg = result["legs"][0] if result["legs"] else None
        state = "NO_FILL" if not leg else leg["reason"] or "MISSING"
        end = leg["exit_ms"] if leg and leg["exit_ms"] is not None else result["evidence_end_ms"]
        # The runner can end much later; only TP1 vs initial stop is at issue.
        event = dict(id=f"{at}-{key[1]}", start=at, end=end, state=state,
                     side=key[1], families=seed["families"], week=_week(at),
                     period=_period(at), hour_utc=iso(at)[11:13], activity=activity,
                     reason=result["reason"] if state in ("MISSING", "NO_FILL") else None)
        pair = seen.setdefault(key, {})
        if path["profile"] in pair:
            raise ValueError("duplicate legacy profile")
        pair[path["profile"]] = event
    for pair in seen.values():
        if set(pair) != {"two", "three"} or pair["two"] != pair["three"]:
            raise ValueError("legacy TP1 profiles disagree")
        yield pair["two"]


def legacy_summary(rows):
    def describe(items):
        states = Counter(r["state"] for r in items)
        known = states["TARGET"]+states["ORIGINAL_SL"]
        fills = len(items)-states["NO_FILL"]
        return dict(states=states, known=known, fills=fills,
                    coverage=known/fills if fills else None,
                    missing_reasons=Counter(r["reason"] for r in items if r["state"] == "MISSING"))

    picked, overlap = separated([r for r in rows if r["state"] != "NO_FILL"])
    by_family = defaultdict(list)
    for r in rows:
        for family in r["families"]:
            by_family[family].append(r)
    return dict(all=describe(rows), overlap=overlap, representatives=describe(picked),
                periods_after_overlap=_buckets(picked, "period", describe),
                weeks=_buckets(rows, "week", describe), sides=_buckets(rows, "side", describe),
                hours=_buckets(rows, "hour_utc", describe),
                activity=_buckets(rows, "activity", describe),
                families={key: describe(group) for key, group in by_family.items()})
