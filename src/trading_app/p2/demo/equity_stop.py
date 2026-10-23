"""Owner-approved per-signal equity threshold with a price-distance fallback."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from trading_app.p2.shadow.inputs import number

POLICY = 'EQUITY90_SL32_V1'


def select(stop, entry, side, tick, equity, projected_loss, *, management=False):
    stop, entry, tick, equity = (number(v, positive=True) for v in (stop, entry, tick, equity))
    loss = number(projected_loss)
    if side not in ('BUY', 'SELL') or loss < 0:
        raise ValueError('P2_EQUITY_STOP_INPUT_INVALID')
    sign = Decimal(1) if side == 'BUY' else Decimal(-1)
    distance = sign * (entry-stop)
    if distance <= 0 and not management:
        raise ValueError('P2_DEMO_PROTECTION_INVALID')
    budget = equity * Decimal('.90')
    effective = stop
    # This is the owner's distance fallback, NOT a second monetary risk cap.
    # Never widen a shorter stop just because its monetary loss exceeds budget.
    if loss > budget and distance > 32:
        effective = ((entry-sign*32)/tick).to_integral_value(
            rounding=ROUND_CEILING if sign == 1 else ROUND_FLOOR)*tick
    return effective, dict(policy=POLICY, reference_entry=str(entry),
        provider_sl=str(stop), provider_distance=str(distance), equity_usd=str(equity),
        threshold_fraction='0.90', threshold_usd=str(budget), projected_loss_usd=str(loss),
        fallback_required=loss > budget, effective_sl=str(effective), capped=effective != stop)


def entry_stop(stop, entry, side, snapshot, lot, settings):
    sign = Decimal(1) if side == 'BUY' else Decimal(-1)
    worst = number(entry)+sign*number(settings.slippage_buffer)
    loss = max(Decimal(0), sign*(worst-number(stop))) * number(snapshot['contract_size'], positive=True)*number(lot, positive=True)*2
    loss += number(settings.cost_buffer_usd)
    from trading_app.p2.demo.manual_exposure import manual_risk,require_known
    require_known(snapshot);loss+=manual_risk(snapshot)
    return select(stop, entry, side, snapshot['tick_size'], snapshot['equity_usd'], loss)


def management_stop(broker, request, stop, snapshot):
    """Value the same proposed SL on every still-open allocation of this idea.

    Native profit calculation uses actual fills/volumes. Never use another
    overlapping signal's position or assume a missing history lookup is closed.
    """
    from trading_app.p2.demo.engine import confirmed
    from trading_app.p2.demo.management_execution import owned_position
    from trading_app.p2.demo.pending import terminal_confirmed
    loss = Decimal(0); positions = {}; m = broker.source.module
    for attempt in broker.read()['attempts'].values():
        r = attempt['request']
        if r['signal_key'] != request['signal_key']:
            continue
        e = broker.evidence(r)
        if terminal_confirmed(r, e):
            continue
        if not confirmed(r, e):
            raise ValueError('P2_MANAGEMENT_POSITION_UNCONFIRMED')
        p = owned_position(broker, r, e)
        profit = m.order_calc_profit(p.type, p.symbol, p.volume, p.price_open, float(stop))
        if profit is None:
            raise ValueError('P2_MANAGEMENT_RISK_UNKNOWN')
        magnitude = number(abs(profit))  # Validate finite magnitude; P/L itself is signed.
        loss += magnitude if profit < 0 else Decimal(0)
        positions[r['client_key']] = p
    if request['client_key'] not in positions:
        raise ValueError('P2_MANAGEMENT_POSITION_NOT_OPEN')
    loss += number(broker.settings.cost_buffer_usd)
    from trading_app.p2.demo.manual_exposure import manual_risk,require_known
    if any((1 if p.type==0 else -1)*(number(stop)-number(p.sl))<0 for p in positions.values()):
        require_known(snapshot)
    loss+=manual_risk(snapshot)
    result, audit = select(stop, positions[request['client_key']].price_open,
        request['side'], snapshot['tick_size'], snapshot['equity_usd'], loss, management=True)
    audit['open_allocations'] = len(positions)
    return result, audit
