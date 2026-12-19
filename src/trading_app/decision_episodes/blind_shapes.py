"""Frozen P1 chart-recognition challenge. Sampling strata are never labels."""

from collections import Counter
from pathlib import Path

import numpy as np

from . import shape_dataset, shape_review
from .artifacts import _contained, read_metadata
from .protocol import content_hash
from .strategy_shapes import EVENT_FIELDS, FAMILIES, SIDES, STAGES

PARENT = "icmarkets-xauusd-batch1-shapes-02"
PARENT_HASH = "ff415842af91c3275e73b0508d6d9bbf062fa8f79386706c976eec5c6062bd0b"
STUDY = "icmarkets-xauusd-blind-shapes-01"
OUTPUT = Path("data/research/xauusd/strategy_blind") / STUDY
REVIEWERS = ("A", "B")
QUOTAS = {"FIT": 12, "VALIDATION": 6}
OPTIONS = ("LONG", "SHORT", "ABSENT", "UNCLEAR")
RUBRIC = {
    "S01": ["Breakout & retest",
            "Price closed through a visible prior turning level, returned from the new "
            "side and now closes away on that side. A first breakout alone is not a retest."],
    "S02": ["Sweep & gap return",
            "Price ran past a recent extreme, reclaimed it, then broke a nearby swing "
            "the other way. A strong push left space between the outer wicks of three "
            "candles. A later candle returned into that gap and price now rejects it."],
    "S03": ["Sweep & block return",
            "After a sweep, reclaim and break the other way, price revisited the range "
            "of the last opposite candle before the push and now rejects it. "
            "A gap is optional. Both S02 and S03 can apply."],
    "S04": ["Repeated level rejection",
            "Two or more distinct earlier turns near one level, with a move away "
            "between visits. Price returns and now rejects it. Several candles "
            "sitting at a level count as one visit, not separate turns."],
}
GUIDE = (
    "Judge the setup completing at the RIGHTMOST M5 candle, not an earlier setup "
    "or a prediction of the next move. M15 gives context. LONG means an upward "
    "rejection or continuation, SHORT the mirror image. Allow small differences "
    "in price, timing and shape. Mark each family separately. ABSENT means no "
    "completed pattern (including clearly unfinished or broken setups). Choose "
    "UNCLEAR for conflicting readings or insufficient evidence. Do not consult "
    "other reviewers, charts, dates, algorithm tags or later prices."
)
GATES = dict(min_joint_coverage=0.75, min_kappa=0.60, min_positive_agreement=0.70,
             min_per_direction={"FIT": 8, "VALIDATION": 4},
             min_absent={"FIT": 24, "VALIDATION": 12})
PROTOCOL = dict(study=STUDY, parent=PARENT_HASH, guide=GUIDE, rubric=RUBRIC,
                choices=OPTIONS, gates=GATES, quota_per_stratum=QUOTAS,
                selection="one_per_continuous_segment_v1", seed=20261219,
                m5_bars=48, m15_max=72, m15_min=20, model_training=False,
                test_opened=False, holdout_opened=False, orders_enabled=False)


def source(root):
    path = shape_dataset.dataset_path(root, PARENT)
    manifest = read_metadata(_contained(path, path / "manifest.json"))[0]
    if manifest["manifest_sha256"] != PARENT_HASH:
        raise ValueError("not the reviewed Phase 1 archive")
    _, data = shape_dataset.inspect(root, PARENT)
    examples = [i for _, _, _, i in shape_review.cases(data)]
    if len(set(examples)) != 12:
        raise ValueError("cannot exclude the illustrated examples")
    return data, examples


def eligible(data, examples):
    t, roles = data["time_utc_s"], data["roles"]
    if np.any(np.diff(t) <= 0) or np.any(t % 300):
        raise ValueError("invalid M5 timeline")
    # One case per continuous run: two charts can never show the same candles.
    # Discard whole runs containing an example shown during Phase 1.
    segment = np.cumsum(np.r_[True, np.diff(t) != 300])
    start = np.flatnonzero(np.r_[True, np.diff(t) != 300])[segment - 1]
    available = ~np.isin(segment, segment[examples])
    # FIT from the first fold only. Use each later validation month once;
    # never recycle those decisions in the expanding fit periods.
    group = (roles[:, 0] == 1).astype(int)
    for j, col in enumerate(roles.T, 2):
        if np.any(group[col == 3]):
            raise ValueError("overlapping development roles")
        group[col == 3] = j
    # Only complete UTC quarter hours; allow up to two M5s after the last.
    idx = np.arange(len(t))
    last = idx - (t // 300) % 3
    count = np.clip((last - start + 1) // 3, 0, PROTOCOL["m15_max"])
    first = last + 1 - 3 * count
    # Enforce a single role for *all* candles, not just the decision.
    boundary = np.maximum.accumulate(np.where(np.r_[True, np.diff(group) != 0], idx, 0))
    ok = (available & (count >= PROTOCOL["m15_min"]) & (first >= boundary)
          & (group > 0) & (idx - start + 1 >= PROTOCOL["m5_bars"]))
    return segment, first, last, {"FIT": ok & (group == 1), "VALIDATION": ok & (group > 1)}


def _strata(data, unit):
    tags = data["tags"]
    confirmed = tags == STAGES.index("CONFIRMED")
    n = confirmed.sum(axis=(1, 2))
    # The unconditioned draw goes first. The rest deliberately enrich rare
    # patterns; these frequencies are NOT estimates of market prevalence.
    yield "UNFILTERED", n >= 0, unit
    yield "OVERLAP", n > 1, unit
    for f, family in enumerate(FAMILIES):
        for s, side in enumerate(SIDES):
            single = (n == 1) & confirmed[:, s, f]
            key = family + "_" + side
            if f == 0:
                visits = data["event_fields"][:, s, EVENT_FIELDS.index("break_prior_visits")]
                yield key + "_REPEATED", single & (visits >= 2), unit // 2
                yield key + "_SINGLE", single & (visits == 1), unit // 2
            else:
                yield key, single, unit
    incomplete = np.isin(tags, [STAGES.index("FORMING"), STAGES.index("RETEST")])
    failed = np.isin(tags, [STAGES.index("FAILED"), STAGES.index("EXPIRED")])
    yield "BROKEN", (n == 0) & failed.any(axis=(1, 2)), unit // 2
    yield "PARTIAL", (n == 0) & incomplete.any(axis=(1, 2)) & ~failed.any(axis=(1, 2)), unit // 2
    yield "ORDINARY", (tags == STAGES.index("ABSENT")).all(axis=(1, 2)), unit


def sample(data, examples):
    segment, first, last, masks = eligible(data, examples)
    used, rows, capacity = set(), [], {}
    rng = np.random.default_rng(PROTOCOL["seed"])
    for role, mask in masks.items():
        capacity[role] = dict(checkpoints=int(mask.sum()), runs=len(np.unique(segment[mask])))
        for name, matches, need in _strata(data, QUOTAS[role]):
            for i in rng.permutation(np.flatnonzero(matches & mask)):
                run = int(segment[i])
                if run in used:
                    continue
                used.add(run)
                rows.append(dict(row=int(i), run=run, first=int(first[i]), last=int(last[i]),
                                 role=role, stratum=name))
                need -= 1
                if not need:
                    break
            if need:
                raise ValueError(f"insufficient independent runs for {role}/{name}")
    if max(x["row"] for x in rows if x["role"] == "FIT") >= min(
            x["first"] for x in rows if x["role"] == "VALIDATION"):
        raise ValueError("development split is not chronological")
    return rows, capacity


def chart(data, case):
    i, first, last = case["row"], case["first"], case["last"]
    if not 0 <= first <= last <= i or i - last > 2:
        raise ValueError("bad chart endpoints")
    t = data["time_utc_s"][first:i + 1]
    if t[-1] - t[0] != (i - first) * 300 or data["time_utc_s"][last] % 900:
        raise ValueError("gap or misaligned M15")
    bars = data["ohlc"][first:i + 1]
    triples = bars[:last - first + 1].reshape(-1, 3, 4)
    if not PROTOCOL["m15_min"] <= len(triples) <= PROTOCOL["m15_max"]:
        raise ValueError("insufficient M15 history")
    m15 = np.column_stack((triples[:, 0, 0], triples[:, :, 1].max(axis=1),
                           triples[:, :, 2].min(axis=1), triples[:, -1, 3]))
    # Same scale and origin in both panes, but no absolute price, calendar,
    # index, tags, split, other rater or any bar after the checkpoint.
    def relative(prices):
        return np.round(prices - bars[-1, 3], 5).tolist()

    return dict(m5=relative(bars[-PROTOCOL["m5_bars"]:]), m15=relative(m15),
                lag_minutes=5 * (i - last))


def packets(data, examples):
    rows, capacity = sample(data, examples)
    charts = [chart(data, case) for case in rows]
    if len(set(map(content_hash, charts))) != len(rows):
        raise ValueError("duplicate chart")
    binding = content_hash([PROTOCOL, rows, charts])
    packets = {}
    for slot in REVIEWERS:
        items = []
        for item, case in zip(charts, rows, strict=True):
            key = content_hash([binding, slot, case["row"]])[:20]
            case[slot] = key
            items.append(dict(id=key, **item))
        items.sort(key=lambda x: x["id"])
        packets[slot] = dict(study=STUDY, slot=slot, binding=binding, guide=GUIDE,
                             rubric=RUBRIC, choices=OPTIONS, items=items)
    summary = {}
    for role in QUOTAS:
        subset = [case for case in rows if case["role"] == role]
        pos = [x["row"] for x in subset]
        complete = (np.isfinite(data["common"][pos]).all(axis=1)
                    & np.isfinite(data["directional"][pos]).all(axis=(1, 2)))
        summary[role] = dict(capacity=capacity[role], charts=len(subset),
                             all_inputs_present=int(complete.sum()),
                             strata=dict(Counter(x["stratum"] for x in subset)))
    return dict(binding=binding, protocol=PROTOCOL, rows=rows, summary=summary), packets
