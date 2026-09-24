"""Offline chronological comparison. No order APIs or learned decisions."""
from datetime import datetime, UTC
from dataclasses import replace
import numpy as np

from trading_app.p2.demo.engine import plans


def iso(ms):
    return datetime.fromtimestamp(float(ms)/1000, UTC).isoformat()


def pending_paths(signals,ticks,delay=10):
    """Quote touches only: unsupported limit instructions never become orders.

    No provider expiry is invented. The diagnostic horizon is the saved data's
    end; both endpoints of a range are shown, not an optimally selected entry.
    """
    paths=[]
    for n,s in enumerate(signals,1):
        p=s['parsed']
        if p.get('entry_kind')!='LIMIT': continue
        start=datetime.fromisoformat(s['available_at']).timestamp()*1000+delay*1000
        for entry in sorted({float(p['entry_low']),float(p['entry_high'])}):
            long=p['side']=='BUY'
            mask=(ticks['ask']<=entry) if long else (ticks['bid']>=entry)
            indexes=np.flatnonzero((ticks['time_msc']>=start)&mask)
            row={'signal':n,'entry_level':entry,'entry_touch_at':None,'first_touches':{},'execution_eligible':False}
            if len(indexes):
                tail=ticks[indexes[0]:];row['entry_touch_at']=iso(tail[0]['time_msc'])
                price=tail['bid'] if long else tail['ask'];direction=1 if long else -1
                for name,level in [('SL',float(p['stop_loss'])),*[(f'TP{k}',float(v)) for k,v in p['targets'] if k<=2]]:
                    hit=(price-level)*direction<=0 if name=='SL' else (price-level)*direction>=0
                    touched=tail[hit]
                    row['first_touches'][name]=iso(touched[0]['time_msc']) if len(touched) else None
            paths.append(row)
    return paths


def simulate(signals, ticks, settings, facts, *, policy='hold', delay=10,
             slip=0.1, rehearsal=False, use_receipts=True, pending_entry=None,
             pending_ttl_seconds=3600, cancel_pending_on_new=False, cancellations=(),
             stop_cap=False, max_pairs=None, aggregate_risk=None):
    """Conditional fills using historical quotes, current specs/margin assumptions.

    Chronology is causal: previous positions exit on bid/ask before evaluating
    a new signal. Price gaps worsen stops; TP fills are capped at their limits.
    Unknown historical broker acceptance is never presented as measured fills.
    """
    if policy not in {'hold', 'replace', 'opposite', 'all'}:
        raise ValueError('P2_DAY_POLICY_INVALID')
    if pending_entry not in {None,'near','far'}:
        raise ValueError('P2_PENDING_POLICY_INVALID')
    if type(pending_ttl_seconds) is not int or not 1<=pending_ttl_seconds<=86400:
        raise ValueError('P2_PENDING_EXPIRY_INVALID')
    if len(ticks) == 0 or np.any(np.diff(ticks['time_msc']) < 0):
        raise ValueError('P2_DAY_TICK_ORDER_INVALID')
    events=[]; active=[]; trades=[]; balance=100.0; spent=0.0; cursor=0
    peak_risk=0.0; peak_legs=0; drawdown=0.0; peak_equity=100.0; minimum_equity=100.0
    waiting=None; pending_records=[]
    unit=float(facts['contract_size'])*float(settings.lots_per_allocation)
    def enter(n,requests,entry,ms,quote_ms,margin):
        nonlocal peak_legs,peak_risk
        direction=1 if requests[0]['side']=='BUY' else -1
        for request in requests:
            leg={'signal':n,'allocation':request['allocation'],'direction':direction,'entry':entry,
                 'entry_at':iso(ms),'quote_at':iso(quote_ms),'sl':float(request['sl']),
                 'tp':float(request['tp']),'margin':margin}
            active.append(leg);trades.append(leg)
        peak_legs=max(peak_legs,len(active))
        peak_risk=max(peak_risk,sum(abs(l['entry']-l['sl'])*unit for l in active))

    def retire_pending(reason,ms):
        nonlocal waiting
        waiting['status']=reason;waiting['finished_at']=iso(ms);waiting=None
    def close(leg, price, ms, reason):
        nonlocal balance, spent
        pnl=(price-leg['entry'])*leg['direction']*unit
        leg.update(exit_at=iso(ms), exit_price=price, outcome=reason, pnl=pnl)
        balance+=pnl; spent+=max(0,-pnl)
        active.remove(leg)
    def advance(end):
        nonlocal cursor, drawdown, peak_equity, minimum_equity, waiting
        if not active and not waiting:
            cursor=end
            return
        for q in ticks[cursor:end]:
            if waiting:
                if q['time_msc']>=waiting['expires_ms']:
                    retire_pending('EXPIRED',waiting['expires_ms'])
                elif ((q['ask']<=waiting['entry']) if waiting['side']=='BUY' else (q['bid']>=waiting['entry'])):
                    # Conservative limit fills at the specified price; no adverse
                    # entry slippage below a sell limit or above a buy limit.
                    # Both legs filling together is a replay assumption only.
                    enter(waiting['signal'],waiting['requests'],waiting['entry'],q['time_msc'],q['time_msc'],waiting['margin'])
                    retire_pending('ACTIVATED',q['time_msc'])
            for leg in active.copy():
                price=float(q['bid'] if leg['direction']==1 else q['ask'])
                if (price-leg['sl'])*leg['direction']<=0:
                    close(leg,price-leg['direction']*slip,q['time_msc'],'SL')
                elif (price-leg['tp'])*leg['direction']>=0:
                    close(leg,leg['tp']-leg['direction']*slip,q['time_msc'],'TP')
            equity=balance+sum((float(q['bid'] if l['direction']==1 else q['ask'])-l['entry'])*l['direction']*unit for l in active)
            peak_equity=max(peak_equity,equity); drawdown=max(drawdown,peak_equity-equity)
            minimum_equity=min(minimum_equity,equity)
        cursor=end
    scheduled=[]
    for n,signal in enumerate(signals,1):
        p=signal['parsed']; base=signal['available_at']
        at=signal.get('live_received_at') if use_receipts else None
        ms=datetime.fromisoformat(at or base).timestamp()*1000+(0 if at else delay*1000)
        scheduled.append((ms,n,signal))
    for cancellation in cancellations:
        scheduled.append((datetime.fromisoformat(cancellation['available_at']).timestamp()*1000,0,cancellation))
    for ms,n,signal in sorted(scheduled,key=lambda item:(item[0],item[1])):
        # Latest quote actually available at the decision, never a future quote.
        i=int(np.searchsorted(ticks['time_msc'],ms,side='right'))-1
        if n==0:
            if i<0 or ms>ticks[-1]['time_msc'] or ms-ticks[i]['time_msc']>float(settings.max_quote_age_seconds)*1000:
                events.append({'signal':0,'available_at':iso(ms),'decision':'CANCEL_COVERAGE_UNKNOWN'})
                continue
            advance(i+1)
            if waiting and waiting['expires_ms']<=ms:retire_pending('EXPIRED',waiting['expires_ms'])
            matched=bool(waiting and waiting['source_key']==signal.get('cancel_key'))
            if matched:retire_pending('PROVIDER_CANCELLED',ms)
            events.append({'signal':0,'available_at':iso(ms),'decision':'PROVIDER_CANCELLED' if matched else 'CANCEL_NO_MATCHING_PENDING'})
            continue
        p=signal['parsed']
        if not {1,2}<=dict(p['targets']).keys():
            events.append({'signal':n,'published_at':signal['published_at'],'available_at':iso(ms),'decision':'MISSING_TP1_TP2'});continue
        event={'signal':n,'published_at':signal['published_at'],'available_at':iso(ms),'side':p['side']}
        if i<0 or ms-ticks[i]['time_msc']>float(settings.max_quote_age_seconds)*1000:
            events.append(event|{'decision':'QUOTE_GAP'});continue
        advance(i+1); q=ticks[i]; direction=1 if p['side']=='BUY' else -1
        if waiting and waiting['expires_ms']<=ms:retire_pending('EXPIRED',waiting['expires_ms'])
        # The approved controller accepts immediate provider-price instructions,
        # not pending/limit orders. Backfill is a conditional research input only.
        is_limit=p.get('entry_kind')=='LIMIT' and pending_entry is not None
        if p.get('entry_kind')!='PROVIDER_PRICE' and not is_limit:
            events.append(event|{'decision':'UNSUPPORTED_PENDING_ENTRY'});continue
        if ms-datetime.fromisoformat(signal['published_at']).timestamp()*1000>float(settings.max_signal_age_seconds)*1000:
            events.append(event|{'decision':'P2_DEMO_STALE_SIGNAL'});continue
        if p.get('expires_at') and datetime.fromisoformat(p['expires_at']).timestamp()*1000<=ms:
            events.append(event|{'decision':'P2_DEMO_EXPIRED_SIGNAL'});continue
        floating=sum(max(0,-(float(q['bid'] if l['direction']==1 else q['ask'])-l['entry'])*l['direction']*unit) for l in active)
        replace_active=bool(active) and (policy=='replace' or (policy=='opposite' and active[0]['direction']!=direction))
        event['active_signals']=sorted({l['signal'] for l in active})
        if waiting and not cancel_pending_on_new:
            events.append(event|{'decision':'PENDING_PAIR_RESERVED'});continue
        if active and ((policy in {'hold','opposite'} and not replace_active) or (is_limit and replace_active)):
            events.append(event|{'decision':'OPEN_PAIR'});continue
        if max_pairs is not None and not replace_active and len({l['signal'] for l in active})>=max_pairs:
            events.append(event|{'decision':'PAIR_COUNT_CAP'});continue
        equity=balance+sum((float(q['bid'] if l['direction']==1 else q['ask'])-l['entry'])*l['direction']*unit for l in active)
        snapshot=dict(facts,quote_at=iso(q['time_msc']),bid=str(q['bid']),ask=str(q['ask']),equity_usd=str(equity),
                      loss_used_usd=str(max(spent+floating,100-balance+floating,0)),positions=[],pending_orders=[])
        candidate={'key':str(n),'side':p['side'],'entry_low':p['entry_low'],'entry_high':p['entry_high'],
                   'sl':p['stop_loss'],'targets':dict(p['targets']),'valid_until':iso(ms+10000),
                   'apply_stop_cap':stop_cap}
        try:
            if is_limit:
                expires=ms+pending_ttl_seconds*1000
                if p.get('expires_at'):
                    expires=min(expires,datetime.fromisoformat(p['expires_at']).timestamp()*1000)
                if expires<=ms:raise ValueError('P2_DEMO_EXPIRED_SIGNAL')
                # Entry-distance cap governs immediate fills, not how far a
                # resting limit is from the market. Validate pending geometry
                # now, then reuse lot/SL/TP/risk checks at its specified entry.
                endpoint='entry_low' if (direction==-1)==(pending_entry=='near') else 'entry_high'
                limit=float(p[endpoint]);market=float(q['ask'] if direction==1 else q['bid'])
                distance=(market-limit)*direction
                if distance<=0 or distance<float(facts['stops_distance']):
                    raise ValueError('P2_PENDING_ALREADY_MARKETABLE_OR_TOO_CLOSE')
                spread=float(q['ask']-q['bid'])
                if spread>float(settings.max_spread):raise ValueError('P2_DEMO_SPREAD_LIMIT')
                projected=dict(snapshot,bid=str(limit-spread if direction==1 else limit),
                               ask=str(limit if direction==1 else limit+spread))
                candidate['entry_low']=candidate['entry_high']=str(limit)
                requests=plans(candidate,projected,replace(settings,slippage_buffer='0'),datetime.fromtimestamp(float(q['time_msc'])/1000,UTC))
            else:
                requests=plans(candidate,snapshot,settings,datetime.fromtimestamp(float(q['time_msc'])/1000,UTC))
            existing_risk=0 if replace_active else sum(abs(l['entry']-l['sl'])*unit for l in active)
            if aggregate_risk is not None and existing_risk+float(requests[0]['combined_risk_usd'])>aggregate_risk:
                raise ValueError('AGGREGATE_RISK_CAP')
            if balance-floating<=0:
                raise ValueError('P2_DAY_EQUITY_EXHAUSTED')
            margin=sum(l['margin'] for l in active) if not replace_active else 0
            required=float(signal.get('margin_per_leg',0))*2+float(requests[0]['combined_risk_usd'])
            if aggregate_risk is not None:
                required+=existing_risk
            if required>balance-floating-margin:
                raise ValueError('P2_DEMO_COMBINED_MARGIN_LIMIT')
        except ValueError as exc:
            events.append(event|{'decision':str(exc)});continue
        if rehearsal:
            rehearsal=False;events.append(event|{'decision':'REHEARSAL'});continue
        if waiting:
            # Only a qualifying replacement may release reserved exposure.
            # A rejected/unparseable new message cannot cancel a valid order.
            retire_pending('REPLACED_WHILE_UNFILLED',ms)
        if is_limit:
            event['stop_audit']=requests[0].get('stop_audit')
            waiting={'signal':n,'source_key':p.get('source_key',str(n)),'side':p['side'],'entry':limit,
                     'placed_at':iso(ms),'expires_ms':expires,'expires_at':iso(expires),
                     'requests':requests,'margin':float(signal.get('margin_per_leg',0)),
                     'status':'PENDING_AT_CUTOFF','reserved_risk':float(requests[0]['combined_risk_usd'])}
            pending_records.append(waiting)
            peak_risk=max(peak_risk,abs(limit-float(requests[0]['sl']))*unit*2)
            events.append(event|{'decision':'PLACE_PENDING','entry':limit,'expires_at':iso(expires),
                                'combined_risk':waiting['reserved_risk']});continue
        if replace_active:
            # Replacement must qualify before closing the existing position.
            for leg in active.copy():
                price=float(q['bid'] if leg['direction']==1 else q['ask'])
                close(leg,price-leg['direction']*slip,ms,'REPLACED')
            # Closing costs can change the loss budget/margin; never assume
            # the replacement remains affordable after realizing the loss.
            snapshot['loss_used_usd']=str(max(spent,100-balance,0))
            try:
                plans(candidate,snapshot,settings,datetime.fromtimestamp(float(q['time_msc'])/1000,UTC))
                if required>balance: raise ValueError('P2_DEMO_COMBINED_MARGIN_LIMIT')
            except ValueError as exc:
                events.append(event|{'decision':'CLOSED_WITHOUT_REPLACEMENT:'+str(exc)});continue
        entry=float(q['ask'] if direction==1 else q['bid'])+direction*slip
        enter(n,requests,entry,ms,q['time_msc'],float(signal.get('margin_per_leg',0)))
        events.append(event|{'stop_audit':requests[0].get('stop_audit'),'decision':'ENTER','entry':entry,'combined_risk':float(requests[0]['combined_risk_usd'])})
    advance(len(ticks))
    last=ticks[-1];floating=sum((float(last['bid'] if l['direction']==1 else last['ask'])-l['entry'])*l['direction']*unit for l in active)
    return {'policy':policy,'delay_seconds':delay,'slippage_per_fill':slip,'events':events,'legs':trades,
            'realized_pnl':round(balance-100,4),'floating_pnl':round(floating,4),
            'equity':round(balance+floating,4),'gross_loss_used':round(spent,4),
            'max_drawdown':round(drawdown,4),'peak_legs':peak_legs,'peak_initial_sl_risk':round(peak_risk,4),
            'open_legs':len(active),'commission_per_side':0,'swap_assumed':0,
            'minimum_equity':round(minimum_equity,4),'capital_exhausted':minimum_equity<=0,
            'broker_stopout_simulated':False,
            'pending_policy':pending_entry,'pending_ttl_seconds':pending_ttl_seconds,
            'cancel_pending_on_new':cancel_pending_on_new,'pending_records':pending_records,
            'pending_legs_at_cutoff':2 if waiting else 0,
            'execution_eligible':False}
