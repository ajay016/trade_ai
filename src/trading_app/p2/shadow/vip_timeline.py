"""Offline chronology audit. Provider claims never substitute for broker price hits."""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, UTC
from decimal import Decimal
import numpy as np
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.lifecycle import operations, UPDATES
from trading_app.p2.shadow.vip_opportunities import first_index


def milliseconds(value):
    return datetime.fromisoformat(value).timestamp()*1000


def updates_for(rows, signals, start, end):
    """Resolve only explicit native reply chains to the selected retained snapshot.

    This is source-time historical reconstruction, NOT the receipt-time lifecycle.
    Multiple retained revisions cannot establish the original historical version.
    """
    grouped=defaultdict(list)
    for row in rows.values():
        obs=row['observation']
        if row['provider_id']=='fxtradingvision_vip' and obs.get('published_at') and start<=datetime.fromisoformat(obs['published_at'])<=end:
            grouped[row['key']].append(row)
    chosen={k:min(v,key=lambda r:r['observation']['observed_at']) for k,v in grouped.items()}
    parsed={k:parse_observation(observation_from_row(r),r['provider_id'],r['revision']).to_dict() for k,r in chosen.items()}
    roots={s['parsed']['source_key']:i for i,s in enumerate(signals,1)}
    counts=Counter();events=[]
    def resolve(key, child_ms, seen=()):
        if key in seen or len(seen)>=32:raise ValueError('REPLY_CYCLE')
        if key not in chosen:raise ValueError('PARENT_NOT_RETAINED')
        if len(grouped[key])!=1:raise ValueError('MULTIPLE_REVISIONS_REQUIRE_REVIEW')
        row=chosen[key];obs=row['observation'];p=parsed[key]
        source=milliseconds(obs.get('edited_at') or obs['published_at'])
        if source>child_ms:raise ValueError('PARENT_NEWER_THAN_UPDATE')
        if p['status']!='PARSED':raise ValueError('PARENT_UNPARSED')
        if key in roots:return roots[key]
        if p['action'] not in UPDATES or not p['reply_target_key']:raise ValueError('PARENT_NOT_LINKED_UPDATE')
        return resolve(p['reply_target_key'],source,(*seen,key))
    for key,p in parsed.items():
        if p['action'] not in UPDATES:continue
        obs=chosen[key]['observation'];source=milliseconds(obs.get('edited_at') or obs['published_at'])
        e=dict(source_ms=source,action=p['action'],operations=operations(p),signal=None,status='UNRESOLVED',reason=p['reason'])
        try:
            if p['status']!='PARSED':raise ValueError(p['reason'])
            if len(grouped[key])!=1:raise ValueError('MULTIPLE_REVISIONS_REQUIRE_REVIEW')
            target=p['reply_target_key']
            if not target:raise ValueError('MISSING_REPLY_TARGET')
            if obs.get('reply_to_chat_id') not in (None,obs['chat_id']):raise ValueError('CROSS_CHANNEL_REPLY')
            n=resolve(target,source);s=signals[n-1]['parsed']
            if p.get('side') and p['side']!=s['side']:raise ValueError('UPDATE_CONTEXT_MISMATCH')
            if p.get('entry_low') and not Decimal(s['entry_low'])<=Decimal(p['entry_low'])<=Decimal(s['entry_high']):raise ValueError('UPDATE_CONTEXT_MISMATCH')
            if any(op=='TP_CLAIM' and int(v) not in dict(s['targets']) for op,v in e['operations']):raise ValueError('UNKNOWN_TARGET_CLAIM')
            e.update(signal=n,status='LINKED',reason='EXPLICIT_REPLY')
        except ValueError as error:e['reason']=str(error)
        counts[e['status']+':'+e['reason']]+=1;events.append(e)
    # Two simultaneous management instructions have no trustworthy internal order.
    ties=Counter((e['signal'],e['source_ms']) for e in events if e['status']=='LINKED')
    for e in events:
        if e['status']=='LINKED' and ties[e['signal'],e['source_ms']]>1:
            counts['LINKED:EXPLICIT_REPLY']-=1;e.update(status='UNRESOLVED',reason='SIMULTANEOUS_UPDATES')
            counts['UNRESOLVED:SIMULTANEOUS_UPDATES']+=1
    return sorted(events,key=lambda e:e['source_ms']),dict(counts)


def managed_path(op, events, ticks, times, facts, delay=10, slip=.1, unit=1.):
    """Apply linked SL/close requests at delayed quotes, with server exits first.

    Missing quotes suspend the counterfactual: an unknown management action must
    not quietly become a favourable HOLD. TP claims alone never modify a leg.
    """
    result=deepcopy(op);result['management_audit']=[]
    relevant=[e for e in events if e['status']=='LINKED' and e['signal']==op['signal']
              and any(a!='TP_CLAIM' for a,_ in e['operations'])]
    if not relevant or op['status']!='VALID':return result
    schedule=[(e['source_ms']+delay*1000,e) for e in relevant]
    # Pending management needs its own event queue. Do not use future cancellation
    # to reject an order at admission. Expose the unsupported scope explicitly.
    for ms,e in schedule:
        if ms>=op['arrival_ms'] and op['entry_kind']=='LIMIT' and (op['fill_ms'] is None or ms<op['fill_ms']):
            result['management_audit'].append(dict(requested_ms=ms,status='PENDING_MANAGEMENT_NOT_MODELLED',operations=e['operations']))
    if not op['legs']:return result
    direction=op['direction'];prices=ticks['bid'] if direction==1 else ticks['ask']
    for leg in result['legs']:
        cursor=op['fill_index'];sl=op['sl'];leg.update(outcome='OPEN',exit_ms=None,exit_index=None,pnl=None)
        def finish(index,reason,price):
            price-=direction*slip
            leg.update(outcome=reason,exit_ms=float(times[index]),exit_index=int(index),exit_price=price,
                       pnl=(price-op['entry'])*direction*unit)
        def scan(end):
            nonlocal cursor
            for begin in range(cursor,end,65536):
                stop=min(end,begin+65536);px=prices[begin:stop]
                hit=first_index(((px-sl)*direction<=0)|((px-leg['tp'])*direction>=0))
                if hit is not None:
                    i=begin+hit;is_sl=(prices[i]-sl)*direction<=0
                    finish(i,'SL' if is_sl else 'TP',float(prices[i]) if is_sl else leg['tp']);return True
            cursor=end;return False
        unknown=False
        for ms,e in schedule:
            if ms<op['fill_ms']:continue
            i=int(np.searchsorted(times,ms,side='left'))
            # Existing server stops/targets win if touched before request execution.
            if scan(min(i+1,len(ticks))):break
            audit=dict(allocation=leg['allocation'],requested_ms=ms,operations=e['operations'])
            result['management_audit'].append(audit)
            if i>=len(ticks) or times[i]-ms>2000:
                audit['status']='UNKNOWN_QUOTE';leg['outcome']='UNKNOWN_MANAGEMENT_QUOTE';unknown=True;break
            audit['executed_ms']=float(times[i]);audit['status']='APPLIED'
            for action,value in e['operations']:
                if action=='CLOSE':finish(i,'PROVIDER_CLOSE',float(prices[i]));break
                if action in ('AMEND_SL','MOVE_SL_TO_ENTRY'):
                    proposed=op['entry'] if action=='MOVE_SL_TO_ENTRY' else float(value)
                    min_distance=max(float(facts.get('stops_distance',0)),float(facts.get('freeze_distance',0)))
                    tick=float(facts['tick_size'])
                    if (prices[i]-proposed)*direction<=min_distance or abs(proposed/tick-round(proposed/tick))>1e-6:
                        audit['status']='BROKER_GEOMETRY_REJECTED';continue
                    sl=proposed;leg['last_managed_sl']=sl
                if action=='CANCEL':audit['status']='CANCEL_IS_PENDING_ONLY'
            if leg['exit_ms'] is not None:break
        if leg['exit_ms'] is None and not unknown:scan(len(ticks))
    last=max((l['exit_index'] if l['exit_index'] is not None else len(ticks)-1) for l in result['legs'])
    gaps=np.diff(times[max(0,op['fill_index']-1):last+1])
    result['max_holding_gap_seconds']=float(np.max(gaps)/1000) if len(gaps) else 0
    result['coverage_uncertain']=bool(op.get('coverage_uncertain') or (len(gaps) and np.max(gaps)>60000))
    return result


def chronology(op, opportunities):
    if not op['legs']:return dict(overlapping=[],opposite=[],tp2_after_later_opposite=False)
    end=max(l['exit_ms'] if l['exit_ms'] is not None else float('inf') for l in op['legs'])
    later=[o for o in opportunities if op['arrival_ms']<o['arrival_ms']<end]
    opposite=[o for o in later if o['side']!=op['side']]
    return dict(overlapping=[o['signal'] for o in later],opposite=[o['signal'] for o in opposite],
                qualified_opposite=[o['signal'] for o in opposite if o['status']=='VALID'],
                tp2_after_later_opposite=op['legs'][1]['outcome']=='TP' and bool(opposite))
