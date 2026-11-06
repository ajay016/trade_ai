"""Offline receipt-to-execution audit. Historical intent is not a simulated fill."""
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, UTC
import html
import json
import re

from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import understand, GRAMMAR_VERSION

ACTIONS={'ENTRY','PRECURSOR','ADD','CLOSE','AMEND_SL','AMEND_TP','MOVE_SL_TO_ENTRY','CONTINUE_CLOSE','CORRECTION','HOLD'}

CAUSES={
    'P2_GROUP_REQUEST_CHANGED':'Earlier frozen-entry/reservation mismatch; stable request/quote retry repairs are in code. Historical miss remains.',
    'P2_MANAGEMENT_PRICE_STEP':'Earlier native floating-point price precision fault; normalized tick-grid repair is in code.',
    'P2_DEMO_STALE_QUOTE':'Earlier no-send stale quote rejection; bounded safe quote refresh/retry is now implemented. Persistent stale feeds still reject.',
    'P2_DEMO_QUOTE_RETRY_EXHAUSTED':'No fresh acceptable quote within bounded retry; do not duplicate an uncertain send or loosen freshness.',
    'P2_GROUP_COUNT_LIMIT':'Capacity rule at the time, not a parser failure. Current owner-selected limit remains unchanged.',
    'P2_DEMO_ENTRY_DISTANCE':'Executable quote exceeded configured entry distance. Current limit remains unchanged.',
    'P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED':'Details belonged to an OPEN that did not execute; must not modify an unrelated group.',
    'P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED':'Required earlier close was not proven. New fix prevents this poisoning later independent short entries.',
    'P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING':'Older EXTRA linkage rejected; independent explicit EXTRA support exists, but explicit ambiguous references remain blocked.',
    'NOT_FRESH_LIVE_MESSAGE':'Receipt was ineligible for live execution; inspect revision/receipt timestamps. First observed edited-NEW fix is already implemented.',
    'P2_PROVISIONAL_NOT_FRESH_LIVE_MESSAGE':'Receipt was ineligible for live execution; inspect revision/receipt timestamps. First observed edited-NEW fix is already implemented.',
    'P2_STOP_DISTANCE_30_OR_MORE':'Historical stop-distance policy rejection; that policy was subsequently changed by the owner, not by this audit.',
    'P2_MANAGEMENT_RISK_INCREASE':'Historical risk policy rejection. No risk settings changed during this audit.',
    'P2_MANAGEMENT_CHECK_REJECTED':'Broker preflight rejected the amendment; no successful modification may be inferred.',
    'WAITING_CONFIRMED_TP1_CLOSE':'TP1 closure was not yet broker-confirmed. A channel TP claim alone is insufficient.',
    'UNRESOLVED_SOURCE_REFERENCE':'Trade reference could not be uniquely bound; no wrong-target execution is allowed.',
    'P2_MANAGEMENT_EXPIRED':'Instruction expired before completion. Accepted conditional entry closes now retain the approved five-minute publication deadline.',
}


def values(value):
    return value.values() if isinstance(value,dict) else value


def build(rows,native,management,provisional,dates,*,before=(),review_notes=None):
    # Private per-message review notes are supplied locally, never built into
    # runtime routing or committed with the generic audit implementation.
    review_notes=review_notes or {}
    groups=defaultdict(list)
    for row in values(rows):
        obs=row['observation'];stamp=obs.get('published_at')
        if (row['provider_id']=='fxtradingvision_vip' and stamp and
                datetime.fromisoformat(stamp).astimezone(UTC).date().isoformat() in dates):
            groups[row['key']].append(row)
    attempts=defaultdict(list)
    for key,a in native.get('attempts',{}).items():
        req=a['request'];ev=a.get('evidence',{})
        attempts[req['signal_key']].append(dict(client_key=key,allocation=req['allocation'],
            side=req['side'],volume=req['volume'],status=a['status'],retcode=a.get('retcode'),
            sl=req['sl'],tp=req['tp'],attempted_at=a.get('attempted_at'),
            stop_policy=req.get('stop_audit',{}).get('policy'),evidence=ev))
    events=defaultdict(list)
    for event in values(management.get('events',{})):
        events[event['source']].append(event)
    old={x['key']:x for x in before};result=[]
    for key,revisions in sorted(groups.items(),key=lambda kv:(kv[1][0]['observation']['published_at'],kv[0])):
        revisions.sort(key=lambda r:r['observation']['observed_at'])
        first=next((r for r in revisions if r['observation']['capture_mode']=='LIVE_CAPTURE'),revisions[0])
        obs=first['observation'];mid=obs['message_id'];versions=[];actions=[]
        for row in revisions:
            i=understand(observation_from_row(row),row['provider_id'])
            parsed=parse_observation(observation_from_row(row),row['provider_id'],row['revision'])
            operations=[asdict(o) for o in i.operations]
            if parsed.action=='CANCEL':operations.append(dict(action='CANCEL',scope='REPLY'))
            actions.extend(o['action'] for o in operations if o['action'] in ACTIONS|{'CANCEL'})
            versions.append(dict(revision=row['revision'],kind=row['observation']['kind'],
                received_at=row['observation']['observed_at'],capture=row['observation']['capture_mode'],
                edited_at=row['observation'].get('edited_at'),text=row['observation'].get('text') or row['observation'].get('caption') or '',
                reply=row['observation'].get('reply_to_message_id'),intent=i.status,operations=operations,
                decision=row.get('demo_decision'),validation=row.get('demo_shadow'),parse_reason=parsed.reason))
        live=any(v['capture']=='LIVE_CAPTURE' for v in versions)
        direct=attempts.get(fingerprint(key),[])
        detail=provisional.get('details',{}).get(key)
        management_events=[]
        for event in events.get(key,[]):
            items=[]
            for op in event.get('plan',{}).get('operations',[]):
                keys=op.get('action_keys',[])
                items.append(dict(operation=op['operation'],reason=op['reason'],targets=op['targets'],
                    results={k:event.get('target_outcomes',{}).get(k,'NO_SAVED_OUTCOME') for k in keys},
                    native_actions={k:management['actions'][k] for k in keys if k in management.get('actions',{})}))
            management_events.append(dict(status=event['status'],at=event['at'],revision=event['revision'],
                outcomes=event.get('outcomes',[]),operations=items))
        outcomes=sorted({v['decision']['outcome'] for v in versions if v.get('decision')})
        reasons=sorted(set(outcomes+[o for e in management_events for o in e['outcomes']]))
        remaining=review_notes.get(str(mid))
        # Informal speculation/claims and size-only notes are not execution orders.
        actionable=bool(actions or remaining)
        if direct:verdict='NATIVE_ENTRY_EVIDENCE'
        elif management_events:verdict='MANAGEMENT_EVIDENCE_REVIEW_TARGET_RESULTS'
        elif detail:verdict='DETAIL_LINK_EVIDENCE'
        elif not actionable:verdict='CONTEXT_MEDIA_OR_UNREVIEWED_TEXT'
        elif not live:verdict='NO_LIVE_RECEIPT_IN_RETAINED_JOURNAL'
        elif any(x.startswith('P2_') or x.startswith('REHEARSAL_') for x in outcomes):verdict='RECEIVED_BLOCKED_SEE_REASON'
        elif outcomes==['SESSION_NOT_ACCEPTING_ORDERS']:verdict='RECEIVED_WHILE_SESSION_NOT_ACCEPTING'
        elif 'NOT_PARSED_INITIAL_SIGNAL' in outcomes:verdict='RECEIVED_NOT_UNDERSTOOD'
        else:verdict='NO_CONFIRMED_ACTION_EVIDENCE'
        fixed_language=old.get(key,{}).get('intent')=='UNSUPPORTED' and any(v['intent'] in ('INTERPRETED','ENTRY') or
                     any(o['action']=='CANCEL' for o in v['operations']) for v in versions)
        result.append(dict(key=key,message_id=mid,date=obs['published_at'][:10],published_at=obs['published_at'],
            text=obs.get('text') or obs.get('caption') or '',reply=obs.get('reply_to_message_id'),
            actionable=actionable,actions=sorted(set(actions)),live_receipt=live,verdict=verdict,outcomes=outcomes,
            revisions=versions,entry_evidence=direct,detail_evidence=detail,management_evidence=management_events,
            wording_recognized_after_fix=fixed_language,remaining=remaining,
            explanations=[CAUSES[x] for x in reasons if x in CAUSES]))
    # Only explicit native replies and saved detail aliases connect a missed
    # command to a filled group here. Never pick the last surviving position.
    for r in result:
        target=r['reply'];visited=set();linked=[]
        while target is not None and target not in visited and len(visited)<8:
            visited.add(target);key=r['key'].rsplit(':',1)[0]+':'+str(target)
            direct=attempts.get(fingerprint(key),[])
            alias=provisional.get('details',{}).get(key)
            if alias:
                target=alias.get('target_message_id');continue
            if direct:linked=direct;break
            candidates=[v for v in groups.get(key,[]) if v['observation']['observed_at']<=r['revisions'][0]['received_at']]
            if not candidates:break
            # A changing reply cannot be resolved by a later revision.
            replies={v['observation'].get('reply_to_message_id') for v in candidates}
            if len(replies)!=1:break
            target=replies.pop()
        r['explicit_reply_native_evidence']=linked
    days=[]
    for date in dates:
        selected=[r for r in result if r['date']==date]
        # Fill-day count is independent of publication-day source retention.
        filled=[a for aa in attempts.values() for a in aa if a['evidence'].get('fill',{}).get('at','')[:10]==date]
        days.append(dict(date=date,messages=len(selected),revisions=sum(len(r['revisions']) for r in selected),
            actionable=sum(r['actionable'] for r in selected),live_actionable=sum(r['actionable'] and r['live_receipt'] for r in selected),
            no_live_actionable=sum(r['actionable'] and not r['live_receipt'] for r in selected),
            allocations_filled=len(filled),
            verdicts=dict(Counter(r['verdict'] for r in selected if r['actionable']))))
        days[-1]['groups_filled']=len({signal for signal,aa in attempts.items() if any(a['evidence'].get('fill',{}).get('at','')[:10]==date for a in aa)})
    represented={fingerprint(key) for key in groups}
    orphans=[dict(signal_key=k,allocations=aa) for k,aa in attempts.items() if k not in represented and
             any(a['evidence'].get('fill',{}).get('at','')[:10] in dates for a in aa)]
    return dict(grammar=GRAMMAR_VERSION,days=days,messages=result,source_unavailable_groups=orphans,
        verdicts=dict(Counter(r['verdict'] for r in result if r['actionable'])),
        limitations=[
            'All retained messages/revisions on these UTC dates; complete Telegram server history is not certified.',
            'No live receipt means no live receipt in retained evidence, not proof the channel message was absent.',
            'Current grammar results are an offline interpretation, not a replay of historical orders or proof of successful deployment.',
            'Native saved evidence proves recorded fills/closes; provider profit/TP claims are not broker evidence.',
            'Management PARTIAL_OR_BLOCKED is not automatically failure: inspect per-operation results and context-only clauses.',
            'Automatic TP1 runner protection is not attributed to a channel message without an event/action-key link.',
            'A date with recorded activity counts toward coverage. Accepting it requires reviewing the session and its exceptions.',
            'No model training, account changes, order submissions or controller control commands were performed.'])


def render(report):
    esc=lambda v:html.escape(str(v))
    unresolved=''.join('<li>'+esc(str(r['message_id'])+': '+r['remaining'])+'</li>' for r in report['messages'] if r['remaining'])
    fixed=sum(r['wording_recognized_after_fix'] and r['actionable'] for r in report['messages'])
    verification=esc(json.dumps(report.get('validation',{}),indent=2))
    stress=esc(json.dumps(report.get('sequence_stress',[]),indent=2))
    dayrows=''.join('<tr>'+''.join('<td>'+esc(d[k])+'</td>' for k in ('date','messages','actionable','live_actionable','no_live_actionable','allocations_filled','groups_filled'))+'</tr>' for d in report['days'])
    lines=[]
    for r in report['messages']:
        evidence={k:r[k] for k in ('revisions','entry_evidence','detail_evidence','management_evidence','explicit_reply_native_evidence','explanations')}
        fix=('Wording supported by new code; deployment pending' if r['wording_recognized_after_fix'] else '')
        if r['remaining']:fix='REMAINS: '+r['remaining']
        cells=[r['published_at'],r['message_id'],r['text'],', '.join(r['actions']),r['verdict'],', '.join(r['outcomes']),fix]
        lines.append('<tr data-action="'+str(int(r['actionable']))+'">'+''.join('<td>'+esc(x)+'</td>' for x in cells)+
            '<td><details><summary>Every revision / broker evidence</summary><pre>'+esc(json.dumps(evidence,indent=2,ensure_ascii=False))+'</pre></details></td></tr>')
    return '''<!doctype html><meta charset="utf-8"><title>Telegram execution audit</title>
<style>body{font:15px system-ui;margin:24px;background:#101722;color:#e9edf3}table{border-collapse:collapse;width:100%;margin:20px 0}td,th{border:1px solid #465061;padding:8px;vertical-align:top}td{white-space:pre-wrap;max-width:380px}pre{white-space:pre-wrap;max-width:700px}input{padding:10px;width:50%}summary{cursor:pointer}h1{color:#73c7ff}</style>
<h1>Telegram signal audit</h1><p>Saved evidence compared with current offline interpretation. No trading or policy changes. Private: keep this report local.</p>
<ul>'''+''.join('<li>'+esc(x)+'</li>' for x in report['limitations'])+'''</ul>
<h2>Implemented in code; not deployed to the running process</h2><p>'''+str(fixed)+''' actionable/review message wordings newly recognized. Added reviewed OPEN/EXTRA/hedge, stop and conditional close variants; short-entry dependency boundaries; exact-reply SELL LIMIT removal with wrong-side protection. This count is not recovered trades. Existing risk settings remain unchanged.</p>
<h2>Still unresolved / requires safe interpretation</h2><ul>'''+unresolved+'''</ul>
<h2>Verification</h2><pre>'''+verification+'''</pre><p>Daily controller stress below uses synthetic quotes, not historical profitability. Negative fake equity deliberately blocks further orders; later messages are still recorded.</p><pre>'''+stress+'''</pre>
<table><tr><th>UTC date</th><th>Messages</th><th>Actionable/requires review</th><th>Live receipt</th><th>History only</th><th>Filled allocations</th><th>Filled groups</th></tr>'''+dayrows+'''</table>
<p>“Actionable/requires review” includes HOLD and explicit unresolved instructions. It is not a count of trades.</p>
<input id="q" placeholder="Search message ID, text, reason or date"><label><input id="a" type="checkbox" style="width:auto"> Actionable/requires review only</label>
<table id="messages"><thead><tr><th>Published UTC</th><th>ID</th><th>Message</th><th>Current intent</th><th>Actual evidence</th><th>Saved decision(s)</th><th>Fix / remaining</th><th>Details</th></tr></thead><tbody>'''+''.join(lines)+'''</tbody></table>
<h2>Filled groups with unavailable retained source</h2><pre>'''+esc(json.dumps(report['source_unavailable_groups'],indent=2))+'''</pre>
<script>function filter(){let s=document.querySelector('#q').value.toLowerCase(),a=document.querySelector('#a').checked;document.querySelectorAll('#messages tbody tr').forEach(r=>r.hidden=(a&&r.dataset.action!='1')||!r.textContent.toLowerCase().includes(s))}document.querySelector('#q').oninput=filter;document.querySelector('#a').onchange=filter;</script>'''
