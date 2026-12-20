"""Tick-only development labels for P1; no terminal or messaging dependencies."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from decimal import Decimal

import numpy as np

from trading_app.simulator.trade_groups import MAX_GAP_MS, PLANS, Group, Rules

from .chart_dataset import _identity
from .strategy_shapes import FAMILIES, SIDES, STAGES
from .tick_outcomes import QuoteWindow, iso
from .tick_source import read_tick_chunk


def rules_from(chunks):
    """One explicit XAUUSD unit convention, not a silent conversion for other symbols."""
    def snapshot(manifest):
        spec = dict(manifest["symbol_specification"])
        spec.pop("observed_at", None)
        return spec

    spec = snapshot(chunks[0][1])
    if (not spec["trade_enabled"] or Decimal(spec["contract_size"]) != 100
            or Decimal(spec["tick_value"]) != 1 or spec["digits"] != 2
            or any(Decimal(spec[name]) != Decimal(".01") for name in ("point", "tick_size"))
            or any(snapshot(m) != spec for _, m in chunks)):
        raise ValueError("unsupported or inconsistent XAUUSD specification")

    def units(field):
        value = Decimal(spec["volume_" + field]) * 100
        if value != int(value):
            raise ValueError("unsupported volume grid")
        return int(value)

    return Rules(minimum=units("min"), maximum=units("max"), step=units("step"),
                 stops=spec["stops_level_points"], freeze=spec["freeze_level_points"])


def candidates(data, chunks):
    """One historical hypothesis per decision/side, not one per matching pattern."""
    times = data["time_utc_s"] * 1000
    matches = data["tags"] == STAGES.index("CONFIRMED")
    for _, _, start, end in chunks:
        a, b = np.searchsorted(times, (start, end))
        for i, j in np.argwhere(matches[a:b].any(axis=2)):
            row = int(a + i)
            at = int(times[row])
            yield dict(decision_ms=at, checkpoint_id=_identity(iso(at)), side=SIDES[j],
                       shape_row=row, families=[FAMILIES[k] for k in np.flatnonzero(matches[row, j])])


def quote_blocks(chunks, progress=None):
    """Decode only two bound chunks at a time and consume in strict source order."""
    with ProcessPoolExecutor(max_workers=2) as pool:
        pending = [pool.submit(read_tick_chunk, c) for c in chunks[:2]]
        for i, (_, _, start, end) in enumerate(chunks):
            t, bid, ask = pending.pop(0).result()
            if i + 2 < len(chunks):
                pending.append(pool.submit(read_tick_chunk, chunks[i+2]))
            if progress:
                progress(f"verified tick chunk {i+1}/{len(chunks)} ({len(t):,} quotes)")
            yield start, QuoteWindow(t, bid, ask, coverage_end=end)


def ticks(window):
    """Preserve conflicted timestamps as evidence boundaries, not favorable ordering."""
    bid, ask = window.bid * 100, window.ask * 100
    valid = (window.valid & (np.abs(bid - np.rint(bid)) < 1e-6)
             & (np.abs(ask - np.rint(ask)) < 1e-6))
    return (np.rint(np.where(valid, bid, 0)).astype(np.int64),
            np.rint(np.where(valid, ask, 0)).astype(np.int64), valid)


def _tie_quotes(q, i, j):
    """QuoteWindow flags both invalid prices and ties; revalidate every price."""
    quotes = []
    for bid, ask in zip(q.bid[i:j], q.ask[i:j], strict=True):
        if not (0 < bid <= ask and np.isfinite(ask)):
            return []
        pair = (round(bid*100), round(ask*100))
        if abs(pair[0]-bid*100) >= 1e-6 or abs(pair[1]-ask*100) >= 1e-6:
            return []
        quotes.append(pair)
    return quotes


def replay(seeds, blocks, rules, plans=PLANS, *, inert_ties=False, initial_stop_for=None):
    """Keep open groups across contiguous chunks; never impose a holding horizon."""
    waiting = iter(seeds)
    seed = next(waiting, None)
    active, previous, boundary = [], None, None
    for start, q in blocks:
        if not len(q.t) or start > q.t[0] or q.t[-1] >= q.coverage_end:
            raise ValueError("invalid quote block")
        if boundary is not None and start < boundary:
            raise ValueError("overlapping quote blocks")
        if boundary is not None and start != boundary:
            for _, _, group in active:
                group.interrupt("SOURCE_BREAK", boundary)
            previous = None
        bid, ask, valid = ticks(q)
        work, active = active, []
        while seed and seed["decision_ms"] < q.coverage_end:
            at = seed["decision_ms"]
            if at < start:
                raise ValueError("candidate outside covered tick ranges")
            index = int(np.searchsorted(q.t, at))
            ref = previous if not index else int(q.t[index-1]) if valid[index-1] else None
            # Only explicitly opted-in studies override the plan's fill-relative stop.
            stop = initial_stop_for(seed) if initial_stop_for is not None else None
            for name, plan in plans.items():
                group = Group(at, seed["side"], plan, rules, reference_ms=ref, initial_stop=stop)
                work.append((seed, name, group))
            seed = next(waiting, None)

        for candidate, name, group in work:
            i = int(np.searchsorted(q.t, group.decision))
            while i < len(q.t) and group.end is None:
                at = int(q.t[i])
                if not valid[i]:
                    if inert_ties and i + 1 < len(q.t) and q.t[i+1] == at:
                        j = int(np.searchsorted(q.t, at, side="right"))
                        group.observe_tie(at, _tie_quotes(q, i, j))
                        i = j
                        continue
                    group.interrupt("INVALID_OR_UNORDERED", at)
                    break
                if at != group.last:  # only identical same-millisecond duplicates survive
                    group.observe(at, int(bid[i]), int(ask[i]))
                i += 1
            if group.end is None and q.coverage_end > group.last + MAX_GAP_MS:
                group.interrupt("QUOTE_GAP", group.last + MAX_GAP_MS)
            if group.end is None:
                active.append((candidate, name, group))
            else:
                yield candidate, name, group.result()
        previous = int(q.t[-1]) if valid[-1] else None
        boundary = q.coverage_end
    if seed is not None:
        raise ValueError("unprocessed decision")
    for candidate, name, group in active:
        group.interrupt("SOURCE_END", boundary)
        yield candidate, name, group.result()


def label(candidate, name, result):
    """Conditional targets have their own observation times. Null is never a loss."""
    legs = result["legs"]
    answers = {}
    for i, task in enumerate(("tp1_first", "tp2_given_tp1", "tp3_given_tp2")):
        available = i < len(legs) and (not i or legs[i-1]["reason"] == "TARGET")
        observed = available and legs[i]["exit_ms"] is not None
        answers[task] = dict(value=legs[i]["reason"] == "TARGET" if observed else None,
                             end_ms=legs[i]["exit_ms"] if observed else None)
    net = result["group_net_cents"]
    end = result["evidence_end_ms"] if net is not None else None
    answers["group_net_cents"] = dict(value=net, end_ms=end)
    answers["profitable"] = dict(value=net > 0 if net is not None else None, end_ms=end)
    return dict(**candidate, profile=name, answers=answers)


def summarize(records, plans=PLANS):
    counts = {k: Counter() for k in plans}
    reasons = {k: Counter() for k in plans}
    for candidate, name, result in records:
        c, legs = counts[name], result["legs"]
        c[result["status"]] += 1
        if result["reason"]:
            reasons[name][result["reason"]] += 1
        if legs:
            c["filled"] += 1
            c["protection_requests"] += int(result["protection_requested_ms"] is not None)
            c["protected_groups"] += int(any(l["protected_ms"] is not None for l in legs))
            c["crossed_groups"] += int(any(l["reason"] == "CROSSED_ENTRY" for l in legs))
            c["original_sl_first"] += int(legs[0]["reason"] == "ORIGINAL_SL")
            c["tp1_then_incomplete"] += int(legs[0]["reason"] == "TARGET"
                                             and result["status"] == "UNRESOLVED")
            c["tp1_unknown"] += int(legs[0]["reason"] is None)
        for key, target in label(candidate, name, result)["answers"].items():
            if target["value"] is not None:
                c[key + "_known"] += 1
                if target["value"] is True:
                    c[key + "_yes"] += 1
    return {k: dict(counts=dict(counts[k]), interruptions=dict(reasons[k]),
                    plan=asdict(plans[k])) for k in plans}
