"""Offline signal paths and causal overlap decisions, independent of account depletion.

This module has no broker API or execution configuration writes. Fixed reference
capital controls the optional SL calculation only; funding is NOT simulated.
"""
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime, UTC
from decimal import Decimal
import heapq
import numpy as np
from trading_app.p2.demo.engine import plans
from trading_app.p2.shadow.day_audit import iso

POLICIES=('hold','all','two_shared_50','three_shared_50','opposite','opposite_if_losing')
CONTROLLED_POLICIES=('one_hedge','one_addon')


def first_index(mask):
    return int(np.argmax(mask)) if np.any(mask) else None


def opportunity(signal, n, ticks, settings, facts, *, delay=10, capped=True, enforce_entry=True, times=None):
    times=np.ascontiguousarray(ticks['time_msc'],dtype=np.float64) if times is None else times
    p=signal['parsed'];ms=datetime.fromisoformat(signal['available_at']).timestamp()*1000+delay*1000
    out=dict(signal=n,published_at=signal['published_at'],arrival_ms=ms,side=p['side'],
             entry_kind=p['entry_kind'],status='REJECTED',legs=[],reason=None)
    if not {1,2}<=dict(p['targets']).keys():return out|{'reason':'MISSING_TP1_TP2'}
    if p['entry_kind'] not in {'PROVIDER_PRICE','LIMIT'}:return out|{'reason':'UNSUPPORTED_ENTRY_KIND'}
    i=int(np.searchsorted(times,ms,side='right'))-1
    if i<0 or ms>ticks[-1]['time_msc'] or ms-ticks[i]['time_msc']>float(settings.max_quote_age_seconds)*1000:
        return out|{'reason':'ENTRY_QUOTE_UNAVAILABLE'}
    if ms-datetime.fromisoformat(signal['published_at']).timestamp()*1000>float(settings.max_signal_age_seconds)*1000:
        return out|{'reason':'STALE_SAVED_REVISION'}
    q=ticks[i];long=p['side']=='BUY';direction=1 if long else -1
    # No lifetime loss or funding gate here: evaluate later opportunities too.
    # The original-SL comparator does not discard wide stops to make it look better.
    settings=replace(settings,max_combined_risk_usd=settings.max_combined_risk_usd if capped else '1000000000',
                     max_entry_deviation=settings.max_entry_deviation if enforce_entry else '1000000000',loss_limit_usd='1000000000')
    snapshot=dict(facts,quote_at=iso(q['time_msc']),bid=str(q['bid']),ask=str(q['ask']),
                  equity_usd='100',loss_used_usd='0',positions=[],pending_orders=[])
    candidate=dict(key=str(n),side=p['side'],entry_low=p['entry_low'],entry_high=p['entry_high'],
                   sl=p['stop_loss'],targets=dict(p['targets']),valid_until=iso(ms+10000),
                   apply_stop_cap=capped,entry_kind=p['entry_kind'])
    try:
        requests=plans(candidate,snapshot,settings,datetime.fromtimestamp(ms/1000,UTC))
    except ValueError as error:return out|{'reason':str(error)}
    sl=float(requests[0]['sl']);entry=float(requests[0]['price'])
    if p['entry_kind']=='PROVIDER_PRICE':entry+=direction*float(settings.slippage_buffer)
    out.update(status='VALID',reason=None,entry=entry,sl=sl,provider_sl=float(p['stop_loss']),
               direction=direction,risk=float(requests[0]['combined_risk_usd']),
               adjusted=sl!=float(p['stop_loss']),fill_ms=ms,fill_index=int(np.searchsorted(times,ms,side='right')))
    if p['entry_kind']=='LIMIT':
        expires=datetime.fromisoformat(requests[0]['expires_at']).timestamp()*1000
        if p.get('expires_at'):expires=min(expires,datetime.fromisoformat(p['expires_at']).timestamp()*1000)
        out['expires_ms']=expires
        a=int(np.searchsorted(times,ms,side='right'));b=int(np.searchsorted(times,expires,side='left'))
        window=ticks[a:b];index=first_index(window['ask']<=entry if long else window['bid']>=entry)
        if index is None:return out|{'fill_ms':None,'fill_index':None,'reason':'PENDING_UNFILLED'}
        out.update(fill_ms=float(window[index]['time_msc']),fill_index=a+index)
    a=out['fill_index'];hits={};levels={'SL':sl,**{f'TP{k}':float(v) for k,v in p['targets'] if k in (1,2)}}
    # Stop as soon as both actual legs resolve; later TP claims after an SL
    # cannot turn a loss into a winner. Vector chunks avoid scanning 90 days per leg.
    for begin in range(a,len(ticks),65536):
        block=ticks[begin:begin+65536];prices=block['bid'] if long else block['ask']
        for key,level in levels.items():
            if key in hits:continue
            hit=first_index((prices-level)*direction<=0 if key=='SL' else (prices-level)*direction>=0)
            if hit is not None:hits[key]=begin+hit
        if 'SL' in hits or ('TP1' in hits and 'TP2' in hits):break
    unit=float(facts['contract_size'])*float(settings.lots_per_allocation)
    for allocation in (1,2):
        ti=hits.get('TP'+str(allocation));si=hits.get('SL')
        exit_index=min(x for x in (ti,si) if x is not None) if ti is not None or si is not None else None
        leg=dict(allocation=allocation,entry=entry,entry_ms=out['fill_ms'],direction=direction,sl=sl,
                 tp=levels['TP'+str(allocation)],outcome='OPEN',exit_ms=None,exit_index=None,pnl=None)
        if exit_index is not None:
            stop=si is not None and si==exit_index
            price=float(ticks[exit_index]['bid'] if long else ticks[exit_index]['ask']) if stop else leg['tp']
            price-=direction*float(settings.slippage_buffer)
            leg.update(outcome='SL' if stop else 'TP',exit_ms=float(ticks[exit_index]['time_msc']),
                       exit_index=exit_index,exit_price=price,pnl=(price-entry)*direction*unit)
        out['legs'].append(leg)
    end_index=max((l['exit_index'] if l['exit_index'] is not None else len(ticks)-1) for l in out['legs'])
    gaps=np.diff(ticks['time_msc'][max(a-1,0):end_index+1])
    out['max_holding_gap_seconds']=float(np.max(gaps)/1000) if len(gaps) else 0
    out['coverage_uncertain']=out['max_holding_gap_seconds']>60
    # Conflicting same-millisecond exit quotes have no trustworthy sub-ms order.
    for l in out['legs']:
        if l['exit_ms'] is None:continue
        lo=np.searchsorted(times,l['exit_ms'],side='left');hi=np.searchsorted(times,l['exit_ms'],side='right')
        if hi-lo>1 and (np.ptp(ticks['bid'][lo:hi])>0 or np.ptp(ticks['ask'][lo:hi])>0):out['coverage_uncertain']=True
    return out


def classify(legs):
    if not legs:return 'NO_FILL'
    if any(l['exit_ms'] is None for l in legs):return 'OPEN'
    outcomes=[l['outcome'] for l in legs]
    if outcomes==['TP','TP']:return 'TP1_AND_TP2'
    if outcomes==['SL','SL']:return 'SL_BEFORE_TP1'
    if outcomes==['TP','SL']:return 'TP1_THEN_SL'
    return 'REPLACED_OR_OTHER'


def totals(pairs):
    net=[sum(l['pnl'] for l in p['legs']) for p in pairs if p['legs'] and all(l['pnl'] is not None for l in p['legs'])]
    return dict(closed_pairs=len(net),profitable_pairs=sum(v>0 for v in net),losing_pairs=sum(v<0 for v in net),
                flat_pairs=sum(v==0 for v in net),gross_profit=round(sum(max(v,0) for v in net),4),
                gross_loss=round(-sum(min(v,0) for v in net),4),net=round(sum(net),4),
                outcomes=dict(Counter(classify(p['legs']) for p in pairs)),
                unresolved_pairs=sum(bool(p['legs']) and any(l['pnl'] is None for l in p['legs']) for p in pairs))


def portfolio(opportunities,ticks,policy,*,unit=1.0,slip=.1,aggregate_risk=None,margin_ratio=0.):
    if policy not in POLICIES+CONTROLLED_POLICIES:raise ValueError('UNKNOWN_OVERLAP_POLICY')
    if (aggregate_risk is not None and (not np.isfinite(aggregate_risk) or aggregate_risk<=0)
            or not np.isfinite(margin_ratio) or margin_ratio<0):raise ValueError('INVALID_PORTFOLIO_LIMIT')
    if policy in CONTROLLED_POLICIES and aggregate_risk is None:raise ValueError('SHARED_RISK_REQUIRED')
    times=np.ascontiguousarray(ticks['time_msc'],dtype=np.float64)
    events=[]; serial=0
    def push(ms,priority,kind,n,leg=None):
        nonlocal serial
        serial+=1;heapq.heappush(events,(ms,priority,serial,kind,n,leg))
    byid={o['signal']:o for o in opportunities};active={};pending={};accepted={};decisions=[]
    balance=0.;peak=0.;dd=0.;minimum=0.;cursor=0;peak_pairs=0;peak_risk=0.;replacement_count=0
    extra_used=False;extra_entries=0;peak_reserved_risk=0.;peak_margin=0.
    for o in opportunities:push(o['arrival_ms'],2,'arrival',o['signal'])
    def mark_until(ms):
        nonlocal cursor,peak,dd,minimum
        end=int(np.searchsorted(times,ms,side='left'))
        if end>cursor and active:
            legs=list(active.values());long_units=sum(unit for l in legs if l['direction']==1);short_units=sum(unit for l in legs if l['direction']==-1)
            base=balance-sum(l['entry']*l['direction']*unit for l in legs)
            q=ticks[cursor:end];eq=base+long_units*q['bid']-short_units*q['ask']
            peaks=np.maximum.accumulate(np.concatenate(([peak],eq)))[1:]
            dd=max(dd,float(np.max(peaks-eq)));peak=max(peak,float(np.max(eq)));minimum=min(minimum,float(np.min(eq)))
        else:peak=max(peak,balance);dd=max(dd,peak-balance)
        cursor=max(cursor,end)
    def close(key,price,ms,reason):
        nonlocal balance
        l=active.pop(key);l.update(exit_ms=ms,exit_price=price,outcome=reason,pnl=(price-l['entry'])*l['direction']*unit)
        balance+=l['pnl']
    def fill(n,ms):
        o=byid[n];pending.pop(n,None)
        accepted[n]['pending_outcome']='ACTIVATED'
        for original in o['legs']:
            l=dict(original,exit_ms=None,exit_index=None,pnl=None,outcome='OPEN');active[n,l['allocation']]=l
            accepted[n]['legs'].append(l)
            if original['exit_ms'] is not None:push(original['exit_ms'],0,'exit',n,original)
    while events:
        ms,_,_,kind,n,leg=heapq.heappop(events);mark_until(ms);o=byid[n]
        if kind=='exit':
            if (n,leg['allocation']) in active:close((n,leg['allocation']),leg['exit_price'],ms,leg['outcome'])
        elif kind=='fill':
            if n in pending:fill(n,ms)
        elif kind=='expire':pending.pop(n,None)
        else:
            if o['status']!='VALID':decisions.append(dict(signal=n,decision=o['reason']));continue
            qi=int(np.searchsorted(times,ms,side='right'))-1;q=ticks[qi]
            current_pairs={k[0] for k in active};replacing=False
            if not current_pairs and not pending:extra_used=False
            floating=sum((float(q['bid'] if l['direction']==1 else q['ask'])-l['entry'])*l['direction']*unit for l in active.values())
            if policy in {'opposite','opposite_if_losing'} and current_pairs and o['entry_kind']=='PROVIDER_PRICE':
                direction=next(iter(active.values()))['direction']
                floating=sum((float(q['bid'] if l['direction']==1 else q['ask'])-l['entry'])*l['direction']*unit for l in active.values())
                replacing=direction!=o['direction'] and (policy=='opposite' or floating<0)
            limit=2 if policy in ('two_shared_50',*CONTROLLED_POLICIES) else 3 if policy=='three_shared_50' else None if policy=='all' else 1
            # Replacement of unfilled pending instructions only after the new
            # candidate qualifies. All-policy diagnostic instead keeps every order.
            old_pending=set(pending) if policy!='all' else set()
            occupied=(set() if replacing else current_pairs)|(set(pending)-old_pending)
            decision=None
            if limit is not None and len(occupied)>=limit:decision='OVERLAP_SKIPPED'
            if policy in CONTROLLED_POLICIES and current_pairs and not decision:
                direction=next(iter(active.values()))['direction']
                if extra_used:decision='EXTRA_ALREADY_USED_UNTIL_FLAT'
                elif o['entry_kind']!='PROVIDER_PRICE':decision='OVERLAP_REQUIRES_MARKET'
                elif policy=='one_hedge' and (o['direction']==direction or floating>=0):decision='HEDGE_NEEDS_OPPOSITE_AND_LOSS'
                elif policy=='one_addon' and (o['direction']!=direction or floating<=0):decision='ADDON_NEEDS_SAME_SIDE_AND_PROFIT'
            risk=sum(abs(l['entry']-l['sl'])*unit for l in active.values()) if not replacing else 0
            if policy in {'two_shared_50','three_shared_50'} and risk+o['risk']>50:decision='AGGREGATE_RISK_CAP'
            # Reserve each leg's original cost-inclusive budget. Opposite sides
            # never cancel gross risk; pending reservations are counted as well.
            reserved=(0. if replacing else sum(byid[k[0]]['risk']/2 for k in active))
            reserved+=sum(pending[k]['risk'] for k in pending if k not in old_pending)
            if aggregate_risk is not None and reserved+o['risk']>aggregate_risk+1e-8:decision='AGGREGATE_RISK_CAP'
            if decision:decisions.append(dict(signal=n,decision=decision,active_signals=sorted(current_pairs)));continue
            for old in old_pending:
                pending.pop(old,None);accepted[old]['pending_outcome']='REPLACED_UNFILLED'
            if replacing:
                replacement_count+=1
                for key,l in list(active.items()):close(key,float(q['bid'] if l['direction']==1 else q['ask'])-l['direction']*slip,ms,'REPLACED')
            accepted[n]=dict(signal=n,published_at=o['published_at'],legs=[],coverage_uncertain=o.get('coverage_uncertain',False))
            if policy in CONTROLLED_POLICIES and current_pairs:
                extra_used=True;extra_entries+=1
            if o['entry_kind']=='LIMIT':
                pending[n]=o;accepted[n]['pending_outcome']='EXPIRED' if o['expires_ms']<=ticks[-1]['time_msc'] else 'PENDING_AT_CUTOFF'
                if o['fill_ms'] is not None:push(o['fill_ms'],1,'fill',n)
                push(o['expires_ms'],1,'expire',n)
                decisions.append(dict(signal=n,decision='PLACE_PENDING',replaced=replacing))
            else:fill(n,ms);decisions.append(dict(signal=n,decision='ENTER',replaced=replacing,active_signals=sorted(current_pairs)))
        peak_pairs=max(peak_pairs,len({k[0] for k in active}));peak_risk=max(peak_risk,sum(abs(l['entry']-l['sl'])*unit for l in active.values())+sum(p['risk'] for p in pending.values()))
        peak_reserved_risk=max(peak_reserved_risk,sum(byid[k[0]]['risk']/2 for k in active)+sum(p['risk'] for p in pending.values()))
        peak_margin=max(peak_margin,sum(byid[k[0]]['entry']*margin_ratio for k in active)+sum(p['entry']*margin_ratio*2 for p in pending.values()))
        qi=min(len(ticks)-1,max(0,int(np.searchsorted(times,ms,side='right'))-1));q=ticks[qi]
        # A simultaneous second TP cannot be marked above its executable limit
        # between processing the two exit events.
        equity=balance+sum(((min(float(q['bid']),l['tp']) if l['direction']==1 else max(float(q['ask']),l['tp']))-l['entry'])*l['direction']*unit for l in active.values())
        peak=max(peak,equity);dd=max(dd,peak-equity);minimum=min(minimum,equity)
    mark_until(float(ticks[-1]['time_msc'])+1)
    pairs=list(accepted.values());result=totals(pairs)
    result.update(policy=policy,minimum_liquidation_pnl=round(minimum,4),entered_pairs=sum(bool(p['legs']) for p in pairs),max_drawdown=round(dd,4),
                  extra_entries=extra_entries,peak_reserved_risk=round(peak_reserved_risk,4),peak_margin_estimate=round(peak_margin,4),
                  peak_simultaneous_pairs=peak_pairs,peak_initial_risk=round(peak_risk,4),replacements=replacement_count,
                  decisions=decisions,pairs=pairs,decision_counts=dict(Counter(e['decision'] for e in decisions)),
                  realized_leg_net=round(balance,4),floating_pnl=round(sum((float(ticks[-1]['bid'] if l['direction']==1 else ticks[-1]['ask'])-l['entry'])*l['direction']*unit for l in active.values()),4),capital_neutral=True,execution_eligible=False)
    return result
