"""Fixed delay experiments on retained historical paths, not live delivery evidence."""
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from trading_app.p2.shadow.historical_replay import Scenario, reconstruct
from trading_app.p2.shadow.inputs import timestamp

DELAYS = (1, 10, 30, 60, 120, 300)


def evaluate(row, journal, quotes, coverage, plan, delay):
    if delay not in DELAYS:
        raise ValueError('P2_DELAY_NOT_DECLARED')
    scenario = Scenario('ARCHIVE_DIAGNOSTIC', '0', str(delay), plan['slippage_price_units'],
        plan['round_trip_cost_price_units'], plan['entry_policy'], plan['max_entry_deviation_price_units'],
        stop_policy='keep-original', follow_provider_updates=False)
    result = reconstruct(row, [], journal, quotes, scenario)
    available = timestamp(row['observation']['edited_at'] or row['observation']['published_at'])
    active = available + timedelta(seconds=delay)
    end = (max(timestamp(leg['exit_at']) for leg in result['legs']) if result['status']=='CLOSED'
           else timestamp(row['observation']['published_at'])+timedelta(seconds=plan['after_seconds']))
    # For a terminal no-entry decision only the observed entry quote is needed.
    attempts = [timestamp(a['at']) for a in result['audit'] if a['reason']=='MARKET_ENTRY_ATTEMPT'] if 'audit' in result else []
    if result['status']=='NOT_EVALUATED' and attempts:
        end = attempts[0]
    relevant = [timestamp(q.event_at) for q in quotes if active <= timestamp(q.event_at) <= end]
    gaps = [(b-a).total_seconds() for a,b in zip(relevant,relevant[1:])]
    max_gap = max(gaps+[(relevant[0]-active).total_seconds(),(end-relevant[-1]).total_seconds()]) if relevant else None
    usable = bool(relevant) and not coverage['issues'] and max_gap<=60 and (
        result['status'] in ('CLOSED','NOT_EVALUATED') or coverage['state']=='END_REACHED')
    parsed = row['signal_parse']; direction = 1 if parsed['side']=='BUY' else -1
    prior = {name:False for name in ('SL','TP1','TP2')}
    targets = dict(parsed['targets'])
    for q in quotes:
        if not available <= timestamp(q.event_at) < active:
            continue
        price = Decimal(q.bid if direction==1 else q.ask)
        prior['SL'] |= direction*(price-Decimal(parsed['stop_loss'])) <= 0
        for i in (1,2):
            if i in targets: prior['TP'+str(i)] |= direction*(price-Decimal(targets[i])) >= 0
    reasons = [leg.get('reason') for leg in result['legs']]
    category = ('DATA_UNRESOLVED' if not usable else
                'TP1_TP2' if reasons==['TP1','TP2'] else
                'SL_BEFORE_TP1' if reasons==['STOP','STOP'] else
                'TP1_THEN_SL' if reasons==['TP1','STOP'] else result['status']+':'+result['reason'])
    return {'delay_seconds':delay,'category':category,'prior_barriers':prior,
            'entered':bool(result.get('entry_at')) or any(a.get('entry_at') for a in result.get('alternatives',[])),
            'closed_usable':usable and result['status']=='CLOSED',
            'gross_price_units':result.get('equal_weight_gross_price_units') if usable and result['status']=='CLOSED' else None}


def summarize(records):
    return [{'delay_seconds':delay,'evaluated':len(rows),
             'categories':dict(Counter(r['category'] for r in rows)),
             'prior_barrier_counts':{k:sum(r['prior_barriers'][k] for r in rows) for k in ('SL','TP1','TP2')},
             'closed_usable':sum(r['closed_usable'] for r in rows),
             'common_exit_paths_with_ambiguous_prices':sum(not r['closed_usable'] and
                 r['category'] in ('TP1_TP2','SL_BEFORE_TP1','TP1_THEN_SL') for r in rows),
             'gross_price_units':str(sum((Decimal(r['gross_price_units']) for r in rows if r['gross_price_units'] is not None),Decimal(0)))}
            for delay in DELAYS for rows in [[r for r in records if r['delay_seconds']==delay]]]
