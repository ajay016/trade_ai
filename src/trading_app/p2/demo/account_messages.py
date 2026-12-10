"""One authenticated receipt at a time; no scheduler or automatic trading start."""
from datetime import datetime
import hashlib
import json
from uuid import UUID
from trading_app.p2.schemas import MessageObservation,MessageEventKind,CaptureMode
from .account_authorization_client import GrantClient


class MessageClient(GrantClient):
    def claim(self,account_id):
        account_id=str(UUID(account_id))
        return self.post(f'/v1/accounts/{account_id}/message-claim/',{'epoch':self.epoch},limit=131072)

    def acknowledge(self,account_id,job):
        account_id=str(UUID(account_id))
        return self.post(f'/v1/accounts/{account_id}/message-ack/',dict(epoch=self.epoch,
            delivery=job['delivery'],token=job['token'],outcome='PROCESSING_RECORDED',decision=job.get('decision',{})))


def observation(session,job):
    """Validate the signed-response scope; never substitute current receipt time."""
    try:
        controller=session.controller
        if (job['account_id']!=session.binding.account_id or type(job['delivery']) is not int
            or job['delivery']<1 or type(job['sequence']) is not int or job['sequence']<1
            or str(UUID(job['token']))!=job['token']
            or controller.journal.providers.get(job['chat_id'])!=job['provider']):raise ValueError
        row=job['payload']
        if set(row)!={'event_key','message_id','kind','reply_to','reply_to_chat_id','text',
                     'published_at','observed_at','edited_at','capture_mode'}:raise ValueError
        expected=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if expected!=job['digest']:raise ValueError
        def stamp(value):return datetime.fromisoformat(value) if value else None
        now=controller.clock()
        if not stamp(row['observed_at'])<=stamp(job['server_received_at'])<=now<stamp(job['lease_until']):raise ValueError
        if row['kind'] in ('delete','redact') and row['text']:raise ValueError
        if row['kind'] not in ('delete','redact') and row['published_at'] is None:raise ValueError
        if row['published_at'] and stamp(row['published_at'])>stamp(row['observed_at']):raise ValueError
        if row['edited_at'] and not stamp(row['published_at'])<=stamp(row['edited_at'])<=stamp(row['observed_at']):raise ValueError
        return MessageObservation(transport='telegram-mtproto',chat_id=job['chat_id'],message_id=row['message_id'],
            kind=MessageEventKind(row['kind'].upper()),capture_mode=CaptureMode(row['capture_mode']),
            observed_at=stamp(row['observed_at']),published_at=stamp(row['published_at']),edited_at=stamp(row['edited_at']),
            reply_to_message_id=row['reply_to'],reply_to_chat_id=row['reply_to_chat_id'],text=row['text'],
            delivery_context='HISTORY_RETRIEVAL' if row['capture_mode']=='HISTORICAL_BACKFILL' else 'TIMELINESS_UNVERIFIED',
            adapter_version='product-receipt-v1')
    except (KeyError,ValueError,TypeError,AttributeError,UnicodeError):
        raise ValueError('PRODUCT_MESSAGE_RECEIPT_INVALID') from None


def recorded_decision(controller,event):
    journal=controller.journal
    _,revision=journal.revision(event)
    row=journal.rows.get(revision)
    decision=(row or {}).get('demo_decision',{})
    key=journal.key(event)
    result=dict(revision=revision,outcome=decision.get('outcome') or
                ('SOURCE_REMOVED' if key in journal.redactions else 'NO_DECISION_RECORDED'),
                reason=decision.get('parse_reason') or '',legs=[],management=[])
    if not row:return result
    from .management_execution import read
    from trading_app.p2.shadow.inputs import fingerprint
    broker=controller.broker
    signal=controller.engine.read()['signals'].get(fingerprint(key),{})
    # A later edit of the same channel message must not inherit the original fills.
    if signal.get('revision')==revision:
        attempts=broker.read()['attempts']
        for leg in signal.get('legs',[]):
            request=leg['request']
            attempt=attempts.get(request['client_key'],{})
            evidence=dict(allocation=request['allocation'],state=attempt.get('status',leg['status']),
                          order=attempt.get('order_ticket') or 0)
            try:stamp=datetime.fromisoformat(attempt.get('attempted_at') or '')
            except (TypeError,ValueError):stamp=None
            if stamp and stamp.utcoffset() is not None:
                evidence['attempted_at']=stamp.isoformat()
            result['legs'].append(evidence)
        reported={leg['allocation'] for leg in result['legs']}
        for allocation in signal.get('unsent_allocations',[]):
            if allocation in (1,2,3) and allocation not in reported:
                conflicting=any(a['request']['signal_key']==fingerprint(key) and
                                a['request']['allocation']==allocation for a in attempts.values())
                result['legs'].append(dict(allocation=allocation,state='UNKNOWN' if conflicting else 'UNSENT',order=0))
                reported.add(allocation)
        if {leg['state'] for leg in result['legs']} == {'FILLED','UNSENT'}:
            result['reason']=signal.get('retry_rejection') or result['reason']
            result['outcome']='PARTIAL_PAIR_FILLED'
    management=read(broker)
    from . import provisional
    if (result['outcome'].startswith(('PROVISIONAL_DETAILS_','P2_')) and provisional.path(controller).exists()):
        details=provisional.read(controller)['details'].get(key,{})
        if details.get('revision')==revision:
            for item in details['operations']:
                allocation=item['operation']['allocation']
                outcome=details['outcomes'].get(item['key'],'UNCONFIRMED')
                action=management['actions'].get(item['key'],{})
                if action.get('client_key')==item['client_key'] and action.get('operation')==item['operation']:
                    if action.get('status')=='CONFIRMED':outcome='CONFIRMED'
                result['management'].append(f'TP{allocation}_PROTECTION_{outcome}')
    for saved in management['events'].values():
        if saved.get('source')==key and saved.get('revision')==revision:
            parent_stop = next((item for item in saved.get('plan', {}).get('operations', [])
                                if item.get('source_reason') == 'ADDON_PARENT'
                                and item['operation']['action'] == 'AMEND_SL'), None)
            if parent_stop:
                for target, action_key in zip(parent_stop['targets'], parent_stop['action_keys'], strict=True):
                    outcome = saved['target_outcomes'].get(action_key, 'UNCONFIRMED')
                    result['management'].append(f"TP{target['allocation']}_SL_{outcome}")
                if not parent_stop['targets']:
                    result['management'].append(parent_stop['reason'])
                continue
            result['management'].extend(saved.get('outcomes',[]))
            for item in saved.get('plan',{}).get('operations',[]):
                action_name = item['operation']['action']
                if action_name in ('AMEND_SL', 'MOVE_SL_TO_ENTRY', 'AMEND_TP', 'CLOSE'):
                    for target, action_key in zip(item['targets'], item['action_keys'], strict=True):
                        status = saved['target_outcomes'].get(action_key, 'UNCONFIRMED')
                        result['management'].append(
                            f"GROUP_{target['idea_id']}_TP{target['allocation']}_{action_name}_{status}")
                for action_key in item['action_keys']:
                    action=management['actions'].get(action_key,{})
                    if (action.get('status')=='CONFIRMED' and action.get('kind')=='CLOSE'
                            and action.get('entry_stop_decision',{}).get('crossed') is True):
                        result['management'].append('ENTRY_STOP_CROSSED_CLOSE_CONFIRMED')
    # The signed acknowledgment accepts at most 100 codes. Keep individual
    # leg identities and deduplicate repeated aggregate statuses first.
    if len(result['management']) > 100:
        codes = list(dict.fromkeys(result['management']))
        result['management'] = codes if len(codes) <= 100 else codes[:99] + ['MORE_TARGETS_IN_WORKER_JOURNAL']
    return result


def process_once(session,client):
    if not session.active:raise ValueError('PRODUCT_SESSION_NOT_ACTIVE')
    from time import monotonic
    started = monotonic()
    job=client.claim(session.binding.account_id)
    if job.get('status') in ('EMPTY','BUSY'):return {'status':job['status'],'message_processed':False}
    if job.get('status')!='CLAIMED':raise ValueError('PRODUCT_MESSAGE_RECEIPT_INVALID')
    event=observation(session,job)
    timings = getattr(session.controller, 'poll_timings', None)
    if timings is not None:
        timings.update(claim_ms=round(1000*(monotonic()-started)), gateway_received_at=job['server_received_at'],
                       gateway_claimed_at=job.get('gateway_claimed_at'))
    proposal = job.get("fallback_proposal")
    if proposal is None and session.binding.environment == "demo":
        proposal = job.get("demo_fallback")
    if proposal:
        session.deliver([event], fallback_proposal=proposal)
    else:
        session.deliver([event])
    # A lost HTTP acknowledgement can cause delivery again. The same original
    # receipt reaches the durable account journal; it cannot become a new entry.
    try:
        job['decision']=recorded_decision(session.controller,event)
    except (KeyError,TypeError,ValueError,OSError):
        # Reporting failure after dispatch must not turn a consumed message into a new attempt.
        job['decision']=dict(revision=session.controller.journal.revision(event)[1],
            outcome='DECISION_EVIDENCE_UNAVAILABLE',reason='',legs=[],management=[])
    result=client.acknowledge(session.binding.account_id,job)
    if result.get('status') not in ('PROCESSING_ACKNOWLEDGED','ALREADY_ACKNOWLEDGED'):
        raise ValueError('PRODUCT_MESSAGE_ACK_UNCONFIRMED')
    return {'status':'PROCESSING_RECORDED','delivery':job['delivery'],'broker_fill_claimed':False}
