"""Count-limited Exness history batches with actual receipt and verified storage."""
from collections import Counter
from datetime import UTC, datetime, timedelta
import json

from trading_app.p2.shadow.inputs import Quote, fingerprint, timestamp
from trading_app.p2.storage.journal import atomic_json

VERSION = 'p2-exness-tick-batch-1'


def read_batch(source, start, count=1000):
    if type(count) is not int or not 1 <= count <= 20000 or start.utcoffset() is None:
        raise ValueError('P2_HISTORY_PROBE_BOUNDS')
    if source.settings.broker_name != 'Exness' or source.source_clock != 'utc':
        raise ValueError('P2_HISTORY_BROKER_MISMATCH')
    start = start.astimezone(UTC)
    if start >= source.clock():
        raise ValueError('P2_HISTORY_FUTURE_REQUEST')
    source.check_identity()
    raw = source.module.copy_ticks_from(source.settings.broker_symbol, start, count, source.module.COPY_TICKS_ALL)
    received = source.clock()  # Batch receipt is real, never the historical event time.
    source.check_identity()
    if raw is None:
        raise ValueError('P2_HISTORY_REQUEST_FAILED')
    if len(raw) > count:
        raise ValueError('P2_HISTORY_PAGE_LIMIT')
    rows = []
    for tick in raw:
        msc = int(tick['time_msc'])
        event = datetime.fromtimestamp(msc/1000 if msc else int(tick['time']), UTC)
        rows.append({'event_at': event.isoformat(), 'raw_time_msc': msc,
                     'bid': str(tick['bid']), 'ask': str(tick['ask']), 'flags': int(tick['flags'])})
    return {'broker': 'Exness', 'symbol': 'XAUUSD', 'broker_symbol': source.settings.broker_symbol,
            'source_clock': 'utc', 'provenance': 'HISTORICAL_BACKFILL', 'requested_from': start.isoformat(),
            'requested_count': count, 'received_at': received.isoformat(), 'rows': rows}


def summarize(page):
    start = timestamp(page['requested_from']); end = start+timedelta(minutes=1)
    issues = Counter(); times = []; inside = 0; previous = None; previous_prices = None
    for row in page['rows']:
        at = timestamp(row['event_at']); times.append(at)
        inside += start <= at < end
        if at < start: issues['BEFORE_REQUEST'] += 1
        if previous and at < previous: issues['REGRESSING_TIME'] += 1
        if at == previous and (row['bid'], row['ask']) != previous_prices:
            issues['CONFLICTING_SAME_TIMESTAMP'] += 1
        try:
            Quote(event_at=row['event_at'], received_at=page['received_at'], bid=row['bid'], ask=row['ask'],
                  broker=page['broker'], symbol=page['symbol'], provenance=page['provenance'], tradable=False,
                  reject_entry=False, reject_exit=False, reject_modify=False)
        except ValueError:
            issues['INVALID_QUOTE_OR_CHRONOLOGY'] += 1
        previous = at
        previous_prices = (row['bid'], row['ask'])
    # A count-based query may jump to a later available date. Neither a returned
    # batch nor an empty batch proves continuous coverage of the requested date.
    return {'rows_returned': len(times), 'rows_in_probe_minute': inside,
            'first_event_at': min(times).isoformat() if times else None,
            'last_event_at': max(times).isoformat() if times else None, 'issues': dict(issues),
            'requested_count_reached': len(times) == page['requested_count'],
            'continuous_coverage_verified': False}


def write_batch(path, page):
    atomic_json(path, {'version': VERSION, 'page': page, 'digest': fingerprint(page)})
    if load_batch(path) != page:
        raise ValueError('P2_HISTORY_SAVE_VERIFICATION_FAILED')


def load_batch(path):
    if path.stat().st_size > 12000000:
        raise ValueError('P2_HISTORY_PAGE_LIMIT')
    wrapper = json.loads(path.read_text())
    page = wrapper['page']
    if wrapper['version'] != VERSION or fingerprint(page) != wrapper['digest']:
        raise ValueError('P2_HISTORY_HASH_MISMATCH')
    if (page['broker'] != 'Exness' or page['symbol'] != 'XAUUSD' or
            page['source_clock'] != 'utc' or page['provenance'] != 'HISTORICAL_BACKFILL' or
            not 1 <= page['requested_count'] <= 20000 or len(page['rows']) > page['requested_count']):
        raise ValueError('P2_HISTORY_PAGE_INVALID')
    summarize(page)
    return page
