"""Phase 4.2. Audit the same S01 groups, never replace a training label."""

from collections import Counter
from copy import deepcopy
from itertools import permutations
from statistics import median

import numpy as np

from trading_app.simulator.trade_groups import MAX_GAP_MS, PLANS, Group

from . import s01_comparison as study
from . import trade_group_labels as paths
from .entry_coverage import separated
from .tick_outcomes import iso, ms
from .chart_features import utc

DESIGN = dict(version="4.2-01", protocol_commit="fbea3ef", max_bucket=5,
              max_gap_ms=MAX_GAP_MS, profile="two", stress_per_group_cents=[-1000, -2000],
              split_ms=study.BOUNDARY, arms=["A", "B", "D"])


def representatives(events, observations, records):
    """Check the original join before removing overlaps, not after filtering D."""
    records = [p for p in records if p["profile"] == "two" and "S01" in p["candidate"]["families"]]
    if study.attach(events["setups"], records) != observations:
        raise ValueError("changed 4.1 join")
    lookup = {obs["id"]: path["result"] for obs, path in zip(observations, records, strict=True)}
    raw = [dict(row, end=lookup[row["id"]]["evidence_end_ms"]) for row in events["setups"]]
    chosen, _ = separated(raw)
    for row in chosen:
        result = lookup[row["id"]]
        if result["status"] == "NO_FILL":
            continue
        legs = result["legs"]
        closed = [leg["net_cents"] for leg in legs if leg["reason"]]
        if (sum(closed) != result["realized_cents"]
                or (sum(closed) if len(closed) == 2 else None) != result["group_net_cents"]):
            raise ValueError("saved group money mismatch")
        yield dict(id=row["id"], start=row["start"], side=row["side"], visits=row["visits"],
                   arms=[a for a in DESIGN["arms"] if study.accepts(row, a)], result=result)


def unanimous(group, at, quotes):
    """Return a diagnostic state only if all within-ms orders are equivalent."""
    if not group.legs or group.end is not None or not 0 < at-group.last <= MAX_GAP_MS:
        raise ValueError("tie audit requires a fresh open group")
    if len(quotes) < 2 or any(bid <= 0 or ask < bid for bid, ask in quotes):
        return None, "BAD_QUOTE"
    if len(quotes) > DESIGN["max_bucket"]:
        return None, "BUCKET_LIMIT"
    states = []
    for order in permutations(quotes):
        trial = deepcopy(group)
        for bid, ask in order:
            if trial.end is not None:
                break
            # observe enforces strictly increasing timestamps. Check freshness
            # against the same pre-bucket timestamp for every member. Do not
            # invent microseconds: protection timers and exits use the real ms.
            trial.last = group.last
            trial.observe(at, bid, ask)
        states.append(trial)
    if any(vars(trial) != vars(states[0]) for trial in states[1:]):
        return None, "ORDER_DEPENDENT"
    return states[0], "UNANIMOUS"


def trace(result, q, vectors, rules):
    """Reproduce the exact first interruption, then diagnose ties on a copy."""
    start, end = result["decision_ms"], result["evidence_end_ms"]
    i = int(np.searchsorted(q.t, start))
    bid, ask, valid = vectors
    if not i or not valid[i-1] or end >= q.coverage_end or result["status"] != "UNRESOLVED":
        raise ValueError("unsupported S01 development interval")
    g = Group(start, result["side"], PLANS["two"], rules, reference_ms=int(q.t[i-1]))
    checked = False
    ties = []
    silence = None
    while g.end is None and i < len(q.t):
        at = int(q.t[i])
        previous = g.last
        quotes = None
        if valid[i]:
            if at != previous:
                g.observe(at, int(bid[i]), int(ask[i]))
            i += 1
        else:
            j = int(np.searchsorted(q.t, at, side="right"))
            quotes = paths._tie_quotes(q, i, j)
            if j-i > 1:
                g.observe_tie(at, quotes)
            else:
                g.interrupt("INVALID_OR_UNORDERED", at)
            i = j
        if g.end is None:
            continue
        if not checked:
            if g.result() != result:
                raise ValueError("development path did not reproduce")
            checked = True
        if at-previous > MAX_GAP_MS:
            silence = at-previous
            break
        if g.reason != "INVALID_OR_UNORDERED":
            break
        # The frozen simulator interrupts without changing the legs, clocks
        # or previous time. Only the diagnostic copy may attempt to continue.
        before = deepcopy(g)
        before.reason = before.end = None
        nxt, reason = unanimous(before, at, quotes)
        ties.append(dict(at=at, size=len(quotes), verdict=reason,
                         first_after=nxt.legs[0].reason if nxt else None))
        if nxt is None:
            break
        g = nxt

    if g.end is None:
        if q.coverage_end > g.last + MAX_GAP_MS:
            g.interrupt("QUOTE_GAP", g.last + MAX_GAP_MS)
        else:
            g.interrupt("CHUNK_BOUNDARY", q.coverage_end)
    if not checked and g.result() != result:
        raise ValueError("missing canonical interruption")
    return dict(ties=ties, silence_ms=silence, diagnostic=g.result())


def replay(rows, chunks, rules, progress=None):
    """Process only days with unresolved representatives from the pinned split."""
    pending = [r for r in rows if r["result"]["status"] == "UNRESOLVED"]
    needed = [c for c in chunks if any(c[2] <= r["start"] < c[3] for r in pending)]
    seen = set()
    for start, q in paths.quote_blocks(needed, progress):
        vectors = paths.ticks(q)
        for row in pending:
            if start <= row["start"] < q.coverage_end:
                if row["id"] in seen:
                    raise ValueError("duplicate audit day")
                row["audit"] = trace(row["result"], q, vectors, rules)
                seen.add(row["id"])
    if len(seen) != len(pending):
        raise ValueError("missing development interval")
    return dict(chunks=len(needed), ticks=sum(c[1]["quality"]["tick_count"] for c in needed),
                verified_paths=len(seen))


def capacity(primary, smoke, probe, days, smoke_chunk):
    """Metadata only. An older probe can suggest retrieval, never certify a full day."""
    identity = ("broker_name", "broker_server", "broker_symbol", "broker_pricing_type", "account_type")
    if any(x[k] != primary[k] for x in (smoke, probe) for k in identity):
        raise ValueError("different feed")
    start, end = (ms(utc(primary[k])) for k in ("requested_start", "requested_end"))
    secondary = (ms(utc(smoke["requested_start"])), ms(utc(smoke["requested_end"])))
    # Only the two specifically approved request manifests are in scope.
    if (secondary != (ms(utc(smoke_chunk["requested_start"])), ms(utc(smoke_chunk["requested_end"])))
            or not secondary[0] < secondary[1] or not smoke_chunk["quality"]["tick_count"]):
        raise ValueError("invalid smoke coverage")
    distinct = secondary[1] <= start or secondary[0] >= end
    samples = [w for c in probe["chunks_detail"] for w in c["windows"]]
    outside = [w for w in samples if ms(utc(w["end"])) <= start or ms(utc(w["start"])) >= end]
    return dict(development_chunks=len(days), smoke_duplicated=secondary in days,
                first_day=iso(start)[:10], exclusive_end=iso(end)[:10],
                probe_windows=len(samples), outside_windows=len(outside),
                outside_status=dict(Counter(w["status"] for w in outside)),
                outside_errors=sum(bool(w.get("error")) for w in outside),
                outside_positive=sum(w["tick_count"] > 0 for w in outside),
                authorized_separate_chunks=int(distinct), broker_availability="NOT_CHECKED")


def _planned_stop(path):
    # Illustration only: one tick of exit slippage, zero commission. A price
    # jump can be worse. Already closed legs keep their own historical cash.
    return path["realized_cents"] - sum(
        leg["volume_100"] * (1 + (0 if leg["protected_ms"] is not None
                                   else abs(leg["entry"]-leg["original_sl"])))
        for leg in path["legs"] if leg["reason"] is None)


def sensitivity(results):
    """Dollar breakpoints in cents. Never infer a group's net from a partial TP1."""
    complete = [p for p in results if p["status"] == "SETTLED"]
    partial = [p for p in results if p["status"] == "UNRESOLVED"]
    net = sum(p["group_net_cents"] for p in complete)
    booked = sum(p["realized_cents"] for p in partial)
    runners = [p for p in partial if p["legs"][0]["reason"] == "TARGET"]
    n = len(partial)
    return dict(fills=len(results), completed=len(complete), unresolved=n,
                confirmed_wins=sum(p["group_net_cents"] > 0 for p in complete),
                completed_cents=net, booked_in_unresolved_cents=booked,
                unknown_first=n-len(runners), unknown_runner=len(runners),
                protected_runner=sum(p["legs"][1]["protected_ms"] is not None for p in runners),
                missing_group_mean_to_zero_cents=-net/n if n else None,
                remaining_cash_mean_to_zero_cents=-(net+booked)/n if n else None,
                whole_group_stress_cents={str(c): net+n*c for c in DESIGN["stress_per_group_cents"]},
                planned_stop_stress_cents=net+sum(_planned_stop(p) for p in partial))


def comparison(rows, diagnostic=False):
    def path(r):
        if diagnostic and "audit" in r:
            return r["audit"]["diagnostic"]
        return r["result"]

    totals = {k: sensitivity([path(r) for r in rows if k in r["arms"]]) for k in DESIGN["arms"]}
    differences = {}
    for baseline in ("A", "B"):
        # D is a strict subset. Unknown shared outcomes cancel, including
        # any partial TP1 cash. Only entries rejected by D can flip this gap.
        removed = [path(r) for r in rows if baseline in r["arms"] and "D" not in r["arms"]]
        skipped = sensitivity(removed)
        delta = totals["D"]["completed_cents"] - totals[baseline]["completed_cents"]
        if delta != -skipped["completed_cents"]:
            raise ValueError("unpaired S01 comparison")
        differences[baseline] = dict(delta_cents=delta, skipped_unresolved=skipped["unresolved"],
                                    skipped_mean_to_tie_cents=skipped["missing_group_mean_to_zero_cents"],
                                    remaining_mean_to_tie_cents=skipped["remaining_cash_mean_to_zero_cents"])
    return dict(arms=totals, d_minus=differences)


def summarize(rows):
    pending = [r for r in rows if r["result"]["status"] == "UNRESOLVED"]
    gaps = [r["audit"]["silence_ms"] for r in pending if r["audit"]["silence_ms"] is not None]
    return dict(canonical=comparison(rows), diagnostic=comparison(rows, True),
                interruptions=dict(Counter(r["result"]["reason"] for r in pending)),
                ties=dict(Counter(t["verdict"] for r in pending for t in r["audit"]["ties"])),
                gaps=dict(count=len(gaps), min_ms=min(gaps, default=None),
                          median_ms=median(gaps) if gaps else None, max_ms=max(gaps, default=None),
                          over_minute=sum(g > 60000 for g in gaps)),
                newly_settled=sum(r["audit"]["diagnostic"]["status"] == "SETTLED" for r in pending),
                newly_known_first=sum(r["result"]["legs"][0]["reason"] is None
                                      and r["audit"]["diagnostic"]["legs"][0]["reason"] is not None
                                      for r in pending))


def report(evidence):
    rows, inventory = evidence["rows"], evidence["inventory"]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate representative")
    overall = summarize(rows)
    if overall["canonical"]["arms"]["A"]["unresolved"] != evidence["verified"]["verified_paths"]:
        raise ValueError("missing audit path")
    periods = {p: comparison([r for r in rows if study.period(r) == p]) for p in study.PERIODS}
    d = summarize([r for r in rows if "D" in r["arms"]])
    limits = {}
    for p in study.PERIODS:
        chosen = [r for r in rows if "D" in r["arms"] and study.period(r) == p]
        limits[p] = dict(max_possible=len(chosen), minimum=study.MIN_PAIRS,
                         repeated_max_possible=sum(r["visits"] >= 2 for r in chosen))
    unresolved_d = [dict(id=r["id"], decision=iso(r["start"]), side=r["side"],
                         interruption=iso(r["result"]["evidence_end_ms"]), reason=r["result"]["reason"],
                         gap_ms=r["audit"]["silence_ms"], first=r["result"]["legs"][0]["reason"],
                         booked_cents=r["result"]["realized_cents"],
                         protected=r["result"]["legs"][1]["protected_ms"] is not None,
                         ties=r["audit"]["ties"], diagnostic_status=r["audit"]["diagnostic"]["status"],
                         diagnostic_net_cents=r["audit"]["diagnostic"]["group_net_cents"])
                    for r in rows if "D" in r["arms"] and "audit" in r]
    return dict(overall=overall, d=d, periods=periods, capacity=limits, unresolved_d=unresolved_d,
                inventory=inventory, verified=evidence["verified"],
                decision="PARK_S01" if not inventory["authorized_separate_chunks"]
                else "REQUIRES_SEPARATE_REVIEW")
