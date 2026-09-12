"""Receipt-based shadow report bound to a recorded quote window; no orders."""

from collections import Counter
from decimal import Decimal
from html import escape
import json

from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.shadow.replay import replay
from trading_app.p2.shadow.scenario import bound_assumptions

VERSION='p2-live-capture-shadow-report-1.2.0'


def evaluate(journal,lifecycle,capture,quotes,assumptions=None,*,synthetic=False):
    start,end=timestamp(capture['started_at']),timestamp(capture['ended_at'] or capture['started_at'])
    if capture['quote_provenance']!='LIVE_CAPTURE' and not synthetic:
        raise ValueError('P2_LIVE_REPORT_CAPTURE_PROVENANCE_INVALID')
    bound = bound_assumptions(capture, lifecycle['provider_id']) if capture.get('scenario_binding') else None
    if bound is not None and assumptions != bound:
        raise ValueError('P2_SCENARIO_OVERRIDE_FORBIDDEN')
    if assumptions:
        if not synthetic and assumptions.evidence!='UNVERIFIED_SCENARIO':
            raise ValueError('P2_LIVE_REPORT_EXPLICIT_SCENARIO_REQUIRED')
        for field,value in capture['measured_symbol_facts'].items():
            if assumptions.d(field)!=Decimal(value):
                raise ValueError('P2_LIVE_REPORT_SYMBOL_FACTS_MISMATCH')
        if timestamp(assumptions.valid_from)>start or timestamp(assumptions.valid_until)<end:
            raise ValueError('P2_LIVE_REPORT_SCENARIO_WINDOW_MISMATCH')
    reasons=Counter();selected=set()
    windows=[(timestamp(a),timestamp(b)) for a,b in capture.get('receipt_windows',
              [[capture['started_at'],capture['ended_at'] or capture['started_at']]])]
    for event in lifecycle['events']:
        if event['action']!='NEW_SIGNAL' or event['status']!='APPLIED':
            continue
        row=journal.rows[event['source_revision']];obs=row['observation']
        if event['capture_mode']!='LIVE_CAPTURE': reason='BACKFILL_NOT_LIVE'
        elif obs['kind']!='NEW' or obs['edited_at']: reason='INITIAL_EDIT_NOT_ORIGINAL_LIVE_SIGNAL'
        elif not any(a<=timestamp(event['received_at'])<=b for a,b in windows): reason='FIRST_RECEIPT_OUTSIDE_CAPTURE'
        else:
            reason='LIVE_FIRST_RECEIPT_IN_CAPTURE';selected.add(event['signal_key'])
        reasons[reason]+=1
    # Scope events to the recorded window before replay: a later edit/TP claim
    # cannot rewrite decisions that would have happened before the capture ended.
    events=[e for e in lifecycle['events'] if e['signal_key'] in selected and timestamp(e['available_at'])<=end]
    scoped=lifecycle | {'events':events}
    ready=bool(capture['quotes_exported']) and assumptions is not None
    if ready and any(not start<=timestamp(q.received_at)<=end for q in quotes):
        raise ValueError('P2_LIVE_REPORT_QUOTE_OUTSIDE_CAPTURE')
    result=replay(journal,scoped,quotes if ready else [],assumptions if ready else None,synthetic=synthetic)
    cases=[]
    for index,state in enumerate(result['signals'].values(),1):
        legs=state['legs'];closed=state['state']=='SHADOW_CLOSED'
        gross=sum((Decimal(l['gross_usd']) for l in legs),Decimal(0)) if closed else None
        after=sum((Decimal(l['net_usd']) for l in legs),Decimal(0)) if closed else None
        cases.append({'case':index,'side':state['side'],'published_at':state['published_at'],
                      'available_at':state['activated_at'],'state':state['state'],'reason':state['reason'],
                      'simulated_entry':state.get('entry'),'simulated_entry_at':state.get('entry_at'),
                      'active_stop':state.get('stop'),
                      'awaiting_more_capture':state['reason']=='END_OF_QUOTES_WITH_OPEN_ALLOCATION',
                      'legs':legs,'gross_usd':str(gross) if gross is not None else None,
                      'after_declared_commission_only_usd':str(after) if after is not None else None})
    closed=[c for c in cases if c['gross_usd'] is not None]
    full=bool(selected) and len(closed)==len(selected)
    lots=assumptions.d('lots_per_allocation') if assumptions else None
    return {'version':VERSION,'source_fingerprint':journal.source_fingerprint(),'capture':capture,
            'selection_counts':dict(reasons),'cases':cases,
            'lots_tp1':str(lots) if lots is not None else None,'lots_tp2':str(lots) if lots is not None else None,
            'lots_total_per_signal':str(2*lots) if lots is not None else None,
            'assumptions':assumptions.to_dict() if assumptions else None,
            'readiness':'SCENARIO_REPLAY_AVAILABLE' if ready else 'SCENARIO_REQUIRED' if capture['quotes_exported'] else 'CAPTURE_NOT_REPLAY_READY',
            'summary':{'selected_live_signals':len(selected),'completed_simulations':len(closed),
                       'states':dict(Counter(c['state'] for c in cases)),
                       'all_selected_gross_usd':str(sum(Decimal(c['gross_usd']) for c in closed)) if full else None,
                       'all_selected_after_commission_only_usd':str(sum(Decimal(c['after_declared_commission_only_usd']) for c in closed)) if full else None},
            'scenario_precommitted':bound is not None,
            'interpretation':('SETTINGS_RECORDED_AT_CAPTURE_START_NOT_EXECUTION_VALIDATION' if bound is not None else
                              'POST_CAPTURE_RECEIPT_REPLAY_NOT_PRECOMMITTED_VALIDATION'),
            'limits':['SAMPLED_QUOTES_MAY_MISS_INTERMEDIATE_PRICE_PATH',
                      'SERIES_REBUILT_FROM_RETAINED_INPUTS' if capture.get('series_runs') else 'NO_CROSS_CAPTURE_POSITION_CARRY',
                      'DECLARED_COSTS_NOT_ACCOUNT_NET','NO_PORTFOLIO_MARGIN_OR_EXECUTION_APPROVAL'],
            'orders_enabled':False,'execution_eligible':False,'ml_training_performed':False}


def render(report):
    esc=lambda v:escape('unknown' if v is None else json.dumps(v,sort_keys=True) if isinstance(v,dict) else str(v))
    parts=['<!doctype html><html><meta charset="utf-8"><title>P2 live-capture shadow</title>',
           '<style>body{font:16px system-ui;max-width:1100px;margin:32px auto;padding:16px}table{border-collapse:collapse;width:100%}td,th{padding:10px;border-bottom:1px solid #ccc;text-align:left}</style>',
           '<h1>P2 live-capture shadow report</h1><p>Receipt-based simulation after collection. No actual trades.</p>',
           '<p>Settings recorded before quote sampling: '+esc(report['scenario_precommitted'])+'. Local capture evidence, not proof of profitability.</p>',
           '<p>Capture UTC: '+esc(report['capture']['started_at'])+' to '+esc(report['capture']['ended_at'])+'</p>',
           '<p><b>TP1: '+esc(report['lots_tp1'])+' lot + TP2: '+esc(report['lots_tp2'])+' lot = '+esc(report['lots_total_per_signal'])+' lots TOTAL per signal.</b></p>',
           '<p>Readiness: '+esc(report['readiness'])+'<br>Selection: '+esc(report['selection_counts'])+'</p>',
           '<p>Summary: '+esc(report['summary'])+'</p>',
           '<table><tr><th>Case</th><th>State</th><th>Reason</th><th>Gross USD</th><th>After declared commission ONLY</th></tr>']
    for c in report['cases']:
        parts.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in
                     (c['case'],c['state'],c['reason'],c['gross_usd'],c['after_declared_commission_only_usd']))+'</tr>')
    parts.append('</table>')
    if report['capture'].get('series_runs'):
        parts.append('<h2>Recorded windows (UTC)</h2><table><tr><th>Run</th><th>Start</th><th>End</th><th>Snapshots</th></tr>')
        for cap in report['capture']['series_runs']:
            parts.append('<tr>'+''.join('<td>'+esc(cap[k])+'</td>' for k in
                         ('run_id','started_at','ended_at','samples'))+'</tr>')
        parts.append('</table>')
        for boundary in report['capture']['capture_boundaries']:
            parts.append('<p>Unrecorded gap before '+esc(boundary['before_run'])+': '+
                         esc(boundary['unrecorded_seconds'])+' seconds. No prices invented for this interval.</p>')
    for c in report['cases']:
        parts.append('<h2>Case '+esc(c['case'])+'</h2><p>Entry UTC: '+esc(c['simulated_entry_at'])+
                     '; active SL: '+esc(c['active_stop'])+'; awaiting more capture: '+esc(c['awaiting_more_capture'])+'</p>')
        for leg in c['legs']:
            parts.append('<p>Allocation '+esc(leg['allocation'])+': '+esc(leg.get('exit_reason'))+
                         ' at '+esc(leg.get('exit_at'))+'; exit price '+esc(leg.get('exit'))+'</p>')
    parts.append('<p>Unknown or unfinished outcomes are not wins or losses. Actual account net is unknown. This file does not monitor new signals.</p></html>')
    return '\n'.join(parts)
