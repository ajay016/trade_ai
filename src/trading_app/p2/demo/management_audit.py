"""Read-only joins of retained instructions, durable intents and saved broker evidence."""
from collections import Counter
from dataclasses import asdict
from datetime import timedelta

from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.signals.management import interpret
from trading_app.p2.signals.pipeline import observation_from_row


def summarize(rows,native,engine,management,controller,*,now,retention_days,policy_active=False,phase_start=None):
    cutoff=now-timedelta(days=retention_days)
    if phase_start:cutoff=max(cutoff,timestamp(phase_start))
    if management:
        account=fingerprint([native.get('binding'),native.get('epoch')])
        if (not native or management.get('account_key')!=account or
                management.get('settings_digest')!=native.get('settings_digest') or
                (engine and (engine.get('account_key')!=account or engine.get('settings_digest')!=native.get('settings_digest')))):
            raise ValueError('P2_MANAGEMENT_AUDIT_BINDING_MISMATCH')
    # Retention/deletion comes from the current journal snapshot, never from
    # copying old reports. Message bodies and account identifiers are excluded.
    retained={k:r for k,r in rows.items() if r['observation'].get('published_at') and
              cutoff<=timestamp(r['observation']['published_at'])<=now}
    sources={r['key']:r for r in retained.values()}
    trades={fingerprint(k):r for k,r in sources.items()}
    attempts=native.get('attempts',{})
    events=management.get('events',{});actions=management.get('actions',{})
    instructions=[];event_actions={};issues=[]
    for row in sorted(retained.values(),key=lambda r:r['observation']['observed_at']):
        intent=interpret(observation_from_row(row),row['provider_id'])
        from trading_app.p2.signals.workflow import understand
        expanded=understand(observation_from_row(row),row['provider_id'])
        if intent['status']!='INTERPRETED' and expanded.status!='INTERPRETED':continue
        if expanded.status=='INTERPRETED':intent['operations']=[asdict(o) for o in expanded.operations]
        event=events.get(intent['event_id'],{});obs=row['observation'];decision=row.get('demo_decision',{})
        # Current grammar expands at most four allocation operations. This
        # reconstructs executor keys exactly, without guessing from nearby times.
        for i in range(4):event_actions[fingerprint([intent['event_id'],i])]=row
        for op in event.get('plan',{}).get('operations',[]):
            for key in op['action_keys']:event_actions[key]=row
        instructions.append(dict(revision=row['revision'],provider=row['provider_id'],
            published_at=obs['published_at'],observed_at=obs['observed_at'],capture_mode=obs['capture_mode'],
            operations=intent['operations'],decision=decision.get('outcome','NO_SAVED_CONTROLLER_DECISION'),
            decided_at=decision.get('decided_at'),link_status=event.get('status','NO_SAVED_MANAGEMENT_LINK'),
            linked_trade=fingerprint(event['linked_source']) if event.get('linked_source') in sources else None,
            workflow_outcomes=[dict(operation=op['operation']['action'],allocation=t['allocation'],
                result=event.get('target_outcomes',{}).get(k,'NOT_ATTEMPTED'))
                for op in event.get('plan',{}).get('operations',[]) for t,k in zip(op['targets'],op['action_keys'])]+[
                    dict(operation=op['operation']['action'],result=op['reason'])
                    for op in event.get('plan',{}).get('operations',[]) if not op['targets']],
            action_ids=[]))
    by_revision={x['revision']:x for x in instructions}
    visible_actions=[];hidden=0
    for key,a in sorted(actions.items(),key=lambda x:x[1]['sequence']):
        req=attempts.get(a['client_key'],{}).get('request',{})
        original=trades.get(req.get('signal_key'))
        event=event_actions.get(key)
        automatic=key==fingerprint(['TP1_TO_ENTRY',a['client_key']])
        if not original or (not automatic and event is None):hidden+=1;continue
        if not cutoff<=timestamp(a['created_at'])<=now:hidden+=1;continue
        if a.get('confirmed_at') and timestamp(a['confirmed_at'])<timestamp(a['created_at']):
            issues.append('ACTION_CONFIRMATION_BEFORE_INTENT')
        evidence=attempts[a['client_key']].get('evidence',{})
        ownership=(req.get('client_key')==a['client_key'] and evidence.get('client_key')==a['client_key'] and
                   evidence.get('position_id')==a.get('position_id') and a.get('position_id') is not None)
        if evidence.get('client_key') not in (None,a['client_key']):issues.append('ACTION_EVIDENCE_CLIENT_MISMATCH')
        if evidence.get('position_id') not in (None,a.get('position_id')):issues.append('ACTION_EVIDENCE_POSITION_MISMATCH')
        corroborated=False
        if a['kind']=='CLOSE':
            corroborated=evidence.get('status')=='CLOSED' and evidence.get('history_verified') is True
        elif evidence.get('status')=='FILLED' and a.get('protection'):
            corroborated=all(evidence.get(k) is not None and number(evidence[k])==number(a['protection'][k]) for k in ('sl','tp'))
        corroborated=bool(corroborated and ownership)
        item=dict(action_id=key,trade=req['signal_key'],allocation=req['allocation'],
            trigger='ACTUAL_TP1_TRANSITION' if automatic else 'CHANNEL_INSTRUCTION',
            instruction_revision=event['revision'] if event else None,
            operation=a['operation'],entry_stop_decision=a.get('entry_stop_decision'),
            unsent_checks=a.get('unsent_checks',[]),intent_created_at=a['created_at'],confirmed_at=a.get('confirmed_at'),
            journal_status=a['status'],broker_retcode=a.get('retcode'),
            saved_broker_status=evidence.get('status','UNAVAILABLE'),
            corroborated_in_saved_broker_snapshot=corroborated,
            broker_close_at=(evidence.get('close') or {}).get('at') if a['kind']=='CLOSE' else None)
        visible_actions.append(item)
        if event:by_revision[event['revision']]['action_ids'].append(key)
        if a['status']=='ATTEMPTED':issues.append('UNRESOLVED_MANAGEMENT_ATTEMPT')
    # Even an expired/deleted source must not hide outstanding execution risk.
    if any(a['status']=='ATTEMPTED' for a in actions.values()):issues.append('UNRESOLVED_MANAGEMENT_ATTEMPT')
    lifecycles=[]
    for key,record in engine.get('signals',{}).items():
        if key not in trades:continue
        legs={x['request']['allocation']:x['request'] for x in record.get('legs',[])}
        if 1 not in legs or len(legs)<2:continue
        first=attempts.get(legs[1]['client_key'],{}).get('evidence',{})
        for allocation, request in legs.items():
            if allocation == 1:continue
            runner=attempts.get(request['client_key'],{}).get('evidence',{})
            own_close=any(a['client_key']==legs[1]['client_key'] and a['kind']=='CLOSE' and
                          a['status']=='CONFIRMED' for a in actions.values())
            trigger=first.get('status')=='CLOSED' and first.get('history_verified') is True and (first.get('closed_by_tp') or own_close)
            entry=(runner.get('fill') or {}).get('price')
            entry_action=bool(trigger and entry is not None and any(
                a['client_key']==request['client_key'] and a['kind']=='SLTP' and a['status']=='CONFIRMED' and
                (number(a['protection']['sl'])-number(entry))*(1 if request['side']=='BUY' else -1)>=0 for a in actions.values()))
            protected=bool(trigger and runner.get('status')=='FILLED' and entry is not None and runner.get('sl') is not None and
                (number(runner['sl'])-number(entry))*(1 if request['side']=='BUY' else -1)>=0)
            status=('RUNNER_CLOSED_VERIFIED' if trigger and runner.get('status')=='CLOSED' and runner.get('history_verified') is True else
                    'RUNNER_ENTRY_STOP_VERIFIED' if protected else
                    'RUNNER_PROTECTION_NOT_VERIFIED' if trigger else 'NO_CONFIRMED_TP1_TRIGGER')
            lifecycles.append(dict(trade=key,allocation=allocation,first_status=first.get('status','UNAVAILABLE'),runner_status=runner.get('status','UNAVAILABLE'),
                first_close_at=(first.get('close') or {}).get('at'),runner_close_at=(runner.get('close') or {}).get('at'),
                entry_stop_action_confirmed=entry_action,status=status))
    missing=[]
    if not policy_active:missing.append('MANAGEMENT_POLICY_NOT_ADOPTED')
    if not visible_actions:missing.append('NO_RETAINED_MANAGEMENT_ACTIONS')
    if not any(x['status']=='RUNNER_ENTRY_STOP_VERIFIED' or x['entry_stop_action_confirmed'] for x in lifecycles):missing.append('ACTUAL_ENTRY_STOP_OBSERVATION_REQUIRED')
    if not any(x['status']=='RUNNER_CLOSED_VERIFIED' for x in lifecycles):missing.append('ACTUAL_RUNNER_CLOSE_OBSERVATION_REQUIRED')
    return dict(version='management-audit-1',generated_at=now.isoformat(),phase_started_at=phase_start,
        policy_active=policy_active,status='REVIEW_ISSUES' if issues else 'OBSERVATIONS_INCOMPLETE' if missing else 'READY_FOR_MANUAL_LIFECYCLE_REVIEW',
        instructions=instructions,actions=visible_actions,lifecycles=lifecycles,
        counts=dict(interpreted_receipts=len(instructions),visible_actions=len(visible_actions),withheld_actions=hidden,
                    journal_confirmed=sum(a['journal_status']=='CONFIRMED' for a in visible_actions),
                    corroborated_actions=sum(a['corroborated_in_saved_broker_snapshot'] for a in visible_actions)),
        decisions=dict(Counter(x['decision'] for x in instructions)),issues=sorted(set(issues)),missing_evidence=missing,
        controller_snapshot_at=controller.get('heartbeat_at'),orders_sent=0,training_fits=0,
        limits=['Saved snapshots only; no fresh broker inquiry or operational acceptance PASS.',
                'Historical instructions and later reinterpretation do not prove a missed eligible execution.',
                'Confirmation time is local verification time; broker close time is separate and may be unavailable.',
                'A confirmed amendment can differ from a later amendment/current snapshot; absence of corroboration is not proof of failure.',
                'Readiness is manual lifecycle review only; no profitability or ML training readiness conclusion.'])
