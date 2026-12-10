"""Offline receipt-to-execution audit. Historical intent is not a simulated fill."""
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, UTC
from decimal import Decimal, InvalidOperation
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


def instant(value):
    """Compare explicit instants, never ISO strings with different UTC offsets."""
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError('AUDIT_TIMESTAMP_REQUIRES_OFFSET')
    return parsed.astimezone(UTC)


def utc_day(value):
    return instant(value).date().isoformat() if value else None


def closed_detail_targets(detail, attempts, source_key, published_at):
    """Explain an obsolete amendment only from both exact, fully closed legs."""
    if detail.get('status')!='NO_OPEN_ALLOCATIONS':return []
    try:
        target=detail['target_message_id']
        if type(target) is not int or target<=0:return []
        target_key=fingerprint(source_key.rsplit(':',1)[0]+':'+str(target))
        if detail['target_key']!=target_key:return []
        legs=attempts.get(target_key,[])
        if (len(legs)!=2 or any(type(leg['allocation']) is not int for leg in legs)
                or {leg['allocation'] for leg in legs}!={1,2}):return []
        positions=set();publication=instant(published_at)
        for leg in legs:
            ev=leg['evidence'];fill=ev['fill'];close=ev['close']
            if leg['status']!='CLOSED' or ev['status']!='CLOSED' or ev['history_verified'] is not True:return []
            volume=Decimal(leg['volume'])
            if not volume.is_finite() or volume<=0:return []
            if not volume==Decimal(fill['volume'])==Decimal(close['volume']):return []
            if not instant(fill['at'])<=instant(close['at'])<publication:return []
            position=str(ev['position_id'])
            if not position.isdecimal() or int(position)<=0 or int(position) in positions:return []
            positions.add(int(position))
        return legs
    except (KeyError,TypeError,ValueError,InvalidOperation,AttributeError):
        # Missing, malformed or partial history must remain unconfirmed.
        return []


def amendment_timing(detail, revisions, native_actions):
    """Only combine a detail revision with its own frozen allocation and native action."""
    if not detail:
        return []
    revision = next((r for r in revisions if r['revision'] == detail.get('revision')), None)
    if not revision:
        return []
    def milliseconds(start, end):
        try:
            return round((instant(end) - instant(start)).total_seconds() * 1000, 3)
        except (ValueError, TypeError, AttributeError):
            return None
    rows = []
    for item in detail.get('operations', []):
        op = item.get('operation', {})
        leg = op.get('allocation')
        if type(leg) is not int or leg not in (1, 2) or op.get('action') != 'AMEND_PROTECTION':
            continue
        key = item.get('key')
        action = native_actions.get(key, {})
        matched = bool(item.get('client_key') and action.get('client_key') == item['client_key']
                       and action.get('operation') == op)
        confirmed = action.get('confirmed_at') if matched and action.get('status') == 'CONFIRMED' else None
        intent = action.get('created_at') if matched else None
        rows.append(dict(allocation=leg, outcome=detail.get('outcomes', {}).get(key),
            preview_ms=detail.get('preview_ms', {}).get(key),
            receipt_to_prepared_ms=milliseconds(revision['observation']['observed_at'], detail.get('at')),
            receipt_to_handler_ms=milliseconds(revision['observation']['observed_at'], detail.get('preparation_started_at')),
            prepared_to_intent_ms=milliseconds(detail.get('at'), intent),
            intent_to_confirmation_ms=milliseconds(intent, confirmed),
            native_send_count=action.get('send_count') if matched else None,
            confirmation_to_deadline_ms=milliseconds(confirmed, detail.get('deadline'))))
    return rows


def blocked_outcome(value):
    # Execution wrappers preserve their underlying rejection; do not misreport
    # known skips as lost decisions merely because the prefix differs.
    for prefix in ('PROVISIONAL_', 'CONTEXT_ENTRY_', 'CORRECTED_ENTRY_'):
        if value.startswith(prefix):
            value = value[len(prefix):]
            break
    return value.startswith(('P2_', 'REHEARSAL_')) or value in {
        'EDIT_PREDATES_SESSION', 'NOT_FRESH_LIVE_MESSAGE',
    }


def build(rows,native,management,provisional,dates,*,before=(),review_notes=None):
    # Private per-message review notes are supplied locally, never built into
    # runtime routing or committed with the generic audit implementation.
    review_notes=review_notes or {}
    groups=defaultdict(list)
    for row in values(rows):
        obs=row['observation'];stamp=obs.get('published_at')
        if (row['provider_id']=='fxtradingvision_vip' and stamp and
                utc_day(stamp) in dates):
            groups[row['key']].append(row)
    attempts=defaultdict(list)
    for key,a in native.get('attempts',{}).items():
        req=a['request'];ev=a.get('evidence',{})
        attempts[req['signal_key']].append(dict(client_key=key,allocation=req['allocation'],
            side=req['side'],volume=req['volume'],status=a['status'],retcode=a.get('retcode'),
            sl=req['sl'],tp=req['tp'],attempted_at=a.get('attempted_at'),
            native_started_at=a.get('native_started_at'),native_returned_at=a.get('native_returned_at'),
            stop_policy=req.get('stop_audit',{}).get('policy'),evidence=ev))
    events=defaultdict(list)
    for event in values(management.get('events',{})):
        events[event['source']].append(event)
    old={x['key']:x for x in before};result=[]
    for key,revisions in sorted(groups.items(),key=lambda kv:(instant(kv[1][0]['observation']['published_at']),kv[0])):
        revisions.sort(key=lambda r:instant(r['observation']['observed_at']))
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
        closed_targets=closed_detail_targets(detail,attempts,key,obs['published_at']) if detail else []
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
        elif detail:
            # An alias proves targeting, not that either protection update sent.
            # Keep blocked/unfinished batches visible even when the alias exists.
            ops=detail.get('operations',[]);saved=detail.get('outcomes',{})
            applied=(detail.get('status')=='UPDATED' and bool(ops)
                     and all(saved.get(op['key']) in ('CONFIRMED','ALREADY_PROTECTED') for op in ops))
            verdict=('DETAIL_TARGETS_ALREADY_CLOSED' if closed_targets else
                     'DETAIL_UPDATES_CONFIRMED' if applied else
                     'DETAIL_LINKED_UPDATES_UNCONFIRMED')
        elif not actionable:verdict='CONTEXT_MEDIA_OR_UNREVIEWED_TEXT'
        elif not live:verdict='NO_LIVE_RECEIPT_IN_RETAINED_JOURNAL'
        elif any(blocked_outcome(x) for x in outcomes):verdict='RECEIVED_BLOCKED_SEE_REASON'
        elif outcomes==['SESSION_NOT_ACCEPTING_ORDERS']:verdict='RECEIVED_WHILE_SESSION_NOT_ACCEPTING'
        elif 'NOT_PARSED_INITIAL_SIGNAL' in outcomes:verdict='RECEIVED_NOT_UNDERSTOOD'
        else:verdict='NO_CONFIRMED_ACTION_EVIDENCE'
        fixed_language=old.get(key,{}).get('intent')=='UNSUPPORTED' and any(v['intent'] in ('INTERPRETED','ENTRY') or
                     any(o['action']=='CANCEL' for o in v['operations']) for v in versions)
        result.append(dict(key=key,message_id=mid,date=utc_day(obs['published_at']),published_at=obs['published_at'],
            text=obs.get('text') or obs.get('caption') or '',reply=obs.get('reply_to_message_id'),
            actionable=actionable,actions=sorted(set(actions)),live_receipt=live,verdict=verdict,outcomes=outcomes,
            revisions=versions,entry_evidence=direct,detail_evidence=detail,detail_closed_targets=closed_targets,management_evidence=management_events,
            detail_timing=amendment_timing(detail,revisions,management.get('actions',{})),
            wording_recognized_after_fix=fixed_language,remaining=remaining,
            explanations=[CAUSES[x] for x in reasons if x in CAUSES]+(
                ['Both exact target allocations have verified full closes before this message was published; no open trade remained to amend. No amendment is claimed.']
                if closed_targets else [])))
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
            candidates=[v for v in groups.get(key,[]) if instant(v['observation']['observed_at'])<=instant(r['revisions'][0]['received_at'])]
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
        filled=[a for aa in attempts.values() for a in aa if utc_day(a['evidence'].get('fill',{}).get('at'))==date]
        days.append(dict(date=date,messages=len(selected),revisions=sum(len(r['revisions']) for r in selected),
            actionable=sum(r['actionable'] for r in selected),live_actionable=sum(r['actionable'] and r['live_receipt'] for r in selected),
            no_live_actionable=sum(r['actionable'] and not r['live_receipt'] for r in selected),
            allocations_filled=len(filled),
            verdicts=dict(Counter(r['verdict'] for r in selected if r['actionable']))))
        days[-1]['groups_filled']=len({signal for signal,aa in attempts.items() if any(utc_day(a['evidence'].get('fill',{}).get('at'))==date for a in aa)})
    represented={fingerprint(key) for key in groups}
    orphans=[dict(signal_key=k,allocations=aa) for k,aa in attempts.items() if k not in represented and
             any(utc_day(a['evidence'].get('fill',{}).get('at')) in dates for a in aa)]
    return dict(grammar=GRAMMAR_VERSION,days=days,messages=result,source_unavailable_groups=orphans,
        verdicts=dict(Counter(r['verdict'] for r in result if r['actionable'])),
        limitations=[
            'All retained messages/revisions on these UTC dates; complete Telegram server history is not certified.',
            'No live receipt means no live receipt in retained evidence, not proof the channel message was absent.',
            'Current grammar results are an offline interpretation, not a replay of historical orders or proof of successful deployment.',
            'Native saved evidence proves recorded fills/closes; provider profit/TP claims are not broker evidence.',
            'Management PARTIAL_OR_BLOCKED is not automatically failure: inspect per-operation results and context-only clauses.',
            'A saved detail alias proves which signal was targeted, not that its SL/TP updates succeeded; inspect every allocation outcome.',
            'Automatic TP1 runner protection is not attributed to a channel message without an event/action-key link.',
            'A date with recorded activity counts toward coverage. Accepting it requires reviewing the session and its exceptions.',
            'No model training, account changes, order submissions or controller control commands were performed.'])


def build_account(rows, native, management, provisional, dates, *, account_id, receipts, deliveries):
    """Join publisher receipts to one account without claiming dispatch means fill.

    Missing account journals remain visible. A publisher receipt proves arrival
    at the service, not execution or even delivery to every eligible account.
    """
    from trading_app.p2.schemas import MessageObservation, MessageEventKind, CaptureMode
    from trading_app.p2.storage.journal import Journal
    combined = dict(rows)
    links = defaultdict(list)
    journal_revisions = set(rows)
    account_deliveries = defaultdict(list)
    for delivery in deliveries:
        if str(delivery['account_id']) == str(account_id):
            account_deliveries[delivery['receipt_id']].append(delivery)
    for receipt in receipts:
        p = receipt['payload']
        if not p.get('published_at') or utc_day(p['published_at']) not in dates:
            continue
        event = MessageObservation(transport='telegram-mtproto', chat_id=receipt['chat_id'],
            message_id=p['message_id'], kind=MessageEventKind(p['kind'].upper()),
            capture_mode=CaptureMode(p['capture_mode']), observed_at=instant(p['observed_at']),
            published_at=instant(p['published_at']), edited_at=instant(p['edited_at']) if p.get('edited_at') else None,
            reply_to_message_id=p.get('reply_to'), reply_to_chat_id=p.get('reply_to_chat_id'),
            text=p['text'], delivery_context='HISTORY_RETRIEVAL' if p['capture_mode']=='HISTORICAL_BACKFILL' else 'TIMELINESS_UNVERIFIED',
            adapter_version='product-receipt-v1')
        obs, revision = Journal.revision(event)
        key = Journal.key(event)
        if revision not in combined:
            combined[revision] = dict(key=key, revision=revision, provider_id=receipt['provider'], observation=obs)
        for delivery in account_deliveries.get(receipt['id'], []):
            decision = delivery.get('decision') or {}
            # Only the exact persisted revision can supply a decision. A newer
            # edit or another account's acknowledgement cannot fill an evidence gap.
            if (revision not in journal_revisions and decision.get('revision') == revision
                    and decision.get('outcome') not in (None, 'NO_DECISION_RECORDED', 'DECISION_EVIDENCE_UNAVAILABLE')):
                combined[revision]['demo_decision'] = dict(outcome=decision['outcome'])
        links[key].append(dict(receipt_id=receipt['id'], revision=revision, received_at=receipt['received_at'],
            deliveries=[{k:d.get(k) for k in ('state','outcome','decision','attempts','completed_at')}
                        for d in account_deliveries.get(receipt['id'], [])]))
    deleted = {key for key, items in links.items() if any(
        combined[item['revision']]['observation']['kind'] == 'DELETE' for item in items)}
    report = build(combined, native, management, provisional, dates)
    for message in report['messages']:
        evidence = links.get(message['key'], [])
        message['publisher_receipts'] = evidence
        message['source_deleted'] = message['key'] in deleted
        if message['source_deleted']:
            message['explanations'].append('A retained source-deletion event can explain journal redaction; it does not prove whether an earlier order was sent.')
        message['account_journal_receipt'] = any(r['revision'] in journal_revisions for r in message['revisions'])
        sent = [d for item in evidence for d in item['deliveries']]
        message['delivery_states'] = dict(Counter(d['state'] for d in sent))
        if message['actionable'] and not message['account_journal_receipt'] and message['verdict']=='NO_CONFIRMED_ACTION_EVIDENCE':
            message['verdict'] = ('ACCOUNT_DELIVERY_WITHOUT_JOURNAL_EVIDENCE' if sent
                                  else 'NO_ACCOUNT_DELIVERY_IN_RETAINED_EVIDENCE')
    report['account_id'] = str(account_id)
    report['verdicts'] = dict(Counter(m['verdict'] for m in report['messages'] if m['actionable']))
    for day in report['days']:
        day['verdicts'] = dict(Counter(m['verdict'] for m in report['messages'] if m['actionable'] and m['date']==day['date']))
    report['limitations'].append('Publisher receipts and account delivery acknowledgements are separate evidence; an acknowledgement is not a broker fill. Missing delivery does not establish account eligibility at publication.')
    return report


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
        evidence['detail_closed_targets']=r.get('detail_closed_targets',[])
        if r.get('detail_timing'):evidence['detail_timing']=r['detail_timing']
        if 'publisher_receipts' in r:
            evidence.update(publisher_receipts=r['publisher_receipts'], account_journal_receipt=r['account_journal_receipt'])
        fix=('Current offline parser recognizes wording; historical execution unchanged' if r['wording_recognized_after_fix'] else '')
        if r['remaining']:fix='SAVED REVIEW NOTE: '+r['remaining']
        cells=[instant(r['published_at']).isoformat(),r['message_id'],r['text'],', '.join(r['actions']),r['verdict'],', '.join(r['outcomes']),fix]
        lines.append('<tr data-action="'+str(int(r['actionable']))+'">'+''.join('<td>'+esc(x)+'</td>' for x in cells)+
            '<td><details><summary>Every revision / broker evidence</summary><pre>'+esc(json.dumps(evidence,indent=2,ensure_ascii=False))+'</pre></details></td></tr>')
    return '''<!doctype html><meta charset="utf-8"><title>Telegram execution audit</title>
<style>body{font:15px system-ui;margin:24px;background:#101722;color:#e9edf3}table{border-collapse:collapse;width:100%;margin:20px 0}td,th{border:1px solid #465061;padding:8px;vertical-align:top}td{white-space:pre-wrap;max-width:380px}pre{white-space:pre-wrap;max-width:700px}input{padding:10px;width:50%}summary{cursor:pointer}h1{color:#73c7ff}</style>
<h1>Telegram signal audit</h1><p>Saved evidence compared with current offline interpretation. No trading or policy changes. Private: keep this report local.</p>
<ul>'''+''.join('<li>'+esc(x)+'</li>' for x in report['limitations'])+'''</ul>
<h2>Current recognition of retained wording</h2><p>'''+str(fixed)+''' actionable/review message wordings newly recognized compared with the saved review. This offline report does not establish which code version a running worker has loaded. Recognition is not broker execution or recovery of missed trades. Existing risk settings remain unchanged.</p>
<h2>Saved review notes</h2><p>These notes are retained from the earlier audit. Compare current intent and verification before treating an old implementation note as a current blocker.</p><ul>'''+unresolved+'''</ul>
<h2>Verification</h2><pre>'''+verification+'''</pre><p>Daily controller stress below uses synthetic quotes, not historical profitability. Negative fake equity deliberately blocks further orders; later messages are still recorded.</p><pre>'''+stress+'''</pre>
<table><tr><th>UTC date</th><th>Messages</th><th>Actionable/requires review</th><th>Live receipt</th><th>History only</th><th>Filled allocations</th><th>Filled groups</th></tr>'''+dayrows+'''</table>
<p>“Actionable/requires review” includes HOLD and explicit unresolved instructions. It is not a count of trades.</p>
<input id="q" placeholder="Search message ID, text, reason or date"><label><input id="a" type="checkbox" style="width:auto"> Actionable/requires review only</label>
<table id="messages"><thead><tr><th>Published UTC</th><th>ID</th><th>Message</th><th>Current intent</th><th>Actual evidence</th><th>Saved decision(s)</th><th>Fix / remaining</th><th>Details</th></tr></thead><tbody>'''+''.join(lines)+'''</tbody></table>
<h2>Filled groups with unavailable retained source</h2><pre>'''+esc(json.dumps(report['source_unavailable_groups'],indent=2))+'''</pre>
<script>function filter(){let s=document.querySelector('#q').value.toLowerCase(),a=document.querySelector('#a').checked;document.querySelectorAll('#messages tbody tr').forEach(r=>r.hidden=(a&&r.dataset.action!='1')||!r.textContent.toLowerCase().includes(s))}document.querySelector('#q').oninput=filter;document.querySelector('#a').onchange=filter;</script>'''
