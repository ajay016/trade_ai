"""Offline M1 outcome component. Future values are labels, never chart inputs.

All execution quantities here are explicitly candle proxies. This module neither
certifies historical broker rules nor resolves ordering inside a minute candle.
"""

from datetime import timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from math import isfinite
from statistics import median

from trading_app.decision_episodes.chart_features import Bar, MINUTE

VERSION = "graph_m1_outcomes_v1"
HORIZONS = (2, 5, 10, 15, 30, 60, 240)
REMAINING_HORIZONS = HORIZONS[:-1]
COSTS = (1, 1.5, 2)
RULES = {
    "version": VERSION,
    "price_only": "BID close at decision to complete BID bars ending decision+h; no costs; not a fill",
    "proxy": "next minute start >= decision+250ms; require intervening minutes; horizon from proxy fill",
    "costs": "LONG entry spread; SHORT contemporaneous exit spread; plus two one-point slips; multiply once",
    "geometry": "frozen decision reference/scale/prior20 excluding current bar; 1/2/3R; max240m",
    "ordering": "open-gap event first, otherwise both barriers in one minute censored; no inferred OHLC path",
    "wait": "first eligible full minute open can establish trigger; intrabar contact remains interval-censored; expiry decision+15m",
    "wait_followup": "known eligible open gets 2..240m proxy paths from that open; intrabar triggers get no invented fill/path",
    "supervision": "hourly seeds; completed minute only; no snapshot in/after stop minute; future remaining ends at stop/gap/240m",
    "scale": "locked V=max(mean20 TR,median20 spreads,tick size); needs21 consecutive past minutes",
    "calendar": "no bound calendar: gaps conservatively MISSING_EXECUTABLE_MINUTE, not guessed closures",
    "feasibility": "DESCRIPTIVE_PROXY_ONLY_HISTORICAL_RULES_UNVERIFIED; no lot P&L or executable claim",
    "phase": "1.3 M1 component; tick tier and full episode assembly not complete",
}


def interval(bar):
    return [bar.start.isoformat(), bar.end.isoformat()]


def grid(value, tick, upward):
    """Decimal rounding protects the outward-stop invariant near tick boundaries."""
    q = Decimal(str(value)) / Decimal(str(tick))
    return float(q.to_integral_value(rounding=ROUND_CEILING if upward else ROUND_FLOOR) * Decimal(str(tick)))


def contiguous(bars, start, minutes):
    """Return only the uninterrupted prefix, never skip an outage to find a fill."""
    result = []
    for b in bars:
        if b.start < start:
            continue
        if len(result) == minutes:
            break
        if b.start != start + len(result) * MINUTE:
            return result, "MISSING_EXECUTABLE_MINUTE"
        result.append(b)
    return result, None if len(result) == minutes else "SOURCE_END"


def context(past, tick):
    if len(past) < 21 or any(a.end != b.start for a, b in zip(past[-21:], past[-20:])):
        return None
    bars = past[-21:]
    tr = [max(b.high-b.low, abs(b.high-a.close), abs(b.low-a.close)) for a, b in zip(bars, bars[1:])]
    return {"V": max(sum(tr)/20, median(b.spread for b in bars[1:]), tick),
            "low": min(b.low for b in bars[:-1]),
            "ask_high": max(b.high+b.spread for b in bars[:-1])}


def _price_path(bars, ref, tick):
    highs = [b.high for b in bars]
    lows = [b.low for b in bars]
    hi, lo = max(highs), min(lows)
    return {"endpoint_price_ticks": (bars[-1].close-ref)/tick,
            "up_ticks": max(0, hi-ref)/tick, "down_ticks": max(0, ref-lo)/tick,
            "up_event_interval": interval(bars[highs.index(hi)]) if hi > ref else None,
            "down_event_interval": interval(bars[lows.index(lo)]) if lo < ref else None}


def price_paths(past, future, tick):
    """Cost-independent labels start at the decision, not a fictional trade fill."""
    decision, ref = past[-1].end, past[-1].close
    rows = []
    for h in HORIZONS:
        bars, reason = contiguous(future, decision, h)
        rows.append({"horizon_minutes": h, "basis": "BID_PRICE_ONLY",
                     "reference_price": ref, "values": None if reason else _price_path(bars, ref, tick),
                     "censor_reason": reason,
                     "label_end": (bars[-1].end if bars else decision).isoformat()})
    return rows


def _exits(bar, side):
    # Ask OHLC is reconstructed using the recorded minute spread; intraminute
    # changes are not known. Never promote these values to verified quotes.
    s = bar.spread if side == "SHORT" else 0
    return bar.open+s, bar.high+s, bar.low+s, bar.close+s


def _moves(bars, side, bid_entry, entry_spread, point, multiplier):
    sign = 1 if side == "LONG" else -1
    values = []
    for b in bars:
        charge = multiplier * ((entry_spread if side == "LONG" else b.spread) + 2*point)
        fav = b.high if side == "LONG" else b.low
        adv = b.low if side == "LONG" else b.high
        values.append((sign*(b.close-bid_entry)-charge,
                       sign*(fav-bid_entry)-charge, sign*(adv-bid_entry)-charge))
    return values


def proxy_paths(bars, reason, side, tick, point):
    rows = []
    for h in HORIZONS:
        selected = bars[:h]
        missing = reason if len(selected) < h else None
        costs = []
        if not missing:
            for c in COSTS:
                moves = _moves(selected, side, bars[0].open, bars[0].spread, point, c)
                fav = max(x[1] for x in moves)
                adv = min(x[2] for x in moves)
                costs.append({"cost_multiplier": c, "endpoint_net_ticks": moves[-1][0]/tick,
                              "mfe_ticks": max(0, fav)/tick, "mae_ticks": max(0, -adv)/tick,
                              "mfe_interval": interval(selected[next(i for i, x in enumerate(moves) if x[1] == fav)]) if fav > 0 else None,
                              "mae_interval": interval(selected[next(i for i, x in enumerate(moves) if x[2] == adv)]) if adv < 0 else None})
        rows.append({"horizon_minutes": h, "costs": costs or None, "censor_reason": missing,
                     "label_end": selected[-1].end.isoformat() if selected else None})
    return rows


def stops(past, ctx, side, tick, point):
    if ctx is None:
        return []
    sign = 1 if side == "LONG" else -1
    ref = past[-1].close + (past[-1].spread if side == "LONG" else 0)
    structure = ctx["low"]-point if side == "LONG" else ctx["ask_high"]+point
    candidates = [("STRUCTURE_20", structure)] + [
        (name, ref-sign*m*ctx["V"]) for name, m in (("VOL_1_0", 1), ("VOL_1_5", 1.5), ("VOL_2_0", 2))]
    seen, result = set(), []
    for name, value in candidates:
        stop = grid(value, tick, side == "SHORT")
        if stop in seen:
            continue
        seen.add(stop)
        result.append((name, stop))
    return result


def first_barrier(bars, side, stop, zone=None):
    """Opening quote precedes extremes; extremes have no known internal order."""
    for i, b in enumerate(bars):
        o, hi, lo, _ = _exits(b, side)
        stop_open = o <= stop if side == "LONG" else o >= stop
        zone_open = zone is not None and (o >= zone if side == "LONG" else o <= zone)
        if stop_open or zone_open:
            return {"event": "STOP" if stop_open else "ZONE", "index": i,
                    "event_interval": [b.start.isoformat()]*2, "censor_reason": None}
        hit_stop = lo <= stop if side == "LONG" else hi >= stop
        hit_zone = zone is not None and (hi >= zone if side == "LONG" else lo <= zone)
        if hit_stop or hit_zone:
            return {"event": "AMBIGUOUS" if hit_stop and hit_zone else "STOP" if hit_stop else "ZONE",
                    "index": i, "event_interval": interval(b),
                    "censor_reason": "AMBIGUOUS_M1_BARRIER_ORDER" if hit_stop and hit_zone else None}
    return None


def geometry_labels(past, bars, reason, ctx, side, tick, point):
    if ctx is None or not bars:
        return {"censor_reason": "VOLATILITY_WARMUP" if ctx is None else reason, "rows": []}
    sign = 1 if side == "LONG" else -1
    entry = bars[0].open + (bars[0].spread if side == "LONG" else 0) + sign*point
    rows = []
    for name, stop in stops(past, ctx, side, tick, point):
        risk = sign*(entry-stop)
        if stop <= 0 or risk <= 0:
            rows.append({"geometry_id": name, "stop": stop, "censor_reason": "INVALID_AT_PROXY_FILL", "zones": []})
            continue
        zones = []
        for r in (1, 2, 3):
            zone = grid(entry+sign*r*risk, tick, side == "LONG")
            if zone <= 0:
                zones.append({"R": r, "price": zone, "censor_reason": "NONPOSITIVE_ZONE"})
                continue
            event = first_barrier(bars, side, stop, zone)
            zones.append({"R": r, "price": zone, "first_event": event,
                          "censor_reason": event["censor_reason"] if event else reason,
                          "label_end": (bars[event["index"]].end if event else bars[-1].end).isoformat()})
        rows.append({"geometry_id": name, "stop": stop, "risk_ticks": risk/tick, "zones": zones,
                     "censor_reason": None})
    return {"censor_reason": None, "rows": rows,
            "feasibility": "DESCRIPTIVE_PROXY_ONLY_HISTORICAL_RULES_UNVERIFIED"}


def wait_labels(past, future, ctx, side, point, tick=.01):
    decision = past[-1].end
    if ctx is None:
        return {"censor_reason": "VOLATILITY_WARMUP", "rows": []}
    sign = 1 if side == "LONG" else -1
    ref = past[-1].close + (past[-1].spread if side == "LONG" else 0)
    # The decision minute starts before latency and may cross the threshold
    # before or after 250ms. A contact there cannot be declared a valid fill.
    bars, reason = contiguous(future, decision, 15)
    result = []
    for mode, direction in (("PULLBACK", -sign), ("CONTINUATION", sign)):
        level = ref+direction*0.25*ctx["V"]
        row = {"probe_id": mode, "level": level, "entry_time": None,
               "fill_or_expiry": "CENSORED" if reason else "EXPIRED",
               "censor_reason": reason, "event_interval": None,
               "label_end": (bars[-1].end if bars else decision).isoformat(),
               "path_values": None, "followup_status": "NO_ESTABLISHED_ENTRY"}
        for b in bars:
            spread = b.spread if side == "LONG" else 0
            opening = b.open+spread
            extreme = (b.high if direction > 0 else b.low)+spread
            hit_open = direction*(opening-level) >= 0
            hit = direction*(extreme-level) >= 0
            if not hit_open and not hit:
                continue
            known_open = b.start >= decision+timedelta(milliseconds=250) and hit_open
            row.update(fill_or_expiry="TRIGGER_AT_PROXY_OPEN" if known_open else "INTERVAL_CENSORED",
                       entry_time=b.start.isoformat() if known_open else None,
                       proxy_price=opening+sign*point if known_open else None,
                       event_interval=[b.start.isoformat()]*2 if known_open else interval(b),
                       censor_reason=None if known_open else "M1_WAIT_TRIGGER_ORDER_OR_LATENCY_UNKNOWN",
                       label_end=b.end.isoformat())
            if known_open:
                after, after_reason = contiguous(future, b.start, 240)
                row.update(path_values=proxy_paths(after, after_reason, side, tick, point),
                           followup_status="M1_PROXY_PATH_FROM_ESTABLISHED_OPEN",
                           label_end=after[-1].end.isoformat())
            break
        result.append(row)
    return {"censor_reason": None, "rows": result}


def supervision_labels(past, bars, reason, ctx, side, tick, point):
    if past[-1].end.minute != 0:
        return {"status": "NOT_HOURLY_SEED", "rows": []}
    if ctx is None or not bars:
        return {"status": "CENSORED", "censor_reason": "VOLATILITY_WARMUP" if ctx is None else reason, "rows": []}
    sign = 1 if side == "LONG" else -1
    ref = past[-1].close+(past[-1].spread if side == "LONG" else 0)
    structure = ctx["low"]-point if side == "LONG" else ctx["ask_high"]+point
    distance = min(max(sign*(ref-structure), 1.5*ctx["V"]), 2*ctx["V"])
    stop = grid(ref-sign*distance, tick, side == "SHORT")
    entry = bars[0].open+(bars[0].spread if side == "LONG" else 0)+sign*point
    if stop <= 0 or sign*(entry-stop) <= 0:
        return {"status": "CENSORED", "censor_reason": "INVALID_AT_PROXY_FILL", "rows": []}
    event = first_barrier(bars, side, stop)
    end = event["index"] if event else len(bars)
    terminal = "HARD_STOP_ALREADY_ENDED_EPISODE" if event else reason or "RESEARCH_WINDOW_END"
    rows = []
    moves = _moves(bars[:end], side, bars[0].open, bars[0].spread, point, 1) if end else []
    for i in range(end):
        b = bars[i]
        close = _exits(b, side)[3]
        remaining = []
        for h in REMAINING_HORIZONS:
            following = bars[i+1:min(i+1+h, end)]
            enough = len(following) == h
            values = None
            if enough:
                # Incremental movement compares two exits of the SAME position.
                # Entry cost cancels; never charge a second entry spread/slip.
                endpoints = [sign*(_exits(x, side)[3]-close) for x in following]
                favorable = [sign*((_exits(x, side)[1] if side == "LONG" else _exits(x, side)[2])-close) for x in following]
                adverse = [sign*((_exits(x, side)[2] if side == "LONG" else _exits(x, side)[1])-close) for x in following]
                values = {"incremental_endpoint_ticks": endpoints[-1]/tick,
                          "mfe_ticks": max(0, max(favorable))/tick,
                          "mae_ticks": max(0, -min(adverse))/tick}
            boundary = following[-1].end if following else b.end
            if not enough and event:
                boundary = bars[event["index"]].end
            remaining.append({"horizon_minutes": h, "values": values,
                              "censor_reason": None if enough else terminal, "label_end": boundary.isoformat()})
        rows.append({"checkpoint_utc": b.end.isoformat(), "elapsed_minutes": i+1,
                     "headroom_ticks": sign*(close-stop)/tick, "immediate_close_net_ticks": moves[i][0]/tick,
                     "remaining_path": remaining})
    return {"status": "STOP_BOUNDED_M1_PROXY", "stop": stop, "stop_event": event,
            "terminal_reason": terminal, "missing_structure_fallback": False, "rows": rows}


def label_checkpoint(past: list[Bar], future: list[Bar], *, point: float, tick_size: float):
    """One deterministic, broad checkpoint; accepts no setup-selected filtering."""
    if not all(isfinite(x) and x > 0 for x in (point, tick_size)):
        raise ValueError("positive finite source units required")
    if not past or any(b.end-b.start != MINUTE for b in past+future):
        raise ValueError("nonempty M1 history required")
    if any(a.start >= b.start for a, b in zip(past+future, (past+future)[1:])):
        raise ValueError("unordered outcome input")
    decision = past[-1].end
    if any(b.start < decision for b in future):
        raise ValueError("future overlaps past")
    ctx = context(past, tick_size)
    prefix, reason = contiguous(future, decision, 241)
    # Require the latency minute too: missing it is an outage, not permission to
    # silently jump to a later quote. The entry minute is decision+1m.
    bars = prefix[1:]
    sides = {}
    for side in ("LONG", "SHORT"):
        sides[side] = {
            "fidelity": "M1_PROXY", "entry_time": bars[0].start.isoformat() if bars else None,
            "paths": proxy_paths(bars, reason, side, tick_size, point),
            "geometry": geometry_labels(past, bars, reason, ctx, side, tick_size, point),
            "wait": wait_labels(past, future, ctx, side, point, tick_size),
            "supervision": supervision_labels(past, bars, reason, ctx, side, tick_size, point),
        }
    return {"checkpoint_utc": decision.isoformat(), "label_version": VERSION,
            "price_only": price_paths(past, future, tick_size), "sides": sides,
            "frozen_context": ctx, "feature_values_included": False,
            "full_episode_fold_admission_performed": False}
