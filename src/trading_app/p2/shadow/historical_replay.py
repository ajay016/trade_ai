"""Conditional historical two-allocation reconstruction, never executable orders."""

from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import timedelta
from decimal import Decimal
from itertools import groupby, permutations

from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.signals.lifecycle import operations

VERSION = "p2-historical-managed-replay-1.2.0"


@dataclass(frozen=True)
class Scenario:
    name: str
    widen_per_side: str
    latency_seconds: str
    slippage_price_units: str
    round_trip_cost_price_units: str | None = None
    entry_policy: str = "strict-zone"
    max_entry_deviation_price_units: str | None = None
    stop_policy: str = "move-after-tp1"
    follow_provider_updates: bool = True

    def __post_init__(self):
        if self.stop_policy not in {'keep-original', 'move-after-tp1'} or type(self.follow_provider_updates) is not bool:
            raise ValueError('P2_STOP_POLICY_INVALID')
        if self.entry_policy not in {"strict-zone","touch-market","market-on-availability"}:
            raise ValueError("P2_HISTORICAL_ENTRY_POLICY_INVALID")
        if self.entry_policy == 'market-on-availability':
            if self.max_entry_deviation_price_units is None:
                raise ValueError('P2_ENTRY_DEVIATION_REQUIRED')
            number(self.max_entry_deviation_price_units)
        elif self.max_entry_deviation_price_units is not None:
            raise ValueError('P2_ENTRY_DEVIATION_NOT_APPLICABLE')
        if self.name not in {"ARCHIVE_DIAGNOSTIC", "REFERENCE_SPREAD_EXTRAPOLATION", "SYNTHETIC"}:
            raise ValueError("P2_HISTORICAL_SCENARIO_INVALID")
        for field in ("widen_per_side", "latency_seconds", "slippage_price_units"):
            number(getattr(self, field))
        if number(self.latency_seconds) > 3600:
            raise ValueError("P2_HISTORICAL_LATENCY_LIMIT")
        if self.round_trip_cost_price_units is not None:
            number(self.round_trip_cost_price_units)


def reconstruct(row, events, journal, quotes, scenario):
    """Use retained source times for a labelled counterfactual, not fake receipts.

    Costs/latency are explicit experiments. No quantity, account risk, broker
    acceptance, margin or completeness guarantee is implied by price-unit output.
    """
    parsed, obs = row["signal_parse"], row["observation"]
    # Observations across explored candidate paths explain missed entries without
    # altering policy or treating a rejected candidate as an executed trade.
    entry_diagnostics = {"entry_zone_quote_observed":False,"slippage_rejected_candidate":False}
    targets = dict(parsed["targets"])
    state = {"status": "WAITING", "entry": None, "entry_at": None,
             "stop": parsed["stop_loss"], "legs": [], "pending": [], "audit": [],
             "reason": "NO_ENTRY_OBSERVED_IN_WINDOW", "execution_eligible": False}
    if parsed["entry_kind"] != "PROVIDER_PRICE" or not {1,2} <= targets.keys():
        return state | {"status": "NOT_EVALUATED", "reason": "UNSUPPORTED_ENTRY_OR_TARGETS"}
    latency = timedelta(seconds=float(number(scenario.latency_seconds)))
    active_at = timestamp(obs["edited_at"] or obs["published_at"])+latency
    long = parsed["side"] == "BUY"
    direction = Decimal(1) if long else Decimal(-1)
    widen, slip = number(scenario.widen_per_side), number(scenario.slippage_price_units)
    timeline = []
    for at, group in groupby(quotes, key=lambda q: timestamp(q.event_at)):
        if at >= active_at:
            timeline.append((at, 0, list(group)))
    for event in events:
        if not scenario.follow_provider_updates:
            continue
        if event["signal_key"] == row["key"] and event["source_revision"] != row["revision"] and event["source_at"]:
            timeline.append((timestamp(event["source_at"])+latency, 1, event))
    timeline.sort(key=lambda item:(item[0],item[1]))
    end = timestamp(quotes[-1].event_at) if quotes else active_at

    def log(s, at, reason, **values):
        s["audit"].append({"at": at.isoformat(), "reason": reason, **values})

    def price_text(value):
        # Equal Decimal values can have different recorded precision. Formatting
        # alone must never create an economically different alternative path.
        return format(value.normalize(), "f")

    def exit_leg(s, leg, price, at, reason, target=None):
        if target is not None:
            price = min(price,target) if long else max(price,target)
        price -= direction*slip
        gross = direction*(price-Decimal(s["entry"]))
        cost = number(scenario.round_trip_cost_price_units) if scenario.round_trip_cost_price_units is not None else None
        leg.update(exit=price_text(price), exit_at=at.isoformat(), reason=reason, gross_price_units=price_text(gross),
                   net_price_units=price_text(gross-cost) if cost is not None else None)
        log(s,at,reason,allocation=leg["allocation"])

    def quote_step(s, q, at):
        if s["status"] not in {"WAITING", "OPEN"}:
            return
        bid, ask = number(q.bid)-widen, number(q.ask)+widen
        if bid <= 0:
            s.update(status="UNCERTAIN",reason="NONPOSITIVE_ADJUSTED_QUOTE")
            return
        exit_price = bid if long else ask
        if s["status"] == "OPEN":
            stop_hit = direction*(exit_price-Decimal(s["stop"])) <= 0
            tp1 = False
            # Previously active protection is checked before any amendment at the
            # same quote. A late stop move cannot erase an already observed stop.
            for leg in s["legs"]:
                if "exit" in leg:
                    continue
                target = Decimal(leg["target"])
                if stop_hit or direction*(exit_price-target) >= 0:
                    reason = "STOP" if stop_hit else "TP"+str(leg["allocation"])
                    exit_leg(s,leg,exit_price,at,reason,None if stop_hit else target)
                    tp1 |= reason == "TP1"
            if all("exit" in leg for leg in s["legs"]):
                s.update(status="CLOSED",reason="BOTH_ALLOCATIONS_CLOSED")
                return
            if tp1 and scenario.stop_policy == 'move-after-tp1':
                s["pending"].append(["MOVE_SL_TO_ENTRY",None,(at+latency).isoformat()])
        pending = []
        for operation,value,ready in s["pending"]:
            if at <= timestamp(ready):
                pending.append([operation,value,ready])
                continue
            if operation in {"CLOSE","CANCEL"} and s["status"] == "WAITING":
                s.update(status="CANCELLED",reason="PROVIDER_CANCELLED_BEFORE_ENTRY")
                log(s,at,s["reason"])
            elif operation == "CLOSE" and s["status"] == "OPEN":
                for leg in s["legs"]:
                    if "exit" not in leg:
                        exit_leg(s,leg,exit_price,at,"PROVIDER_CLOSE")
                s.update(status="CLOSED",reason="PROVIDER_CLOSE")
            elif operation == "CANCEL":
                log(s,at,"CANCEL_DOES_NOT_CLOSE_OPEN_ALLOCATIONS")
            elif operation in {"AMEND_SL","MOVE_SL_TO_ENTRY"}:
                if operation == "MOVE_SL_TO_ENTRY" and s["entry"] is None:
                    log(s,at,"ENTRY_STOP_REQUEST_WITHOUT_ENTRY_NOT_APPLIED")
                    continue
                desired = Decimal(s["entry"] if operation == "MOVE_SL_TO_ENTRY" else value)
                if direction*(desired-Decimal(s["stop"])) < 0:
                    log(s,at,"STOP_WIDENING_NOT_APPLIED")
                elif s["status"] == "OPEN" and direction*(exit_price-desired) <= 0:
                    log(s,at,"STOP_ALREADY_CROSSED_AMENDMENT_NOT_APPLIED")
                else:
                    s["stop"] = price_text(desired)
                    log(s,at,"STOP_CHANGE_CONDITIONAL_ON_BROKER_ACCEPTANCE",stop=str(desired))
            if s["status"] not in {"WAITING","OPEN"}:
                break
        s["pending"] = pending
        if s["status"] != "WAITING" or pending:
            return
        if parsed["expires_at"] and at >= timestamp(parsed["expires_at"]):
            s.update(status="NOT_EVALUATED",reason="EXPLICIT_PROVIDER_EXPIRY")
            return
        entry = ask if long else bid
        low, high = number(parsed['entry_low']), number(parsed['entry_high'])
        in_zone = low <= entry <= high
        market_now = scenario.entry_policy == 'market-on-availability'
        if not market_now and not in_zone:
            return
        entry_diagnostics["entry_zone_quote_observed"] |= in_zone
        fill = entry+direction*slip
        if market_now:
            # One attempt at the first available actionable quote. Bound the
            # actual simulated fill (including slippage), on both sides of the
            # provider zone. Rejection is terminal: never wait for a nicer price.
            deviation = max(low-fill, fill-high, Decimal(0))
            log(s,at,'MARKET_ENTRY_ATTEMPT',quote=price_text(entry),fill=price_text(fill),
                deviation=price_text(deviation))
            if deviation > number(scenario.max_entry_deviation_price_units):
                s.update(status='NOT_EVALUATED',reason='ENTRY_DEVIATION_LIMIT')
                return
        # A touch-market experiment treats the zone as the trigger, not a limit
        # on the slipped market fill. Both modes still require an observed touch.
        if scenario.entry_policy == "strict-zone" and not number(parsed["entry_low"]) <= fill <= number(parsed["entry_high"]):
            entry_diagnostics["slippage_rejected_candidate"] = True
            log(s,at,"SLIPPAGE_OUTSIDE_ENTRY_ZONE")
            return
        if direction*(exit_price-Decimal(s["stop"])) <= 0 or any(direction*(Decimal(targets[i])-fill) <= 0 for i in (1,2)):
            s.update(status="UNCERTAIN",reason="INVALID_ENTRY_PROTECTION_GEOMETRY")
            return
        s.update(status="OPEN",entry=price_text(fill),entry_at=at.isoformat(),reason="CONDITIONAL_ENTRY",
                 legs=[{"allocation":i,"weight":"0.5","target":targets[i]} for i in (1,2)])
        log(s,at,"CONDITIONAL_ENTRY")

    economic = lambda s: {k:v for k,v in s.items() if k != "audit"}
    states = [state]
    for at, kind, item in timeline:
        if all(s['status'] not in {'WAITING','OPEN'} for s in states):
            break
        if at < active_at or at > end:
            continue
        if kind == 0 and len(item) == 1 and len(states) == 1:
            # The common unambiguous path needs neither permutations nor a
            # repeated fingerprint of an unchanged accumulated audit trail.
            quote_step(states[0], item[0], at)
            continue
        following = []
        for state in states:
            if state["status"] not in {"WAITING","OPEN"}:
                following.append(state)
                continue
            if kind == 1:
                event = item
                if event["status"] != "APPLIED" or event["action"] == "NEW_SIGNAL":
                    state.update(status="UNCERTAIN",reason="LINKED_REVISION_REQUIRES_REVIEW")
                    log(state,at,state["reason"])
                else:
                    for op,value in operations(journal.rows[event["source_revision"]]["signal_parse"]):
                        if op == "TP_CLAIM":
                            log(state,at,"TP_CLAIM_NOT_A_FILL",target=value)
                        else:
                            state["pending"].append([op,value,at.isoformat()])
                following.append(state)
                continue
            group = item
            if len(group) == 1:
                # No unknown within-timestamp ordering to branch over. Preserve
                # the same state transition without copying the entire audit.
                quote_step(state, group[0], at)
                following.append(state)
                continue
            # Explore source-timestamp order only when it changes economic state.
            # Carry alternatives forward; do not discard a usable path or fabricate
            # an ordering. Limits make combinatorial ambiguity explicit.
            singles = []
            for q in group:
                branch = deepcopy(state)
                quote_step(branch,q,at)
                singles.append(branch)
            if all(economic(s)==economic(state) for s in singles):
                following.append(state)
                continue
            if len(group) > 4:
                state.update(status="UNCERTAIN",reason="MATERIAL_SAME_TIMESTAMP_BRANCH_LIMIT")
                log(state,at,state["reason"])
                following.append(state)
                continue
            for order in permutations(group):
                branch = deepcopy(state)
                for q in order:
                    quote_step(branch,q,at)
                following.append(branch)
        unique = {fingerprint(economic(s)):s for s in following}
        if len(unique)>16:
            states = [{"status":"UNCERTAIN","reason":"ALTERNATIVE_PATH_LIMIT","entry":None,
                       "entry_at":None,"stop":parsed["stop_loss"],"legs":[],"pending":[],"audit":[],
                       "execution_eligible":False}]
            log(states[0],at,"ALTERNATIVE_PATH_LIMIT")
        else:
            states = [unique[k] for k in sorted(unique)]
    for state in states:
        if state["status"] == "OPEN":
            state.update(status="UNRESOLVED",reason="END_OF_WINDOW_WITH_OPEN_ALLOCATION")
        elif state["status"] == "WAITING":
            state.update(status="NOT_EVALUATED",reason="NO_ENTRY_OBSERVED_IN_WINDOW")
        closed = state["status"] == "CLOSED"
        state["equal_weight_gross_price_units"] = str(sum(Decimal(l["gross_price_units"])*Decimal("0.5") for l in state["legs"])) if closed else None
        state["equal_weight_net_price_units"] = str(sum(Decimal(l["net_price_units"])*Decimal("0.5") for l in state["legs"])) if closed and scenario.round_trip_cost_price_units is not None else None
    metadata = {"scenario":asdict(scenario), "initial_snapshot_edited":bool(obs["edited_at"]),
                "entry_diagnostics":entry_diagnostics,
                "entry_policy":({'strict-zone':'QUOTE_AND_SLIPPED_FILL_WITHIN_PROVIDER_ZONE',
                                 'touch-market':'OBSERVED_ZONE_TOUCH_THEN_DECLARED_SLIPPED_MARKET_FILL',
                                 'market-on-availability':'FIRST_ACTIONABLE_QUOTE_BOUNDED_SLIPPED_FILL'}[scenario.entry_policy]),
                "provider_entry_width":str(number(parsed["entry_high"])-number(parsed["entry_low"])),
                "source_revision":row["revision"], "timing_basis":"RETAINED_SOURCE_TIME_COUNTERFACTUAL_NOT_ORIGINAL_RECEIPTS",
                "broker_acceptance_modeled":False, "account_risk_modeled":False, "net_pnl_usd":None}
    if len(states)==1:
        return states[0] | metadata
    all_closed = all(s["status"]=="CLOSED" for s in states)
    gross = [Decimal(s["equal_weight_gross_price_units"]) for s in states] if all_closed else []
    net = [Decimal(s["equal_weight_net_price_units"]) for s in states] if all_closed and scenario.round_trip_cost_price_units is not None else []
    # Alternatives are not independent trades. Count only exits common to every
    # branch, and report a range instead of averaging unknown quote order.
    common_legs = []
    for allocation in (1,2):
        legs = [next((l for l in s["legs"] if l["allocation"]==allocation and "exit" in l),None) for s in states]
        if all(legs) and len({l["reason"] for l in legs})==1:
            common_legs.append({"allocation":allocation,"exit":None,"reason":legs[0]["reason"],"price_is_range":True})
    return metadata | {"status":"CLOSED_WITH_ALTERNATIVES" if all_closed else "UNCERTAIN_ALTERNATIVES",
                       "reason":"SAME_TIMESTAMP_ALTERNATIVES","alternatives":states,"alternative_count":len(states),
                       "legs":common_legs,"audit":[],"execution_eligible":False,
                       "equal_weight_gross_price_units":None,"equal_weight_net_price_units":None,
                       "gross_price_units_range":[str(min(gross)),str(max(gross))] if gross else None,
                       "net_price_units_range":[str(min(net)),str(max(net))] if net else None}
