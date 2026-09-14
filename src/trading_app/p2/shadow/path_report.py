"""Source-bound chronology records and display sampling; no trading decisions."""

from decimal import Decimal
from datetime import timedelta

from trading_app.p2.shadow.inputs import timestamp

VERSION='p2-signal-path-report-1.2.0'


def entry_quote_summary(row, quotes, scenario):
    """Describe full post-activation quotes without inferring entry eligibility."""
    if scenario is None:
        return None
    obs, parsed = row['observation'], row['signal_parse']
    active = timestamp(obs['edited_at'] or obs['published_at']) + timedelta(seconds=float(scenario['latency_seconds']))
    field = 'ask' if parsed['side']=='BUY' else 'bid'
    widen = Decimal(scenario['widen_per_side']) * (1 if field=='ask' else -1)
    low, high = Decimal(parsed['entry_low']), Decimal(parsed['entry_high'])
    first = minimum = maximum = None
    count = touches = 0
    for q in quotes:
        if timestamp(q.event_at) < active:
            continue
        price = Decimal(getattr(q,field)) + widen
        if first is None:
            first = {'at':q.event_at, 'price':str(price)}
        minimum = price if minimum is None else min(minimum,price)
        maximum = price if maximum is None else max(maximum,price)
        count += 1
        touches += low <= price <= high
    # Range bracketing cannot prove an observed zone touch, quote ordering,
    # broker fill, or entry permission after a cancel/expiry/previous exit.
    return {'scope':'FULL_POST_ACTIVATION_WINDOW_NOT_ENTRY_ELIGIBILITY',
            'active_at':active.isoformat(), 'quote_side':field, 'quote_count':count,
            'first_quote':first, 'minimum':str(minimum) if minimum is not None else None,
            'maximum':str(maximum) if maximum is not None else None,
            'zone_quote_count':touches, 'exact_price_required':low==high,
            'prices_on_both_sides':minimum is not None and minimum<low and maximum>high,
            'execution_inferred':False}


def timing_summary(case):
    """Compact elapsed-time view; ambiguous branches never become exact exits."""
    known=case['outcome']!='UNCERTAIN_PATH'
    result={'timing_status':'CONDITIONAL_PATH' if known else 'AMBIGUOUS_PATH',
            'window_seconds':(timestamp(case['window_end'])-timestamp(case['published_at'])).total_seconds()}
    for name,kind in (('entry','SIM_ENTRY'),('tp1','SIM_TP1'),('tp2','SIM_TP2'),
                      ('stop','SIM_STOP'),('sl_change','SIM_SL_CHANGE')):
        values=[e['seconds_after_publication'] for e in case['events'] if e['kind']==kind]
        result[name+'_seconds']=min(values) if known and values else None
    # Distinguish later archive touches from allocation exits; these columns
    # must never inflate the TP completion count after a stop or provider close.
    for target in (1,2):
        values=[(timestamp(e['at'])-timestamp(case['published_at'])).total_seconds()
                for e in case['later_target_touches'] if e['target']==target]
        result['later_uncredited_tp'+str(target)+'_seconds']=min(values) if values else None
    return result


def classify(outcome):
    status=outcome['status']
    if 'UNCERTAIN' in status or status=='CLOSED_WITH_ALTERNATIVES':
        return 'UNCERTAIN_PATH'
    exits={leg['allocation']:leg.get('reason') for leg in outcome.get('legs',[]) if leg.get('exit_at')}
    if exits.get(1)=='TP1' and exits.get(2)=='TP2':
        return 'BOTH_TARGETS_COMPLETED'
    if exits.get(1)=='TP1' and exits.get(2)=='STOP':
        return 'TP1_THEN_SL'
    if 'STOP' in exits.values() and 'TP1' not in exits.values():
        return 'SL_BEFORE_TP1'
    if 'PROVIDER_CLOSE' in exits.values():
        return 'TP1_THEN_PROVIDER_CLOSE' if 'TP1' in exits.values() else 'PROVIDER_CLOSE'
    if status=='CANCELLED':
        return 'CANCELLED_BEFORE_ENTRY'
    if outcome.get('entry') is None and status=='NOT_EVALUATED':
        if outcome.get('reason')=='ENTRY_DEVIATION_LIMIT':
            return 'ENTRY_REJECTED_BY_POLICY'
        return 'ENTRY_REJECTED_BY_POLICY' if outcome.get('entry_diagnostics',{}).get('slippage_rejected_candidate') else 'NO_ENTRY'
    return 'UNRESOLVED'


def scenario_events(outcome):
    events=[]
    if outcome.get('entry_at'):
        events.append({'kind':'SIM_ENTRY','at':outcome['entry_at'],'price':outcome['entry']})
    for leg in outcome.get('legs',[]):
        if leg.get('exit_at'):
            events.append({'kind':'SIM_'+leg['reason'],'at':leg['exit_at'],'price':leg['exit'],
                           'allocation':leg['allocation']})
    for item in outcome.get('audit',[]):
        if item['reason']=='STOP_CHANGE_CONDITIONAL_ON_BROKER_ACCEPTANCE':
            events.append({'kind':'SIM_SL_CHANGE','at':item['at'],'price':item['stop']})
    return sorted(events,key=lambda event:(timestamp(event['at']),event['kind'],event.get('allocation',0)))


def display_points(quotes, published):
    """Retain first/last and both sides' extrema per 5s bucket, not averaged fills."""
    points=[]; group=[]; prior=None
    def flush():
        if not group:
            return
        indices={0,len(group)-1}
        for axis in (1,2):
            indices.update((min(range(len(group)),key=lambda i:group[i][axis]),
                            max(range(len(group)),key=lambda i:group[i][axis])))
        points.extend(group[i] for i in sorted(indices))
    for quote in quotes:
        seconds=(timestamp(quote.event_at)-published).total_seconds()
        bucket=int(seconds//5)
        if bucket!=prior:
            flush();group=[];prior=bucket
        group.append([seconds/60,float(quote.bid),float(quote.ask)])
    flush()
    return points


def build_case(number,row,outcome,quotes,lifecycle,window_end):
    obs,parsed=row['observation'],row['signal_parse']
    published=timestamp(obs['published_at'])
    events=[{'kind':'PROVIDER_PUBLICATION','at':obs['published_at'],'received_at':obs['observed_at'],
             'capture_mode':obs['capture_mode'],'edited_at':obs['edited_at']}]
    events.extend(scenario_events(outcome))
    for event in lifecycle['events']:
        if event['signal_key']==row['key'] and event['source_revision']!=row['revision'] and event['source_at']:
            events.append({'kind':'PROVIDER_'+event['action'],'at':event['source_at'],
                           'received_at':event['received_at'],'available_at':event['available_at'],
                           'lifecycle_status':event['status'],'lifecycle_reason':event['reason'],
                           'capture_mode':event['capture_mode']})
    for event in events:
        event['seconds_after_publication']=(timestamp(event['at'])-published).total_seconds()
        event['within_price_window']=timestamp(event['at'])<window_end
        event['timing_basis']='COUNTERFACTUAL_NOT_ACTUAL_FILL' if event['kind'].startswith('SIM_') else 'RETAINED_SOURCE_AND_RECEIPT'
    events.sort(key=lambda e:(timestamp(e['at']),e['kind'],e.get('allocation',0)))
    # Later target touches are evidence only: a stopped allocation is never
    # resurrected by a price that reaches its original target after final exit.
    later=[]
    legs=outcome.get('legs',[])
    if legs and all(leg.get('exit_at') for leg in legs):
        closed=max(timestamp(leg['exit_at']) for leg in legs)
        direction=Decimal(1) if parsed['side']=='BUY' else Decimal(-1)
        for allocation,target in parsed['targets']:
            if allocation not in (1,2) or any(leg['allocation']==allocation and leg['reason']=='TP'+str(allocation) for leg in legs):
                continue
            touch=next((q for q in quotes if timestamp(q.event_at)>closed and
                        direction*(Decimal(q.bid if parsed['side']=='BUY' else q.ask)-Decimal(target))>=0),None)
            if touch:
                later.append({'target':allocation,'at':touch.event_at,'credited_as_exit':False,
                              'quote_basis':'UNADJUSTED_ARCHIVE_PRICE_OBSERVATION',
                              'reason':'TARGET_AFTER_ALLOCATION_ALREADY_CLOSED'})
    case={'case':number,'source_revision':row['revision'],'side':parsed['side'],
            'published_at':obs['published_at'],'received_at':obs['observed_at'],
            'first_receipts':row.get('first_receipts',{}),'capture_mode':obs['capture_mode'],
            'initial_snapshot_edited':bool(obs['edited_at']),'entry_low':parsed['entry_low'],
            'entry_high':parsed['entry_high'],'initial_sl':parsed['stop_loss'],
            'targets':{str(k):v for k,v in parsed['targets'] if k in (1,2)},
            'outcome':classify(outcome),'replay_status':outcome['status'],'replay_reason':outcome['reason'],
            'events':events,'later_target_touches':later,
            'alternatives':[{'outcome':classify(a),'events':scenario_events(a)} for a in outcome.get('alternatives',[])],
            'gross_price_units':outcome.get('equal_weight_gross_price_units'),
            'net_price_units':outcome.get('equal_weight_net_price_units'),
            'gross_price_units_range':outcome.get('gross_price_units_range'),
            'net_price_units_range':outcome.get('net_price_units_range'),
            'net_pnl_usd':None,'coverage':outcome['coverage'],
            'window_end':window_end.isoformat(),'points':display_points(quotes,published)}
    case['timing']=timing_summary(case)
    case['entry_quotes']=entry_quote_summary(row,quotes,outcome.get('scenario'))
    return case
