"""Read-only recovery of a market order whose native response was lost."""
from datetime import timedelta

from .account_history import history_window, utc_fill_time
from trading_app.p2.shadow.inputs import number, timestamp


def recover_ticket(broker, request, attempt, state):
    contract = attempt.get('send_contract')
    if not contract or request.get('entry_kind') == 'LIMIT':
        return None
    comment = 'p2:' + request['client_key'][:24]
    # A shortened comment is useful only when unique in this account's journal.
    if sum('p2:' + key[:24] == comment for key in state['attempts']) != 1:
        return None
    expected = dict(comment=comment, magic=26091801, symbol=request['symbol'],
                    type=0 if request['side'] == 'BUY' else 1,
                    volume_initial=request['volume'], sl=request['sl'], tp=request['tp'])
    if contract != expected:
        return None
    sent = timestamp(attempt['attempted_at'])
    getter = getattr(broker.source.module, 'history_orders_get', None)
    if getter is None:
        return None
    orders = history_window(broker.source, 'history_orders_get',
                            sent - timedelta(minutes=5), sent + timedelta(minutes=5))
    if orders is None or len(orders) > 10000:
        return None
    matches = []
    for order in orders:
        if getattr(order, 'comment', None) != comment:
            continue
        # Any colliding identifier prevents adoption, even if its price differs.
        matches.append(order)
    if len(matches) != 1:
        return None
    order = matches[0]
    try:
        if any(getattr(order, k) != expected[k] for k in ('magic', 'symbol', 'type')):
            return None
        if any(number(getattr(order, k)) != number(expected[k]) for k in ('volume_initial', 'sl', 'tp')):
            return None
        from datetime import datetime, timezone
        placed = utc_fill_time(broker.source, datetime.fromtimestamp(order.time_setup_msc / 1000, timezone.utc))
        if not sent - timedelta(seconds=5) <= placed <= sent + timedelta(minutes=2):
            return None
        if order.ticket <= 0 or order.state != broker.source.module.ORDER_STATE_FILLED:
            return None
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None
    if any(a.get('order_ticket') == order.ticket for key, a in state['attempts'].items()
           if key != request['client_key']):
        return None
    broker.source.check_identity()
    return int(order.ticket)
