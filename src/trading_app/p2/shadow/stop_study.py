"""Frozen historical cohort and paired stop-policy comparison. Never orders."""
from collections import Counter
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from trading_app.p2.shadow.exness_history import load_batch, read_batch, write_batch
from trading_app.p2.shadow.historical_replay import Scenario, reconstruct
from trading_app.p2.shadow.inputs import Quote, fingerprint, timestamp
from trading_app.p2.storage.journal import atomic_json

VERSION = 'p2-stop-study-1'


def select_rows(journal, provider, start, end, limit=500):
    left, right = timestamp(start), timestamp(end)
    if not 0 < (right-left).total_seconds() <= 90*86400 or type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError('P2_STUDY_BOUNDS')
    roots = {}
    for row in sorted(journal.rows.values(), key=lambda r: (r['observation']['observed_at'], r['revision'])):
        parsed = row.get('signal_parse', {})
        obs = row['observation']
        if (row['provider_id'] == provider and parsed.get('status') == 'PARSED' and
                parsed.get('action') == 'NEW_SIGNAL' and left <= timestamp(obs['published_at']) < right):
            roots.setdefault(row['key'], row)
    ordered = sorted(roots.values(), key=lambda r: (timestamp(r['observation']['published_at']), r['key']))
    return ordered[:limit], len(ordered)


def frozen_plan(journal, provider, start, end, limit=500):
    rows, available = select_rows(journal, provider, start, end, limit)
    if not rows:
        raise ValueError('P2_STUDY_NO_SIGNALS')
    return {'version': VERSION, 'provider': provider, 'start': start, 'end': end,
            'source_fingerprint': journal.source_fingerprint(), 'available_initial_signals': available,
            'selection': 'EARLIEST_PUBLICATION_THEN_KEY_FIRST_RETAINED_REVISION',
            'revisions': [r['revision'] for r in rows], 'before_seconds': 300, 'after_seconds': 18000,
            'entry_policy': 'market-on-availability', 'max_entry_deviation_price_units': '2.00',
            'latency_seconds': '1', 'slippage_price_units': '0.10',
            'round_trip_cost_price_units': None, 'provider_updates': False,
            'orders_enabled': False, 'assumptions_measured': False}


def collect_window(source, directory, start, end, max_pages=100):
    """Overlap the last whole second: MT5 date_from can have second precision.

    Existing verified pages resume without a new download. The last second of a
    full batch is never considered complete until the following request passes it.
    """
    cursor = start
    for index in range(max_pages):
        path = directory/f'p{index:03d}.json'
        page = load_batch(path) if path.exists() else read_batch(source, cursor, 20000)
        if timestamp(page['requested_from']) != cursor or page['broker_symbol'] != source.settings.broker_symbol:
            raise ValueError('P2_STUDY_PAGE_MISMATCH')
        if not path.exists():
            write_batch(path, page)
        rows = page['rows']
        times = [timestamp(r['event_at']) for r in rows]
        if any(b < a for a, b in zip(times, times[1:])) or any(t < cursor for t in times):
            return {'state': 'INVALID_ORDER', 'pages': index+1}
        if times and times[-1] >= end:
            return {'state': 'END_REACHED', 'pages': index+1}
        if len(rows) < page['requested_count']:
            return {'state': 'SOURCE_EXHAUSTED', 'pages': index+1}
        following = times[-1].replace(microsecond=0)
        if following <= cursor:
            return {'state': 'SATURATED_SECOND', 'pages': index+1}
        cursor = following
    return {'state': 'PAGE_BUDGET_EXHAUSTED', 'pages': max_pages}


def load_quotes(directory, start, end, coverage):
    quotes, seen, issues = [], set(), Counter()
    previous = None
    digests = []
    cursor = start
    symbol = None
    for index in range(coverage['pages']):
        page = load_batch(directory/f'p{index:03d}.json')
        if timestamp(page['requested_from']) != cursor or (symbol and symbol != page['broker_symbol']):
            raise ValueError('P2_STUDY_PAGE_MISMATCH')
        symbol = page['broker_symbol']
        digests.append(fingerprint(page))
        times = [timestamp(r['event_at']) for r in page['rows']]
        if any(b < a for a,b in zip(times,times[1:])) or any(t < cursor for t in times):
            issues['INVALID_ORDER'] += 1
        for row in page['rows']:
            at = timestamp(row['event_at'])
            if not start <= at < end:
                continue
            key = (at, Decimal(row['bid']), Decimal(row['ask']))
            if key in seen:
                continue
            seen.add(key)
            try:
                q = Quote(row['event_at'], page['received_at'], row['bid'], row['ask'],
                          'Exness', 'XAUUSD', 'HISTORICAL_BACKFILL', False, False, False, False)
            except ValueError:
                issues['INVALID_QUOTE'] += 1
                continue
            if previous and at < previous:
                issues['INVALID_ORDER'] += 1
            previous = at
            quotes.append(q)
        if times:
            cursor = times[-1].replace(microsecond=0)
    gaps = [(timestamp(b.event_at)-timestamp(a.event_at)).total_seconds() for a,b in zip(quotes,quotes[1:])]
    head = (timestamp(quotes[0].event_at)-start).total_seconds() if quotes else None
    tail = (end-timestamp(quotes[-1].event_at)).total_seconds() if quotes else None
    # Report sparse paths; a six-hour market closure is not invented as six hours
    # of price continuity. 60 seconds is a declared data-quality threshold only.
    reliable = bool(quotes) and coverage['state']=='END_REACHED' and not issues and max(gaps+[head,tail]) <= 60
    return quotes, {**coverage, 'quotes': len(quotes), 'issues': dict(issues),
                    'max_gap_seconds': max(gaps,default=None), 'head_gap_seconds': head,
                    'tail_gap_seconds': tail, 'page_digest': fingerprint(digests),
                    'sampled_path_usable': reliable, 'continuous_coverage_guaranteed': False}


def compare(row, journal, quotes, coverage, plan):
    base = Scenario('ARCHIVE_DIAGNOSTIC', '0', plan['latency_seconds'], plan['slippage_price_units'],
                    plan['round_trip_cost_price_units'], plan['entry_policy'], plan['max_entry_deviation_price_units'],
                    follow_provider_updates=False)
    policies = {}
    for policy in ('keep-original', 'move-after-tp1'):
        policies[policy] = reconstruct(row, [], journal, quotes, replace(base, stop_policy=policy))
    a, b = (policies[k] for k in ('keep-original', 'move-after-tp1'))
    coverage = dict(coverage)
    if 'state' in coverage:
        # A gap after BOTH policies have exited cannot change either trade.
        # Conversely an unresolved path needs coverage through the fixed cutoff.
        active = timestamp(row['observation']['edited_at'] or row['observation']['published_at'])+timedelta(seconds=float(plan['latency_seconds']))
        closed = all(p['status']=='CLOSED' for p in policies.values())
        required_end = (max(timestamp(leg['exit_at']) for p in policies.values() for leg in p['legs']) if closed
                        else timestamp(row['observation']['published_at'])+timedelta(seconds=plan['after_seconds']))
        relevant = [timestamp(q.event_at) for q in quotes if active <= timestamp(q.event_at) <= required_end]
        gaps = [(b-a).total_seconds() for a,b in zip(relevant,relevant[1:])]
        max_gap = max(gaps+[(relevant[0]-active).total_seconds(),(required_end-relevant[-1]).total_seconds()]) if relevant else None
        coverage.update(full_window_usable=coverage['sampled_path_usable'], required_path_end=required_end.isoformat(),
                        required_path_max_gap_seconds=max_gap,
                        sampled_path_usable=bool(relevant) and not coverage['issues'] and max_gap<=60 and
                        (closed or coverage['state']=='END_REACHED'))
    reasons = lambda r: [leg.get('reason') for leg in r['legs']]
    if not coverage['sampled_path_usable']:
        category = 'DATA_GAP_OR_QUALITY_UNRESOLVED'
    elif a['status'] != 'CLOSED' or b['status'] != 'CLOSED':
        category = 'OPEN_NO_ENTRY_OR_AMBIGUOUS'
    elif reasons(a) == ['STOP','STOP']:
        category = 'ORIGINAL_SL_BEFORE_TP1'
    elif reasons(a) == ['TP1','TP2'] and reasons(b) == ['TP1','STOP']:
        category = 'MOVED_STOP_MISSED_LATER_TP2'
    elif reasons(a) == ['TP1','STOP'] and reasons(b) == ['TP1','STOP']:
        category = 'TP1_THEN_ORIGINAL_STOP'
    elif reasons(a) == ['TP1','TP2'] and reasons(b) == ['TP1','TP2']:
        category = 'BOTH_POLICIES_TP1_TP2'
    else:
        category = 'OTHER_CLOSED_PATH'
    published = timestamp(row['observation']['published_at'])
    for result in policies.values():
        for leg in result['legs']:
            if leg.get('exit_at'):
                leg['seconds_after_publication'] = (timestamp(leg['exit_at'])-published).total_seconds()
    return {'category': category, 'coverage': coverage, 'policies': policies,
            'source_revision': row['revision'], 'published_at': published.isoformat(),
            'window_end': (published+timedelta(seconds=plan['after_seconds'])).isoformat(),
            'initial_snapshot_edited': bool(row['observation']['edited_at'])}


def summarize(records, selected):
    eligible = [r for r in records if r['coverage']['sampled_path_usable'] and
                all(p['status']=='CLOSED' for p in r['policies'].values())]
    totals = {policy: str(sum((Decimal(r['policies'][policy]['equal_weight_gross_price_units'])
                              for r in eligible), Decimal(0))) for policy in ('keep-original','move-after-tp1')}
    diagnostics = {}
    for policy in totals:
        exits, exposure = [], []
        for r in records:
            result = r['policies'][policy]
            if not r['coverage']['sampled_path_usable'] or not result.get('entry_at'):
                continue
            exposure.append((timestamp(result['entry_at']),2))
            for leg in result['legs']:
                exposure.append((timestamp(leg.get('exit_at',r['window_end'])),-1))
        for r in eligible:
            exits.extend((timestamp(leg['exit_at']),Decimal(leg['gross_price_units'])*Decimal('.5'))
                         for leg in r['policies'][policy]['legs'])
        balance=peak=drawdown=Decimal(0)
        # Aggregate simultaneous exits; their unspecified order must not create
        # an artificial drawdown. This is realized P&L, not intratrade equity.
        by_time = {}
        for at,value in exits: by_time[at]=by_time.get(at,Decimal(0))+value
        for at in sorted(by_time):
            balance+=by_time[at]; peak=max(peak,balance); drawdown=max(drawdown,peak-balance)
        active=maximum=0
        for at,delta in sorted(exposure):
            active+=delta; maximum=max(maximum,active)
        diagnostics[policy]={'realized_gross_drawdown_price_units':str(drawdown),
            'maximum_observed_open_allocations':maximum,
            'mean_completed_gross_price_units':str(Decimal(totals[policy])/len(eligible)) if eligible else None,
            'states':dict(Counter(r['policies'][policy]['status'] for r in records))}
    delta = Decimal(totals['keep-original'])-Decimal(totals['move-after-tp1'])
    return {'selected': selected, 'evaluated': len(records), 'pending': selected-len(records),
            'categories': dict(Counter(r['category'] for r in records)), 'paired_complete_usable': len(eligible),
            'sum_equal_weight_gross_price_units': totals, 'original_minus_moved_gross_price_units':str(delta),
            'diagnostics':diagnostics, 'initially_edited_snapshots':sum(r['initial_snapshot_edited'] for r in records),
            'net_profit': None,
            'orders_enabled': False, 'ml_training_performed': False,
            'conclusion': 'CONDITIONAL_PRICE_PATH_COMPARISON_NOT_DEMO_APPROVAL'}
