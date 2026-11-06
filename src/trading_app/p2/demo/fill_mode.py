"""Market deals use only a broker-advertised mode. Pending orders have a separate contract."""

def market_fill(symbol, *, product=False, reason='P2_DEMO_FOK_NOT_SUPPORTED'):
    flags=getattr(symbol,'filling_mode',0)
    if flags & 1:
        return 0  # ORDER_FILLING_FOK
    if product and flags & 2:
        return 1  # ORDER_FILLING_IOC: unfilled volume is cancelled, never resubmitted.
    raise ValueError(reason)
