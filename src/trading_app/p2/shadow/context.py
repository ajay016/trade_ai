"""Descriptive pre-publication quote context; never a signal gate or ML dataset."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal

from trading_app.p2.shadow.inputs import fingerprint, number, timestamp, validate_quotes
from trading_app.p2.signals.lifecycle import operations

VERSION = "p2-pre-signal-context-1.0.0"


def measure(quotes, cutoff, lookback_seconds, *, reconstruction=False, synthetic=False):
    """Strictly precede publication, including confirmation of any local extrema.

    Historical reconstruction may use prices retrieved later, but cannot claim
    contemporaneous availability. Never use receipt of backfill as signal time.
    """
    start = cutoff - timedelta(seconds=lookback_seconds)
    selected = [q for q in quotes if start <= timestamp(q.event_at) < cutoff and
                (reconstruction or (q.provenance in ({"LIVE_CAPTURE", "SYNTHETIC"} if synthetic else
                                                    {"LIVE_CAPTURE"}) and timestamp(q.received_at) < cutoff))]
    basis = "HISTORICAL_SOURCE_TIME_RECONSTRUCTION" if reconstruction else "OBSERVED_BEFORE_PUBLICATION"
    result = {"basis": basis, "cutoff": cutoff.isoformat(), "lookback_seconds": lookback_seconds,
              "quote_count": len(selected), "status": "NO_MATCHING_PRE_SIGNAL_QUOTES",
              "metrics": None, "execution_eligible": False}
    if not selected:
        return result
    events = [timestamp(q.event_at) for q in selected]
    gaps = [(b-a).total_seconds() for a, b in zip(events, events[1:])]
    result.update(first_event_at=events[0].isoformat(), last_event_at=events[-1].isoformat(),
                  observed_span_seconds=(events[-1]-events[0]).total_seconds(),
                  leading_unobserved_seconds=(events[0]-start).total_seconds(),
                  trailing_unobserved_seconds=(cutoff-events[-1]).total_seconds(),
                  max_observed_gap_seconds=max(gaps) if gaps else None,
                  late_received_quotes=sum(timestamp(q.received_at) >= cutoff for q in selected),
                  coverage="SAMPLED_QUOTES_COMPLETENESS_UNVERIFIED")
    if len(selected) < 2:
        result["status"] = "INSUFFICIENT_PRE_SIGNAL_QUOTES"
        return result
    mids = [(number(q.bid, positive=True)+number(q.ask, positive=True))/2 for q in selected]
    spreads = [number(q.ask)-number(q.bid) for q in selected]
    changes = [b-a for a, b in zip(mids, mids[1:])]
    returns = [(b-a)/a for a, b in zip(mids, mids[1:])]
    mean = sum(returns)/len(returns)
    # Population deviation of irregular sampled returns, not annualized volatility
    # or volatility of uniform bars. Polling cadence changes this statistic.
    deviation = (sum((r-mean)**2 for r in returns)/len(returns)).sqrt()
    swings = []
    for i in range(1, len(mids)-1):
        kind = "HIGH" if mids[i] > mids[i-1] and mids[i] > mids[i+1] else \
            "LOW" if mids[i] < mids[i-1] and mids[i] < mids[i+1] else None
        if kind:
            swings.append({"kind": kind, "price": str(mids[i]),
                           "event_at": selected[i].event_at,
                           "confirmed_event_at": selected[i+1].event_at})
    last_high = next((s for s in reversed(swings) if s["kind"] == "HIGH"), None)
    last_low = next((s for s in reversed(swings) if s["kind"] == "LOW"), None)
    net = mids[-1]-mids[0]
    travel = sum(abs(change) for change in changes)
    result.update(status="DESCRIPTIVE_CONTEXT_AVAILABLE", metrics={
        "direction": "UP" if net > 0 else "DOWN" if net < 0 else "FLAT",
        "mid_change": str(net), "mid_return_bps": str(net/mids[0]*10000),
        "mid_min": str(min(mids)), "mid_max": str(max(mids)), "mid_range": str(max(mids)-min(mids)),
        "path_efficiency": str(abs(net)/travel) if travel else "0",
        "sampled_return_population_std_bps": str(deviation*10000),
        "spread_min": str(min(spreads)), "spread_max": str(max(spreads)),
        "last_spread": str(spreads[-1]), "confirmed_local_high_count": sum(s["kind"] == "HIGH" for s in swings),
        "confirmed_local_low_count": sum(s["kind"] == "LOW" for s in swings),
        "last_confirmed_local_high": last_high, "last_confirmed_local_low": last_low,
        "last_mid_minus_local_high": str(mids[-1]-Decimal(last_high["price"])) if last_high else None,
        "last_mid_minus_local_low": str(mids[-1]-Decimal(last_low["price"])) if last_low else None})
    return result


def build_context(journal, lifecycle, quotes, lookback_seconds, *, synthetic=False):
    if type(lookback_seconds) is not int or not 1 <= lookback_seconds <= 86400:
        raise ValueError("P2_CONTEXT_LOOKBACK_INVALID")
    if lifecycle["source_fingerprint"] != journal.source_fingerprint():
        raise ValueError("P2_CONTEXT_SOURCE_MISMATCH")
    validate_quotes(quotes)
    if not synthetic and any(q.provenance == "SYNTHETIC" for q in quotes):
        raise ValueError("P2_CONTEXT_SYNTHETIC_REAL_MIX")
    roots = {}
    for event in lifecycle["events"]:
        if event["action"] == "NEW_SIGNAL" and event["status"] == "APPLIED":
            roots.setdefault(event["signal_key"], event)
    if len(roots)*len(quotes) > 10_000_000:
        raise ValueError("P2_CONTEXT_WORK_LIMIT")
    records = {}
    for key, event in roots.items():
        row = journal.rows[event["source_revision"]]
        observation = row["observation"]
        reconstructed = (observation["capture_mode"] != "LIVE_CAPTURE" or
                         observation["kind"] != "NEW" or bool(observation["edited_at"]))
        # Even live receipt can be delayed. Publication is the conservative cutoff
        # for "before the signal"; later quotes never enter these measurements.
        context = measure(quotes, timestamp(observation["published_at"]), lookback_seconds,
                          reconstruction=reconstructed, synthetic=synthetic)
        records[key] = {"source_revision": row["revision"], "context": context,
                        "initial_snapshot_unedited_live": not reconstructed,
                        "provider_claimed_targets": [], "price_outcome": "NOT_EVALUATED",
                        "net_pnl": None, "execution_eligible": False}
    # Claims belong to a separate after-publication annotation. They cannot affect
    # context selection/metrics or become price-proven exits.
    for event in lifecycle["events"]:
        if event["status"] == "APPLIED" and event["signal_key"] in records:
            for action, value in operations(journal.rows[event["source_revision"]]["signal_parse"]):
                if action == "TP_CLAIM":
                    targets = records[event["signal_key"]]["provider_claimed_targets"]
                    if int(value) not in targets:
                        targets.append(int(value))
                        targets.sort()
    return {"version": VERSION, "source_fingerprint": journal.source_fingerprint(),
            "quote_fingerprint": fingerprint([q.to_dict() for q in quotes]),
            "quote_count": len(quotes), "lookback_seconds": lookback_seconds, "records": records,
            "parser_statuses": dict(Counter(journal.rows[e["source_revision"]]["signal_parse"]["status"]
                                             for e in lifecycle["events"])),
            "lifecycle_event_statuses": dict(Counter(e["status"] for e in lifecycle["events"])),
            "context_used_as_filter": False, "synthetic": synthetic, "execution_eligible": False}


def summarize(result):
    rows = list(result["records"].values())
    return {"status": "P2_CONTEXT_REPORT_OK", "version": VERSION,
            "signals_examined": len(rows), "quote_count": result["quote_count"],
            "lookback_seconds": result["lookback_seconds"],
            "context_statuses": dict(Counter(r["context"]["status"] for r in rows)),
            "context_bases": dict(Counter(r["context"]["basis"] for r in rows)),
            "signals_with_tp1_claim": sum(1 in r["provider_claimed_targets"] for r in rows),
            "signals_with_tp2_claim": sum(2 in r["provider_claimed_targets"] for r in rows),
            "parser_statuses": result["parser_statuses"],
            "lifecycle_event_statuses": result["lifecycle_event_statuses"],
            "price_outcomes_measured": 0, "win_rate": None, "net_pnl": None,
            "context_used_as_filter": False, "synthetic": result["synthetic"],
            "orders_enabled": False, "ml_training_performed": False,
            "interpretation": "DESCRIPTIVE_CONTEXT_AND_PROVIDER_CLAIMS_NOT_TRADE_OUTCOMES"}
