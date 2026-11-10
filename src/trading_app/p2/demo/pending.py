"""PENDING_V1: fixed limit geometry and evidence predicates, never native sends."""
from dataclasses import replace
from datetime import timedelta

from trading_app.p2.shadow.inputs import number, timestamp

POLICY = 'PENDING_V1'
TERMINAL = {'CLOSED', 'CANCELED', 'EXPIRED', 'REJECTED'}


def limit_plans(signal, snapshot, settings, now):
    from trading_app.p2.demo.engine import plans
    long = signal['side'] == 'BUY'
    entry = number(signal['entry_high' if long else 'entry_low'], positive=True)
    quote = number(snapshot['ask' if long else 'bid'], positive=True)
    distance = quote-entry if long else entry-quote
    if number(snapshot['ask']) < number(snapshot['bid']):
        raise ValueError('P2_DEMO_SPREAD_LIMIT')
    if entry % number(snapshot['tick_size'], positive=True) or distance <= 0 or distance < number(snapshot['stops_distance']):
        raise ValueError('P2_DEMO_LIMIT_NOT_RESTING')
    # Validate live account/spread/freshness first, then geometry/risk at LIMIT,
    # not at today's market price. Existing same-pair orders reserve the slot.
    if number(snapshot['ask'])-number(snapshot['bid']) > number(settings.max_spread):
        raise ValueError('P2_DEMO_SPREAD_LIMIT')
    if snapshot['positions'] or any(not isinstance(p,dict) or p.get('signal_key') != signal['key'] for p in snapshot['pending_orders']):
        raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
    projected = dict(snapshot, bid=str(entry), ask=str(entry), pending_orders=[])
    requests = plans(signal, projected, replace(settings, slippage_buffer='0'), now)
    expiry = signal.get('pending_expires_at') or (now+timedelta(hours=1)).isoformat()
    if signal.get('provider_expires_at'):
        expiry = min(timestamp(expiry), timestamp(signal['provider_expires_at'])).isoformat()
    if int(timestamp(expiry).timestamp()) <= int(now.timestamp()):
        raise ValueError('P2_DEMO_EXPIRED_SIGNAL')
    return [r | {'entry_kind': 'LIMIT', 'pending_policy': POLICY,
                  'expires_at': expiry, 'slippage_buffer': '0'} for r in requests]


def pending_confirmed(request, evidence):
    return (request.get('entry_kind') == 'LIMIT' and evidence.get('status') == 'PENDING'
            and evidence.get('client_key') == request['client_key']
            and evidence.get('pending_verified') is True)


def terminal_confirmed(request, evidence):
    return (evidence.get('status') in TERMINAL and (evidence.get('history_verified') is True
            or evidence.get('status')=='REJECTED' and evidence.get('rejection_verified') is True)
            and evidence.get('client_key') == request['client_key'])


def native_limit_request(module, request, source=None):
    expiry=timestamp(request['expires_at'])
    if getattr(source,'source_clock','utc')=='icmarkets-server':
        from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
        # The durable lifetime remains UTC. Only the native API boundary uses
        # the approved broker clock, as do its order-history expiry fields.
        expiry+=icmarkets_us_dst_history_offset(expiry)
    return {'action': module.TRADE_ACTION_PENDING, 'symbol': request['symbol'],
            'volume': float(request['volume']), 'price': float(request['price']),
            'type': module.ORDER_TYPE_BUY_LIMIT if request['side'] == 'BUY' else module.ORDER_TYPE_SELL_LIMIT,
            'sl': float(request['sl']), 'tp': float(request['tp']),
            'type_filling': module.ORDER_FILLING_RETURN, 'type_time': module.ORDER_TIME_SPECIFIED,
            'expiration': int(expiry.timestamp()),
            'magic': 26091801, 'comment': 'p2:' + request['client_key'][:24]}


def verify_limit_order(module, order, request, source=None):
    native = native_limit_request(module, request, source)
    # Observed broker history floors specified expiry to the start of its minute.
    # Accept only exact seconds or that earlier minute boundary, never an
    # extension or arbitrary tolerance. Ticket identity is checked by the caller;
    # volume, prices, protection, type and strategy identity remain exact below.
    expiry = native['expiration']
    allowed_expiries = (expiry, expiry // 60 * 60)
    return (all(getattr(order, k, None) == native[k] for k in ('symbol', 'type', 'magic', 'type_time'))
            and getattr(order, 'time_expiration', None) in allowed_expiries
            and all(number(getattr(order, k, -1)) == number(request[v]) for k, v in
                    [('volume_initial', 'volume'), ('price_open', 'price'), ('sl', 'sl'), ('tp', 'tp')]))


def verify_filled_limit_order(module, order, request, source=None):
    """Filled history header only; exact deals and live protection must follow."""
    native = native_limit_request(module, request, source)
    # Observed Exness filled-order history clears pending-only metadata. Never
    # extend this allowance to resting/canceled orders, or use it as fill proof.
    # The caller still verifies the exact opening deal's strategy tag, side,
    # volume and position, and the engine checks the actual position's SL/TP.
    return (getattr(order, 'state', None) == module.ORDER_STATE_FILLED
            and all(getattr(order, k, None) == native[k] for k in ('symbol', 'type'))
            and getattr(order, 'magic', None) in (0, native['magic'])
            and getattr(order, 'type_time', None) in (module.ORDER_TIME_GTC, native['type_time'])
            and getattr(order, 'time_expiration', None) in
                (0, native['expiration'], native['expiration']//60*60)
            and number(getattr(order, 'volume_current', -1)) == 0
            and all(number(getattr(order, k, -1)) == number(request[v]) for k, v in
                    [('volume_initial', 'volume'), ('price_open', 'price')])
            and all(number(getattr(order, k, -1)) in (0, number(request[k])) for k in ('sl', 'tp')))


def check_limit_pair(broker, requests, snapshot, settings, *, reserved=()):
    """Read-only broker feasibility. Replacement checks do not cancel anything."""
    m = broker.source.module
    raw = m.symbol_info(settings.broker_symbol)
    if not getattr(raw, 'order_mode', 0) & 2 or not getattr(raw, 'expiration_mode', 0) & 4:
        raise ValueError('P2_DEMO_LIMIT_OR_EXPIRY_UNSUPPORTED')
    risk = number(settings.cost_buffer_usd); margin = number('0'); checks = []
    for request in requests:
        side = m.ORDER_TYPE_BUY if request['side'] == 'BUY' else m.ORDER_TYPE_SELL
        volume, entry = float(request['volume']), float(request['price'])
        loss = m.order_calc_profit(side, settings.broker_symbol, volume, entry, float(request['sl']))
        needed = m.order_calc_margin(side, settings.broker_symbol, volume, entry)
        if loss is None or needed is None or float(loss) >= 0:
            raise ValueError('P2_DEMO_BROKER_CALCULATION_UNAVAILABLE')
        risk += number(-float(loss))
        # MT5 free margin already reflects accepted pending reservations. Count
        # only unsent legs again; keep the full pair's stop risk in the guard.
        if request['client_key'] not in reserved:
            margin += number(needed)
        result = m.order_check(native_limit_request(m, request, broker.source))
        checks.append({'allocation': request['allocation'], 'check_passed': getattr(result, 'retcode', None) == 0,
                       'retcode': getattr(result, 'retcode', None)})
    blockers = []
    from trading_app.p2.demo.equity_sizing import exceeds_cap
    if exceeds_cap(settings,risk):
        blockers.append('P2_DEMO_COMBINED_RISK_LIMIT')
    # Conservative while replacing: do not assume cancel releases margin before
    # the broker confirms it. This can reject a replacement, never overspend.
    if margin+risk > number(snapshot['margin_free']):
        blockers.append('P2_DEMO_COMBINED_MARGIN_LIMIT')
    if not all(c['check_passed'] for c in checks):
        blockers.append('P2_DEMO_BROKER_CHECK_REJECTED')
    return {'checks': checks, 'blockers': blockers, 'combined_margin_usd': str(margin),
            'broker_stop_risk_with_buffer_usd': str(risk)}
