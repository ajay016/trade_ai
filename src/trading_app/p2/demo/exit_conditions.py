"""Exact provider exit bands; no inferred entry tolerance or extended lifetime."""
from decimal import Decimal
import re

from trading_app.p2.signals.parser import NUMBER
from trading_app.p2.shadow.inputs import number, timestamp

WAITING = 'P2_MANAGEMENT_WAITING_EXIT_RANGE'


def bounds(operation):
    condition=operation.get('condition') or ''
    match=re.fullmatch(r'EXIT_RANGE:('+NUMBER+r')',condition)
    if operation.get('action')!='CLOSE' or not match:
        return None
    low=number(operation['price'],positive=True);high=number(match[1],positive=True)
    if low>high:raise ValueError('P2_MANAGEMENT_INVALID_EXIT_RANGE')
    return str(low),str(high)


def check_quote(broker, request, band):
    """Check executable side, freshness and original bounds, including after preflight."""
    snapshot=broker.snapshot()
    if not 0 <= (broker.clock()-timestamp(snapshot['quote_at'])).total_seconds() <= float(broker.settings.max_quote_age_seconds):
        raise ValueError('P2_MANAGEMENT_STALE_EXIT_QUOTE')
    quote=number(snapshot['bid' if request['side']=='BUY' else 'ask'],positive=True)
    if not Decimal(band[0])<=quote<=Decimal(band[1]):raise ValueError(WAITING)
    return snapshot,quote
