"""Expanded management orchestration; NativeBroker remains the only sender."""
from copy import deepcopy

from trading_app.p2.demo.workflow_binding import capture, freeze
from trading_app.p2.demo.management_execution import read, path
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.management import management_event_id
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import WorkflowLedger
from trading_app.p2.storage.journal import atomic_json

VERSION='CONTEXT_MANAGEMENT_1'


def context(controller,row,*,reviewed_intent=None):
    """Reconstruct retained context only; never replay its commands as orders."""
    event=observation_from_row(row); w=WorkflowLedger(row['provider_id'],event.chat_id)
    decision_source_at=max(event.published_at,event.edited_at or event.published_at)
    entries=[]
    for r in controller.journal.rows.values():
        e=observation_from_row(r)
        if (r['provider_id']!=row['provider_id'] or e.chat_id!=event.chat_id or
                e.observed_at>event.observed_at or not e.published_at or
                e.published_at>decision_source_at):continue
        # Backfill can supply context, never its missing pre-edit wording.
        at=max(e.published_at,e.edited_at or e.published_at)
        if at>decision_source_at:continue
        entries.append((at,e.message_id,e.observed_at,e,r))
    result=None
    from trading_app.p2.demo.provisional import restore_context, read as read_provisional
    # Rebuild one causal message against one durable snapshot, rather than reading
    # both ledgers for every historical message in its context.
    provisional_records=controller.engine.read()['signals']
    provisional_details=read_provisional(controller)['details']
    management_events=read(controller.broker)['events']
    for at,_,__,e,source_row in sorted(entries,key=lambda x:x[:3]):
        r=w.apply(e,at,reviewed_intent=reviewed_intent if source_row['revision']==row['revision'] else None)
        if r is None:  # An identical observation already supplied its causal record.
            continue
        from trading_app.p2.demo.corrected_entries import restore_idea
        restore_idea(controller,w,r)
        restore_context(controller,w,r,records=provisional_records,details=provisional_details,
                        source_revision=source_row['revision'])
        saved=management_events.get(management_event_id(e),{})
        node=w.state['nodes'].get(str(e.message_id),{})
        # Replies inherit the original frozen ownership, never today's surviving
        # position. Edited/deleted messages cannot revive an old target alias.
        # A compound stop-and-add has two distinct groups: the protected parent
        # and the resulting entry. Replies to the entry must keep the owned
        # child (or no target if the addition failed), as restored above.
        entry_boundary = any(o['action'] in ('PRECURSOR','ADD','HEDGE') and o.get('side') in ('BUY','SELL')
                             for o in r['intent']['operations'])
        if (not entry_boundary and saved.get('workflow_version')==VERSION and saved.get('source')==source_row['key']
                and saved.get('revision')==source_row['revision'] and node and not node.get('invalidated')):
            targets=sorted({t['idea_id'] for op in saved['plan']['operations'] for t in op['targets']})
            if targets and all(t in w.state['ideas'] and not w.state['ideas'][t].get('invalidated') for t in targets):
                node['targets']=targets
        if e==event:result=r
    if result is None:raise ValueError('P2_WORKFLOW_CONTEXT_UNAVAILABLE')
    return w,result


def qualify_unscoped(w,record,snapshot,controller,row):
    """Resolve the latest causal entry anchor, never the last surviving position."""
    from trading_app.p2.demo.entry_context import latest
    opened={r['idea_id'] for r in snapshot['allocations'] if r['state']=='OPEN'}
    closed=set(snapshot.get('closed_ideas',[]))
    unscoped=[link for link in record['links'] if link['reason'] in
              ('UNIQUE_SOURCE_CONTEXT','AMBIGUOUS_SOURCE_CONTEXT')]
    try:anchor=latest(controller,row)
    except ValueError:anchor=None
    node=w.state['nodes'].get(str(anchor['observation']['message_id']),{}) if anchor else {}
    targets=node.get('targets',[])
    prefix=f'telegram-mtproto:{w.chat_id}:'
    executed=controller.engine.read()['signals']
    # A deleted newer entry remains a chronology barrier even after its tickets
    # close. Do not make an older survivor the implicit "latest trade".
    deleted_barrier=any(key.startswith(prefix) and key[len(prefix):].isdigit()
        and proof.get('reason')=='TELEGRAM_DELETE_NOTICE' and fingerprint(key) in executed
        and (anchor is None or int(key[len(prefix):])>anchor['observation']['message_id'])
        and int(key[len(prefix):])<row['observation']['message_id']
        for key,proof in controller.journal.redactions.items())
    # Apply the barrier even with only one old idea. A rejected newer short call
    # has no owned idea, so source-only resolution could otherwise close the old one.
    for link in unscoped:
        candidates=link.get('candidates',link.get('targets',[]))
        if (not deleted_barrier and not node.get('invalidated') and len(targets)==1 and targets[0] in opened|closed
                and targets[0] in candidates):
            link.update(targets=targets[:],reason='OWNED_LATEST_ENTRY_ALREADY_CLOSED' if targets[0] in closed else 'OWNED_LATEST_ENTRY_CONTEXT')
        else:
            link.update(targets=[],reason='LATEST_ENTRY_NOT_OPEN_OR_OWNED')


def qualify_deleted(w,record,snapshot,row):
    """Fresh explicit scope may manage owned tickets whose source was deleted.

    Never add deleted ideas to language context: doing so could invent a parent
    for a new EXTRA or make an unscoped close select an old surviving position.
    """
    obs=row['observation'];reply=obs.get('reply_to_message_id')
    if obs.get('reply_to_chat_id') not in (None,w.chat_id):return
    deleted={a['idea_id']:a for a in snapshot['allocations'] if a.get('deleted_source')}
    target=None
    if reply is not None:
        key=str(reply);visited=set()
        for _ in range(8):
            if key in visited:break
            visited.add(key)
            if key in deleted:target=key;break
            node=w.state['nodes'].get(key,{})
            if node.get('invalidated'):break
            alias = node.get('confirmed_detail_target')
            if alias in deleted and deleted[alias]['source_key'] == f'telegram-mtproto:{w.chat_id}:{alias}':
                target = alias
                break
            if node.get('reply') is None:break
            key=str(node['reply'])
    for link in record['links']:
        op=link['operation']
        if op.get('condition')=='FIRST_ENTRY_AT_OR_BETTER':continue
        if op['action'] not in ('CLOSE','AMEND_SL','AMEND_TP','MOVE_SL_TO_ENTRY','HOLD'):continue
        if op.get('condition') in ('ENTRY_REFERENCE','ENTRY_REFERENCE_AT_OR_BETTER','EXTRA_ENTRY_REFERENCE'):continue  # Removed advertised entry is not recoverable.
        if target and op.get('side') in (None,deleted[target]['side']):
            link.update(targets=[target],reason='EXACT_OWNED_DELETED_REFERENCE')
        elif reply is None and op['scope'] in ('BASKET','SIDE'):
            targets=[mid for mid,a in deleted.items() if op.get('side') in (None,a['side'])]
            link.update(targets=sorted(set(link['targets'])|set(targets)),reason='EXPLICIT_OWNED_SCOPE')



def process(controller,row,*,stop_parent=None,reviewed_intent=None,workflow_context=None,stop_edit=False):
    broker=controller.broker;event=observation_from_row(row)
    event_key=management_event_id(event)
    state=read(broker)
    # Existing events, including partially executed ones, are never resubmitted.
    # Native refresh resolves ATTEMPTED actions by broker evidence only.
    if event_key in state['events']:return 'MANAGEMENT_DUPLICATE'
    if reviewed_intent is not None and controller.clock() >= controller.reviewed_fallback[1]:
        raise ValueError("P2_FALLBACK_EXPIRED")
    w,record = workflow_context if workflow_context is not None else context(controller,row,reviewed_intent=reviewed_intent)
    snapshot=capture(controller,w)
    qualify_unscoped(w,record,snapshot,controller,row)
    qualify_deleted(w,record,snapshot,row)
    from trading_app.p2.demo.ordinal_targets import qualify
    qualify(controller,w,record,snapshot,row)
    if stop_parent is not None:
        # Use the same already-resolved parent for protection and the add-on.
        # freeze() still checks ownership, receipt time and each open allocation.
        parents = [key for key, idea in w.state['ideas'].items()
                   if not idea.get('invalidated') and fingerprint(idea['source_key']) == stop_parent]
        if len(parents) != 1:
            raise ValueError('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
        for link in record['links']:
            if link['operation']['action'] == 'AMEND_SL':
                if link['targets'] != parents:
                    raise ValueError('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
                link['reason'] = 'ADDON_PARENT'
    # A numeric correction may amend only an unambiguous prior SL directive.
    # Its receipt is a new decision time; neither the old price nor old action
    # is rewritten. Missing/multiple references stay non-executable.
    for link in record['links']:
        if link['reason']=='ALLOCATION_FRAGMENT_REFERENCE':
            previous=[e for e in w.state['events'] if e['message_id']==link['prior_message_id']]
            if len(previous)==1:
                prior_record=previous[0]
                from trading_app.p2.demo.delivery import live_snapshot
                from datetime import timedelta
                deadline=min(timestamp(prior_record['source_at'])+timedelta(seconds=float(controller.settings.max_signal_age_seconds)),
                             timestamp(prior_record['received_at'])+timedelta(seconds=float(controller.settings.max_processing_age_seconds)))
                # Both halves must have been seen live in this session. Backfill
                # and restart cannot revive an old incomplete close instruction.
                if (live_snapshot(dict(prior_record,published_at=prior_record['source_at'],observed_at=prior_record['received_at']))
                        and timestamp(prior_record['received_at'])>=controller.started_at
                        and controller.clock()<deadline):
                    prior_row=next((r for r in controller.journal.rows.values()
                        if r['provider_id']==row['provider_id'] and r['observation']['chat_id']==w.chat_id
                        and r['observation']['message_id']==prior_record['message_id']),None)
                    if prior_row:qualify_unscoped(w,prior_record,snapshot,controller,prior_row)
                    prior=[l for l in prior_record['links'] if l['operation'].get('condition')=='ALLOCATION_UNSPECIFIED']
                    if len(prior)==1 and prior[0]['targets']:
                        link['targets']=prior[0]['targets']
                        link['operation'].update(action='CLOSE',condition=None)
            continue
        if link['operation']['action']!='CORRECTION' or link['reason']!='CORRECTION_REFERENCE':continue
        previous=[e for e in w.state['events'] if e['message_id']==link['prior_message_id']]
        if len(previous)!=1:continue
        prior=[l for l in previous[0]['links'] if l['operation']['action']=='AMEND_SL']
        if len(prior)==1 and link['targets']:
            corrected=deepcopy(prior[0]['operation']);corrected['price']=link['operation']['price']
            link['operation']=corrected
    binding_path=broker.path.with_name(broker.path.stem+'.workflow-'+fingerprint([w.provider,w.chat_id])[:16]+'.json')
    if stop_edit:
        from .stop_revisions import correction_plan
        plan=correction_plan(controller,row,w,record,snapshot,state,event_key,VERSION)
    else:
        plan=freeze(binding_path,w,record,snapshot,controller.settings,controller.clock())
    if reviewed_intent is not None:
        cutoff = controller.reviewed_fallback[1]
        plan['deadline'] = min(timestamp(plan['deadline']), cutoff).isoformat()
        for item in plan['operations']:
            item['deadline'] = min(timestamp(item['deadline']), cutoff).isoformat()
    # New policy is stamped only on newly accepted messages. Loading an upgrade
    # must never reinterpret an old persisted instruction as a market close.
    from .entry_stop_recovery import POLICY as ENTRY_STOP_POLICY
    for item in plan['operations']:
        if item['operation']['action']=='MOVE_SL_TO_ENTRY':
            item['operation']['entry_stop_policy']=ENTRY_STOP_POLICY
    by_client={}
    for item in plan['operations']:
        if item['operation']['action']=='HOLD':continue
        for target in item['targets']:by_client.setdefault(target['client_key'],[]).append(item['operation'])
    for operations in by_client.values():
        # Only the reviewed protect-now/close-in-entry-band pair may share a
        # target. Arbitrary conflicting immediate amendments still reject.
        compound=(len(operations)==2 and operations[0]['action']=='AMEND_SL'
            and operations[1]['action']=='CLOSE'
            and (operations[1].get('condition') or '').startswith('ENTRY_EXIT_RANGE:'))
        if len(operations)>1 and not compound:
            raise ValueError('P2_WORKFLOW_CONFLICTING_TARGET_ACTIONS')
    targets={t['idea_id'] for op in plan['operations'] for t in op['targets']}
    state['events'][event_key]=dict(source=row['key'],revision=row['revision'],workflow_version=VERSION,
        linked_source=next((a['source_key'] for a in snapshot['allocations'] if a['idea_id'] in targets),None) if len(targets)==1 else None,
        status='PREPARED',at=controller.clock().isoformat(),session_started_at=controller.started_at.isoformat(),
        plan=plan,target_outcomes={},outcomes=[])
    # A later resolved management directive supersedes an unsent price trigger
    # for the same allocation. Never add newly opened positions to an old band.
    from trading_app.p2.demo.exit_conditions import WAITING_CODES
    new_clients={t['client_key'] for item in plan['operations'] for t in item['targets']}
    for old_key,old in state['events'].items():
        if old_key==event_key or old.get('workflow_version')!=VERSION:continue
        for item in old['plan']['operations']:
            for target,key in zip(item['targets'],item['action_keys']):
                if target['client_key'] in new_clients and old['target_outcomes'].get(key) in WAITING_CODES:
                    old['target_outcomes'][key]='SUPERSEDED_BY_NEW_INSTRUCTION'
    reconcile_events(state)
    atomic_json(path(broker),state)
    return execute_plan(controller,event_key)


def execute_plan(controller,event_key,*,only_waiting=False):
    broker=controller.broker
    state=read(broker);saved=state['events'][event_key];plan=saved['plan']
    from trading_app.p2.demo.exit_conditions import WAITING_CODES,bounds
    for item in plan['operations']:
        # Old persisted plans keep their original expiry; upgrades must not
        # revive previously accepted or expired instructions.
        deadline=item.get('deadline',plan['deadline'])
        for target,key in zip(item['targets'],item['action_keys']):
            if only_waiting and saved['target_outcomes'].get(key) not in WAITING_CODES:continue
            try:
                controller.guard(require_entry_proof=False)
                if controller.clock()>=timestamp(deadline):raise ValueError('P2_MANAGEMENT_EXPIRED')
                request=broker.read()['attempts'][target['client_key']]['request']
                if fingerprint(request)!=target['request_digest']:raise ValueError('P2_BINDING_REQUEST_CHANGED')
                op=item['operation']
                if op['action']=='HOLD':outcome='HOLD_RECORDED'
                elif op.get('condition') == 'BROKER_TP_HIT' and not group_tp_hit(broker, request):
                    outcome = 'WAITING_BROKER_TP_HIT'
                elif op.get('condition')=='CONFIRMED_TP1_CLOSE' and not first_closed(broker,request):
                    outcome='WAITING_CONFIRMED_TP1_CLOSE'
                else:
                    evidence=broker.evidence(request)
                    if evidence.get('status')=='CLOSED' and evidence.get('history_verified'):
                        outcome='ALREADY_CLOSED'
                    else:
                        operation=dict(action=op['action'],allocation=target['allocation'],
                                       expected_position={k:target[k] for k in ('position_id','ticket','volume','entry')})
                        if plan.get('corrects_event'):
                            operation['prior_protection'] = target['prior_protection']
                        if op.get('entry_stop_policy'):
                            operation['entry_stop_policy']=op['entry_stop_policy']
                        if op.get('price') is not None:operation['price']=op['price']
                        band=bounds(op)
                        if band:operation['exit_range']=list(band)
                        if (op.get('condition') in ('ENTRY_AT_OR_BETTER','ENTRY_REFERENCE_AT_OR_BETTER')
                                or (op.get('condition') or '').startswith('ENTRY_EXIT_RANGE:')):
                            operation['exit_at_entry']=True
                        outcome=broker.manage(request,operation,key,deadline)
                record_outcome(broker,event_key,key,outcome)
            except Exception as error:
                from trading_app.services.p2_demo_shadow import safe_code
                from .management_execution import ManagementPreflightRejected
                code = safe_code(error)
                if (item.get('group_protection') and isinstance(error, ManagementPreflightRejected)
                        and code == 'P2_MANAGEMENT_QUOTE_STALE' and controller.clock() < timestamp(deadline)):
                    code = 'P2_MANAGEMENT_WAITING_QUOTE'
                record_outcome(broker,event_key,key,code)
                # An uncertain send stops the basket; a deterministic preflight
                # rejection can leave independent members processable.
                if broker.engine_path.with_suffix('.stop').exists() or not isinstance(error,ValueError):raise
    state=read(broker);saved=state['events'][event_key]
    outcomes=list(saved['target_outcomes'].values())
    annotations=[op['reason'] for op in plan['operations'] if not op['targets']]
    blocks=blocking_operations(plan)
    saved['outcomes']=outcomes+annotations
    completed=outcomes+[x for x in annotations if x=='ALREADY_CLOSED']
    saved['status']='PROCESSED' if completed and all(x in SUCCESS for x in completed) and not blocks else 'PARTIAL_OR_BLOCKED'
    if any(x in WAITING_CODES for x in outcomes) and all(x in SUCCESS or x in WAITING_CODES for x in outcomes) and not blocks:
        saved['status']='WAITING_PRICE'
    atomic_json(path(broker),state)
    return 'MANAGEMENT_'+saved['status']


def poll_conditions(controller):
    """Revisit price triggers and proven SLTP rejections within their original deadline."""
    from trading_app.p2.demo.exit_conditions import WAITING_CODES
    from trading_app.p2.signals.management import conflicting_management_revision
    broker=controller.broker
    for event_key,saved in list(read(broker)['events'].items()):
        if saved.get('workflow_version')!=VERSION or not any(x in WAITING_CODES for x in saved.get('target_outcomes',{}).values()):continue
        row=controller.journal.rows.get(saved['revision'])
        reason=None
        if saved.get('session_started_at')!=controller.started_at.isoformat():reason='CONDITIONAL_EXIT_RESTART_REVIEW_REQUIRED'
        elif row is None or conflicting_management_revision(
                controller.journal,row,verified_stop_history=saved['plan'].get('verified_stop_history',())):
            reason='CONDITIONAL_EXIT_SOURCE_CHANGED'
        else:
            w,_=context(controller,row)
            targets={t['idea_id'] for item in saved['plan']['operations'] for t in item['targets']}
            # New receipts can revise/remove the referenced initial signal after
            # the command was frozen. Never retarget or ignore that invalidation.
            originals=[r for r in controller.journal.rows.values() if r['provider_id']==row['provider_id']
                       and r['observation']['chat_id']==w.chat_id and str(r['observation']['message_id']) in targets]
            deleted_targets={t['idea_id'] for item in saved['plan']['operations'] for t in item['targets']
                             if t.get('deleted_source') and controller.journal.redactions.get(t['source_key'],{}).get('reason')=='TELEGRAM_DELETE_NOTICE'}
            if (any(w.state['ideas'].get(t,{}).get('invalidated',True) for t in targets-deleted_targets)
                    or any(conflicting_management_revision(controller.journal,r) for r in originals)):
                reason='CONDITIONAL_EXIT_TRADE_SOURCE_CHANGED'
        if reason:
            state=read(broker)
            for key,value in state['events'][event_key]['target_outcomes'].items():
                if value in WAITING_CODES:state['events'][event_key]['target_outcomes'][key]=reason
            reconcile_events(state);atomic_json(path(broker),state);continue
        controller.guard(require_entry_proof=False);controller.arm(require_entry_proof=False)
        try:execute_plan(controller,event_key,only_waiting=True)
        finally:broker.permit=None


SUCCESS={'CONFIRMED','SUPERSEDED_CLOSED','ALREADY_PROTECTED','ALREADY_CLOSED','HOLD_RECORDED'}


def blocking_operations(plan):
    """Claims/size annotations cannot turn a confirmed amendment into a failure.

    Preserve their outcomes for review. Unexecuted entries, conditions, unknown
    targets and real broker rejections remain blocking; this changes reporting only.
    """
    return [op for op in plan['operations'] if not op['targets'] and op['reason']!='ALREADY_CLOSED' and not (
        op['reason']=='CONTEXT_OR_DEPENDENCY_ONLY' and op['operation']['action'] in ('CLAIM','SIZE'))]


def group_tp_hit(broker, request):
    for attempt in broker.read()['attempts'].values():
        leg = attempt['request']
        if leg['signal_key'] != request['signal_key']:
            continue
        evidence = broker.evidence(leg)
        if evidence.get('status') == 'CLOSED' and evidence.get('history_verified') and evidence.get('closed_by_tp'):
            return True
    return False


def first_closed(broker,request):
    attempts=broker.read()['attempts']
    first=[a['request'] for a in attempts.values() if a['request']['signal_key']==request['signal_key'] and a['request']['allocation']==1]
    if len(first)!=1:return False
    e=broker.evidence(first[0])
    from .management_execution import confirmed_early_close
    early=confirmed_early_close(read(broker), e)
    return e.get('status')=='CLOSED' and e.get('history_verified') is True and (e.get('closed_by_tp') or early)


def record_outcome(broker,event,key,outcome):
    state=read(broker);state['events'][event]['target_outcomes'][key]=outcome
    state['events'][event]['status']='PARTIAL_OR_PENDING'
    atomic_json(path(broker),state)


def reconcile_events(state):
    """Refresh per-target reporting after crash/lost acknowledgement; never send."""
    changed=False
    for event in state['events'].values():
        if event.get('workflow_version')!=VERSION:continue
        for op in event['plan']['operations']:
            for key in op['action_keys']:
                action=state['actions'].get(key)
                if action and action['status'] == 'NOT_SENT_QUOTE_STALE' and op.get('group_protection'):
                    # Preserve the heartbeat's wait, expiry or supersession decision.
                    if event['target_outcomes'].get(key) not in (None, 'ATTEMPTED', 'NOT_SENT_QUOTE_STALE'):
                        continue
                # Expiry/source invalidation must not be undone by read-only
                # reconciliation of a still-persisted rejected amendment.
                if (action and action['status'] in ('RETRY_PENDING','P2_MANAGEMENT_WAITING_GRANT')
                        and event['target_outcomes'].get(key) not in
                        (None,'ATTEMPTED','RETRY_PENDING','P2_MANAGEMENT_WAITING_GRANT')):continue
                if action and event['target_outcomes'].get(key)!=action['status']:
                    event['target_outcomes'][key]=action['status'];changed=True
        outcomes=event['target_outcomes']
        expected=[key for op in event['plan']['operations'] for key in op['action_keys']]
        closed=any(op['reason']=='ALREADY_CLOSED' for op in event['plan']['operations'])
        status=('PROCESSED' if (expected or closed) and all(outcomes.get(k) in SUCCESS for k in expected)
                and not blocking_operations(event['plan']) else 'PARTIAL_OR_BLOCKED')
        from trading_app.p2.demo.exit_conditions import WAITING_CODES
        if (any(outcomes.get(k) in WAITING_CODES for k in expected)
                and all(outcomes.get(k) in SUCCESS or outcomes.get(k) in WAITING_CODES for k in expected)
                and not blocking_operations(event['plan'])):status='WAITING_PRICE'
        if event['status']!=status:event['status']=status;changed=True
        updated=[outcomes.get(k,'NOT_ATTEMPTED') for k in expected]+[
            op['reason'] for op in event['plan']['operations'] if not op['targets']]
        if event.get('outcomes')!=updated:event['outcomes']=updated;changed=True
    return changed
