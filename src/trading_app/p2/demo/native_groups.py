"""Native evidence adapter for account-wide group reservations; never sends orders."""
from decimal import Decimal
import json

from trading_app.p2.demo.engine import confirmed
from trading_app.p2.demo.pending import pending_confirmed, terminal_confirmed
from trading_app.p2.demo.group_reservations import GroupReservations, TERMINAL
from trading_app.p2.shadow.inputs import fingerprint, number
from trading_app.p2.storage.journal import WriterLock, atomic_json
from trading_app.p2.demo.equity_sizing import risk_limit


def contract(request):
    # Existing execution refreshes entry price between legs. All protection,
    # volume, source and deadline fields remain bound; money is recalculated.
    value={k:v for k,v in request.items() if k not in ('price','combined_risk_usd')}
    if (value.get('stop_audit') or {}).get('policy')=='EQUITY90_SL32_V1':
        # Equity/P&L are observations, not a changed order contract. Protection
        # and provider SL remain bound; otherwise each price tick invalidates a reservation.
        value['stop_audit']={k:value['stop_audit'][k] for k in ('policy','provider_sl','effective_sl')}
    return fingerprint(value)


class NativeGroups:
    def __init__(self, broker):
        self.broker=broker
        self.path=getattr(broker,'group_reservation_path',broker.path.with_name(broker.path.stem+'.groups.json'))

    def store(self):
        b=self.broker
        limit=getattr(b,'max_active_groups',1)
        return GroupReservations(self.path,account_key=b.account_key(),settings_digest=b.settings.digest,
            environment=getattr(getattr(b,'product_binding',None),'environment','demo'),
            risk_limit=risk_limit(b.settings),
            margin_limit=None if risk_limit(b.settings) is None else b.read()['baseline_equity'],
            max_groups=getattr(b,'group_capacity_limit',None if getattr(b,'group_count_unlimited',False) else limit),independent_groups=limit>1,
            multiple_linked_children=getattr(b,'group_capacity_limit',None) is not None,
            max_age_seconds=min(60,float(b.settings.max_quote_age_seconds)))

    def project(self, snapshot, signal_key):
        """Validate all exposure, then project only this group's geometry checks.

        Other groups are NOT removed from gross reservation accounting. Projection
        is allowed only after native ownership evidence verifies the whole account.
        """
        if getattr(self.broker,'max_active_groups',1)==1:return snapshot
        store,evidence,current=self.capture(self.broker.pairs.get(signal_key,()))
        result=store.reconcile(evidence,snapshot=current,now=self.broker.clock())
        if result['status']!='RECONCILED':raise ValueError('P2_GROUP_RECONCILIATION_REQUIRED')
        from trading_app.p2.demo.manual_exposure import require_known
        require_known(snapshot)
        known=set(store.read()['groups'])|{signal_key}
        if snapshot.get('manual_exposure',{}).get('policy'):known.add('MANUAL_EXPOSURE')
        if any(not isinstance(p,dict) or p.get('signal_key') not in known
               for p in snapshot['positions']+snapshot['pending_orders']):
            raise ValueError('P2_GROUP_ACCOUNT_OR_EXPOSURE_UNVERIFIED')
        return dict(snapshot,positions=[p for p in snapshot['positions'] if p['signal_key']==signal_key],
                    pending_orders=[p for p in snapshot['pending_orders'] if p['signal_key']==signal_key])

    def preview(self, pair, *, replacing_pending=None):
        """Reject normal capacity/risk limits BEFORE an engine send intent exists."""
        if getattr(self.broker,'max_active_groups',1)==1:return
        store,evidence,snapshot=self.capture(pair)
        if store.reconcile(evidence,snapshot=snapshot,now=self.broker.clock())['status']!='RECONCILED':
            raise ValueError('P2_GROUP_RECONCILIATION_REQUIRED')
        legs=[dict(client_key=r['client_key'],allocation=r['allocation'],request_digest=contract(r),
                   **self.amounts(r)) for r in pair]
        lineage=self.lineage(pair)
        store.reserve(pair[0]['signal_key'],**lineage,side=pair[0]['side'],
                      legs=legs,snapshot=snapshot,now=self.broker.clock(),persist=False,
                      replacing_pending=replacing_pending)

    def lineage(self,pair):
        values=[r.get('entry_lineage') for r in pair]
        if values[0]!=values[1]:raise ValueError('P2_LINKED_ENTRY_PAIR_MISMATCH')
        if values[0] is None:return dict(role='ORIGINAL',parent=None)
        b=self.broker
        if getattr(b,'max_active_groups',1)<2 or not getattr(b,'linked_entries_enabled',False):
            raise ValueError('P2_LINKED_ENTRY_NOT_APPROVED')
        b.concurrency_guard()
        value=values[0]
        if value.get('role') not in ('HEDGE','ADDON') or not value.get('parent'):
            raise ValueError('P2_LINKED_ENTRY_LINEAGE_INVALID')
        return dict(role=value['role'],parent=value['parent'])

    def amounts(self, request, evidence=None):
        b=self.broker;m=b.source.module;direction=1 if request['side']=='BUY' else -1
        side=m.ORDER_TYPE_BUY if direction==1 else m.ORDER_TYPE_SELL
        start=number(evidence['price']) if evidence and evidence.get('status')=='FILLED' else (
            number(request['price'])+direction*number(request['slippage_buffer']))
        sl=number(evidence['sl']) if evidence and evidence.get('status')=='FILLED' else number(request['sl'])
        volume=float(number(evidence['volume'] if evidence and evidence.get('status')=='FILLED' else request['volume'],positive=True))
        loss=m.order_calc_profit(side,request['symbol'],volume,float(start),float(sl))
        margin=m.order_calc_margin(side,request['symbol'],volume,float(start))
        if loss is None or margin is None:raise ValueError('P2_GROUP_BROKER_CALCULATION_UNAVAILABLE')
        from trading_app.p2.demo.native_broker import signed
        legs = len(request.get('group_layout', {}).get('allocations', [1, 2]))
        risk=max(Decimal(0),-signed(loss))+number(b.settings.cost_buffer_usd)/legs
        # Some broker leverage schedules legitimately require zero margin.
        # Keep risk/funding checks; only missing, negative or nonfinite margin fails.
        return dict(risk=str(risk),margin=str(number(margin)))

    def capture(self, requests=()):
        b=self.broker;store=self.store();state=store.read();at=b.clock()
        account=b.source.check_identity()
        native_bytes=b.path.read_bytes()
        native=b._decode_ledger(native_bytes)
        engine_bytes=b.engine_path.read_bytes() if b.engine_path.exists() else None
        engine=json.loads(engine_bytes) if engine_bytes is not None else {'signals':{}}
        if engine.get('account_key') not in (None,b.account_key()):raise ValueError('P2_GROUP_ACCOUNT_CHANGED')
        m=b.source.module
        def exposure():
            positions, orders = m.positions_get(), m.orders_get()
            if positions is None or orders is None:
                raise ValueError('P2_GROUP_EXPOSURE_UNKNOWN')
            version = b._exposure_version(positions), b._exposure_version(orders)
            return positions, orders, version
        positions, orders, before = exposure()
        evidence={};owned_positions=set();owned_orders=set()
        incoming={r['client_key']:r for r in requests}
        for group_id,group in state['groups'].items():
            record=engine['signals'].get(group_id,{})
            recorded={l['request']['client_key']:l['request'] for l in record.get('legs',[])}
            for key,leg in group['legs'].items():
                attempt=native['attempts'].get(key)
                request=(attempt or {}).get('request') or incoming.get(key) or recorded.get(key)
                proof=dict(request_digest=leg['request_digest'],state='UNKNOWN',verified=False)
                if leg['state'] in TERMINAL:
                    # Previously verified terminal proofs are immutable; retain
                    # them without depending on indefinite broker history access.
                    evidence[key]=dict(leg['evidence']);continue
                if request and contract(request)!=leg['request_digest']:
                    raise ValueError('P2_GROUP_REQUEST_CHANGED')
                if attempt:
                    e=b.evidence(request, ledger=native, snapshot_positions=positions)
                    if confirmed(request,e):
                        owned_positions.add(e['position_id'])
                        proof.update(state='OPEN',verified=True,**self.amounts(request,e))
                    elif pending_confirmed(request,e):
                        owned_orders.add(attempt['order_ticket'])
                        proof.update(state='PENDING',verified=True,**self.amounts(request))
                    elif terminal_confirmed(request,e):
                        status={'CLOSED':'CLOSED','REJECTED':'REJECTED','CANCELED':'CANCELLED','EXPIRED':'CANCELLED'}[e['status']]
                        proof.update(state=status,verified=True)
                elif (record.get('completion') in ('PARTIAL_PAIR_SLIPPAGE','PARTIAL_PAIR_QUOTE_MOVED') and
                      leg['allocation'] in record.get('unsent_allocations',[])):
                    # No native attempt plus durable skip proof retires the unused
                    # reservation; never infer a cancellation for an attempted leg.
                    proof.update(state='CANCELLED',verified=True)
                elif record.get('state')=='SETTLED':
                    # The native ledger precedes every send. An explicitly
                    # recovered/settled engine record with no attempt proves unsent.
                    proof.update(state='CANCELLED',verified=True)
                elif request and record.get('state') in ('PREPARED','SUBMITTING','REQUIRES_REVIEW'):
                    proof.update(state='RESERVED',verified=True,**self.amounts(request))
                evidence[key]=proof
        from trading_app.p2.demo.manual_exposure import observe
        manual=observe(b,positions,orders,owned_positions,owned_orders)
        # With no current exposure or active reservation, historical ledger
        # checks do not supply any current price or margin calculation. Date
        # the flat proof from the independent final broker read. Slow or changed
        # final reads still fail the normal freshness and stability checks.
        if not positions and not orders and all(p['verified'] and p['state'] in TERMINAL for p in evidence.values()):
            at = b.clock()
        if before!=exposure()[2] or b.path.read_bytes()!=native_bytes:
            raise ValueError('P2_GROUP_EXPOSURE_CHANGED')
        fresh_account=b.source.check_identity()
        if fresh_account.login!=account.login or b.account_key()!=store.binding['account_key']:
            raise ValueError('P2_GROUP_ACCOUNT_CHANGED')
        if (b.engine_path.read_bytes() if b.engine_path.exists() else None)!=engine_bytes:
            raise ValueError('P2_GROUP_ENGINE_CHANGED')
        from .native_broker import signed
        snapshot=dict(account_key=b.account_key(),demo=getattr(account,'trade_mode',None)==0,
            complete=True,unowned_exposure=manual['unowned'],manual_exposure=manual,
            sequence=state['sequence']+1,at=at.isoformat(),equity=str(signed(fresh_account.equity)),
            free_margin=str(signed(fresh_account.margin_free)),floating_by_group={})
        return store,evidence,snapshot

    def sync(self):
        if not self.path.exists():return {'status':'NOT_INITIALIZED','execution_eligible':False}
        with WriterLock(self.broker.path.with_suffix('.lock')):
            store,evidence,snapshot=self.capture()
            return store.reconcile(evidence,snapshot=snapshot,now=self.broker.clock())

    def refresh_unsent(self, pair):
        """Rebind unsent SL20 requests without releasing reserved capacity."""
        b = self.broker
        old_pair = b.pairs.get(pair[0]['signal_key'])
        if not old_pair or not self.path.exists():
            return
        from trading_app.p2.demo.stop_distance import POLICY, select
        from trading_app.p2.demo.equity_stop import POLICY as EQUITY_STOP, entry_stop
        if b.settings.max_combined_risk_usd not in (POLICY,EQUITY_STOP):
            return
        if [r['client_key'] for r in old_pair] != [r['client_key'] for r in pair]:
            raise ValueError('P2_GROUP_REQUEST_CHANGED')
        if all(contract(old) == contract(new) for old, new in zip(old_pair, pair)):
            return
        # Use the same locks as send admission. A missing native attempt alone
        # is insufficient: require the engine's explicit pre-send rejection proof
        # for a first-leg refresh, or its confirmed immutable first fill.
        with WriterLock(b.path.with_suffix('.lock')):
            store = self.store()
            with WriterLock(store.path.with_suffix('.lock')):
                state = store.read()
                group = state['groups'].get(pair[0]['signal_key'])
                if not group:
                    return
                native = b.read()
                engine = json.loads(b.engine_path.read_text())
                record = engine['signals'].get(pair[0]['signal_key'], {})
                if (engine['account_key'] != b.account_key() or engine['halted']
                        or engine['settings_digest'] != b.settings.digest):
                    raise ValueError('P2_GROUP_REQUEST_CHANGED')
                first_unsent = (record.get('state') == 'PREPARED'
                    and not record.get('legs') and any(
                        (q.get('allocation') == 1 or q.get('allocations') == record.get('allocations', [1, 2])) and q.get('native_send_attempted') is False
                        for q in record.get('quote_rejections', [])))
                if first_unsent:
                    indices = range(len(pair))
                elif (record.get('state') == 'SUBMITTING'
                        and len(record.get('legs', [])) == 1
                        and pair[0] == old_pair[0]
                        and record['legs'][0]['request'] == pair[0]
                        and confirmed(pair[0], b.evidence(pair[0]))):
                    indices = (1,)
                else:
                    raise ValueError('P2_GROUP_REQUEST_CHANGED')
                allowed = {'price', 'combined_risk_usd', 'sl', 'stop_audit'}
                # Validate the entire update before writing either reservation.
                # Volume, targets, lineage and original deadline cannot change.
                updates = []
                for index in indices:
                    old, new = old_pair[index], pair[index]
                    leg = group['legs'].get(new['client_key'])
                    if (new.get('entry_kind') == 'LIMIT' or not leg
                            or leg['state'] != 'RESERVED' or leg['seen_open']
                            or leg['request_digest'] != contract(old)
                            or new['client_key'] in native['attempts']
                            or {k:v for k,v in old.items() if k not in allowed}
                               != {k:v for k,v in new.items() if k not in allowed}):
                        raise ValueError('P2_GROUP_REQUEST_CHANGED')
                    previous = old.get('stop_audit') or {}
                    if previous.get('policy') != b.settings.max_combined_risk_usd:
                        raise ValueError('P2_GROUP_REQUEST_CHANGED')
                    spec = b.source.module.symbol_info(new['symbol'])
                    if b.settings.max_combined_risk_usd==EQUITY_STOP:
                        # Validate the recorded decision's arithmetic, not equality
                        # with a later floating-equity observation. Native admission
                        # independently checks current broker funding before sending.
                        snapshot=dict(b.snapshot(),equity_usd=new['stop_audit']['equity_usd'])
                        sl,audit=entry_stop(previous['provider_sl'],new['price'],new['side'],
                                            snapshot,new.get('equity_sizing', {}).get('lots_per_allocation', new['volume']),b.settings)
                    else:
                        sl, audit = select(previous['provider_sl'], new['price'], new['side'],
                                           str(spec.trade_tick_size))
                    if new.get('stop_audit') != audit or number(new['sl']) != sl:
                        raise ValueError('P2_GROUP_REQUEST_CHANGED')
                    amounts = self.amounts(new)
                    amounts = {k:str(max(number(leg[k]), number(v))) for k,v in amounts.items()}
                    updates.append((old, new, leg, amounts))
                for old, new, leg, amounts in updates:
                    digest = contract(new)
                    group.setdefault('quote_refreshes', []).append(dict(
                        client_key=new['client_key'], at=b.clock().isoformat(),
                        previous_request=old, request=new))
                    leg.update(request_digest=digest, **amounts)
                    leg['evidence'] = dict(request_digest=digest, state='RESERVED',
                                           verified=True, **amounts)
                    group['contract']['legs'][new['client_key']].update(
                        request_digest=digest, **amounts)
                # Capacity is never released. Final admission and native checks
                # still re-evaluate account exposure and funding before a send.
                atomic_json(store.path, state)

    def admit(self, pair, request, *, require_pair_reserved=False):
        """Under native writer lock before send intent; final native checks follow."""
        b=self.broker
        from .group_sizing import valid_group
        if (not valid_group(r['allocation'] for r in pair) or request not in pair
                or any(r['signal_key']!=request['signal_key'] or r['side']!=request['side'] for r in pair)):
            raise ValueError('P2_GROUP_INVALID_PAIR')
        store,evidence,snapshot=self.capture(pair)
        from .account_funds import require_entry_funds
        require_entry_funds(snapshot)
        if store.read()['groups']:
            result=store.reconcile(evidence,snapshot=snapshot,now=b.clock())
            if result['status']!='RECONCILED':raise ValueError('P2_GROUP_RECONCILIATION_REQUIRED')
        from trading_app.p2.demo.manual_exposure import require_known
        require_known(snapshot)
        key=request['signal_key'];existing=store.read()['groups'].get(key)
        lineage=self.lineage(pair)
        if existing:
            if any(existing['contract'][k]!=v for k,v in lineage.items()):
                raise ValueError('P2_LINKED_ENTRY_LINEAGE_CHANGED')
            for r in pair:
                leg=existing['legs'].get(r['client_key'])
                if not leg or leg['request_digest']!=contract(r):raise ValueError('P2_GROUP_REQUEST_CHANGED')
            required = pair if require_pair_reserved else (request,)
            if any(existing['legs'][r['client_key']]['state']!='RESERVED' for r in required):
                raise ValueError('P2_GROUP_ALREADY_ATTEMPTED')
            totals=store.exposure(store.read())
            if totals['unbooked_margin']+totals['risk']>number(snapshot['free_margin']):
                raise ValueError('P2_GROUP_MARGIN_LIMIT')
            return
        legs=[dict(client_key=r['client_key'],allocation=r['allocation'],request_digest=contract(r),**self.amounts(r)) for r in pair]
        store.reserve(key,**lineage,side=request['side'],legs=legs,snapshot=snapshot,now=b.clock())
