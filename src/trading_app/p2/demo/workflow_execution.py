"""Expanded management orchestration; NativeBroker remains the only sender."""
from copy import deepcopy

from trading_app.p2.demo.workflow_binding import capture, freeze
from trading_app.p2.demo.management_execution import read, path
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.management import interpret
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import WorkflowLedger
from trading_app.p2.storage.journal import atomic_json

VERSION='CONTEXT_MANAGEMENT_1'


def context(controller,row):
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
        r=w.apply(e,at)
        from trading_app.p2.demo.corrected_entries import restore_idea
        restore_idea(controller,w,r)
        restore_context(controller,w,r,records=provisional_records,details=provisional_details)
        saved=management_events.get(interpret(e,row['provider_id'])['event_id'],{})
        node=w.state['nodes'].get(str(e.message_id),{})
        # Replies inherit the original frozen ownership, never today's surviving
        # position. Edited/deleted messages cannot revive an old target alias.
        if (saved.get('workflow_version')==VERSION and saved.get('source')==source_row['key']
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
    unscoped=[link for link in record['links'] if link['reason'] in
              ('UNIQUE_SOURCE_CONTEXT','AMBIGUOUS_SOURCE_CONTEXT')]
    try:anchor=latest(controller,row)
    except ValueError:anchor=None
    node=w.state['nodes'].get(str(anchor['observation']['message_id']),{}) if anchor else {}
    targets=node.get('targets',[])
    # Apply the barrier even with only one old idea. A rejected newer short call
    # has no owned idea, so source-only resolution could otherwise close the old one.
    for link in unscoped:
        candidates=link.get('candidates',link.get('targets',[]))
        if (not node.get('invalidated') and len(targets)==1 and targets[0] in opened
                and targets[0] in candidates):
            link.update(targets=targets[:],reason='OWNED_LATEST_ENTRY_CONTEXT')
        else:
            link.update(targets=[],reason='LATEST_ENTRY_NOT_OPEN_OR_OWNED')



def process(controller,row):
    broker=controller.broker;event=observation_from_row(row)
    event_key=interpret(event,row['provider_id'])['event_id']
    state=read(broker)
    # Existing events, including partially executed ones, are never resubmitted.
    # Native refresh resolves ATTEMPTED actions by broker evidence only.
    if event_key in state['events']:return 'MANAGEMENT_DUPLICATE'
    w,record=context(controller,row);snapshot=capture(controller,w)
    qualify_unscoped(w,record,snapshot,controller,row)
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
    plan=freeze(binding_path,w,record,snapshot,controller.settings,controller.clock())
    clients=[t['client_key'] for op in plan['operations'] if op['operation']['action']!='HOLD' for t in op['targets']]
    if len(clients)!=len(set(clients)):
        raise ValueError('P2_WORKFLOW_CONFLICTING_TARGET_ACTIONS')
    targets={t['idea_id'] for op in plan['operations'] for t in op['targets']}
    state['events'][event_key]=dict(source=row['key'],revision=row['revision'],workflow_version=VERSION,
        linked_source=w.state['ideas'][next(iter(targets))]['source_key'] if len(targets)==1 else None,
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
                controller.guard()
                if controller.clock()>=timestamp(deadline):raise ValueError('P2_MANAGEMENT_EXPIRED')
                request=broker.read()['attempts'][target['client_key']]['request']
                if fingerprint(request)!=target['request_digest']:raise ValueError('P2_BINDING_REQUEST_CHANGED')
                op=item['operation']
                if op['action']=='HOLD':outcome='HOLD_RECORDED'
                elif op.get('condition')=='CONFIRMED_TP1_CLOSE' and not first_closed(broker,request):
                    outcome='WAITING_CONFIRMED_TP1_CLOSE'
                else:
                    evidence=broker.evidence(request)
                    if evidence.get('status')=='CLOSED' and evidence.get('history_verified'):
                        outcome='ALREADY_CLOSED'
                    else:
                        operation=dict(action=op['action'],allocation=target['allocation'],
                                       expected_position={k:target[k] for k in ('position_id','ticket','volume','entry')})
                        if op.get('price') is not None:operation['price']=op['price']
                        band=bounds(op)
                        if band:operation['exit_range']=list(band)
                        if op.get('condition')=='ENTRY_AT_OR_BETTER':operation['exit_at_entry']=True
                        outcome=broker.manage(request,operation,key,deadline)
                record_outcome(broker,event_key,key,outcome)
            except Exception as error:
                from trading_app.services.p2_demo_shadow import safe_code
                record_outcome(broker,event_key,key,safe_code(error))
                # An uncertain send stops the basket; a deterministic preflight
                # rejection can leave independent members processable.
                if broker.engine_path.with_suffix('.stop').exists() or not isinstance(error,ValueError):raise
    state=read(broker);saved=state['events'][event_key]
    outcomes=list(saved['target_outcomes'].values())
    blocks=[op['reason'] for op in plan['operations'] if not op['targets']]
    saved['outcomes']=outcomes+blocks
    saved['status']='PROCESSED' if outcomes and all(x in SUCCESS for x in outcomes) and not blocks else 'PARTIAL_OR_BLOCKED'
    if any(x in WAITING_CODES for x in outcomes) and all(x in SUCCESS or x in WAITING_CODES for x in outcomes) and not blocks:
        saved['status']='WAITING_PRICE'
    atomic_json(path(broker),state)
    return 'MANAGEMENT_'+saved['status']


def poll_conditions(controller):
    """Revisit only unsent price triggers, in the same session/original deadline."""
    from trading_app.p2.demo.exit_conditions import WAITING_CODES
    from trading_app.p2.signals.management import conflicting_management_revision
    broker=controller.broker
    for event_key,saved in list(read(broker)['events'].items()):
        if saved.get('workflow_version')!=VERSION or not any(x in WAITING_CODES for x in saved.get('target_outcomes',{}).values()):continue
        row=controller.journal.rows.get(saved['revision'])
        reason=None
        if saved.get('session_started_at')!=controller.started_at.isoformat():reason='CONDITIONAL_EXIT_RESTART_REVIEW_REQUIRED'
        elif row is None or conflicting_management_revision(controller.journal,row):reason='CONDITIONAL_EXIT_SOURCE_CHANGED'
        else:
            w,_=context(controller,row)
            targets={t['idea_id'] for item in saved['plan']['operations'] for t in item['targets']}
            # New receipts can revise/remove the referenced initial signal after
            # the command was frozen. Never retarget or ignore that invalidation.
            originals=[r for r in controller.journal.rows.values() if r['provider_id']==row['provider_id']
                       and r['observation']['chat_id']==w.chat_id and str(r['observation']['message_id']) in targets]
            if (any(w.state['ideas'].get(t,{}).get('invalidated',True) for t in targets)
                    or any(conflicting_management_revision(controller.journal,r) for r in originals)):
                reason='CONDITIONAL_EXIT_TRADE_SOURCE_CHANGED'
        if reason:
            state=read(broker)
            for key,value in state['events'][event_key]['target_outcomes'].items():
                if value in WAITING_CODES:state['events'][event_key]['target_outcomes'][key]=reason
            reconcile_events(state);atomic_json(path(broker),state);continue
        controller.guard();controller.arm()
        try:execute_plan(controller,event_key,only_waiting=True)
        finally:broker.permit=None


SUCCESS={'CONFIRMED','SUPERSEDED_CLOSED','ALREADY_PROTECTED','ALREADY_CLOSED','HOLD_RECORDED'}


def first_closed(broker,request):
    attempts=broker.read()['attempts']
    first=[a['request'] for a in attempts.values() if a['request']['signal_key']==request['signal_key'] and a['request']['allocation']==1]
    if len(first)!=1:return False
    e=broker.evidence(first[0])
    early=any(a['client_key']==first[0]['client_key'] and a['kind']=='CLOSE' and a['status']=='CONFIRMED' for a in read(broker)['actions'].values())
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
                if action and event['target_outcomes'].get(key)!=action['status']:
                    event['target_outcomes'][key]=action['status'];changed=True
        outcomes=event['target_outcomes']
        expected=[key for op in event['plan']['operations'] for key in op['action_keys']]
        status=('PROCESSED' if expected and all(outcomes.get(k) in SUCCESS for k in expected)
                and all(op['targets'] for op in event['plan']['operations']) else 'PARTIAL_OR_BLOCKED')
        from trading_app.p2.demo.exit_conditions import WAITING_CODES
        if (any(outcomes.get(k) in WAITING_CODES for k in expected)
                and all(outcomes.get(k) in SUCCESS or outcomes.get(k) in WAITING_CODES for k in expected)
                and all(op['targets'] for op in event['plan']['operations'])):status='WAITING_PRICE'
        if event['status']!=status:event['status']=status;changed=True
        updated=[outcomes.get(k,'NOT_ATTEMPTED') for k in expected]+[
            op['reason'] for op in event['plan']['operations'] if not op['targets']]
        if event.get('outcomes')!=updated:event['outcomes']=updated;changed=True
    return changed
