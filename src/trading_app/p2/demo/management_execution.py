"""Deterministic management journal and native preflight; submission stays in NativeBroker."""
import json
from decimal import Decimal
from math import ulp

from trading_app.p2.shadow.inputs import number, timestamp, fingerprint
from trading_app.p2.storage.journal import atomic_json, WriterLock
from trading_app.p2.demo.equity_stop import POLICY as EQUITY_STOP, management_stop

POLICY='CHANNEL_MANAGEMENT_V1'


class ManagementPreflightRejected(ValueError):
    """Known-unsent rejection, including a durably cancelled pre-send intent."""
    native_send_attempted = False


class ManagementPositionClosed(ManagementPreflightRejected):
    """Exact broker history proves the target closed before this send."""


UNSENT_RUNNER_REJECTIONS = frozenset((
    'P2_MANAGEMENT_STOP_DISTANCE', 'P2_MANAGEMENT_FROZEN',
    'P2_MANAGEMENT_CHECK_REJECTED', 'P2_MANAGEMENT_PRICE_STEP',
    'P2_MANAGEMENT_EXPIRED', 'P2_MANAGEMENT_QUOTE_STALE', 'PRODUCT_GRANT_UNAVAILABLE',
))


def check_send_time(broker, deadline, quote_at=None):
    """Known-unsent timing failure; never use this exception after order_send."""
    now = broker.clock()
    if now >= timestamp(deadline):
        raise ManagementPreflightRejected('P2_MANAGEMENT_EXPIRED')
    if quote_at is not None and not 0 <= (now-timestamp(quote_at)).total_seconds() <= float(broker.settings.max_quote_age_seconds):
        raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE')


def broker_price(value, step):
    """Remove binary float residue, never round a materially off-grid price.

    Only native broker prices use this tolerance. Explicit channel amendments
    still pass the exact tick check below; this is not a risk/price allowance.
    """
    price=number(value,positive=True);step=number(step,positive=True)
    aligned=(price/step).to_integral_value()*step
    tolerance=min(Decimal(str(ulp(float(price))))*4,step*Decimal('0.000001'))
    if abs(price-aligned)>tolerance:raise ValueError('P2_MANAGEMENT_PRICE_STEP')
    return aligned


def path(broker):
    return broker.path.with_suffix('.management.json')


def read(broker):
    state=json.loads(path(broker).read_text()) if path(broker).exists() else dict(
        account_key=broker.account_key(),settings_digest=broker.settings.digest,actions={},events={})
    if state['account_key']!=broker.account_key() or state['settings_digest']!=broker.settings.digest:
        raise ValueError('P2_MANAGEMENT_BINDING_CHANGED')
    return state


def protection(broker,request):
    result={k:request[k] for k in ('sl','tp')}
    for action in sorted(read(broker)['actions'].values(),key=lambda a:a['sequence']):
        if action['client_key']==request['client_key'] and action['status']=='CONFIRMED' and action['kind']=='SLTP':
            result.update(action['protection'])
    return result


def owned_position(broker,request,evidence):
    positions=broker.source.module.positions_get()
    if positions is None:raise ValueError('P2_MANAGEMENT_EXPOSURE_UNKNOWN')
    found=[p for p in positions if p.identifier==evidence.get('position_id')]
    if (not found and evidence.get('status')=='CLOSED' and evidence.get('history_verified') is True
            and evidence.get('client_key')==request['client_key']):
        raise ManagementPositionClosed('P2_MANAGEMENT_TARGET_CLOSED_BEFORE_SEND')
    if len(found)!=1:raise ValueError('P2_MANAGEMENT_POSITION_NOT_OPEN')
    p=found[0];m=broker.source.module
    from .partial_reduction import volume_confirmed
    if (not volume_confirmed(request,evidence) or p.ticket<=0 or p.symbol!=request['symbol'] or number(p.volume)!=number(evidence['volume']) or
            p.type!=(m.ORDER_TYPE_BUY if request['side']=='BUY' else m.ORDER_TYPE_SELL)):
        raise ValueError('P2_MANAGEMENT_POSITION_MISMATCH')
    return p


def close_attributed(key, action, evidence):
    if (action['kind'] != 'CLOSE' or action['status'] not in ('ATTEMPTED', 'CONFIRMED')
            or action.get('position_id') != evidence.get('position_id')
            or action['client_key'] != evidence.get('client_key')):
        return False
    expected = action.get('before_position', {}).get('volume')
    if expected is None:
        return False
    deal_id, order_id = action.get('broker_deal'), action.get('broker_order')
    fills = (fill for fill in evidence.get('exit_fills', [])
             if (deal_id and fill['ticket'] == deal_id)
             or (order_id and fill['order'] == order_id)
             or fill['management_comment'] == 'p2manage:' + key[:20])
    return sum(number(fill['volume'], positive=True) for fill in fills) == number(expected, positive=True)


def confirmed_early_close(state, evidence):
    # Old journals could mark an externally closed position as CONFIRMED.
    # Recheck their broker proof before using that status to manage a second leg.
    return any(action['status'] == 'CONFIRMED' and close_attributed(key, action, evidence)
               for key, action in state['actions'].items())


def refresh(broker):
    """Read-only resolution of submitted intents, including rejected amendments."""
    if not path(broker).exists():return
    with WriterLock(path(broker).with_suffix('.lock')):
        state=read(broker);changed=False
        for key, action in state['actions'].items():
            if action['status'] not in ('ATTEMPTED','RETRY_PENDING'):continue
            request=broker.read()['attempts'][action['client_key']]['request']
            evidence=broker.evidence(request)
            if evidence.get('status')=='CLOSED' and evidence.get('history_verified'):
                action['status']='CONFIRMED' if close_attributed(key, action, evidence) else 'SUPERSEDED_CLOSED'
                action['confirmed_at']=broker.clock().isoformat();changed=True
            elif action['kind']=='SLTP' and action.get('protection') and evidence.get('status')=='FILLED':
                raw=broker.source.module.symbol_info(request['symbol'])
                step=getattr(raw,'trade_tick_size',0) or getattr(raw,'point',0)
                try:matches=all(broker_price(evidence[k],step)==number(action['protection'][k]) for k in ('sl','tp'))
                except ValueError:matches=False  # Uncertain confirmation must never authorize a retry.
                if matches:
                    action['status']='CONFIRMED';action['confirmed_at']=broker.clock().isoformat();changed=True
        from trading_app.p2.demo.workflow_execution import reconcile_events
        changed=reconcile_events(state) or changed
        if changed:atomic_json(path(broker),state)


def prepare(broker,request,operation,key,deadline,*,record_rejections=False):
    try:
        return _prepare(broker, request, operation, key, deadline, record_rejections=record_rejections)
    except ValueError as error:
        # A TP can fill between ownership capture, evidence and positions_get.
        # Only prepare is known unsent. Never infer closure from an absent
        # position, or let a different leg's fill settle this frozen target.
        expected = operation.get('expected_position') or {}
        if (str(error) not in ('P2_MANAGEMENT_POSITION_NOT_OPEN', 'P2_MANAGEMENT_POSITION_UNCONFIRMED')
                or not expected.get('position_id')):
            raise
        proof = broker.evidence(request)
        if (proof.get('status') == 'CLOSED' and proof.get('history_verified') is True
                and proof.get('client_key') == request['client_key']
                and proof.get('position_id') == expected['position_id']):
            raise ManagementPositionClosed('P2_MANAGEMENT_TARGET_CLOSED_BEFORE_SEND') from error
        raise


def _prepare(broker,request,operation,key,deadline,*,record_rejections=False):
    from trading_app.p2.demo.engine import confirmed
    broker.authorized(management=True)
    if not getattr(broker,'management_enabled',False):raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
    broker.management_guard()
    state=read(broker)
    previous=None
    if key in state['actions']:
        previous=state['actions'][key]
        if previous['client_key']!=request['client_key'] or previous['operation']!=operation:
            raise ValueError('P2_MANAGEMENT_INTENT_MISMATCH')
        if previous['status'] not in ('RETRY_PENDING','NOT_SENT_EXPIRED','NOT_SENT_QUOTE_STALE','P2_MANAGEMENT_WAITING_GRANT'):return state,None,None
        check_send_time(broker,deadline)
        from trading_app.p2.demo.management_retry import retry_state
        if not retry_state(broker,request,previous,state):return state,None,previous
    if any(a['status']=='ATTEMPTED' for a in state['actions'].values()):
        raise ValueError('P2_MANAGEMENT_UNCONFIRMED')
    check_send_time(broker,deadline)
    if previous and previous['operation'].get('entry_stop_policy'):
        # A caller/heartbeat cannot renew an accepted instruction's original expiry.
        deadline=min(timestamp(deadline),timestamp(previous['deadline'])).isoformat()
        check_send_time(broker,deadline)
    attempt=broker.read()['attempts'].get(request['client_key'])
    if not attempt or attempt['request']!=request:raise ValueError('P2_MANAGEMENT_NOT_OWNED')
    evidence=broker.evidence(request)
    if not confirmed(request,evidence):raise ValueError('P2_MANAGEMENT_POSITION_UNCONFIRMED')
    p=owned_position(broker,request,evidence);snapshot=broker.snapshot()
    band=operation.get('exit_range')
    if band:
        from trading_app.p2.demo.exit_conditions import check_quote
        if operation['action']!='CLOSE' or len(band)!=2 or number(band[0],positive=True)>number(band[1],positive=True):
            raise ValueError('P2_MANAGEMENT_INVALID_EXIT_RANGE')
        snapshot,_=check_quote(broker,request,band)
    frozen=operation.get('expected_position')
    from .partial_reduction import reduced_since
    if frozen and (p.identifier!=frozen['position_id'] or p.ticket!=frozen['ticket'] or
                   (number(p.volume)!=number(frozen['volume']) and not reduced_since(request,evidence,frozen['volume']))
                   or number(p.price_open)!=number(frozen['entry'])):
        raise ValueError('P2_MANAGEMENT_FROZEN_TARGET_CHANGED')
    entry_exit=operation.get('exit_at_entry',False)
    if entry_exit:
        if entry_exit is not True or operation['action']!='CLOSE' or not frozen:
            raise ValueError('P2_MANAGEMENT_ENTRY_REFERENCE_REQUIRED')
        from trading_app.p2.demo.exit_conditions import check_entry_quote
        snapshot,_=check_entry_quote(broker,request,frozen['entry'],band)
    m=broker.source.module;raw=m.symbol_info(request['symbol'])
    if 'prior_protection' in operation:
        step = getattr(raw,'trade_tick_size',0) or getattr(raw,'point',0)
        if (operation['action'] != 'AMEND_SL' or number(p.volume) != number(frozen['volume'])
                or any(broker_price(getattr(p,k),step) != number(operation['prior_protection'][k])
                       for k in ('sl','tp'))):
            raise ValueError('P2_STOP_EDIT_TARGET_CHANGED')
    point=number(snapshot['point'],positive=True)
    quote=number(snapshot['bid' if request['side']=='BUY' else 'ask'])
    direction=Decimal(1) if request['side']=='BUY' else Decimal(-1)
    freeze=number(getattr(raw,'trade_freeze_level',0))*point
    action=dict(client_key=request['client_key'],operation=operation,deadline=deadline,sequence=len(state['actions']),
                position_ticket=int(p.ticket),position_id=int(p.identifier),status='PREPARED',
                created_at=broker.clock().isoformat(),quote_at=snapshot['quote_at'])
    from trading_app.p2.demo.management_retry import contract
    action['before_position']=contract(p)
    action['send_count']=0
    if previous:
        # Keep the original intent's ordering and submission history. Full
        # ownership, quote, stop/freeze and risk preflight still runs below.
        for field in ('sequence','created_at','send_count','rejections','unsent_checks'):
            if field in previous:action[field]=previous[field]
    from .entry_stop_recovery import enabled, crossed, defer_check, final_quote
    entry_policy=enabled(operation)
    fallback_close=False
    if entry_policy:
        check_send_time(broker,deadline,snapshot['quote_at'])
        # Already-protected positions remain broker-managed, even if a stale
        # terminal observation temporarily shows their stop as crossed.
        if direction*(number(p.sl)-number(p.price_open))>=0 and number(p.sl)>0:
            action.update(kind='SLTP',protection=dict(sl=str(p.sl),tp=str(p.tp)),status='ALREADY_PROTECTED')
            state['actions'][key]=action;return state,None,action
        fallback_close=crossed(request,p,snapshot)
    if freeze and any(abs(quote-number(x))<=freeze for x in (p.sl,p.tp)):
        if entry_policy:
            action['kind']='CLOSE' if fallback_close else 'SLTP'
            return defer_check(broker,state,key,action,'P2_MANAGEMENT_FROZEN',retry=True,record=record_rejections)
        raise ValueError('P2_MANAGEMENT_FROZEN')
    if operation['action']=='CLOSE' or fallback_close:
        from .fill_mode import market_fill
        filling=market_fill(raw,product=hasattr(broker,'product_binding'),reason='P2_MANAGEMENT_FOK_UNAVAILABLE')
        native=dict(action=m.TRADE_ACTION_DEAL,symbol=p.symbol,position=int(p.ticket),volume=float(p.volume),
                    type=m.ORDER_TYPE_SELL if request['side']=='BUY' else m.ORDER_TYPE_BUY,price=float(quote),
                    deviation=int(number(broker.settings.slippage_buffer)/point),type_filling=filling,
                    type_time=m.ORDER_TIME_GTC,magic=26091801,comment='p2manage:'+key[:20])
        action['kind']='CLOSE'
    else:
        step=number(getattr(raw,'trade_tick_size',0) or point,positive=True)
        targets=dict(sl=str(broker_price(p.sl,step)),tp=str(broker_price(p.tp,step)))
        if operation['action']=='MOVE_SL_TO_ENTRY':
            targets['sl']=str(broker_price(p.price_open,step))
            # Do not move an already better stop backwards to entry.
            if direction*(broker_price(p.sl,step)-number(targets['sl']))>=0:
                action.update(kind='SLTP',protection=targets,status='ALREADY_PROTECTED')
                state['actions'][key]=action;return state,None,action
        elif operation['action'] in ('AMEND_SL','AMEND_TP'):
            targets['sl' if operation['action']=='AMEND_SL' else 'tp']=operation['price']
            from trading_app.p2.demo.stop_distance import POLICY as DISTANCE_RISK, select as select_stop
            if operation['action']=='AMEND_SL' and broker.settings.max_combined_risk_usd==DISTANCE_RISK:
                sl,audit=select_stop(targets['sl'],p.price_open,request['side'],
                                    snapshot['tick_size'],management=True)
                targets['sl']=str(sl);action['stop_distance_audit']=audit
            elif operation['action']=='AMEND_SL' and broker.settings.max_combined_risk_usd==EQUITY_STOP:
                sl,audit=management_stop(broker,request,targets['sl'],snapshot)
                targets['sl']=str(sl);action['stop_distance_audit']=audit
        elif operation['action']=='AMEND_PROTECTION':
            # A source-bound detail batch may widen temporary protection after
            # account-wide risk and margin checks, not a per-original-stop veto.
            targets.update(sl=operation['sl'],tp=operation['tp'])
            from trading_app.p2.demo.amendment_risk import check as check_amendment_risk
            action['aggregate_risk_usd'] = check_amendment_risk(broker,request,operation,key,deadline)
            if broker.settings.max_combined_risk_usd==EQUITY_STOP:
                checked,audit=management_stop(broker,request,operation['stop_distance_audit']['provider_sl'],snapshot)
                if checked!=number(targets['sl']):raise ValueError('P2_MANAGEMENT_EQUITY_CHANGED')
                action['stop_distance_audit']=audit
        else:raise ValueError('P2_MANAGEMENT_ACTION_UNSUPPORTED')
        if any(number(x,positive=True)%step for x in targets.values()):raise ValueError('P2_MANAGEMENT_PRICE_STEP')
        # A valid instruction may already match broker protection. Do not send
        # an unchanged SLTP request and turn a broker no-change response into failure.
        if all(number(targets[k])==broker_price(getattr(p,k),step) for k in ('sl','tp')):
            action.update(kind='SLTP',protection=targets,status='ALREADY_PROTECTED')
            state['actions'][key]=action;return state,None,action
        distance=max(freeze,number(getattr(raw,'trade_stops_level',0))*point)
        if direction*(quote-number(targets['sl']))<=distance or direction*(number(targets['tp'])-quote)<=distance:
            if entry_policy:
                action.update(kind='SLTP',protection=targets)
                return defer_check(broker,state,key,action,'P2_MANAGEMENT_STOP_DISTANCE',retry=True,record=record_rejections)
            raise ValueError('P2_MANAGEMENT_STOP_DISTANCE')
        # Explicit amendments cannot widen risk beyond the original approved stop.
        if (operation['action'] not in ('AMEND_PROTECTION','AMEND_TP')
                and not (operation['action']=='AMEND_SL' and broker.settings.max_combined_risk_usd==EQUITY_STOP)
                and direction*(number(targets['sl'])-number(request['sl']))<0):
            raise ValueError('P2_MANAGEMENT_RISK_INCREASE')
        if direction*(number(targets['tp'])-number(p.price_open))<=0:
            raise ValueError('P2_MANAGEMENT_TARGET_NOT_PROFIT_SIDE')
        native=dict(action=m.TRADE_ACTION_SLTP,position=int(p.ticket),symbol=p.symbol,
                    sl=float(targets['sl']),tp=float(targets['tp']))
        action.update(kind='SLTP',protection=targets)
        if previous and previous.get('protection') and targets!=previous['protection']:
            raise ValueError('P2_MANAGEMENT_RETRY_TARGET_CHANGED')
    try:
        result=m.order_check(native)
    except Exception as error:
        # A failed preflight is known-unsent, unlike a lost order_send reply.
        # Store the exception class, not arbitrary potentially sensitive text.
        return defer_check(broker,state,key,action,'P2_MANAGEMENT_CHECK_REJECTED',
            retry=False,details=dict(retcode=None,error_type=type(error).__name__),record=record_rejections)
    retcode=getattr(result,'retcode',None)
    if retcode!=0:
        from .management_retry import REJECTIONS
        # order_check cannot place an order. Preserve its reason separately
        # from order_send responses and retry only explicitly temporary codes.
        details=dict(retcode=retcode,comment=str(getattr(result,'comment',''))[:240])
        if result is None:
            details['last_error']=list(m.last_error()) if hasattr(m,'last_error') else None
        return defer_check(broker,state,key,action,'P2_MANAGEMENT_CHECK_REJECTED',
                           retry=retcode in REJECTIONS|{10012,10028,10031},details=details,record=record_rejections)
    broker.authorized(management=True);broker.management_guard()
    check_send_time(broker,deadline,snapshot['quote_at'])
    # Recheck exact live contract after a potentially slow native preflight.
    current=owned_position(broker,request,broker.evidence(request))
    if any(getattr(current,k)!=getattr(p,k) for k in ('ticket','volume','sl','tp')):
        raise ValueError('P2_MANAGEMENT_POSITION_CHANGED')
    if operation['action']=='AMEND_PROTECTION':
        action['aggregate_risk_usd'] = check_amendment_risk(broker,request,operation,key,deadline)
    if operation['action'] in ('AMEND_SL','AMEND_PROTECTION') and broker.settings.max_combined_risk_usd==EQUITY_STOP:
        # Revalue after native preflight; changed equity cannot admit a wider
        # provider stop using the earlier snapshot's budget.
        provider_sl=(operation['price'] if operation['action']=='AMEND_SL'
                     else operation['stop_distance_audit']['provider_sl'])
        checked,audit=management_stop(broker,request,provider_sl,broker.snapshot())
        if checked!=number(action['protection']['sl']):
            raise ValueError('P2_MANAGEMENT_EQUITY_CHANGED')
        action['stop_distance_audit']=audit
    if band:
        # order_check may take time. A changed price cannot bypass the explicit
        # exit condition using an earlier in-range snapshot.
        snapshot,quote=check_quote(broker,request,band)
        native['price']=float(quote);action['quote_at']=snapshot['quote_at']
    if entry_exit:
        if number(current.price_open)!=number(frozen['entry']):
            raise ValueError('P2_MANAGEMENT_FROZEN_TARGET_CHANGED')
        snapshot,quote=check_entry_quote(broker,request,frozen['entry'],band)
        native['price']=float(quote);action['quote_at']=snapshot['quote_at']
    final_quote(broker,request,action,native)
    state['actions'][key]=action
    return state,native,action


def contexts(controller):
    from trading_app.p2.signals.management import TradeContext
    from trading_app.p2.demo.engine import confirmed
    result=[]
    for record in controller.engine.read()['signals'].values():
        legs=record.get('legs',[])
        if len(legs)!=len(record.get('allocations', [1, 2])):continue
        requests=[x['request'] for x in legs];key=requests[0]['signal_key']
        originals=[r for r in controller.journal.rows.values() if fingerprint(r['key'])==key]
        if not originals or len({r['key'] for r in originals})!=1:continue
        original=min(originals,key=lambda r:r['observation']['observed_at'])
        from trading_app.p2.demo.coordinator import conflicting_revision
        if conflicting_revision(controller.journal,original):continue
        allocations=[];opened=[]
        for request in requests:
            evidence=controller.broker.evidence(request)
            if confirmed(request,evidence):
                allocations.append(request['allocation'])
                at=(evidence.get('fill') or {}).get('at')
                if at:opened.append(timestamp(at))
        if not allocations or len(opened)!=len(allocations):continue
        obs=original['observation']
        result.append(TradeContext(original['key'],original['provider_id'],controller.broker.account_key(),
            obs['chat_id'],'XAUUSD',timestamp(obs['published_at']),max(opened),controller.clock(),tuple(allocations)))
    return result


def process(controller,row):
    from trading_app.p2.signals.management import link
    from trading_app.p2.signals.pipeline import observation_from_row
    event=observation_from_row(row);broker=controller.broker
    available=contexts(controller)
    if not event.reply_to_message_id:
        # One account position is insufficient if a newer channel signal was
        # skipped: an unlinked management message may concern that skipped idea.
        from trading_app.p2.signals.parser import parse_observation
        newer=[]
        for candidate in controller.journal.rows.values():
            if candidate['provider_id']!=row['provider_id']:continue
            obs=observation_from_row(candidate)
            if obs.chat_id!=event.chat_id or not obs.published_at or obs.published_at>event.published_at:continue
            parsed=parse_observation(obs,candidate['provider_id'],candidate['revision'])
            if parsed.status=='PARSED' and parsed.action=='NEW_SIGNAL':newer.append((obs.published_at,candidate['key']))
        if newer:
            latest=max(at for at,_ in newer);keys={key for at,key in newer if at==latest}
            available=[c for c in available if keys=={c.source_key}]
    linked=link(event,row['provider_id'],available,broker.account_key(),as_of=controller.clock(),
                max_age_seconds=float(controller.settings.max_signal_age_seconds),
                max_snapshot_age_seconds=float(controller.settings.max_quote_age_seconds))
    event_key=linked['intent']['event_id'];state=read(broker)
    if event_key in state['events']:return 'MANAGEMENT_DUPLICATE'
    # Even rejected/ambiguous receipts get a durable non-executable decision.
    state['events'][event_key]=dict(source=row['key'],revision=row['revision'],status=linked['reason'],
                                    linked_source=linked['source_key'],at=controller.clock().isoformat())
    atomic_json(path(broker),state)
    if linked['status']!='LINKED_FOR_REVIEW':return 'MANAGEMENT_'+linked['reason']
    record=controller.engine.read()['signals'][fingerprint(linked['source_key'])]
    requests={x['request']['allocation']:x['request'] for x in record['legs']}
    from datetime import timedelta
    deadline=min(timestamp(row['observation']['observed_at'])+timedelta(seconds=float(controller.settings.max_processing_age_seconds)),
                 timestamp(row['observation']['published_at'])+timedelta(seconds=float(controller.settings.max_signal_age_seconds))).isoformat()
    outcomes=[]
    for i,op in enumerate(linked['operations']):
        if op['action']=='HOLD':outcomes.append('HOLD_RECORDED');continue
        if op.get('requires_confirmed_tp1_close'):
            evidence=broker.evidence(requests[1])
            if evidence.get('status')!='CLOSED' or not evidence.get('history_verified'):
                outcomes.append('WAITING_CONFIRMED_TP1_CLOSE');continue
        outcome=broker.manage(requests[op['allocation']],op,fingerprint([event_key,i]),deadline)
        outcomes.append(outcome)
    state=read(broker);state['events'][event_key].update(status='PROCESSED',outcomes=outcomes)
    atomic_json(path(broker),state)
    return 'MANAGEMENT_PROCESSED'


def protect_runner(controller):
    """Only native TP1 close evidence or our confirmed early close triggers this."""
    broker=controller.broker
    for record in controller.engine.read()['signals'].values():
        if record.get('state') == 'SETTLED':continue
        legs={x['request']['allocation']:x['request'] for x in record.get('legs',[])}
        if 1 not in legs or len(legs) < 2:continue
        first = broker.evidence(legs[1])
        if first.get('status') != 'CLOSED' or not first.get('history_verified'):continue
        state = read(broker)
        if not first.get('closed_by_tp') and not confirmed_early_close(state, first):continue
        for allocation, request in legs.items():
            if allocation != 1 and broker.evidence(request).get('status') == 'FILLED':
                protect_remaining_position(controller, request, first, state)


def protect_remaining_position(controller, request, first, state):
    from datetime import timedelta
    broker = controller.broker
    key=fingerprint(['TP1_TO_ENTRY',request['client_key']])
    if key in state['actions'] and state['actions'][key]['status'] not in ('RETRY_PENDING','NOT_SENT_EXPIRED','NOT_SENT_QUOTE_STALE','P2_MANAGEMENT_WAITING_GRANT'):return
    try:
        controller.arm(require_entry_proof=False)
        operation=dict(action='MOVE_SL_TO_ENTRY',allocation=request['allocation'])
        deadline=(controller.clock()+timedelta(seconds=float(controller.settings.max_processing_age_seconds))).isoformat()
        previous=state['actions'].get(key)
        if previous:
            operation=previous['operation']
            if operation.get('entry_stop_policy'):deadline=previous['deadline']
        else:
            # Only a newly observed TP1 exit can authorize the close fallback.
            # Old TP1 history after restart retains the legacy SL-only behavior.
            closed_at=(first.get('close') or {}).get('at')
            if closed_at:
                end=timestamp(closed_at)+timedelta(seconds=float(controller.settings.max_processing_age_seconds))
                from .exit_conditions import WAITING_CODES
                pending_exit=any(op['operation']['action']=='CLOSE'
                    and target['client_key']==request['client_key']
                    and event.get('target_outcomes',{}).get(action_key) in WAITING_CODES
                    for event in state['events'].values()
                    for op in event.get('plan',{}).get('operations',[])
                    for target,action_key in zip(op['targets'],op['action_keys']))
                # A channel instruction to wait for a favorable exit wins
                # over the automatic runner fallback derived from TP1.
                if not pending_exit and controller.started_at<=timestamp(closed_at)<=controller.clock()<end:
                    from .entry_stop_recovery import POLICY
                    operation['entry_stop_policy']=POLICY;deadline=end.isoformat()
        outcome=broker.manage(request,operation,key,deadline)
        if outcome=='RETRY_PENDING':controller.execution_reasons['P2_MANAGEMENT_RETRY_PENDING']+=1
    except ValueError as error:
        # Only the adapter's pre-send proof permits continuing. An identically
        # named exception after order_send, or unknown confirmation, still halts.
        if not isinstance(error,ManagementPreflightRejected) or str(error) not in UNSENT_RUNNER_REJECTIONS:
            raise
        controller.execution_reasons[str(error)]+=1
    finally:broker.permit=None
