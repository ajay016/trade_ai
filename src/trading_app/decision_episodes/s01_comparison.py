"""Four predeclared S01 decisions on one development-only opportunity list."""

from collections import Counter
from math import isfinite

import numpy as np

from .chart_features import FRAMES
from .entry_coverage import BOUNDARY, MIN_COVERAGE, MIN_PAIRS, separated
from .strategy_shapes import COMMON, EVENT_FIELDS, FAMILIES, SIDES, STAGES, TRACE

ARMS = ("A", "B", "C", "D")
PERIODS = ("early", "later")
DESIGN = dict(version="S01-01", arms=list(ARMS), profile="two", split_ms=BOUNDARY,
              minimum=MIN_PAIRS, minimum_coverage=MIN_COVERAGE,
              protocol_commit="7c8f947", reference="A", comparison="settled_common_opportunities")


def period(row):
    return "early" if row["start"] < BOUNDARY else "later"


def rejection(ohlc, side, depth):
    """A later impulse away from the level is not itself a rejection there."""
    op, high, low, close = (round(float(p) * 100) for p in ohlc)
    body = close - op
    if side == "LONG":
        wick, tail = op - low, high - close
    else:
        body, wick, tail = -body, high - op, close - low
    return depth <= 0.25 and 0 < body <= wick and 3 * tail <= high - low


def trend(side, at, hourly_end, move):
    # The last closed hour may end exactly at the M5 decision, never after it.
    if hourly_end > at:
        raise ValueError("future hourly context")
    if not hourly_end or hourly_end != at // 3600 * 3600 or not isfinite(move):
        return "missing"
    if move == 0:
        return "flat"
    return "aligned" if (move > 0) == (side == "LONG") else "opposed"


def accepts(row, arm):
    if arm not in ARMS:
        raise ValueError("unknown S01 combination")
    return ((arm not in ("B", "D") or row["rejection"]) and
            (arm not in ("C", "D") or row["trend"] == "aligned"))


def scan(data, chunks):
    """No outcome inputs. Reuse the causal archive, not a newly fitted detector."""
    times = data["time_utc_s"]
    milliseconds = times * 1000
    covered = np.zeros(len(times), dtype=bool)
    for _, _, start, end in chunks:
        a, b = np.searchsorted(milliseconds, (start, end))
        covered[a:b] = True
    family = FAMILIES.index("S01")
    origins = data["trace"][:, :, family, TRACE.index("origin_utc_s")]
    confirmed = data["tags"][:, :, family] == STAGES.index("CONFIRMED")
    events = (origins == times[:, None]) | confirmed
    breaks, setups = [], []
    for i, j in np.argwhere(covered[:, None] & events):
        side, at, origin = SIDES[j], int(times[i]), int(origins[i, j])
        first = int(np.searchsorted(times, origin))
        if (first > i or times[first] != origin or origins[first, j] != origin
                or at - origin > 6 * 300 or confirmed[i, j] != (first < i)):
            raise ValueError("inconsistent S01 breakout clock")
        fields = dict(zip(EVENT_FIELDS, data["event_fields"][i, j], strict=True))
        visits = int(fields["break_prior_visits"])
        if visits < 1:
            raise ValueError("missing prior M15 pivot")
        op, high, low, close = (round(float(p)*100) for p in data["ohlc"][first])
        impulse = (close - op) if side == "LONG" else (op - close)
        activity = float(fields["break_tick_ratio"])
        strong = (2 <= visits <= 3 and impulse > 0 and 5 * impulse >= 3 * (high - low)
                  and activity >= 1.5)
        common = dict(side=side, start=at*1000, visits=visits, strong=strong)
        if first == i:
            breaks.append(common)
            continue
        # The stored ratio is for the first touch, not necessarily this confirmation.
        quiet = float(fields["retest_tick_ratio"]) < min(1.0, activity)
        wick = rejection(data["ohlc"][i], side, float(fields["retest_depth_atr"]))
        hour = int(data["frame_end"][i, tuple(FRAMES).index("H1")])
        direction = trend(side, at, hour, float(data["common"][i, COMMON.index("H1.move3_fraction")]))
        setups.append(dict(**common, id=f"{at}:{side}", shape_row=int(i), origin_ms=origin*1000,
                           rejection=wick, trend=direction, quiet=quiet, h1_end_ms=hour*1000))
    return dict(breakouts=breaks, setups=setups)


def _count(rows):
    return dict(total=len(rows), sides=dict(Counter(r["side"] for r in rows)),
                utc_dates=len({r["start"] // 86_400_000 for r in rows}))


def frequency(events):
    """Gate the shared study before reading any group outcomes, never individual winners."""
    counts, failed = {}, []
    for p in PERIODS:
        origins = [r for r in events["breakouts"] if period(r) == p]
        rows = [r for r in events["setups"] if period(r) == p]
        for key, sample in (("breakouts", origins), ("confirmations", rows)):
            if len(sample) < MIN_PAIRS or {r["side"] for r in sample} != set(SIDES):
                failed.append(f"{p}_{key}")
        strong = [r for r in rows if r["strong"]]
        quiet = [r for r in strong if r["quiet"]]
        counts[p] = dict(breakouts=_count(origins),
                         repeated_breakouts=_count([r for r in origins if r["visits"] >= 2]),
                         strong_breakouts=_count([r for r in origins if r["strong"]]),
                         strong_confirmations=_count(strong), quiet_returns=_count(quiet),
                         trend=dict(Counter(r["trend"] for r in rows)),
                         arms={k: _count([r for r in rows if accepts(r, k)]) for k in ARMS},
                         repeated={k: _count([r for r in rows if r["visits"] >= 2 and accepts(r, k)])
                                   for k in ARMS},
                         trap=_count([r for r in quiet if r["rejection"]]))
    return dict(periods=counts, failed=failed)


def attach(setups, paths):
    """Exact one-to-one match. Family overlap is not an extra fill."""
    pending = {(r["start"], r["side"]): r for r in setups}
    if len(pending) != len(setups):
        raise ValueError("duplicate S01 decision")
    observations = []
    for path in paths:
        candidate = path["candidate"]
        if path["profile"] != DESIGN["profile"] or "S01" not in candidate["families"]:
            continue
        key = (candidate["decision_ms"], candidate["side"])
        row = pending.pop(key, None)
        result = path["result"]
        if (not row or row["shape_row"] != candidate["shape_row"]
                or key != (result["decision_ms"], result["side"])):
            raise ValueError("unmatched S01 decision")
        status, legs, net = result["status"], result["legs"], result["group_net_cents"]
        if (status not in {"NO_FILL", "UNRESOLVED", "SETTLED"}
                or len(legs) != (0 if status == "NO_FILL" else 2)
                or (status == "SETTLED") != (net is not None)):
            raise ValueError("inconsistent group path")
        observations.append(dict(id=row["id"], end=result["evidence_end_ms"], status=status,
                                 first=legs[0]["reason"] if legs else None, net=net,
                                 reason=result["reason"]))
    if pending:
        raise ValueError("missing S01 paths")
    return observations


def _ratio(n, d):
    return n / d if d else None


def _measure(rows, arm):
    taken = [r for r in rows if accepts(r, arm)]
    fills = [r for r in taken if r["status"] != "NO_FILL"]
    tp = sum(r["first"] == "TARGET" for r in fills)
    sl = sum(r["first"] == "ORIGINAL_SL" for r in fills)
    # A missing runner never becomes zero. A skip is zero only on a known A path.
    known = [r for r in rows if r["status"] == "SETTLED"]
    settled = [r for r in known if accepts(r, arm)]
    skipped = [r["net"] for r in known if not accepts(r, arm)]
    # Only unresolved SKIPPED fills can change the cash difference: a shared
    # entry cancels in both arms, even when its own final result is unknown.
    missing = sum(r["status"] == "UNRESOLVED" and not accepts(r, arm) for r in rows)
    net = sum(r["net"] for r in settled)
    return dict(signals=len(taken), fills=len(fills), unresolved=len(fills)-len(settled),
                tp1=tp, stop=sl, first_unknown=len(fills)-tp-sl, tp1_rate=_ratio(tp, tp+sl),
                settled=len(settled), coverage=_ratio(len(settled), len(fills)),
                settled_sides=dict(Counter(r["side"] for r in settled)),
                interruptions=dict(Counter(r["reason"] for r in taken if r["reason"])),
                common=len(known), skipped=len(skipped), missed=sum(n > 0 for n in skipped),
                skipped_unresolved=missing, skipped_mean_cents_to_tie=_ratio(-sum(skipped), missing),
                avoided=sum(n < 0 for n in skipped), wins=sum(r["net"] > 0 for r in settled),
                net_cents=net if known else None, delta_cents=-sum(skipped) if known else None,
                cents_per_opportunity=_ratio(net, len(known)), cents_per_taken=_ratio(net, len(settled)))


def _table(rows):
    return {arm: _measure(rows, arm) for arm in ARMS}


def _failures(x, arm):
    support, performance = [], []
    if x["settled"] < MIN_PAIRS:
        support.append("TOO_FEW_SETTLED")
    if (x["coverage"] or 0) < MIN_COVERAGE:
        support.append("LOW_COVERAGE")
    if set(x["settled_sides"]) != set(SIDES):
        support.append("MISSING_SIDE")
    if not x["tp1"] or not x["stop"]:
        support.append("MISSING_FIRST_EVENT")
    if arm != "A" and x["skipped"] < MIN_PAIRS:
        support.append("TOO_FEW_DIFFERENCES")
    if x["net_cents"] is not None and x["net_cents"] <= 0:
        performance.append("NONPOSITIVE_NET")
    if arm != "A" and x["delta_cents"] is not None and x["delta_cents"] <= 0:
        performance.append("NO_GAIN_VS_A")
    return dict(support=support, performance=performance)


def compare(events, observations):
    counts = frequency(events)
    if counts["failed"]:
        if observations:
            raise ValueError("outcomes supplied after failed screen")
        return dict(counts=counts, decision="STOP_AT_COUNTS")
    indexed = {r["id"]: r for r in observations}
    if (len(indexed) != len(observations) or len(indexed) != len(events["setups"])
            or set(indexed) != {r["id"] for r in events["setups"]}):
        raise ValueError("S01 observations do not match decisions")
    raw = [dict(r, **indexed[r["id"]]) for r in events["setups"]]
    # Partition AFTER deduplication. A filter never gets to replace an overlapping loser.
    shared, overlap = separated(raw)
    samples = {}
    for name, rows in (("all", shared), ("repeated", [r for r in shared if r["visits"] >= 2]),
                       ("single", [r for r in shared if r["visits"] == 1])):
        periods = {p: _table([r for r in rows if period(r) == p]) for p in PERIODS}
        samples[name] = dict(total=_table(rows), periods=periods,
                             sides={s: _table([r for r in rows if r["side"] == s]) for s in SIDES})
    verdict = {}
    for arm in ARMS:
        checks = {f"{name}_{p}": _failures(samples[name]["periods"][p][arm], arm)
                  for name in ("all", "repeated") for p in PERIODS}
        status = ("INSUFFICIENT_EVIDENCE" if any(c["support"] for c in checks.values())
                  else "STOP_NON_IMPROVEMENT" if any(c["performance"] for c in checks.values())
                  else "REPLICATION_ONLY")
        verdict[arm] = dict(status=status, checks=checks)
    decision = ("INDEPENDENT_REPLICATION_ONLY" if any(v["status"] == "REPLICATION_ONLY"
                                                     for v in verdict.values()) else "NO_ADVANCEMENT")
    return dict(counts=counts, raw=_table(raw), overlap=overlap, samples=samples,
                verdict=verdict, decision=decision)
