"""Offline fixed-lot account replay; no broker connection or execution writes."""
from collections import Counter
from copy import deepcopy
import heapq
import math
import numpy as np
from trading_app.p2.shadow.vip_opportunities import totals

RULES = {
    "current_hold": ("cap", False, False),
    "cap_replace_losing": ("cap", True, False),
    "original_hold_split": ("original", False, False),
    "original_replace_split": ("original", True, False),
    "original_hold_tp1": ("original", False, True),
    "original_replace_tp1": ("original", True, True),
}


def replay(paths, ticks, settings, *, starting_balance, rule, margin_ratio,
           margin_multiplier=1.0, extra_cost_per_pair=0.0, initial_loss_used=0.0):
    """One active pair. Paths are precomputed, but admission never reads outcomes.

    Current margin scaled by price is an assumption, not historical broker checks.
    A margin/equity breach invalidates fundability; never invent broker stop-out fills.
    """
    if rule not in RULES or not all(math.isfinite(v) for v in
            (starting_balance, margin_ratio, margin_multiplier, extra_cost_per_pair, initial_loss_used)):
        raise ValueError("P2_FUNDED_CONFIG_INVALID")
    if starting_balance <= 0 or margin_ratio <= 0 or margin_multiplier <= 0 or min(extra_cost_per_pair, initial_loss_used) < 0:
        raise ValueError("P2_FUNDED_CONFIG_INVALID")
    policy, replace_losing, tp1_only = RULES[rule]
    times = np.ascontiguousarray(ticks['time_msc'], dtype=np.float64)
    balance = float(starting_balance); spent = float(initial_loss_used)
    peak = balance; minimum = balance; drawdown = 0.; cursor = 0
    active = {}; pending = None; accepted = {}; events = []; queue = []; serial = 0
    breaches = False; replacements = 0; cap_entries = 0; wide_rejected = 0
    fee = extra_cost_per_pair / 2
    # Existing P2 fixed lots are 0.01 per leg and the saved gold contract is 100.
    # The runner binds unit to each independently simulated leg, not a broker guess.
    def push(ms, priority, kind, n, payload=None):
        nonlocal serial
        serial += 1; heapq.heappush(queue, (ms, priority, serial, kind, n, payload))
    def quote(ms):
        return ticks[max(0, min(len(ticks)-1, int(np.searchsorted(times, ms, side='right'))-1))]
    def pnl(leg, q, closing=False):
        price = float(q['bid'] if leg['direction'] == 1 else q['ask'])
        if closing: price -= leg['direction'] * float(settings.slippage_buffer)
        return (price-leg['entry'])*leg['direction']*leg['unit'] - (fee if closing else 0)
    def equity(q): return balance + sum(pnl(l, q) for l in active.values())
    def mark(ms):
        nonlocal cursor, peak, minimum, drawdown, breaches
        end = int(np.searchsorted(times, ms, side='left'))
        if active and end > cursor:
            q = ticks[cursor:end]
            values = np.full(len(q), balance)
            for l in active.values():
                values += ((q['bid'] if l['direction'] == 1 else q['ask'])-l['entry'])*l['direction']*l['unit']
            peaks = np.maximum.accumulate(np.concatenate(([peak], values)))[1:]
            drawdown = max(drawdown, float(np.max(peaks-values)))
            minimum = min(minimum, float(values.min())); peak = max(peak, float(values.max()))
            used = sum(l['margin'] for l in active.values())
            breaches |= bool(np.any(values <= used))
        cursor = max(cursor, end)
    def close(key, ms, value, outcome):
        nonlocal balance, spent
        leg = active.pop(key); leg.update(exit_ms=ms, pnl=value, outcome=outcome)
        balance += value; spent += max(0., -value)
    def fill(n, op, ms):
        nonlocal cap_entries
        for source in op['legs']:
            leg = dict(source, pnl=None, exit_ms=None, outcome='OPEN', margin=op['margin']/2)
            active[n, leg['allocation']] = leg; accepted[n]['legs'].append(leg)
            if source['exit_ms'] is not None: push(source['exit_ms'], 0, 'exit', n, source)
        cap_entries += bool(op.get('adjusted'))
        accepted[n]['pending_outcome'] = 'ACTIVATED'
    for n, op in enumerate(paths['original'], 1): push(op['arrival_ms'], 2, 'arrival', n)
    while queue:
        ms, _, _, kind, n, payload = heapq.heappop(queue); mark(ms); q = quote(ms)
        if kind == 'exit':
            key = n, payload['allocation']
            if key in active: close(key, ms, payload['pnl']-fee, payload['outcome'])
        elif kind == 'fill':
            if pending and pending['signal'] == n:
                fill(n, pending, ms); pending = None
        elif kind == 'expire':
            if pending and pending['signal'] == n:
                accepted[n]['pending_outcome'] = 'EXPIRED'; pending = None
        else:
            eq = equity(q)
            selected = 'cap' if policy == 'cap' and eq < 500 else 'original'
            op = deepcopy(paths[selected][n-1])
            event = dict(signal=n, at_ms=ms, equity=round(eq, 4), balance=round(balance, 4),
                         gross_loss_used=round(spent, 4), stop_variant=selected)
            reason = None
            if op['status'] != 'VALID': reason = op['reason']
            elif breaches: reason = 'PRIOR_MARGIN_OR_EQUITY_BREACH'
            elif eq <= 0: reason = 'EQUITY_EXHAUSTED'
            replacing = bool(active and replace_losing and op.get('entry_kind') == 'PROVIDER_PRICE'
                and next(iter(active.values()))['direction'] != op.get('direction')
                and sum(pnl(l,q) for l in active.values()) < 0)
            if not reason and active and not replacing: reason = 'OPEN_PAIR'
            if not reason:
                if tp1_only and op['legs']:
                    # Two fixed allocations both exit at TP1; no retrospective
                    # switch after observing whether TP2 would succeed.
                    first = dict(op['legs'][0]); op['legs'] = [first, dict(first, allocation=2)]
                op['margin'] = op['entry'] * margin_ratio * 2 * margin_multiplier
                closing = [pnl(l,q,closing=True) for l in active.values()] if replacing else []
                projected_balance = balance + sum(closing)
                projected_spent = spent + sum(max(0., -x) for x in closing)
                # Forecast the known close costs BEFORE closing the old pair.
                # The live implementation must still recheck after confirmations.
                used_loss = max(projected_spent, starting_balance-projected_balance, 0.)
                risk = op['risk'] + max(0., extra_cost_per_pair-float(settings.cost_buffer_usd))
                event.update(projected_loss_used=round(used_loss,4), risk=round(risk,4), margin=round(op['margin'],4))
                if used_loss >= float(settings.loss_limit_usd): reason = 'LOSS_BUDGET_EXHAUSTED'
                elif risk > float(settings.max_combined_risk_usd) + 1e-8:
                    reason = 'ORIGINAL_SL_UNAFFORDABLE_MIN_LOT' if selected == 'original' else 'PAIR_RISK_LIMIT'
                    wide_rejected += selected == 'original'
                elif used_loss + risk > float(settings.loss_limit_usd) + 1e-8: reason = 'REMAINING_LOSS_BUDGET'
                elif op['margin'] + risk + (pending['margin'] if pending else 0.) > projected_balance:
                    reason = 'MARGIN_AND_RISK_RESERVE'
                if not reason:
                    if pending:
                        accepted[pending['signal']]['pending_outcome'] = 'REPLACED_UNFILLED'; pending = None
                    if replacing:
                        replacements += 1
                        for key, value in zip(list(active), closing): close(key, ms, value, 'REPLACED')
                    accepted[n] = dict(signal=n, published_at=op['published_at'], legs=[],
                        coverage_uncertain=op.get('coverage_uncertain',False))
                    if op['entry_kind'] == 'LIMIT':
                        pending = op; pending['signal'] = n
                        accepted[n]['pending_outcome'] = 'PENDING_AT_CUTOFF'
                        if op['fill_ms'] is not None: push(op['fill_ms'], 1, 'fill', n)
                        push(op['expires_ms'], 1, 'expire', n)
                        reason = 'PLACE_PENDING'
                    else: fill(n, op, ms); reason = 'REPLACE' if replacing else 'ENTER'
            events.append(event | {'decision': reason})
        eq = equity(q)
        # Do not mark an as-yet-unprocessed simultaneous TP beyond its limit.
        if active:
            eq = balance + sum(((min(float(q['bid']),l['tp']) if l['direction']==1 else max(float(q['ask']),l['tp']))-l['entry'])*l['direction']*l['unit'] for l in active.values())
        minimum = min(minimum, eq); peak = max(peak, eq); drawdown = max(drawdown, peak-eq)
        breaches |= eq <= 0 or (bool(active) and eq <= sum(l['margin'] for l in active.values()))
    mark(float(times[-1])+1)
    pairs = list(accepted.values()); result = totals(pairs)
    result.update(rule=rule, starting_balance=starting_balance, final_balance=round(balance,4),
        final_equity=round(equity(ticks[-1]),4), minimum_equity=round(minimum,4), max_drawdown=round(drawdown,4),
        gross_loss_used=round(spent,4), remaining_loss_budget=round(max(0.,float(settings.loss_limit_usd)-spent),4),
        entered_pairs=sum(bool(p['legs']) for p in pairs), replacements=replacements, capped_pairs=cap_entries,
        original_sl_min_lot_rejections=wide_rejected, margin_or_equity_breach=bool(breaches),
        fundability='INVALID_MARGIN_OR_EQUITY_BREACH' if breaches else 'CONDITIONAL_ASSUMPTIONS_ONLY',
        uncertain_pairs=sum(bool(p['legs']) and p['coverage_uncertain'] for p in pairs),
        decision_counts=dict(Counter(e['decision'] for e in events)), events=events, pairs=pairs,
        realized_net=round(balance-starting_balance,4), floating_pnl=round(equity(ticks[-1])-balance,4),
        margin_multiplier=margin_multiplier, extra_cost_per_pair=extra_cost_per_pair,
        initial_loss_used=initial_loss_used, orders_sent=0, execution_eligible=False)
    return result
