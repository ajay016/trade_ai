"""Exact provider exit triggers; binding freezes their approved publication expiry."""
from decimal import Decimal
import re

from trading_app.p2.signals.parser import NUMBER
from trading_app.p2.shadow.inputs import number, timestamp

WAITING = 'P2_MANAGEMENT_WAITING_EXIT_RANGE'
ENTRY_WAITING = 'P2_MANAGEMENT_WAITING_ENTRY_EXIT'
WAITING_CODES = {WAITING, ENTRY_WAITING, 'WAITING_BROKER_TP_HIT', 'RETRY_PENDING', 'P2_MANAGEMENT_WAITING_GRANT', 'P2_MANAGEMENT_WAITING_QUOTE'}


def bounds(operation):
    condition=operation.get('condition') or ''
    match=re.fullmatch(r'(?:ENTRY_)?EXIT_RANGE:('+NUMBER+r')',condition)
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


def check_entry_quote(broker, request, entry, band=None):
    """A favorable crossing is executable; exact floating-point equality is not required.

    Entry is the frozen native fill, not the advertised signal price. This is a
    gross-price trigger, not a promise of zero net cost or a guaranteed fill.
    """
    entry=number(entry,positive=True)
    snapshot=broker.snapshot()
    if not 0 <= (broker.clock()-timestamp(snapshot['quote_at'])).total_seconds() <= float(broker.settings.max_quote_age_seconds):
        raise ValueError('P2_MANAGEMENT_STALE_EXIT_QUOTE')
    if request['side'] not in ('BUY','SELL'):raise ValueError('P2_MANAGEMENT_SIDE_INVALID')
    quote=number(snapshot['bid' if request['side']=='BUY' else 'ask'],positive=True)
    # The band and entry threshold must hold on the SAME fresh executable quote.
    if band and not Decimal(band[0])<=quote<=Decimal(band[1]):
        raise ValueError(WAITING)
    if (request['side']=='BUY' and quote<entry) or (request['side']=='SELL' and quote>entry):
        raise ValueError(ENTRY_WAITING)
    return snapshot,quote
