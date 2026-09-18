"""Fixed entry-distance comparison; percentage means percent of entry midpoint."""
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from trading_app.p2.shadow.entry_delay import evaluate
from trading_app.p2.shadow.inputs import number, timestamp

LIMITS = (('USD_2','flat','2'), ('USD_3','flat','3'), ('USD_4','flat','4'),
          ('PCT_0.05','percent','0.05'), ('PCT_0.10','percent','0.10'), ('PCT_0.15','percent','0.15'))


def price_limit(parsed, kind, value):
    amount=number(value,positive=True)
    if kind=='flat':
        return amount
    if kind!='percent':
        raise ValueError('P2_ENTRY_LIMIT_KIND_INVALID')
    midpoint=(number(parsed['entry_low'],positive=True)+number(parsed['entry_high'],positive=True))/2
    return midpoint*amount/100


def compare_limits(row,journal,quotes,quality,plan,delay):
    if plan['entry_policy']!='market-on-availability' or plan['provider_updates']:
        raise ValueError('P2_ENTRY_GRID_REQUIRES_SINGLE_MARKET_ATTEMPT')
    parsed=row['signal_parse']
    active=timestamp(row['observation']['edited_at'] or row['observation']['published_at'])+timedelta(seconds=delay)
    first=[]; first_time=None
    for q in quotes:
        at=timestamp(q.event_at)
        if at<active: continue
        if first_time is None: first_time=at
        if at!=first_time: break
        first.append(q)
    valid=parsed['entry_kind']=='PROVIDER_PRICE' and {1,2}<=dict(parsed['targets']).keys()
    cache={}; records=[]
    for label,kind,value in LIMITS:
        cap=price_limit(parsed,kind,value) if valid else number(value)
        # Every branch makes ONE market attempt at the first timestamp. Limits
        # giving the same accept/reject mask for ALL same-time quotes have identical
        # later paths. Reuse only those exact masks, never inferred winning results.
        mask=[]
        for q in first if valid else []:
            direction=1 if parsed['side']=='BUY' else -1
            fill=number(q.ask if direction==1 else q.bid)+direction*number(plan['slippage_price_units'])
            deviation=max(number(parsed['entry_low'])-fill,fill-number(parsed['entry_high']),Decimal(0))
            mask.append(deviation<=cap)
        key=tuple(mask)
        if key not in cache:
            cache[key]=evaluate(row,journal,quotes,quality,plan | {'max_entry_deviation_price_units':str(cap)},delay)
        records.append(cache[key] | {'limit':label,'kind':kind,'value':value,
            'effective_price_limit':str(cap) if valid else None})
    baseline=records[0]
    for record in records:
        record['additional_vs_2']=bool(baseline['category']=='NOT_EVALUATED:ENTRY_DEVIATION_LIMIT' and record['entered'])
        record['removed_vs_2']=bool(baseline['entered'] and record['category']=='NOT_EVALUATED:ENTRY_DEVIATION_LIMIT')
    return records


def summarize_limits(records):
    result=[]
    for label,kind,value in LIMITS:
        rows=[r for r in records if r['limit']==label]
        extra=[r for r in rows if r['additional_vs_2']]
        caps=[Decimal(r['effective_price_limit']) for r in rows if r['effective_price_limit'] is not None]
        def gross(items):
            return str(sum((Decimal(r['gross_price_units']) for r in items if r['gross_price_units'] is not None),Decimal(0)))
        result.append({'limit':label,'kind':kind,'value':value,'evaluated':len(rows),
            'effective_price_limit_min':str(min(caps)) if caps else None,
            'effective_price_limit_max':str(max(caps)) if caps else None,
            'categories':dict(Counter(r['category'] for r in rows)),
            'entered':sum(r['entered'] for r in rows),'closed_usable':sum(r['closed_usable'] for r in rows),
            'gross_price_units':gross(rows),'additional_entries_vs_2':len(extra),
            'removed_entries_vs_2':sum(r['removed_vs_2'] for r in rows),
            'additional_categories':dict(Counter(r['category'] for r in extra)),
            'additional_completed_gross_price_units':gross(extra),
            'additional_prior_barrier_counts':{k:sum(r['prior_barriers'][k] for r in extra) for k in ('SL','TP1','TP2')},
            'common_exit_paths_with_ambiguous_prices':sum(not r['closed_usable'] and
                r['category'] in ('TP1_TP2','SL_BEFORE_TP1','TP1_THEN_SL') for r in rows)})
    return result
