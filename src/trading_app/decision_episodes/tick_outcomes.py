"""Quote-supported P1 labels, not broker fill guarantees or an order interface."""

from datetime import UTC, datetime

import numpy as np

from trading_app.decision_episodes.outcomes import COSTS, HORIZONS, REMAINING_HORIZONS, context, grid

VERSION = "graph_tick_outcomes_v1"
RULES = {
    "version": VERSION,
    "entry": "first quote >=decision+250ms and <=decision+5000ms; never skip invalid first quote",
    "reference": "last quote strictly before decision, age<=5000ms; no future reference",
    "continuity": "gap>5000ms or invalid/conflicting-timestamp quote ends trusted prefix; no interpolation",
    "equal_timestamps": "identical bid/ask repeats allowed; differing quotes at same millisecond censored as unordered",
    "endpoint": "last quote<=fill+horizon, age<=5000ms and within bound source range",
    "costs": "LONG entry spread; SHORT respective exit spread; two one-point slips; multiply charges once",
    "geometry": "past M1 V/prior20; last predecision quote reference; listed stop dedup; zones1/2/3R",
    "wait": "first eligible observed crossing before decision+15m; quoted-price fill assumption, not exact limit execution",
    "supervision": "hourly seeds; completed UTC M1 boundaries after fill; no rows at/after stop or gap; remaining labels stop-bounded",
    "fidelity": "TICK_VERIFIED means quote-supported calculation only; historical rules/fill acceptance unverified",
    "comparison": "M1 and tick fills have different clocks; linked alternatives, never silently overwrite proxy labels",
}


def ms(time):
    if time.utcoffset() is None or time.utcoffset().total_seconds() != 0:
        raise ValueError("UTC timestamp required")
    if time.microsecond % 1000:
        raise ValueError("quote precision finer than milliseconds is unsupported")
    return int(round(time.timestamp()*1000))


def iso(value):
    return datetime.fromtimestamp(int(value)/1000, UTC).isoformat()


class QuoteWindow:
    """Small rolling day window; arrays are sorted, no future data used as inputs."""

    def __init__(self, times, bid, ask, *, coverage_end):
        self.t = np.asarray(times, dtype=np.int64)
        self.bid, self.ask = np.asarray(bid, dtype=float), np.asarray(ask, dtype=float)
        if not (self.t.ndim == self.bid.ndim == self.ask.ndim == 1) or not (len(self.t) == len(self.bid) == len(self.ask)):
            raise ValueError("quote arrays must be matching vectors")
        if len(self.t) and np.any(np.diff(self.t) < 0):
            raise ValueError("unordered quotes")
        self.coverage_end = int(coverage_end)
        self.valid = np.isfinite(self.bid) & np.isfinite(self.ask) & (self.bid > 0) & (self.ask >= self.bid)
        if len(self.t):
            # A millisecond timestamp cannot establish which of two different
            # quotes came first. Do not manufacture barrier order from row order.
            starts = np.r_[0, np.flatnonzero(np.diff(self.t) != 0)+1]
            conflict = ((np.maximum.reduceat(self.bid, starts) != np.minimum.reduceat(self.bid, starts)) |
                        (np.maximum.reduceat(self.ask, starts) != np.minimum.reduceat(self.ask, starts)))
            self.valid &= ~np.repeat(conflict, np.diff(np.r_[starts, len(self.t)]))
        gap = np.r_[False, np.diff(self.t) > 5000] if len(self.t) else np.array([], dtype=bool)
        self.bad = np.flatnonzero(~self.valid | gap)

    def reference(self, decision):
        i = int(np.searchsorted(self.t, decision, side="left"))-1
        return i if i >= 0 and self.valid[i] and decision-int(self.t[i]) <= 5000 else None

    def entry(self, decision):
        i = int(np.searchsorted(self.t, decision+250, side="left"))
        if i == len(self.t) or self.t[i] > decision+5000 or self.t[i] >= self.coverage_end:
            return None, "NO_QUOTE_WITHIN_ENTRY_DEADLINE"
        if not self.valid[i]:
            return None, "STALE_OR_CROSSED_OR_UNORDERED_QUOTE"
        return i, None

    def prefix(self, entry, boundary):
        """First bad quote/gap cannot be skipped even if later quotes recover."""
        if entry is None or not self.valid[entry]:
            return entry or 0, "INVALID_ENTRY", boundary
        b = int(np.searchsorted(self.bad, entry, side="right"))
        stop = int(self.bad[b]) if b < len(self.bad) else len(self.t)
        end = min(stop, int(np.searchsorted(self.t, boundary, side="right")))
        if boundary >= self.coverage_end:
            reason, limit = "SOURCE_END", self.coverage_end
        else:
            reason, limit = None, boundary
        if stop < len(self.t):
            # Long quote silence becomes stale at previous+5s, not only when
            # a later quote eventually reveals the gap.
            bad_at = min(int(self.t[stop]), int(self.t[stop-1])+5000)
            if boundary > bad_at or (not self.valid[stop] and boundary >= self.t[stop]):
                reason, limit = "STALE_OR_CROSSED_OR_UNORDERED_QUOTE", bad_at
        if end <= entry or boundary-int(self.t[end-1]) > 5000:
            reason = reason or "STALE_ENDPOINT"
            limit = min(limit, int(self.t[end-1])+5000 if end > entry else boundary)
        return end, reason, limit

    def exits(self, side):
        return self.bid if side == "LONG" else self.ask


def path_labels(q, entry, side, point, tick, horizons=HORIZONS):
    rows = []
    sign = 1 if side == "LONG" else -1
    for h in horizons:
        boundary = int(q.t[entry])+h*60000
        end, reason, limit = q.prefix(entry, boundary)
        costs = None
        if not reason:
            price = q.bid[entry:end]
            spread = q.ask[entry]-q.bid[entry] if side == "LONG" else q.ask[entry:end]-price
            costs = []
            for c in COSTS:
                net = sign*(price-q.bid[entry])-c*(spread+2*point)
                hi, lo = int(np.argmax(net)), int(np.argmin(net))
                costs.append({"cost_multiplier": c, "endpoint_net_ticks": float(net[-1]/tick),
                              "mfe_ticks": float(max(0, net[hi])/tick), "mae_ticks": float(max(0, -net[lo])/tick),
                              "mfe_at": iso(q.t[entry+hi]) if net[hi] > 0 else None,
                              "mae_at": iso(q.t[entry+lo]) if net[lo] < 0 else None})
        rows.append({"horizon_minutes": h, "costs": costs, "censor_reason": reason,
                     "label_end": iso(limit if reason else boundary)})
    return rows


def frozen_stops(ctx, side, ref, point, tick):
    sign = 1 if side == "LONG" else -1
    structure = ctx['low']-point if side == "LONG" else ctx['ask_high']+point
    candidates = [("STRUCTURE_20", structure)] + [(name, ref-sign*m*ctx['V']) for name, m in
                                                  (("VOL_1_0", 1), ("VOL_1_5", 1.5), ("VOL_2_0", 2))]
    seen, result = set(), []
    for name, price in candidates:
        stop = grid(price, tick, side == "SHORT")
        if stop not in seen:
            seen.add(stop)
            result.append((name, stop))
    return result


def barrier(q, entry, side, stop, zone=None, boundary=None):
    boundary = int(q.t[entry])+240*60000 if boundary is None else boundary
    end, reason, limit = q.prefix(entry, boundary)
    prices = q.exits(side)[entry:end]
    hit_stop = prices <= stop if side == "LONG" else prices >= stop
    hit_zone = np.zeros(len(prices), dtype=bool) if zone is None else (prices >= zone if side == "LONG" else prices <= zone)
    hits = np.flatnonzero(hit_stop | hit_zone)
    if len(hits):
        j = int(hits[0])
        return {"event": "STOP" if hit_stop[j] else "ZONE", "at": iso(q.t[entry+j]),
                "quote_index": entry+j, "censor_reason": None, "label_end": iso(q.t[entry+j])}
    return {"event": None, "at": None, "quote_index": None, "censor_reason": reason,
            "label_end": iso(limit if reason else boundary)}


def geometry_labels(q, entry, ctx, side, ref, point, tick):
    sign = 1 if side == "LONG" else -1
    fill = (q.ask[entry] if side == "LONG" else q.bid[entry])+sign*point
    rows = []
    for name, stop in frozen_stops(ctx, side, ref, point, tick):
        risk = sign*(fill-stop)
        zones = []
        if stop > 0 and risk > 0:
            for r in (1, 2, 3):
                zone = grid(fill+sign*r*risk, tick, side == "LONG")
                event = barrier(q, entry, side, stop, zone) if zone > 0 else {"censor_reason": "NONPOSITIVE_ZONE"}
                zones.append({"R": r, "price": zone, "first_event": event})
        rows.append({"geometry_id": name, "stop": stop, "risk_ticks": float(risk/tick), "zones": zones,
                     "censor_reason": None if zones else "INVALID_AT_QUOTED_FILL"})
    return {"rows": rows, "censor_reason": None, "feasibility": "QUOTE_SUPPORTED_HISTORICAL_BROKER_RULES_UNVERIFIED"}


def wait_labels(q, decision, entry, ctx, side, ref, point, tick):
    sign = 1 if side == "LONG" else -1
    # Expiry is exclusive; no fill at/after the fifteen-minute deadline.
    boundary = decision+15*60000-1
    end, reason, limit = q.prefix(entry, boundary)
    quotes = (q.ask if side == "LONG" else q.bid)[entry:end]
    rows = []
    for name, direction in (("PULLBACK", -sign), ("CONTINUATION", sign)):
        level = ref+direction*.25*ctx['V']
        hits = np.flatnonzero(direction*(quotes-level) >= 0)
        row = {"probe_id": name, "level": level, "entry_time": None, "path_values": None,
               "fill_or_expiry": "CENSORED" if reason else "EXPIRED", "censor_reason": reason,
               "label_end": iso(limit if reason else boundary)}
        if len(hits):
            i = entry+int(hits[0])
            paths = path_labels(q, i, side, point, tick)
            row.update(entry_time=iso(q.t[i]), quote_fill_price=float(quotes[int(hits[0])]+sign*point),
                       fill_or_expiry="QUOTED_TRIGGER", censor_reason=None, path_values=paths,
                       label_end=max(p['label_end'] for p in paths))
        rows.append(row)
    return {"rows": rows, "censor_reason": None}


def supervision_labels(q, decision, entry, ctx, side, ref, point, tick):
    if decision % 3600000:
        return {"status": "NOT_HOURLY_SEED", "rows": []}
    sign = 1 if side == "LONG" else -1
    structure = ctx['low']-point if side == "LONG" else ctx['ask_high']+point
    distance = min(max(sign*(ref-structure), 1.5*ctx['V']), 2*ctx['V'])
    stop = grid(ref-sign*distance, tick, side == "SHORT")
    fill = (q.ask[entry] if side == "LONG" else q.bid[entry])+sign*point
    if stop <= 0 or sign*(fill-stop) <= 0:
        return {"status": "CENSORED", "rows": [], "censor_reason": "INVALID_AT_QUOTED_FILL"}
    final = int(q.t[entry])+240*60000
    stop_event = barrier(q, entry, side, stop)
    stop_time = ms(datetime.fromisoformat(stop_event['at'])) if stop_event['at'] else None
    rows = []
    exits = q.exits(side)
    for at in range((int(q.t[entry])//60000+1)*60000, final, 60000):
        if stop_time is not None and at >= stop_time:
            break
        end, reason, _ = q.prefix(entry, at)
        if reason:
            break
        current = end-1
        value = float(exits[current])
        remaining = []
        for h in REMAINING_HORIZONS:
            boundary = at+h*60000
            e, why, limit = q.prefix(entry, min(boundary, final))
            if boundary > final:
                why, limit = "RESEARCH_WINDOW_END", final
            if stop_time is not None and stop_time <= boundary:
                why, limit = "HARD_STOP_ALREADY_ENDED_EPISODE", stop_time
            movement = None
            if not why:
                # Current liquidation versus future liquidation of one existing
                # position: entry costs cancel, not a second hypothetical entry.
                first = int(np.searchsorted(q.t, at, side="right"))
                values = sign*(exits[first:e]-value)
                endpoint = sign*(float(exits[e-1])-value)
                movement = {"incremental_endpoint_ticks": endpoint/tick,
                            "mfe_ticks": float(max(0, np.max(values)))/tick if len(values) else 0.,
                            "mae_ticks": float(max(0, -np.min(values)))/tick if len(values) else 0.}
            remaining.append({"horizon_minutes": h, "values": movement, "censor_reason": why,
                              "label_end": iso(limit if why else boundary)})
        rows.append({"checkpoint_utc": iso(at), "headroom_ticks": sign*(value-stop)/tick,
                     "immediate_close_net_ticks": sign*(value-fill)/tick-point/tick,
                     "remaining_path": remaining})
    return {"status": "STOP_BOUNDED_TICK_PATH", "stop": stop, "stop_event": stop_event,
            "missing_structure_fallback": False, "rows": rows}


def label_tick_checkpoint(past, q, *, point, tick_size):
    if not all(np.isfinite(x) and x > 0 for x in (point, tick_size)):
        raise ValueError("positive finite units required")
    decision = ms(past[-1].end)
    ctx = context(past, tick_size)
    entry, error = q.entry(decision)
    reference = q.reference(decision)
    sides = {}
    for side in ("LONG", "SHORT"):
        missing = error or ("VOLATILITY_WARMUP" if ctx is None else
                            "NO_PAST_QUOTE_REFERENCE" if reference is None else None)
        paths = path_labels(q, entry, side, point, tick_size) if entry is not None else [
            {"horizon_minutes": h, "costs": None, "censor_reason": error, "label_end": iso(decision+5000)} for h in HORIZONS]
        empty = {"rows": [], "censor_reason": missing}
        if not missing:
            ref = float(q.ask[reference] if side == "LONG" else q.bid[reference])
            geometry = geometry_labels(q, entry, ctx, side, ref, point, tick_size)
            wait = wait_labels(q, decision, entry, ctx, side, ref, point, tick_size)
            supervision = supervision_labels(q, decision, entry, ctx, side, ref, point, tick_size)
        else:
            geometry, wait = dict(empty), dict(empty)
            supervision = {**empty, "status": "CENSORED" if decision % 3600000 == 0 else "NOT_HOURLY_SEED"}
        sides[side] = {"entry_time": iso(q.t[entry]) if entry is not None else None,
                       "fidelity": "TICK_VERIFIED", "paths": paths, "geometry": geometry,
                       "wait": wait, "supervision": supervision}
    return {"checkpoint_utc": iso(decision), "label_version": VERSION, "sides": sides,
            "reference_quote_at": iso(q.t[reference]) if reference is not None else None}
