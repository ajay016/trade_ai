"""Convert UTC query bounds to the approved broker clock for product deal/order history."""
from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset


def history_window(source,kind,start,end):
    if getattr(source,'source_clock','utc')=='icmarkets-server':
        start=start+icmarkets_us_dst_history_offset(start)
        end=end+icmarkets_us_dst_history_offset(end)
    return getattr(source.module,kind)(start,end)

def utc_fill_time(source, broker_time):
    if getattr(source,'source_clock','utc')!='icmarkets-server':
        return broker_time
    # Select a UTC instant whose documented server offset round-trips exactly.
    from datetime import timedelta
    candidates=[broker_time-timedelta(hours=n) for n in (2,3)]
    valid=[v for v in candidates if v+icmarkets_us_dst_history_offset(v)==broker_time]
    if len(valid)!=1:
        raise ValueError('ACCOUNT_HISTORY_CLOCK_AMBIGUOUS')
    return valid[0]
