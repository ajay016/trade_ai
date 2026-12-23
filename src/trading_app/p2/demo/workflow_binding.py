"""Read-only owned-allocation binding. No submission or controller activation."""
from copy import deepcopy
from datetime import timedelta
import json
import re

from trading_app.p2.demo.engine import confirmed
from trading_app.p2.demo.delivery import live_snapshot
from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.storage.journal import atomic_json, WriterLock

VERSION = 'workflow-binding-1'


def position_contract(position):
    return dict(position_id=int(position.identifier), ticket=int(position.ticket),
                symbol=position.symbol, side='BUY' if position.type == 0 else 'SELL',
                volume=str(number(position.volume)), entry=str(number(position.price_open)),
                sl=str(number(position.sl)), tp=str(number(position.tp)))


def finished(request, evidence):
    """Expired/cancelled LIMITs cannot require retained language context forever."""
    allowed = {'CLOSED'}
    if request.get('entry_kind') == 'LIMIT':
        allowed.update(('EXPIRED', 'CANCELED'))
    return (evidence.get('status') in allowed
            and evidence.get('history_verified') is True
            and evidence.get('client_key') == request['client_key'])


def deleted_reference(controller, workflow, request):
    prefix=f'telegram-mtproto:{workflow.chat_id}:'
    if controller.journal.providers.get(workflow.chat_id)!=workflow.provider:return None
    matches=[key for key,proof in controller.journal.redactions.items()
             if key.startswith(prefix) and key[len(prefix):].isdigit()
             and proof.get('reason')=='TELEGRAM_DELETE_NOTICE'
             and fingerprint(key)==request['signal_key']]
    if len(matches)!=1:return None
    return matches[0],matches[0][len(prefix):]


def capture(controller, workflow, *, signal_key=None):
    """Join engine requests, durable broker attempts, source rows and native evidence.

    Caller supplies an already connected controller; this does not connect, arm,
    reconcile sends or change approval. A moving snapshot is rejected as a whole.
    """
    broker=controller.broker; start=controller.clock()
    broker.source.check_identity()
    account=broker.account_key(); engine=controller.engine.read(); attempts=broker.read()['attempts']
    if (engine['account_key'] is None and engine['settings_digest']==controller.settings.digest
            and not engine['signals'] and not attempts):
        raise ValueError('P2_BINDING_NO_OWNED_ENTRY')
    if engine['account_key'] != account or engine['settings_digest'] != controller.settings.digest:
        raise ValueError('P2_BINDING_ACCOUNT_MISMATCH')
    before=broker.source.module.positions_get()
    if before is None:raise ValueError('P2_BINDING_EXPOSURE_UNKNOWN')
    positions=[position_contract(p) for p in before]; allocations=[]; closed_clients=set()
    target_aliases = None
    source_rows = None
    records = engine['signals'].values() if signal_key is None else [engine['signals'][signal_key]]
    for record in records:
        for leg in record.get('legs',[]):
            request=leg['request']; client=request['client_key']
            attempt=attempts.get(client)
            if not attempt or attempt['request']!=request:raise ValueError('P2_BINDING_NOT_OWNED')
            if (attempt.get('status') == attempt.get('evidence',{}).get('status')
                    and finished(request, attempt.get('evidence',{}))):
                if attempt['evidence']['status']=='CLOSED':closed_clients.add(client)
                continue  # A verified closed allocation cannot become open again.
            evidence=broker.evidence(request)
            # Verified closed history need not keep expired source messages alive
            # or block management of unrelated currently open allocations.
            if finished(request,evidence):
                if evidence['status']=='CLOSED':closed_clients.add(client)
                continue
            if source_rows is None:
                source_rows = {}
                for row in controller.journal.rows.values():
                    source_rows.setdefault(fingerprint(row['key']), []).append(row)
            originals = source_rows.get(request['signal_key'], [])
            deleted=deleted_reference(controller,workflow,request) if not originals else None
            if not originals and not deleted:raise ValueError('P2_BINDING_SOURCE_UNAVAILABLE')
            if originals:
                original=min(originals,key=lambda r:r['observation']['observed_at'])
                obs=original['observation']
                if original['provider_id']!=workflow.provider or obs['chat_id']!=workflow.chat_id:continue
                if record.get('context_entry'):
                    from trading_app.p2.demo.context_entry import missing_historical_contract
                    if missing_historical_contract(controller, record, original['key']):
                        # The instruction survived, but its price contract did
                        # not. Use the existing explicit-scope-only path for
                        # owned tickets. Never infer levels or a new parent.
                        deleted = original['key'], str(obs['message_id'])
            if deleted:
                source_key,mid=deleted
            else:
                idea=workflow.state['ideas'].get(str(obs['message_id']))
                if not idea or idea.get('invalidated') or idea['source_key']!=original['key']:
                    raise ValueError('P2_BINDING_SOURCE_CHANGED')
                from trading_app.p2.demo.coordinator import conflicting_revision
                if record.get('provisional_entry'):
                    from trading_app.p2.demo.provisional import verify
                    verify(controller, record)
                elif record.get('context_entry'):
                    from trading_app.p2.demo.context_entry import verify as verify_reentry
                    verify_reentry(controller,record)
                elif record.get('entry_correction'):
                    from trading_app.p2.demo.corrected_entries import verify_saved
                    corrected=verify_saved(controller,record)
                    if corrected['key']!=original['key']:raise ValueError('P2_BINDING_SOURCE_CHANGED')
                elif conflicting_revision(controller.journal,original):raise ValueError('P2_BINDING_SOURCE_CHANGED')
                source_key,mid=original['key'],str(obs['message_id'])
            item=dict(idea_id=mid,source_key=source_key,deleted_source=bool(deleted),
                      extra_group=((record.get('entry_lineage') or {}).get('role') == 'ADDON'
                                   or (record.get('provisional_entry') or {}).get('role') == 'ADD'),
                      client_key=client,allocation=request['allocation'],
                      side=request['side'],symbol=request['symbol'],state='UNRESOLVED',
                      request_digest=fingerprint(request))
            if record.get('trades_per_group') == 3 and record.get('provisional_entry'):
                if target_aliases is None:
                    from .provisional import read as read_details
                    target_aliases = {}
                    for detail in sorted(read_details(controller)['details'].values(), key=lambda v:v.get('at','')):
                        for item_plan in detail['operations']:
                            alias = item_plan['operation'].get('provider_target')
                            if alias and detail['outcomes'].get(item_plan['key']) in ('CONFIRMED', 'ALREADY_PROTECTED'):
                                target_aliases[item_plan['client_key']] = alias
                item['provider_target'] = target_aliases.get(client, request['allocation'])
            if confirmed(request,evidence):
                matches=[p for p in positions if p['position_id']==evidence.get('position_id')]
                if len(matches)!=1:raise ValueError('P2_BINDING_POSITION_MISSING')
                p=matches[0]
                # Evidence normalizes native binary residue. Compare the same
                # tick representation here without relaxing identity or volume.
                from trading_app.p2.demo.management_execution import broker_price
                raw=broker.source.module.symbol_info(request['symbol'])
                step=getattr(raw,'trade_tick_size',0) or getattr(raw,'point',0)
                if (p['side']!=request['side'] or p['symbol']!=request['symbol'] or
                    number(p['volume'])!=number(evidence['volume']) or
                    any(broker_price(p[k],step)!=number(evidence[k]) for k in ('sl','tp')) or
                    number(p['entry'])!=number(evidence['price'])):
                    raise ValueError('P2_BINDING_POSITION_CHANGED')
                opened=(evidence.get('fill') or {}).get('at')
                if not opened:raise ValueError('P2_BINDING_FILL_TIME_UNKNOWN')
                item.update(p,state='OPEN',opened_at=opened)
            elif evidence.get('status')=='CLOSED' and evidence.get('history_verified'):
                item['state']='CLOSED'
            allocations.append(item)
    after=broker.source.module.positions_get()
    if after is None or sorted(positions,key=lambda p:p['ticket'])!=sorted(
            [position_contract(p) for p in after],key=lambda p:p['ticket']):
        raise ValueError('P2_BINDING_SNAPSHOT_CHANGED')
    broker.source.check_identity()
    if account!=broker.account_key() or controller.engine.read()!=engine or broker.read()['attempts']!=attempts:
        raise ValueError('P2_BINDING_LEDGER_CHANGED')
    # Keep positive closure evidence separate from executable allocations. Absence
    # of a position alone cannot prove closure or turn a rejected entry into one.
    closed_ideas=[]
    for mid,idea in workflow.state['ideas'].items():
        group = engine['signals'].get(fingerprint(idea['source_key']), {})
        legs = group.get('legs', [])
        if (not idea.get('invalidated') and sorted(l['request']['allocation'] for l in legs)==group.get('allocations', [1, 2])
                and all(l['request']['client_key'] in closed_clients for l in legs)):
            closed_ideas.append(mid)
    return dict(account_key=account,settings_digest=controller.settings.digest,
                provider=workflow.provider,chat_id=workflow.chat_id,captured_at=start.isoformat(),
                allocations=allocations,closed_ideas=sorted(closed_ideas))


def bind(workflow, record, snapshot, settings, now, *, stop_correction=None):
    """Freeze candidates for preflight, not permission to execute them."""
    if snapshot['provider']!=workflow.provider or snapshot['chat_id']!=workflow.chat_id:
        raise ValueError('P2_BINDING_CHANNEL_MISMATCH')
    if snapshot['settings_digest']!=settings.digest:raise ValueError('P2_BINDING_SETTINGS_CHANGED')
    if not 0 <= (now-timestamp(snapshot['captured_at'])).total_seconds() <= float(settings.max_quote_age_seconds):
        raise ValueError('P2_BINDING_STALE_SNAPSHOT')
    if record not in workflow.state['events']:raise ValueError('P2_BINDING_UNKNOWN_EVENT')
    rows=snapshot['allocations']; keys=[r['client_key'] for r in rows]
    open_rows=[r for r in rows if r['state']=='OPEN']
    if (len(keys)!=len(set(keys)) or len({r['position_id'] for r in open_rows})!=len(open_rows)
            or len({(r['idea_id'],r['allocation']) for r in rows})!=len(rows)):
        raise ValueError('P2_BINDING_DUPLICATE_OWNERSHIP')
    for r in rows:
        idea=workflow.state['ideas'].get(r['idea_id'])
        if ((not r.get('deleted_source') and (not idea or idea.get('invalidated') or idea['side']!=r['side'])) or
            r['allocation'] not in (1,2,3) or r['state'] not in ('OPEN','CLOSED','UNRESOLVED')):
            raise ValueError('P2_BINDING_ALLOCATION_INVALID')
        if r['state']=='OPEN' and (r['ticket']<=0 or r['position_id']<=0 or number(r['volume'])<=0):
            raise ValueError('P2_BINDING_POSITION_INVALID')
    deadline=min(timestamp(record['received_at'])+timedelta(seconds=float(settings.max_processing_age_seconds)),
                 timestamp(record['source_at'])+timedelta(seconds=float(settings.max_signal_age_seconds)))
    node=workflow.state['nodes'].get(str(record['message_id']),{})
    blocked=None
    if not live_snapshot(dict(record, published_at=record['source_at'], observed_at=record['received_at'])):blocked='NOT_FRESH_LIVE_MESSAGE'
    elif node.get('invalidated') and stop_correction is None:blocked='SOURCE_REVISION_CHANGED'
    elif not timestamp(record['source_at'])<=timestamp(record['received_at'])<=now<deadline:blocked='MESSAGE_EXPIRED_OR_FUTURE'
    result=dict(version=VERSION,event_id=record['event_id'],message_id=record['message_id'],
                account_key=snapshot['account_key'],settings_digest=settings.digest,
                snapshot_at=snapshot['captured_at'],bound_at=now.isoformat(),deadline=deadline.isoformat(),
                execution_eligible=False,status=blocked or 'REVIEWED',operations=[])
    if blocked:return result
    # A verified price correction supplies a single link to the frozen group.
    # Do not revalidate the invalidated source node for any later messages.
    links = record['links'] if stop_correction is None else [stop_correction]
    for index,link in enumerate(links):
        op=deepcopy(link['operation']); targets=[]; reason=link['reason']
        from trading_app.p2.demo.exit_conditions import bounds
        try:exit_band=bounds(op)
        except ValueError:
            result['operations'].append(dict(index=index,operation=op,reason='INVALID_EXIT_RANGE',targets=[],action_keys=[]))
            continue
        # Claims, incomplete entries, corrections and price conditions are not
        # executable commands. The future executor must explicitly support them.
        extra_only = (op['action'] == 'CLOSE' and op['side'] in ('BUY','SELL') and (
            (op['scope'] == 'SIDE' and op.get('condition') in ('EXTRA_GROUPS_ONLY', 'EXTRA_ENTRY_REFERENCE'))
            or (op['scope'] == 'CONTEXT' and len(link['targets']) == 1
                and op.get('condition') == 'EXTRA_GROUPS_ONLY')))
        replied_extra = (op['action'] == 'MOVE_SL_TO_ENTRY' and op['scope'] == 'CONTEXT'
                         and op.get('condition') == 'REPLIED_EXTRA_ONLY'
                         and node.get('reply') is not None)
        pip_limit = op['action'] == 'AMEND_SL' and re.fullmatch(
            r'MAX_GOLD_PIPS:([1-9][0-9]{0,3}(?:-[1-9][0-9]{0,3})?)', op.get('condition') or '')
        if op['action'] not in ('CLOSE','AMEND_SL','AMEND_TP','MOVE_SL_TO_ENTRY','HOLD'):
            reason='CONTEXT_OR_DEPENDENCY_ONLY'
        elif op.get('condition') == 'PARTIAL_VOLUME_UNSPECIFIED':
            reason='PARTIAL_VOLUME_UNSPECIFIED'
        elif op.get('condition') not in (None,'CONFIRMED_TP1_CLOSE','BROKER_TP_HIT','ENTRY_REFERENCE','ENTRY_REFERENCE_AT_OR_BETTER','ENTRY_AT_OR_BETTER') and exit_band is None and not (extra_only or replied_extra or pip_limit):
            # Recognizing a conditional exit is not permission to drop its
            # trigger/tolerance. No new price or risk policy is inferred here.
            reason='PRICE_OR_ALLOCATION_CONDITION_REQUIRES_POLICY'
        elif not link['targets']:
            reason='UNRESOLVED_SOURCE_REFERENCE'
        elif set(link['targets']).issubset(snapshot.get('closed_ideas',[])):
            reason='ALREADY_CLOSED'
        else:
            candidates=[r for r in rows if r['idea_id'] in link['targets'] and
                        (not (extra_only or replied_extra) or r.get('extra_group') is True) and
                        (op['allocation']=='OPEN' or
                         (r['allocation'] != 1 if op.get('condition')=='CONFIRMED_TP1_CLOSE' else
                          r.get('provider_target', r['allocation']) == int(op['allocation']))) and
                        (op['side'] is None or r['side']==op['side'])]
            if any(r['state']=='UNRESOLVED' for r in candidates):reason='OWNERSHIP_OR_FILL_UNRESOLVED'
            elif any(timestamp(r['opened_at'])>timestamp(record['received_at']) for r in candidates if r['state']=='OPEN'):
                reason='POSITION_OPENED_AFTER_INSTRUCTION'
            else:
                targets=[deepcopy(r) for r in candidates if r['state']=='OPEN']
                reason='BOUND_FOR_PREFLIGHT' if targets else 'NO_OWNED_OPEN_ALLOCATION'
                if pip_limit:
                    # Ten channel pips per gold price unit. The explicit stop
                    # must satisfy both ends of a quoted range on every fill.
                    limit = min(map(int, pip_limit[1].split('-')))
                    if any((number(t['entry']) - number(op['price'])) *
                           (10 if t['side'] == 'BUY' else -10) > limit for t in targets):
                        reason, targets = 'PROVIDER_STOP_DISTANCE_EXCEEDED', []
        # Acceptance still uses the short processing deadline above. Only an
        # accepted price-triggered close may wait until publication + signal age;
        # immediate amendments in the same message retain the short deadline.
        conditional_close=op['action']=='CLOSE' and (exit_band is not None or op.get('condition') in ('ENTRY_AT_OR_BETTER','ENTRY_REFERENCE_AT_OR_BETTER'))
        operation_deadline=(timestamp(record['source_at'])+timedelta(seconds=float(settings.max_signal_age_seconds))
                            if conditional_close or op.get('condition') == 'BROKER_TP_HIT' else deadline)
        # Once multiple owned tickets have been bound in time, give the group
        # one processing interval for execution. Never renew it on a retry.
        group_protection = len(targets) > 1 and op['action'] in ('MOVE_SL_TO_ENTRY', 'AMEND_SL', 'AMEND_TP')
        if group_protection and op.get('condition') != 'BROKER_TP_HIT':
            operation_deadline = min(now + timedelta(seconds=float(settings.max_processing_age_seconds)),
                                     timestamp(record['source_at']) + timedelta(seconds=float(settings.max_signal_age_seconds)))
        result['operations'].append(dict(index=index,operation=op,reason=reason,source_reason=link['reason'],targets=targets,
            deadline=operation_deadline.isoformat(), group_protection=group_protection,
            action_keys=[fingerprint([snapshot['account_key'],workflow.provider,workflow.chat_id,
                                    record['message_id'],index,t['client_key']]) for t in targets]))
    return result


def freeze(path, workflow, record, snapshot, settings, now):
    """Write once per source message. Restart never adds new basket members."""
    with WriterLock(path.with_suffix('.lock')):
        binding=[snapshot['account_key'],settings.digest,workflow.provider,workflow.chat_id]
        state=json.loads(path.read_text()) if path.exists() else dict(version=VERSION,binding=binding,messages={})
        if state['version']!=VERSION or state['binding']!=binding:raise ValueError('P2_BINDING_STORE_MISMATCH')
        key=str(record['message_id'])
        if workflow.state['nodes'].get(key,{}).get('invalidated'):
            raise ValueError('P2_BINDING_SOURCE_CHANGED')
        if record.get('resolution')=='DUPLICATE_CONTENT':
            # An identical delivery has no new links. Reuse the first retained
            # interpretation instead of treating its empty link list as a change.
            record=next(r for r in workflow.state['events'] if str(r['message_id'])==key)
        # Receipt/event IDs can change on duplicate deliveries; semantic content
        # cannot silently change a frozen instruction or its target set.
        content=fingerprint([record['intent'],record['source_at'],record['links']])
        old=state['messages'].get(key)
        if old:
            if old['content']!=content:raise ValueError('P2_BINDING_INSTRUCTION_CHANGED')
            if any(not t.get('deleted_source') and workflow.state['ideas'].get(t['idea_id'],{}).get('invalidated',True)
                   for op in old['result']['operations'] for t in op['targets']):
                raise ValueError('P2_BINDING_SOURCE_CHANGED')
            return deepcopy(old['result'])
        result=bind(workflow,record,snapshot,settings,now)
        state['messages'][key]=dict(content=content,result=result)
        atomic_json(path,state)
        return result
