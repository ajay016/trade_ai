"""P1 only: independent native-quote diagnostic of the S05.2 clocks, no broker imports."""

from collections import Counter, defaultdict
from dataclasses import asdict

import numpy as np

from trading_app.simulator import trade_groups as engine

from . import chart_dataset, entry_timing, s05_structure, shape_dataset, tick_source
from . import trade_group_labels as groups
from .chart_features import utc
from .tick_outcomes import ms

START = utc("2026-04-06T00:00:00+00:00")
END = utc("2026-07-03T00:00:00+00:00")
PROFILE = {"two": engine.PLANS["two"]}
TAGS = ("touch_now", "break_now", *s05_structure.RULES)


def native(root):
    protocol = shape_dataset._protocol(root)
    chunks = tick_source.tick_chunks(root, protocol)
    if len(chunks) != 64 or chunks[0][2] != ms(START) or chunks[-1][3] != ms(END):
        raise ValueError("different native development window")
    candles = [item for item in chart_dataset.source_chunks(root, protocol)
               if utc(item[1]["requested_end"]) > START and utc(item[1]["requested_start"]) < END]
    rows = ((int(b.start.timestamp()//60), b.open, b.high, b.low, b.close)
            for b in chart_dataset.iter_bars(candles, END) if START <= b.start < END)
    bars = np.fromiter(rows, dtype=np.dtype((np.float64, 5)))
    if not len(bars):
        raise ValueError("missing bound development candles")
    maps, m5 = s05_structure.scan(bars[:, 0].astype(np.int64), bars[:, 1:], channels=False)
    return maps, m5, chunks, groups.rules_from(candles)


def candidates(rows, m5):
    ends, bars = m5
    signals = defaultdict(set)
    for row in rows:
        if row["role"] not in ("touch", "break"):
            raise ValueError("not a main map")
        for rule, item in row["signals"].items():
            if item["reason"] == "ENTER":
                key = (item["at"], row["side"])
                signals[key].add(row["role"]+"_now" if rule == "immediate" else rule)
    for (at, side), tags in sorted(signals.items()):
        j = int(np.searchsorted(ends, at))
        if j == len(ends) or ends[j] != at:
            raise ValueError("missing trigger candle")
        candle = dict(zip(("open", "high", "low", "close"),
                          map(entry_timing.points, bars[j]), strict=True))
        yield dict(decision_ms=at*60000, side=side, tags=sorted(tags),
                   formation=[dict(start=(at-5)*60000, end=at*60000, **candle)])


def replay(seeds, blocks, rules, windows, *, initial_stop_for=None):
    """Every seed gets a record. A failed candle match is not a losing group."""
    records = []
    ready = []
    days = defaultdict(list)
    for seed in seeds:
        t = seed["decision_ms"]
        start = next((a for a, b in windows if a <= t < b), None)
        if start is None or seed["formation"][0]["start"] < start:
            records.append(dict(seed=seed, status="NO_WINDOW"))
        else:
            days[start].append(seed)
            ready.append(seed)

    # The engine primes its iterator before streaming quotes. Check each closed
    # trigger on that same stream and discard any unverified path entirely.
    matches = {}

    def checked():
        for start, quotes in blocks:
            for s in days[start]:
                matches[(s["decision_ms"], s["side"])] = entry_timing.aligned(s, quotes)
            yield start, quotes

    if ready:
        for seed, _, result in groups.replay(ready, checked(), rules, PROFILE, inert_ties=True,
                                             initial_stop_for=initial_stop_for):
            if not matches[(seed["decision_ms"], seed["side"])]:
                records.append(dict(seed=seed, status="UNMATCHED"))
            else:
                records.append(dict(seed=seed, status=result["status"], result=result))
    if len(records) != len(seeds):
        raise ValueError("missing simulated group")
    return sorted(records, key=lambda row: (row["seed"]["decision_ms"], row["seed"]["side"]))


def summarize(records):
    keys = set()
    for row in records:
        seed, status = row["seed"], row["status"]
        key = (seed["decision_ms"], seed["side"])
        if key in keys or not seed["tags"] or not set(seed["tags"]).issubset(TAGS):
            raise ValueError("duplicate or invalid replay key")
        keys.add(key)
        if status in ("NO_WINDOW", "UNMATCHED"):
            if "result" in row:
                raise ValueError("unverified path")
            continue
        r = row["result"]
        if (status not in ("SETTLED", "UNRESOLVED", "NO_FILL") or status != r["status"]
                or (r["decision_ms"], r["side"]) != key
                or len(r["legs"]) != (0 if status == "NO_FILL" else 2)
                or (status == "SETTLED") != (r["group_net_cents"] is not None)):
            raise ValueError("inconsistent native replay")
    stats = {}
    for rule in TAGS:
        selected = [row for row in records if rule in row["seed"]["tags"]]
        paths = [(row["seed"], "two", row["result"]) for row in selected if "result" in row]
        detail = groups.summarize(paths, PROFILE)["two"]
        # The simulator stores immutable tuples; save lists so a JSON reload is identical.
        for key in ("targets", "lots_100"):
            detail["plan"][key] = list(detail["plan"][key])
        settled = [r["group_net_cents"] for _, _, r in paths if r["status"] == "SETTLED"]
        detail.update(signals=len(selected), status=dict(Counter(x["status"] for x in selected)),
                      settled_only_cents=sum(settled) if settled else None)
        stats[rule] = detail
    return dict(unique=len(records), statuses=dict(Counter(x["status"] for x in records)),
                by_rule=stats, interpretation="DESCRIPTIVE_ONLY_NOT_PORTFOLIO_PNL")


def run(root, progress):
    maps, m5, chunks, rules = native(root)
    seeds = list(candidates(maps, m5))
    progress(f"Native: {len(maps)} zones, {len(seeds)} unique decision/side pairs")
    windows = [(a, b) for _, _, a, b in chunks]
    records = replay(seeds, groups.quote_blocks(chunks, progress), rules, windows)
    meta = dict(chunks=len(chunks), source_ticks=sum(m["quality"]["tick_count"] for _, m, _, _ in chunks),
                rules=asdict(rules), profile="two", inert_ties=True, gap_ms=engine.MAX_GAP_MS,
                entry_ms=engine.ENTRY_WAIT_MS, protection_window_ms=engine.PROTECTION_WINDOW_MS)
    return maps, records, meta
