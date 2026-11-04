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

    def snapshot(self):
        self.b.verify_policy();self.b._verify_identity()
        account=self.m.account_info();terminal=self.m.terminal_info()
        if (not account or account.trade_mode!=0 or account.margin_mode!=2 or not terminal
            or not terminal.connected or not terminal.trade_allowed or not account.trade_allowed):
            raise ValueError('OWNER_CLOSE_DEMO_CONNECTION_REQUIRED')
        positions=rows(self.m.positions_get());pending=rows(self.m.orders_get())
        self.b._verify_identity()
        return positions,pending

    def history(self,identifier):
        return rows(self.m.history_deals_get(position=identifier))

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
        if raw is None or quote is None or not raw.filling_mode&1:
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
        return dict(action=1,position=int(target.ticket),symbol=target.symbol,volume=volume,
                    type=1-side,price=price,deviation=int(float(self.b.settings.slippage_buffer)/point),
                    type_filling=0,comment='Owner close all')

    def step(self,job):
        binding=self.b.product_binding
        if job.get('account_id')!=binding.account_id:raise ValueError('OWNER_CLOSE_WRONG_ACCOUNT')
        command=str(UUID(job['command_id']));deadline=timestamp(job['expires_at'])
        expected=dict(account_id=binding.account_id,account_key=self.b.account_key(),settings_digest=self.b.settings.digest)
        if self.path.exists():
            ledger=json.loads(self.path.read_text(encoding='utf-8'))
            if ledger['binding']!=expected:raise ValueError('OWNER_CLOSE_BINDING_CHANGED')
        else:ledger={'binding':expected,'commands':{}}
        state=ledger['commands'].get(command)
        if state is None:
            if job['ever_authorized']:raise ValueError('OWNER_CLOSE_JOURNAL_MISSING')
            state={'effects':[]};ledger['commands'][command]=state;atomic_json(self.path,ledger)
        positions,pending=self.snapshot()
        for effect in state['effects']:
            if effect['state']=='SENT' and self.proven(effect,positions,pending):
                effect['state']='PROVEN';atomic_json(self.path,ledger)
            elif effect['state']=='INTENT':
                # Process loss before/after grant cannot be distinguished here.
                # Do not infer that it was unsent from absence of an ack.
                effect['state']='SENT';atomic_json(self.path,ledger)
        unresolved=[e for e in state['effects'] if e['state'] in ('SENT','INTENT')]
        if deadline>self.b.clock():
            candidates=[('cancel',p) for p in pending]+[('close',p) for p in positions]
            for kind,target in candidates:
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
                try:grant=self.client.close_grant(binding,self.b.account_key(),self.b.settings.digest,command,effect['id'],fingerprint(request),request)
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
                if fresh is None or (kind=='close' and (fresh.identifier!=target.identifier or fresh.volume!=target.volume or fresh.type!=target.type)):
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
        status='FLAT' if not positions and not pending and not unresolved else (
            'EXPIRED' if deadline<=self.b.clock() else 'UNCERTAIN' if unresolved else 'PENDING')
        if status=='PENDING' and all(sum((e['kind'],e['ticket'])==(kind,p.ticket) for e in state['effects'])>=3
            for kind,p in [('cancel',p) for p in pending]+[('close',p) for p in positions]):
            status='BLOCKED'
        return dict(status=status,positions=len(positions),pending=len(pending),unresolved=unresolved,
                    observed_at=self.b.clock().isoformat())
