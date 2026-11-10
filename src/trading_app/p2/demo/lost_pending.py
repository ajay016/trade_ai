"""Identify a lost pending-placement reply without issuing another order."""
from datetime import datetime, timedelta, timezone

from .account_history import history_window, utc_fill_time
from .pending import native_limit_request, verify_limit_order, verify_filled_limit_order
from trading_app.p2.shadow.inputs import timestamp


def recover_ticket(broker, request, attempt, state):
    m = broker.source.module
    expected = native_limit_request(m, request, broker.source)
    if attempt.get('pending_send_contract') != expected:
        return None
    comment = expected['comment']
    if sum('p2:' + key[:24] == comment for key in state['attempts']) != 1:
        return None
    sent = timestamp(attempt['attempted_at'])
    live = m.orders_get()
    history = history_window(broker.source, 'history_orders_get', sent-timedelta(minutes=5),
                             timestamp(request['expires_at'])+timedelta(minutes=5))
    # Both sources are required: unavailable history must not hide a colliding
    # earlier order. A transitional duplicate is retried by reading, never sending.
    if live is None or history is None or len(live)+len(history)>10000:
        return None
    matches = [o for o in (*live, *history) if getattr(o, 'comment', None)==comment]
    if len(matches)!=1:
        return None
    o = matches[0]
    try:
        placed = utc_fill_time(broker.source, datetime.fromtimestamp(o.time_setup_msc/1000,timezone.utc))
        if o.ticket<=0 or not sent-timedelta(seconds=5)<=placed<=sent+timedelta(minutes=2):
            return None
        if o.state==m.ORDER_STATE_FILLED:
            valid=verify_filled_limit_order(m,o,request,broker.source)
        else:
            valid=(o.state in (m.ORDER_STATE_PLACED,m.ORDER_STATE_CANCELED,
                              m.ORDER_STATE_EXPIRED,m.ORDER_STATE_REJECTED)
                   and verify_limit_order(m,o,request,broker.source))
        if not valid:return None
    except (AttributeError,ValueError,TypeError,OverflowError):
        return None
    if any(a.get('order_ticket')==o.ticket for key,a in state['attempts'].items()
           if key!=request['client_key']):
        return None
    broker.source.check_identity()
    # The adapter must still prove live remaining volume, or full exact
    # fill/cancellation history; an identified ticket alone is not acceptance.
    return int(o.ticket)
