"""Deterministic two-allocation quote replay, with no broker API or execution path."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal

from trading_app.p2.signals.lifecycle import operations
from trading_app.p2.shadow.inputs import fingerprint, number, timestamp, validate_quotes

VERSION = "p2-bid-ask-receipt-replay-1.1.0"
ACTIVE = {"WAITING_FOR_ENTRY", "SHADOW_OPEN"}


def replay(journal, lifecycle, quotes, assumptions=None, *, synthetic=False):
    """Simulate from source receipts; never use final lifecycle state as past terms.

    Same-time quotes precede instructions. Existing protection is evaluated before
    newly available amendments, preventing a late move from erasing a stop-out.
    Original decisions/fills and missing intermediate revisions remain unknown.
    """
    if lifecycle["source_fingerprint"] != journal.source_fingerprint():
        raise ValueError("P2_REPLAY_SOURCE_MISMATCH")
    validate_quotes(quotes)
    if quotes and assumptions is None:
        raise ValueError("P2_REPLAY_ASSUMPTIONS_REQUIRED")
    if assumptions and any((q.broker, q.symbol) != (assumptions.broker, assumptions.symbol) for q in quotes):
        raise ValueError("P2_REPLAY_BROKER_MISMATCH")
    if not synthetic and (any(q.provenance == "SYNTHETIC" for q in quotes) or
                          (assumptions and assumptions.evidence == "SYNTHETIC")):
        raise ValueError("P2_REPLAY_SYNTHETIC_REAL_MIX")
    latency = timedelta(seconds=float(assumptions.d("latency_seconds"))) if assumptions else timedelta()
    signals, audit, timeline = {}, [], []
    for event in lifecycle["events"]:
        timeline.append((timestamp(event["available_at"]) + latency, 1, event))
    for quote in quotes:
        timeline.append((timestamp(quote.received_at), 0, quote))
    timeline.sort(key=lambda item: (item[0], item[1]))

    def log(state, at, reason, **extra):
        if len(audit) >= 200_000:
            raise ValueError("P2_REPLAY_WORK_LIMIT")
        audit.append({"signal_key": state["signal_key"], "at": at.isoformat(),
                      "reason": reason, "execution_eligible": False, **extra})

    def finish(state, at, status, reason):
        state.update(state=status, reason=reason)
        log(state, at, reason)

    def is_long(state):
        return state["side"] == "BUY"

    def exit_side(state, quote):
        return number(quote.bid if is_long(state) else quote.ask)

    def stop_valid(state, desired, quote):
        current = exit_side(state, quote)
        distance = current - desired if is_long(state) else desired - current
        old_distance = abs(current - number(state["stop"]))
        # Reject a widening request and any frozen/too-close change. The previous
        # protective stop survives rejection; no request is assumed successful.
        tighter = desired >= number(state["stop"]) if is_long(state) else desired <= number(state["stop"])
        return (tighter and distance > 0 and distance >= assumptions.d("stops_distance") and
                distance > assumptions.d("freeze_distance") and
                old_distance > assumptions.d("freeze_distance") and not quote.reject_modify)

    def amend(state, desired, quote, at):
        if stop_valid(state, desired, quote):
            state["stop"] = str(desired)
            log(state, at, "STOP_AMENDMENT_SIMULATED", stop=str(desired))
        else:
            log(state, at, "STOP_AMENDMENT_REJECTED_OLD_STOP_RETAINED")

    def settle(state, leg, quote, at, reason, target=None):
        if quote.reject_exit:
            finish(state, at, "OUTCOME_UNCERTAIN", "EXIT_REJECTED")
            return False
        direction = Decimal(1) if is_long(state) else Decimal(-1)
        price = exit_side(state, quote)
        if target is not None:
            # Cap favorable gap improvement at the target; adverse slippage still
            # applies. This is a declared market-on-touch model, not a limit fill.
            price = min(price, target) if is_long(state) else max(price, target)
        price -= direction * assumptions.d("adverse_slippage")
        if price <= 0:
            finish(state, at, "OUTCOME_UNCERTAIN", "NONPOSITIVE_SIMULATED_FILL")
            return False
        units = assumptions.d("contract_size") * assumptions.d("lots_per_allocation")
        gross = direction * (price - number(state["entry"])) * units
        commission = 2 * assumptions.d("commission_per_lot_per_side") * assumptions.d("lots_per_allocation")
        leg.update(exit=str(price), exit_at=at.isoformat(), exit_reason=reason,
                   gross_usd=str(gross), commission_usd=str(commission), net_usd=str(gross - commission))
        log(state, at, reason, allocation=leg["allocation"], price=str(price))
        return True

    previous_quote, comparisons = None, 0
    for at, kind, item in timeline:
        if kind == 1:
            event = item
            key = event["signal_key"]
            if not key:
                continue
            row = journal.rows[event["source_revision"]]
            parsed = row["signal_parse"]
            state = signals.get(key)
            if event["action"] == "NEW_SIGNAL" and event["status"] == "APPLIED" and state is None:
                state = {"signal_key": key, "source_revision": event["source_revision"],
                         "side": parsed["side"], "state": "WAITING_FOR_ENTRY", "reason": "AWAITING_QUOTE",
                         "entry_kind": parsed["entry_kind"], "entry_low": parsed["entry_low"],
                         "entry_high": parsed["entry_high"], "stop": parsed["stop_loss"],
                         "targets": parsed["targets"], "expires_at": parsed["expires_at"],
                         "published_at": row["observation"]["published_at"],
                         "activated_at": at.isoformat(), "pending": [], "legs": [],
                         "execution_eligible": False}
                signals[key] = state
                # An edited snapshot or backfill cannot reconstruct an original
                # fresh signal, even if it has recently been delivered again.
                if event["capture_mode"] != "LIVE_CAPTURE":
                    finish(state, at, "EXCLUDED", "HISTORICAL_BACKFILL_NOT_FRESH")
                elif row["observation"]["kind"] != "NEW" or row["observation"]["edited_at"]:
                    finish(state, at, "EXCLUDED", "INITIAL_EDIT_SNAPSHOT_NOT_FRESH")
                elif assumptions is None:
                    finish(state, at, "NOT_EVALUATED", "QUOTE_AND_ASSUMPTIONS_REQUIRED")
                elif parsed["entry_kind"] != "PROVIDER_PRICE":
                    finish(state, at, "EXCLUDED", "PENDING_ORDER_KIND_NOT_IMPLEMENTED")
                elif len(parsed["targets"]) < 2:
                    finish(state, at, "EXCLUDED", "TWO_TARGETS_REQUIRED")
                elif at - timestamp(state["published_at"]) > timedelta(seconds=float(assumptions.d("max_signal_age_seconds"))):
                    finish(state, at, "EXCLUDED", "STALE_SIGNAL_AT_AVAILABILITY")
                else:
                    log(state, at, "CANDIDATE_AVAILABLE")
                continue
            if not state or state["state"] not in ACTIVE:
                continue
            if event["status"] != "APPLIED" or event["action"] == "NEW_SIGNAL":
                finish(state, at, "OUTCOME_UNCERTAIN" if state["legs"] else "EXCLUDED",
                       "SIGNAL_OR_UPDATE_REVISION_REQUIRES_REVIEW")
                continue
            if event["capture_mode"] != "LIVE_CAPTURE":
                finish(state, at, "OUTCOME_UNCERTAIN" if state["legs"] else "EXCLUDED", "BACKFILLED_UPDATE")
                continue
            for operation, value in operations(parsed):
                if operation == "TP_CLAIM":
                    log(state, at, "PROVIDER_TP_CLAIM_NOT_A_FILL", target=value)
                else:
                    state["pending"].append([operation, value, at.isoformat()])
            continue

        quote = item
        event_at = timestamp(quote.event_at)
        previous_at = timestamp(previous_quote.event_at) if previous_quote else None
        for state in signals.values():
            if state["state"] not in ACTIVE:
                continue
            comparisons += 1
            if comparisons > 1_000_000:
                raise ValueError("P2_REPLAY_WORK_LIMIT")
            opened = state["state"] == "SHADOW_OPEN"
            uncertain = "OUTCOME_UNCERTAIN" if opened else "NOT_EVALUATED"
            activated = timestamp(state["activated_at"])
            if not timestamp(assumptions.valid_from) <= at < timestamp(assumptions.valid_until):
                finish(state, at, uncertain, "ASSUMPTIONS_OUTSIDE_VALIDITY")
                continue
            if quote.provenance == "HISTORICAL_BACKFILL":
                finish(state, at, uncertain, "QUOTE_ORIGINAL_RECEIPT_UNKNOWN")
                continue
            if not quote.tradable:
                finish(state, at, uncertain, "SESSION_UNAVAILABLE")
                continue
            if at - event_at > timedelta(seconds=float(assumptions.d("max_quote_age_seconds"))):
                finish(state, at, uncertain, "STALE_QUOTE")
                continue
            # Never bridge an unobserved price interval and claim barrier order.
            baseline = max(previous_at, activated) if previous_at else activated
            if event_at - baseline > timedelta(seconds=float(assumptions.d("max_quote_gap_seconds"))):
                finish(state, at, uncertain, "QUOTE_GAP")
                continue
            if opened and at.date() != timestamp(state["entry_at"]).date():
                finish(state, at, "OUTCOME_UNCERTAIN", "OVERNIGHT_FINANCING_NOT_MODELED")
                continue
            if opened and event_at < timestamp(state["entry_at"]):
                finish(state, at, "OUTCOME_UNCERTAIN", "QUOTE_PRECEDES_ENTRY_RECEIPT")
                continue
            if opened:
                current, stop = exit_side(state, quote), number(state["stop"])
                stop_hit = current <= stop if is_long(state) else current >= stop
                tp1_now = False
                for leg in state["legs"]:
                    if leg.get("exit") is not None:
                        continue
                    target = number(leg["target"])
                    target_hit = current >= target if is_long(state) else current <= target
                    if stop_hit or target_hit:
                        reason = "STOP" if stop_hit else "TP" + str(leg["allocation"])
                        if not settle(state, leg, quote, at, reason, None if stop_hit else target):
                            break
                        tp1_now |= reason == "TP1"
                if state["state"] == "OUTCOME_UNCERTAIN":
                    continue
                if all(leg.get("exit") is not None for leg in state["legs"]):
                    finish(state, at, "SHADOW_CLOSED", "ALL_ALLOCATIONS_CLOSED")
                    continue
                if tp1_now:
                    # Moving the survivor's stop is delayed like an amendment;
                    # it cannot retroactively protect the quote that hit TP1.
                    state["pending"].append(["MOVE_SL_TO_ENTRY", None, (at + latency).isoformat()])
            pending = []
            for operation, value, ready in state["pending"]:
                if at <= timestamp(ready) or event_at < timestamp(ready):
                    pending.append([operation, value, ready])
                    continue
                if operation in {"CLOSE", "CANCEL"} and not opened:
                    finish(state, at, "CANCELLED", "PROVIDER_CANCELLED_BEFORE_ENTRY")
                elif operation == "CLOSE" and opened:
                    for leg in state["legs"]:
                        if leg.get("exit") is None and not settle(state, leg, quote, at, "PROVIDER_CLOSE"):
                            break
                    if state["state"] != "OUTCOME_UNCERTAIN":
                        finish(state, at, "SHADOW_CLOSED", "PROVIDER_CLOSE")
                elif operation == "CANCEL" and opened:
                    log(state, at, "CANCEL_DOES_NOT_CLOSE_FILLED_ALLOCATIONS")
                elif operation in {"MOVE_SL_TO_ENTRY", "AMEND_SL"} and opened:
                    amend(state, number(state["entry"] if operation == "MOVE_SL_TO_ENTRY" else value), quote, at)
                elif operation == "AMEND_SL":
                    desired, old = number(value), number(state["stop"])
                    if (desired >= old if is_long(state) else desired <= old):
                        state["stop"] = str(desired)
                    else:
                        log(state, at, "STOP_WIDENING_REJECTED")
                elif operation == "MOVE_SL_TO_ENTRY":
                    finish(state, at, "EXCLUDED", "ENTRY_STOP_REQUEST_BEFORE_FILL")
                if state["state"] not in ACTIVE:
                    break
            state["pending"] = pending
            if state["state"] != "WAITING_FOR_ENTRY":
                continue
            if state["expires_at"] and at >= timestamp(state["expires_at"]):
                finish(state, at, "EXPIRED", "EXPLICIT_PROVIDER_EXPIRY")
                continue
            if at - timestamp(state["published_at"]) > timedelta(seconds=float(assumptions.d("max_signal_age_seconds"))):
                finish(state, at, "EXPIRED", "CONFIGURED_ENTRY_FRESHNESS_LIMIT")
                continue
            if event_at < activated or pending:
                continue
            entry_quote = number(quote.ask if is_long(state) else quote.bid)
            market_now = assumptions.entry_policy == 'market-on-availability'
            low, high = number(state['entry_low']), number(state['entry_high'])
            if not market_now and not low <= entry_quote <= high:
                log(state, at, "ENTRY_PRICE_OUTSIDE_PROVIDER_ZONE")
                continue
            if number(quote.ask) - number(quote.bid) > assumptions.d("max_spread"):
                # A market-now attempt must not silently wait for a better
                # spread. The existing strict-zone retry behavior is preserved.
                if market_now:
                    finish(state, at, 'REJECTED', 'ENTRY_SPREAD_REJECTED')
                else:
                    log(state, at, "ENTRY_SPREAD_REJECTED")
                continue
            direction = Decimal(1) if is_long(state) else Decimal(-1)
            fill = entry_quote + direction * assumptions.d("adverse_slippage")
            if market_now:
                deviation = max(low-fill, fill-high, Decimal(0))
                log(state, at, 'MARKET_ENTRY_ATTEMPT', price=str(fill), deviation=str(deviation))
                if deviation > assumptions.d('max_entry_deviation_price_units'):
                    finish(state, at, 'REJECTED', 'ENTRY_DEVIATION_LIMIT')
                    continue
            stop = number(state["stop"])
            targets = [number(t[1]) for t in state["targets"][:2]]
            side = exit_side(state, quote)
            stop_distance = direction * (side - stop)
            if fill <= 0 or (not market_now and not low <= fill <= high):
                finish(state, at, "REJECTED", "SLIPPAGE_OUTSIDE_ENTRY_ZONE")
                continue
            if stop_distance <= 0 or stop_distance < assumptions.d("stops_distance") or any(
                    direction * (target - fill) <= 0 or direction * (target - side) < assumptions.d("stops_distance")
                    for target in targets):
                finish(state, at, "REJECTED", "BROKER_STOP_OR_TARGET_GEOMETRY")
                continue
            units = assumptions.d("contract_size") * assumptions.d("lots_per_allocation")
            risk = 2 * ((direction * (fill - stop) + assumptions.d("adverse_slippage")) * units +
                        2 * assumptions.d("commission_per_lot_per_side") * assumptions.d("lots_per_allocation"))
            reserved = sum(number(other["initial_risk_usd"]) for other in signals.values()
                           if other.get("initial_risk_usd") and other["state"] in {"SHADOW_OPEN", "OUTCOME_UNCERTAIN"})
            if risk + reserved > assumptions.d("max_combined_risk_usd"):
                finish(state, at, "REJECTED", "COMBINED_RISK_LIMIT")
                continue
            if quote.reject_entry:
                finish(state, at, "REJECTED", "ENTRY_REJECTED")
                continue
            state.update(state="SHADOW_OPEN", reason="ENTRY_SIMULATED", entry=str(fill),
                         entry_at=at.isoformat(), initial_risk_usd=str(risk),
                         legs=[{"allocation": i + 1, "target": str(target)} for i, target in enumerate(targets)])
            log(state, at, "ENTRY_SIMULATED", price=str(fill))
        previous_quote = quote

    for state in signals.values():
        if state["state"] == "SHADOW_OPEN":
            state.update(state="OUTCOME_UNCERTAIN", reason="END_OF_QUOTES_WITH_OPEN_ALLOCATION")
        elif state["state"] == "WAITING_FOR_ENTRY":
            state.update(state="NOT_EVALUATED", reason="NO_ENTRY_BEFORE_END_OF_QUOTES")
    return {"version": VERSION, "source_fingerprint": journal.source_fingerprint(),
            "quote_fingerprint": fingerprint([q.to_dict() for q in quotes]),
            "quote_count": len(quotes), "assumptions": assumptions.to_dict() if assumptions else None,
            "synthetic": synthetic, "signals": signals, "audit": audit,
            "lifecycle_event_statuses": dict(Counter(e["status"] for e in lifecycle["events"])),
            "coverage": "RETAINED_REVISIONS_AND_SUPPLIED_QUOTES_ONLY_COMPLETENESS_UNVERIFIED",
            "timing_basis": "RECEIPT_REPLAY_WITH_DECLARED_LATENCY_NOT_ORIGINAL_DECISIONS",
            "execution_eligible": False, "orders_enabled": False, "ml_training_performed": False}


def summarize(result):
    states = list(result["signals"].values())
    closed = [s for s in states if s["state"] == "SHADOW_CLOSED"]
    net = sum((Decimal(leg["net_usd"]) for s in closed for leg in s["legs"]), Decimal(0))
    return {"status": "P2_SHADOW_REPLAY_OK", "version": VERSION, "signals": len(states),
            "signal_states": dict(Counter(s["state"] for s in states)),
            "signal_reasons": dict(Counter(s["reason"] for s in states)),
            "audit_reasons": dict(Counter(e["reason"] for e in result["audit"])),
            "quote_count": result["quote_count"], "completed_simulations": len(closed),
            "completed_simulations_net_usd": str(net) if closed else None,
            "synthetic": result["synthetic"], "timing_basis": result["timing_basis"],
            "lifecycle_event_statuses": result["lifecycle_event_statuses"], "coverage": result["coverage"],
            "interpretation": "SCENARIO_SIMULATION_NOT_VERIFIED_PROVIDER_PERFORMANCE",
            "execution_eligible": False, "orders_enabled": False, "ml_training_performed": False}
