"""Durable owner flattening. Never called by the legacy demo controller.

One broker effect per pump iteration; uncertain effects are reconciled from
history and never resent. Manual and bot exposure have the same close scope.
"""
import json
import math
from datetime import datetime, timezone
from uuid import UUID, uuid4
from .management_retry import REJECTIONS
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.storage.journal import atomic_json


def rows(value):
    if value is None:raise ValueError('OWNER_CLOSE_BROKER_READ_FAILED')
    return list(value)


class CloseAllExecutor:
    def __init__(self,broker,client):
        self.b=broker;self.client=client;self.m=broker.source.module
        self.path=broker.workspace/'owner_close_all.json'

    def snapshot(self,*,for_send=True):
        self.b.verify_policy();self.b._verify_identity()
        account=self.m.account_info();terminal=self.m.terminal_info()
        if (not account or account.trade_mode!=(2 if self.b.product_binding.environment=='live' else 0) or account.margin_mode!=2 or not terminal
            or not terminal.connected or for_send and (not terminal.trade_allowed or not account.trade_allowed)):
            raise ValueError('OWNER_CLOSE_DEMO_CONNECTION_REQUIRED')
        positions=rows(self.m.positions_get());pending=rows(self.m.orders_get())
        self.b._verify_identity()
        return positions,pending

    def history(self,identifier):
        result=rows(self.m.history_deals_get(position=identifier))
        if (len({d.ticket for d in result})!=len(result) or any(d.position_id!=identifier
            or not math.isfinite(float(d.volume)) or float(d.volume)<0 for d in result)):
            raise ValueError('OWNER_CLOSE_HISTORY_INVALID')
        return result

    def load(self):
        expected=dict(account_id=self.b.product_binding.account_id,account_key=self.b.account_key(),
                      settings_digest=self.b.settings.digest)
        if not self.path.exists():return {'binding':expected,'commands':{}}
        if self.path.resolve()!=self.path.absolute() or self.path.stat().st_size>4_000_000:
            raise ValueError('OWNER_CLOSE_JOURNAL_INVALID')
        try:
            def unique(pairs):
                value={}
                for key,item in pairs:
                    if key in value:raise ValueError
                    value[key]=item
                return value
            ledger=json.loads(self.path.read_text(encoding='utf-8'),object_pairs_hook=unique)
            if ledger['binding']!=expected:raise ValueError
            identifiers=set()
            for command,state in ledger['commands'].items():
                if str(UUID(command))!=command:raise ValueError
                for effect in state['effects']:
                    effect_id=str(UUID(effect['id']))
                    if effect_id in identifiers:raise ValueError
                    identifiers.add(effect_id)
                    if effect['state'] not in {'SENT','INTENT','PROVEN','UNSENT','REJECTED'}:raise ValueError
                    kind=effect['kind'];request=effect['request'];ticket=effect['ticket']
                    if type(ticket) is not int or ticket<=0:raise ValueError
                    if kind=='cancel':
                        if request!={'action':8,'order':ticket}:raise ValueError
                    elif kind=='close':
                        if (request['action']!=1 or request['position']!=ticket or request['type'] not in (0,1)
                            or type(effect['identifier']) is not int or effect['identifier']<=0
                            or not math.isfinite(float(request['volume'])) or float(request['volume'])<=0
                            or not isinstance(request['symbol'],str)
                            or not isinstance(effect['baseline'],list)
                            or any(type(v) is not int for v in effect['baseline'])):raise ValueError
                    else:raise ValueError
            return ledger
        except (KeyError,TypeError,ValueError,AttributeError):
            raise ValueError('OWNER_CLOSE_JOURNAL_INVALID') from None

    def reconcile_saved(self):
        """History-only inspection, also callable through the send-denying module.

        INTENT is uncertain after process loss; neither a missing position nor a
        flat account alone proves that an earlier close attempt was executed.
        """
        ledger=self.load();positions,pending=self.snapshot(for_send=False)
        result=[];unresolved=0
        for command,state in ledger['commands'].items():
            effects=[]
            for effect in state['effects']:
                if effect['state'] in ('SENT','INTENT') and self.proven(effect,positions,pending):
                    effect['state']='PROVEN';atomic_json(self.path,ledger)
                unresolved+=effect['state'] in ('SENT','INTENT')
                effects.append(dict(id=effect['id'],request_digest=fingerprint(effect['request']),state=effect['state']))
            result.append(dict(command_id=command,effects=effects))
        return dict(close_evidence=result,close_unresolved=unresolved)

    def proven(self,effect,positions,pending):
        req=effect['request'];kind=effect['kind'];ticket=effect['ticket']
        if kind=='cancel':
            if any(p.ticket==ticket for p in pending):return False
            history=rows(self.m.history_orders_get(ticket=ticket))
            order=next((p for p in history if p.ticket==ticket),None)
            if order is None:return False
            if order.state in (2,5,6):return True  # cancelled, rejected, expired
            if order.state!=4:return False       # filled cancellation race
            identifier=getattr(order,'position_id',0)
            if not identifier:return False
            if any(p.identifier==identifier for p in positions):return True
            deals=self.history(identifier)
            incoming=sum(float(d.volume) for d in deals if d.entry==0)
            outgoing=sum(float(d.volume) for d in deals if d.entry in (1,3))
            return incoming>0 and outgoing+1e-9>=incoming
        current=next((p for p in positions if p.ticket==ticket),None)
        if current and current.identifier!=effect['identifier']:
            raise ValueError('OWNER_CLOSE_POSITION_ID_CHANGED')
        exits=[d for d in self.history(effect['identifier'])
               if d.entry in (1,3) and d.ticket not in effect['baseline']
               and d.symbol==req['symbol'] and d.type==req['type']]
        closed=sum(float(d.volume) for d in exits)
        remaining=float(current.volume) if current else 0
        # A successful retcode alone is insufficient. History and remaining
        # volume must agree before a partial remainder can be submitted again.
        return closed>0 and closed+remaining+1e-9>=req['volume'] and remaining<req['volume']-1e-9

    def native_request(self,kind,target):
        if kind=='cancel':return {'action':8,'order':int(target.ticket)}
        raw=self.m.symbol_info(target.symbol);quote=self.m.symbol_info_tick(target.symbol)
        if raw is None or quote is None:
            raise ValueError('OWNER_CLOSE_QUOTE_OR_FILLING_UNAVAILABLE')
        at=datetime.fromtimestamp(quote.time_msc/1000,tz=timezone.utc)
        if getattr(self.b.source,'source_clock','utc')=='icmarkets-server':
            from trading_app.p2.shadow.quote_capture import icmarkets_us_dst_history_offset
            at-=icmarkets_us_dst_history_offset(self.b.clock())
        if not 0<=(self.b.clock()-at).total_seconds()<=float(self.b.settings.max_quote_age_seconds):
            raise ValueError('OWNER_CLOSE_STALE_QUOTE')
        side=int(target.type)
        if side not in (0,1):raise ValueError('OWNER_CLOSE_SIDE_INVALID')
        price=float(quote.bid if side==0 else quote.ask)
        volume=float(target.volume);point=float(raw.point)
        if not all(math.isfinite(v) and v>0 for v in (price,volume,point)):
            raise ValueError('OWNER_CLOSE_PRICE_VOLUME_INVALID')
        from .fill_mode import market_fill
        filling=market_fill(raw,product=True,reason='OWNER_CLOSE_QUOTE_OR_FILLING_UNAVAILABLE')
        return dict(action=1,position=int(target.ticket),symbol=target.symbol,volume=volume,
                    type=1-side,price=price,deviation=int(float(self.b.settings.slippage_buffer)/point),
                    type_filling=filling,comment='Owner close all')

    def step(self,job):
        binding=self.b.product_binding
        if job.get('account_id')!=binding.account_id:raise ValueError('OWNER_CLOSE_WRONG_ACCOUNT')
        command=str(UUID(job['command_id']));deadline=timestamp(job['expires_at'])
        ledger=self.load();expected=ledger['binding']
        state=ledger['commands'].get(command)
        if state is None:
            if job['ever_authorized']:raise ValueError('OWNER_CLOSE_JOURNAL_MISSING')
            state={'effects':[]};ledger['commands'][command]=state;atomic_json(self.path,ledger)
        positions,pending=self.snapshot()
        scope=job.get('target','legacy')
        if scope not in ('legacy','positions','limits') or (
            (job.get('status')=='OWNER_CLOSE_SCOPED')!=(scope!='legacy')
            or state.get('scope','legacy')!=scope and ('scope' in state or state['effects'])):
            raise ValueError('OWNER_CLOSE_SCOPE_CHANGED')

        def eligible(positions,pending):
            if scope=='legacy':return [('cancel',p) for p in pending]+[('close',p) for p in positions]
            if scope=='positions':return [('close',p) for p in positions]
            return [('cancel',p) for p in pending if p.type in (2,3)]

        def target_id(kind,p):
            return [p.ticket,p.identifier if kind=='close' else p.type]

        if scope!='legacy' and 'targets' not in state:
            if deadline<=self.b.clock():
                return dict(status='EXPIRED',positions=len(positions),pending=len(pending),unresolved=0,
                            affected=0,matched=0,remaining=0,observed_at=self.b.clock().isoformat())
            requested=timestamp(job['requested_at'])
            cutoff=requested
            if getattr(self.b.source,'source_clock','utc')=='icmarkets-server':
                from trading_app.p2.shadow.quote_capture import icmarkets_us_dst_history_offset
                cutoff+=icmarkets_us_dst_history_offset(requested)
            targets=[]
            for kind,p in eligible(positions,pending):
                opened=p.time_msc if kind=='close' else p.time_setup_msc
                if type(opened) is not int or opened<=0:raise ValueError('OWNER_CLOSE_TARGET_TIME_INVALID')
                if opened<=int(cutoff.timestamp()*1000):targets.append(target_id(kind,p))
            state.update(scope=scope,targets=targets)
            atomic_json(self.path,ledger)
        def candidates(positions,pending):
            return [(k,p) for k,p in eligible(positions,pending)
                    if scope=='legacy' or target_id(k,p) in state['targets']]
        for effect in state['effects']:
            if effect['state']=='SENT' and self.proven(effect,positions,pending):
                effect['state']='PROVEN';atomic_json(self.path,ledger)
            elif effect['state']=='INTENT':
                # Process loss before/after grant cannot be distinguished here.
                # Do not infer that it was unsent from absence of an ack.
                effect['state']='SENT';atomic_json(self.path,ledger)
        unresolved=[e for e in state['effects'] if e['state'] in ('SENT','INTENT')]
        if deadline>self.b.clock():
            for kind,target in candidates(positions,pending):
                previous=[e for e in state['effects'] if (e['kind'],e['ticket'])==(kind,target.ticket)]
                if any(e in unresolved for e in previous):continue
                # Bounded retries of proven no-send rejection only. Do not loop
                # forever on market closure, broker rejects or changing exposure.
                if len(previous)>=3:continue
                request=self.native_request(kind,target)
                baseline=[d.ticket for d in self.history(target.identifier)] if kind=='close' else []
                effect=dict(id=str(uuid4()),kind=kind,ticket=target.ticket,
                    identifier=getattr(target,'identifier',0),baseline=baseline,request=request,state='INTENT')
                state['effects'].append(effect);atomic_json(self.path,ledger)
                try:grant=self.client.close_grant(binding,self.b.account_key(),self.b.settings.digest,command,effect['id'],fingerprint(request),request,
                        **({'limit_type':target.type} if scope=='limits' else {}))
                except Exception:
                    # No broker call was made. A lost grant response is not an
                    # unknown broker send. Preserve the attempt, don't reuse ID.
                    effect['state']='UNSENT';atomic_json(self.path,ledger);raise
                if (grant.get('account_id')!=binding.account_id or grant.get('account_key')!=expected['account_key']
                    or grant.get('settings_digest')!=expected['settings_digest'] or grant.get('command_id')!=command
                    or grant.get('effect_id')!=effect['id'] or grant.get('request_digest')!=fingerprint(request)
                    or not 0<(timestamp(grant['expires_at'])-self.b.clock()).total_seconds()<=3):
                    effect['state']='UNSENT';atomic_json(self.path,ledger)
                    raise ValueError('OWNER_CLOSE_GRANT_INVALID')
                fresh_positions,fresh_pending=self.snapshot()
                fresh=next((p for p in (fresh_pending if kind=='cancel' else fresh_positions) if p.ticket==target.ticket),None)
                if fresh is None or (scope=='limits' and fresh.type!=target.type) or (kind=='close' and (fresh.identifier!=target.identifier or fresh.volume!=target.volume or fresh.type!=target.type)):
                    effect['state']='UNSENT';atomic_json(self.path,ledger);break
                if kind=='close':
                    refreshed=self.native_request(kind,fresh)
                    if abs(refreshed['price']-request['price'])>float(self.b.settings.slippage_buffer):
                        effect['state']='UNSENT';atomic_json(self.path,ledger);break
                if min(deadline,timestamp(grant['expires_at']))<=self.b.clock():
                    effect['state']='UNSENT';atomic_json(self.path,ledger);break
                # Persist uncertainty before the external side effect. A crash
                # at the next instruction must not authorize a duplicate close.
                effect['state']='SENT';atomic_json(self.path,ledger)
                try:
                    self.b._verify_identity()
                    if kind=='close':
                        final_request=self.native_request(kind,fresh)
                        if abs(final_request['price']-request['price'])>float(self.b.settings.slippage_buffer):
                            raise ValueError('OWNER_CLOSE_QUOTE_CHANGED')
                    if min(deadline,timestamp(grant['expires_at']))<=self.b.clock():
                        effect['state']='UNSENT';atomic_json(self.path,ledger);break
                except Exception:
                    effect['state']='UNSENT';atomic_json(self.path,ledger);raise
                try:result=self.m.order_send(request)
                except Exception:result=None
                code=getattr(result,'retcode',None)
                effect['retcode']=code
                if code in REJECTIONS:
                    # Native reject is explicit no-fill evidence; a new attempt
                    # still builds fresh prices, identity and authorization.
                    check_positions,check_pending=self.snapshot()
                    check=next((p for p in (check_pending if kind=='cancel' else check_positions) if p.ticket==target.ticket),None)
                    if check is not None and (kind=='cancel' or (check.identifier==target.identifier
                        and check.volume==target.volume and check.type==target.type)):
                        effect['state']='REJECTED'
                atomic_json(self.path,ledger)
                break
        positions,pending=self.snapshot()
        unresolved=sum(e['state'] in ('INTENT','SENT') for e in state['effects'])
        if scope!='legacy':
            remaining=candidates(positions,pending)
            completed=set()
            for effect in state['effects']:
                if effect['state']!='PROVEN':continue
                if scope=='limits' and not any(o.ticket==effect['ticket'] and o.state==2 for o in
                        rows(self.m.history_orders_get(ticket=effect['ticket']))):continue
                if any(p.ticket==effect['ticket'] for _,p in remaining):continue
                completed.add(effect['ticket'])
            status='COMPLETE'
            if unresolved or remaining:
                status='UNCERTAIN' if unresolved else 'PENDING'
                if deadline<=self.b.clock():status='EXPIRED'
                elif not unresolved and all(sum(e['ticket']==p.ticket for e in state['effects'])>=3 for _,p in remaining):
                    status='BLOCKED'
            return dict(status=status,positions=len(positions),pending=len(pending),unresolved=unresolved,
                        affected=len(completed),matched=len(state['targets']),remaining=len(remaining),
                        observed_at=self.b.clock().isoformat())
        if not positions and not pending and not unresolved:
            # Empty snapshots cannot prove an earlier entry wasn't accepted.
            # Reconcile the account's ordinary send ledger before claiming flat.
            try:
                native=self.b.reconcile()
                unresolved+=sum(a['status'] not in {'CLOSED','CANCELED','EXPIRED','REJECTED'}
                                for a in native['attempts'].values())
            except ValueError:unresolved+=1
        status='FLAT' if not positions and not pending and not unresolved else (
            'EXPIRED' if deadline<=self.b.clock() else 'UNCERTAIN' if unresolved else 'PENDING')
        if status=='PENDING' and all(sum((e['kind'],e['ticket'])==(kind,p.ticket) for e in state['effects'])>=3
            for kind,p in [('cancel',p) for p in pending]+[('close',p) for p in positions]):
            status='BLOCKED'
        return dict(status=status,positions=len(positions),pending=len(pending),unresolved=unresolved,
                    observed_at=self.b.clock().isoformat())
