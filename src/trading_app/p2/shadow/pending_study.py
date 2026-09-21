"""Predeclared pending-entry replay grid. No broker connection or execution."""
from trading_app.p2.shadow.day_audit import simulate


def compare(signals,ticks,settings,facts,cancellations=()):
    portfolios=[];independent=[]
    # Fixed grid, not a search expanded after observing profitable cases.
    for rehearsal in (False,True):
        baseline=simulate(signals,ticks,settings,facts,rehearsal=rehearsal)
        baseline.update(label='CURRENT_MARKET_ONLY',first_rehearsal_skipped=rehearsal)
        portfolios.append(baseline)
        for endpoint in ('near','far'):
            for ttl in (3600,14400):
                result=simulate(signals,ticks,settings,facts,rehearsal=rehearsal,
                    pending_entry=endpoint,pending_ttl_seconds=ttl,cancel_pending_on_new=True,
                    cancellations=cancellations)
                result.update(label=f'{endpoint.upper()}_{ttl//3600}H',first_rehearsal_skipped=rehearsal,
                    equity_difference_from_baseline=round(result['equity']-baseline['equity'],4))
                portfolios.append(result)
    for n,s in enumerate(signals,1):
        if s['parsed']['entry_kind']!='LIMIT':continue
        for endpoint in ('near','far'):
            for ttl in (3600,14400):
                result=simulate([s],ticks,settings,facts,pending_entry=endpoint,
                    pending_ttl_seconds=ttl,cancel_pending_on_new=True,cancellations=cancellations)
                independent.append({'cohort_signal':n,'label':f'{endpoint.upper()}_{ttl//3600}H',**result})
    return {'version':1,'portfolios':portfolios,'independent_limits':independent,
            'limit_signals':sum(s['parsed']['entry_kind']=='LIMIT' for s in signals),
            'assumptions':['Two limit allocations fill together at their specified price.',
                'Cancel/expiry has no broker latency or rejection in this replay.',
                'Near: SELL lower range endpoint; BUY upper. Far: opposite endpoint.',
                'One pair, including pending exposure; no queue for skipped signals.',
                'Cancel unfilled pending pair only for a qualifying new signal or exact linked cancellation.',
                'Provider expiry, when present, can only shorten the tested owner timeout.',
                'No automatic close/reversal of already filled positions.',
                'Original SL retained; same spread/cost/margin assumptions as the daily audit.'],
            'owner_policy_approved':False,'execution_eligible':False,'orders_sent':0}


def summary(study):
    fields=('label','first_rehearsal_skipped','realized_pnl','floating_pnl','equity',
            'max_drawdown','pending_legs_at_cutoff','open_legs','equity_difference_from_baseline')
    return {'limit_signals':study['limit_signals'],'portfolios':[
        {k:r[k] for k in fields if k in r} for r in study['portfolios']],
        'owner_policy_approved':False,'orders_sent':0}
