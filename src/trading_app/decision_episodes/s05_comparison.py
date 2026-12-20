"""Paired movement comparisons. Entry selection never receives these outcomes."""

from collections import Counter, defaultdict
from datetime import UTC, datetime

import numpy as np

from . import s05_channels as base
from .s05_structure import DESIGN, RULES


def score(row, times, prices):
    paths = {}
    for rule, sig in row["signals"].items():
        at = sig["at"]
        if sig["reason"] == "ENTER":
            paths[rule] = base.movement(times, prices, at, row["side"], row["scale"])
        else:
            # A missing setup candle is not a decision to stand aside.
            paths[rule] = dict(end=at, score=None if sig["reason"] == "GAP" else 0,
                               reason=sig["reason"], reference=None)
    return dict(row, paths=paths)


def lower_bounds(common):
    weeks = defaultdict(lambda: np.zeros(3))
    for r in common:
        dt = datetime.fromtimestamp(r["start"]*60, UTC)
        weeks[dt.strftime("%G-W%V")] += (r["score"], r["score"]-r["control"], 1)
    if len(weeks) < 2:
        return dict(weeks=len(weeks), signal=None, change=None)
    totals = np.asarray(list(weeks.values()))
    rng = np.random.default_rng(DESIGN["seed"])
    # One sampled week includes its skips, entries and control paths together.
    ix = rng.integers(len(weeks), size=(DESIGN["draws"], len(weeks)))
    samples = totals[ix].sum(axis=1)
    lo = np.quantile(samples[:, :2]/samples[:, 2:], DESIGN["tail"], axis=0)
    return dict(weeks=len(weeks), signal=float(lo[0]), change=float(lo[1]))


def pairs(rows, rule):
    for r in rows:
        if rule not in r["paths"]:
            continue
        control, path = r["paths"]["immediate"], r["paths"][rule]
        yield dict(start=r["start"], end=max(control["end"], path["end"]),
                   score=path["score"], control=control["score"], side=r["side"],
                   approach=r.get("context", {}).get("approach"),
                   reason=r["signals"][rule]["reason"], outcome=path["reason"])


def measure(rows, rule, *, bootstrap=False):
    raw = list(pairs(rows, rule))
    reps = list(base.separated(raw))
    common = [r for r in reps if None not in (r["score"], r["control"])]
    fired = [r for r in common if r["score"]]
    score = sum(r["score"] for r in fired)
    baseline = sum(r["control"] for r in common)
    wins = sum(r["score"] == 1 for r in fired)
    stats = dict(raw=len(raw), reps=len(reps), paired=len(common), passes=len(common)-len(fired),
                 missing=len(reps)-len(common), coverage=len(common)/len(reps) if reps else 0,
                 signals=len(fired), wins=wins, rate=wins/len(fired) if fired else None,
                 sides=dict(Counter(r["side"] for r in fired)),
                 approach=dict(Counter(r["approach"] for r in fired if r["approach"])),
                 score=score, control=baseline, change=score-baseline,
                 triggers=dict(Counter(r["reason"] for r in reps)),
                 outcomes=dict(Counter(r["outcome"] for r in reps)))
    if bootstrap:
        stats["lower"] = lower_bounds(common)
    return stats


def verdict(periods, pooled):
    if any(p["signals"] < DESIGN["min_signals"] or len(p["sides"]) != 2
           or p["coverage"] < DESIGN["min_coverage"] for p in periods):
        return "INSUFFICIENT_EVIDENCE"
    lower = pooled["lower"]
    if (any(min(p["score"], p["change"]) <= 0 for p in periods)
            or lower["signal"] is None or min(lower["signal"], lower["change"]) <= 0):
        return "STOP_NO_STABLE_IMPROVEMENT"
    return "INDEPENDENT_RESEARCH_ONLY"


def summary(rows):
    main = [r for r in rows if r["role"] != "channel"]
    channel = [r for r in rows if r["role"] == "channel"]
    aligned = [r for r in channel if r["aligned"]]
    return dict(maps=dict(Counter(r["role"] for r in rows)),
                main={rule: measure(main, rule) for rule in RULES},
                channel=dict(original=measure(channel, "old_wait"),
                             aligned=measure(aligned, "old_wait"),
                             revised={k: measure(aligned, k) for k in RULES[:-1]}))


def pooled(rows, periods):
    main = [r for r in rows if r["role"] != "channel"]
    result = {}
    for rule in RULES:
        total = measure(main, rule, bootstrap=True)
        blocks = [x["main"][rule] for x in periods]
        total["decision"] = verdict(blocks, total)
        result[rule] = total
    return result
