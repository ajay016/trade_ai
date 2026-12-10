"""Account-bound DEMO broker adapter. Disarmed unless given an explicit permit.

Only this module may call the native submission API. The controller issues permits.
Uncertain sends are never retried; reconciliation reads broker evidence only.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import timedelta
from .fill_mode import market_fill
from .account_history import history_window
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import json
from threading import Event
import time
import uuid

from trading_app.p2.demo.engine import confirmed, accepted
from trading_app.p2.demo.pending import (POLICY, native_limit_request, verify_limit_order,
    check_limit_pair, pending_confirmed, terminal_confirmed)
from trading_app.p2.demo.native_checks import NativeChecks
from trading_app.p2.shadow.inputs import fingerprint, number, timestamp
from trading_app.p2.storage.journal import WriterLock, atomic_json, utcnow


def signed(value):
    try:
        if isinstance(value, bool):
            raise ValueError()
        result = Decimal(str(value))
        if not result.is_finite():
            raise ValueError()
        return result
    except (InvalidOperation, ValueError):
        raise ValueError('P2_DEMO_INVALID_BROKER_NUMBER') from None


@dataclass(frozen=True)
class DemoPermit:
    account_key: str
    settings_digest: str
    expires_at: str
    fresh_shadow_verified: bool
    # The controller validates signed local consent and retained rehearsal evidence.
    owner_approved: bool


class NativeBroker(NativeChecks):
    # The historical owner demo bootstrap required exactly $100. Product
    # accounts have a separate explicit identity/approval binding instead.
    requires_100_start_balance = True
    def __init__(self, source, settings, ledger_path, engine_path, identity_secret, *, clock=utcnow, permit=None, pending_enabled=False, ledger_scope='owner_demo'):
        super().__init__(source)
        if len(identity_secret) < 32:
            raise ValueError('P2_DEMO_IDENTITY_SECRET_INVALID')
        self.settings, self.path, self.engine_path = settings, ledger_path, engine_path
        self.secret, self.clock, self.permit = identity_secret, clock, permit
        self.pairs = {}
        self.closed_history = {}
        self.pending_enabled = pending_enabled
        self.replacement_enabled = False
        # Activation requires separately validated account-bound policy; default
        # remains single-group and does not change existing signed settings.
        self.max_active_groups = 1
        account = source.check_identity()
        token = hmac.new(identity_secret, str([account.login, account.server]).encode(), hashlib.sha256).hexdigest()
        self.binding = token
        with WriterLock(self.path.with_suffix('.lock')):
            if not self.path.exists():
                # A new ledger epoch changes the engine binding. Deleting a ledger
                # cannot reset loss limits behind an existing engine's back.
                equity = number(account.equity, positive=self.requires_100_start_balance)
                balance = number(account.balance, positive=self.requires_100_start_balance)
                from .equity_sizing import risk_limit
                if equity == 0 and risk_limit(settings) is not None:
                    # Fixed-cap policies bind their margin ceiling to opening equity.
                    raise ValueError('ACCOUNT_OPENING_EQUITY_REQUIRED')
                state = {'version': 1, 'binding': token, 'epoch': uuid.uuid4().hex,
                         'settings_digest': settings.digest, 'scope': ledger_scope,
                         'started_at': clock().isoformat(), 'baseline_equity': str(equity),
                         'starting_balance': str(balance), 'attempts': {}}
                atomic_json(self.path, state)
            self.read()

    def read(self):
        return self._decode_ledger(self.path.read_bytes())

    def _decode_ledger(self, raw):
        state = json.loads(raw)
        if state['version'] != 1 or state['binding'] != self.binding or state['settings_digest'] != self.settings.digest:
            raise ValueError('P2_DEMO_LEDGER_BINDING_CHANGED')
        return state

    def account_key(self):
        # The native journal is replaced atomically. Verify its exact bytes,
        # including after a restart/epoch change; never cache a mutable ledger.
        raw = self.path.read_bytes()
        identity = (self.binding, self.settings.digest, getattr(self, '_scope', None))
        cached = getattr(self, '_account_key_proof', None)
        if cached and cached[0] == identity and cached[1] == raw:
            return cached[2]
        state = self._decode_ledger(raw)
        key = fingerprint([state['binding'], state['epoch']])
        self._account_key_proof = identity, raw, key
        return key

    def authorized(self, *, management=False):
        if self.max_active_groups>1:
            if not hasattr(self,'concurrency_guard'):
                raise ValueError('P2_GROUP_CONCURRENCY_NOT_APPROVED')
            self.concurrency_guard()
        guard = (getattr(self, 'management_authorization_guard', None) if management else None)
        guard = guard or getattr(self, 'authorization_guard', None)
        if guard:
            guard()
        if hasattr(self,'stop_cap_guard'):
            self.stop_cap_guard()
        if hasattr(self,'pending_guard'):
            self.pending_guard()
        if hasattr(self,'replacement_guard'):
            self.replacement_guard()
        p = self.permit
        if (p is None or p.owner_approved is not True or p.fresh_shadow_verified is not True or
                p.account_key != self.account_key() or p.settings_digest != self.settings.digest or
                self.clock() >= timestamp(p.expires_at)):
            raise ValueError('P2_DEMO_NATIVE_NOT_ARMED')
        from trading_app.p2.demo.equity_sizing import POLICY as EQUITY_POLICY
        if self.requires_100_start_balance and self.settings.lots_per_allocation != EQUITY_POLICY and number(self.read()['starting_balance']) != Decimal('100'):
            raise ValueError('P2_DEMO_EXPECTED_100_START_BALANCE')
        self.source.check_identity()
        if self.engine_path.with_suffix('.stop').exists():
            raise ValueError('P2_DEMO_HALTED')

    def reconciliation_snapshot(self):
        # Pass this proof only to the caller reconciling this exact snapshot.
        closed = {}
        facts = self.snapshot(require_fresh_quote=False, closed_proofs=closed)
        return facts, closed

    def snapshot(self, *, require_fresh_quote=True, closed_proofs=None):
        # MT5 account, positions and deal history are separate reads. Retry the
        # entire observation, never a submission, when a close/fill crosses them.
        retryable = {'P2_DEMO_UNRECONCILED_BALANCE_CHANGE',
                     'P2_DEMO_UNMAPPED_CONTROLLER_DEAL',
                     'P2_DEMO_ACCOUNT_HISTORY_INCOMPLETE',
                     'P2_DEMO_SNAPSHOT_CHANGED'}
        failures = []
        for attempt in range(3):
            try:
                options = {} if closed_proofs is None else {'closed_proofs':closed_proofs}
                facts = self._snapshot_once(require_fresh_quote=require_fresh_quote, **options)
            except ValueError as error:
                if str(error) not in retryable:
                    raise
                failures.append(dict(code=str(error), **getattr(error, 'diagnostics', {})))
                if attempt == 2:
                    self._snapshot_diagnostics(failures, 'BLOCKED')
                    raise
                time.sleep(0.1)
            else:
                if failures:
                    self._snapshot_diagnostics(failures, 'RECOVERED')
                return facts

    def _snapshot_diagnostics(self, failures, outcome):
        # Local numeric evidence only; never serialize account IDs or credentials.
        self.last_snapshot_diagnostics = dict(checked_at=self.clock().isoformat(),
            outcome=outcome, failed_reads=failures, max_reads=3, orders_sent=0)
        try:
            atomic_json(self.path.with_suffix('.snapshot-check.json'), self.last_snapshot_diagnostics)
        except OSError:
            # A diagnostic write must not turn a recovered observation into a halt.
            pass

    @staticmethod
    def _exposure_version(rows):
        if rows is None:
            raise ValueError('P2_DEMO_EXPOSURE_UNKNOWN')
        # Exclude floating P/L and market price: ordinary ticks are not lifecycle
        # changes. Include partial fills, protection and pending-order volume.
        names = ('ticket', 'identifier', 'type', 'symbol', 'volume', 'volume_current',
                 'price_open', 'sl', 'tp', 'time_expiration')
        return sorted(tuple(str(getattr(row, key, None)) for key in names) for row in rows)

    def _closed_deals_by_position(self, state):
        # Product accounts already require a complete account history for cash
        # reconciliation. One broker read can verify old position histories too.
        if not getattr(self, 'product_binding', None) or not any(
                a.get('status') == 'CLOSED' for a in state['attempts'].values()):
            return None, {}
        self.source.check_identity()
        deals = history_window(self.source, 'history_deals_get', timestamp(state['started_at']), self.clock())
        if deals is None or len(deals) > 10000:
            raise ValueError('P2_DEMO_ACCOUNT_HISTORY_UNAVAILABLE')
        by_position = {}
        for deal in deals:
            by_position.setdefault(deal.position_id, []).append(deal)
        return deals, by_position

    def _ledger_evidence(self, attempt, state, positions, by_position):
        req = attempt['request']
        pos = attempt.get('position_id')
        previous = attempt.get('evidence') or {}
        if (attempt.get('status') != 'CLOSED' or not previous.get('history_verified')
                or not pos or positions is None or any(p.identifier == pos for p in positions)):
            return self.evidence(req, ledger=state, snapshot_positions=None)
        deals = by_position.get(pos, ())
        # A partial time window must never validate or seed a historical proof.
        if not deals or sorted(d.ticket for d in deals) != previous.get('deal_tickets'):
            return self.evidence(req, ledger=state, snapshot_positions=positions)
        version = (state['epoch'], req, attempt.get('order_ticket'), attempt.get('submitted_price'),
                   tuple(tuple(d) if isinstance(d, tuple) else tuple(sorted(vars(d).items())) for d in deals))
        cached = self.closed_history.get(req['client_key'])
        if cached and cached[0] == version and cached[1] == previous:
            return previous
        proof = self.evidence(req, ledger=state, snapshot_positions=positions, snapshot_deals=deals)
        if proof.get('status') == 'CLOSED' and proof.get('history_verified'):
            self.closed_history[req['client_key']] = version, proof
        return proof

    def _snapshot_once(self, *, require_fresh_quote=True, closed_proofs=None):
        facts = super().snapshot(require_fresh_quote=require_fresh_quote)
        raw_ledger = self.path.read_bytes()
        state = self._decode_ledger(raw_ledger)
        account = self.source.check_identity()
        balance = signed(account.balance)
        positions = self.source.module.positions_get()
        if positions is None:
            raise ValueError('P2_DEMO_EXPOSURE_UNKNOWN')
        orders=self.source.module.orders_get()
        if orders is None:
            raise ValueError('P2_DEMO_EXPOSURE_UNKNOWN')
        exposure = (self._exposure_version(positions), self._exposure_version(orders))
        known_orders={a.get('order_ticket'):a for a in state['attempts'].values() if a.get('order_ticket')}
        facts['pending_orders']=[{'signal_key':known_orders[o.ticket]['request']['signal_key']
            if o.ticket in known_orders else 'EXISTING_EXPOSURE'} for o in orders]
        # Preserve historical accounting across restart for reports, not entry
        # eligibility. The owner removed the cumulative-loss gate. Cash movements
        # that do not reconcile to our known trading ledger block later entries.
        closed_net = Decimal(0); spent = Decimal(0); known_tickets = set()
        verified_positions = {}
        if closed_proofs is not None:
            closed_proofs.clear()  # Discard every proof from a rejected snapshot attempt.
        deal_history, by_position = self._closed_deals_by_position(state)
        for attempt in state['attempts'].values():
            evidence = self._ledger_evidence(attempt, state, positions, by_position)
            if closed_proofs is not None and evidence['status'] == 'CLOSED' and evidence.get('history_verified'):
                closed_proofs[attempt['request']['client_key']] = (attempt['request'], evidence)
            if evidence['status'] == 'UNKNOWN':
                raise ValueError('P2_DEMO_RECONCILIATION_REQUIRED')
            # A pending order can fill between reconciliation cycles. Its old
            # durable position_id may be empty; current verified deal/position
            # evidence, not that stale cache, establishes snapshot ownership.
            if confirmed(attempt['request'], evidence):
                verified_positions[evidence['position_id']] = attempt
            net = signed(evidence['net_realized_usd'])
            tickets = set(evidence.get('deal_tickets', []))
            if known_tickets & tickets:
                raise ValueError('P2_DEMO_DUPLICATE_ACCOUNT_DEAL')
            known_tickets.update(tickets)
            closed_net += net
            spent += max(Decimal(0), -net)
        facts['positions'] = [{'signal_key': verified_positions[p.identifier]['request']['signal_key']
                               if p.identifier in verified_positions else 'EXISTING_EXPOSURE',
                               'client_key': verified_positions[p.identifier]['request']['client_key']
                               if p.identifier in verified_positions else None,
                               'volume': str(p.volume),
                               'floating_net_usd': str(signed(p.profit)+signed(p.swap))} for p in positions]
        from trading_app.p2.demo.manual_exposure import observe
        manual=observe(self,positions,orders,set(verified_positions),set(known_orders))
        facts['manual_exposure']=manual
        for p,row in zip(positions,facts['positions']):
            if p.identifier in manual['position_ids']:row['signal_key']='MANUAL_EXPOSURE'
        for o,row in zip(orders,facts['pending_orders']):
            if o.ticket in manual['order_tickets']:row['signal_key']='MANUAL_EXPOSURE'
        floating_loss = sum(max(Decimal(0), -(signed(p.profit) + signed(p.swap))) for p in positions)
        from trading_app.p2.demo.account_movements import reconcile
        cash, external_net, external_losses = reconcile(self, state, balance, closed_net, known_tickets, **({} if deal_history is None else {'deals':deal_history}))
        current_exposure = (self._exposure_version(self.source.module.positions_get()),
                            self._exposure_version(self.source.module.orders_get()))
        current_account = self.source.check_identity()
        if balance != signed(current_account.balance) or exposure != current_exposure or self.path.read_bytes() != raw_ledger:
            raise ValueError('P2_DEMO_SNAPSHOT_CHANGED')
        equity = signed(current_account.equity)
        facts.update(account_key=self.account_key(), balance_usd=str(balance), equity_usd=str(equity),
                     margin_free=str(signed(current_account.margin_free)),
                     loss_used_usd=str(max(spent + external_losses + floating_loss,
                                          number(state['baseline_equity']) + cash - equity, Decimal(0))),
                     loss_basis='PERSISTENT_ANCHOR_AND_RECONCILED_DEAL_LOSSES', realized_net_usd=str(closed_net),
                     external_cashflow_usd=str(cash), external_realized_net_usd=str(external_net))
        # Deal/account reconciliation can outlive the sampled tick. Refresh at
        # this boundary, before plans use it, without repeating any submission.
        if require_fresh_quote and (self.clock()-timestamp(facts['quote_at'])).total_seconds()>float(self.settings.max_quote_age_seconds):
            facts.update(self.quote_snapshot(require_fresh_quote=True))
        return facts

    def prepare_pair(self, requests):
        from .group_sizing import valid_group
        indices = [r['allocation'] for r in requests]
        layout = requests[0].get('group_layout') if requests else None
        if (not valid_group(indices) or indices != sorted(indices)
                or not layout and indices != [1, 2]
                or any(r.get('group_layout') != layout for r in requests)):
            raise ValueError('P2_DEMO_PAIR_INVALID')
        if any(r.get('equity_sizing') != requests[0].get('equity_sizing') for r in requests):
            raise ValueError('P2_EQUITY_SIZING_PAIR_MISMATCH')
        from trading_app.p2.demo.equity_sizing import request_lots
        sizing_policy = dict(lot_overrides=getattr(self,'lot_overrides',()),
                             channel_lot_increases=getattr(self,'channel_lot_increases',False),
                             account_key=self.account_key())
        if layout:
            from .group_sizing import volumes
            from .equity_sizing import lots
            base = lots(self.settings, sizing_policy, requests[0].get('equity_sizing'))
            expected = volumes(base, len(layout['provider_prices']), layout['volume_min'], layout['volume_step'])
            if indices != list(expected) or layout['allocations'] != indices:
                raise ValueError('P2_DEMO_PAIR_INVALID')
        if any(number(r['volume']) != request_lots(self.settings,sizing_policy,r) for r in requests):
            raise ValueError('P2_DEMO_VOLUME_INVALID')
        from trading_app.p2.demo.native_groups import NativeGroups
        NativeGroups(self).refresh_unsent(requests)
        self.pairs[requests[0]['signal_key']] = requests

    def _entry_snapshot(self, request):
        snapshot = self.snapshot()
        if self.max_active_groups>1:
            from trading_app.p2.demo.native_groups import NativeGroups
            snapshot=NativeGroups(self).project(snapshot,request['signal_key'])
        return snapshot

    def check(self, request, *, pair_snapshot=None):
        """Check each order against the account observation for its dispatch."""
        snapshot = self._entry_snapshot(request) if pair_snapshot is None else pair_snapshot
        if request.get('entry_kind')=='LIMIT':
            if not self.pending_enabled or request.get('pending_policy')!=POLICY:
                raise ValueError('P2_DEMO_PENDING_NOT_APPROVED')
            pair=self.pairs.get(request['signal_key'])
            if not pair:
                raise ValueError('P2_DEMO_PAIR_NOT_PREPARED')
            from trading_app.p2.demo.pending import limit_plans
            signal={'key':request['signal_key'],'side':request['side'],'entry_low':request['price'],
                    'entry_high':request['price'],'sl':request['sl'],
                    'targets':{r['allocation']:r['tp'] for r in pair},'valid_until':request['valid_until'],
                    'pending_expires_at':request['expires_at']}
            layout = request.get('group_layout')
            signal['trades_per_group'] = 3 if layout else 2
            if layout:
                signal['provider_targets'] = dict(enumerate(layout['provider_prices'], 1))
            if request.get('equity_sizing'):
                signal['equity_sizing'] = request['equity_sizing']
            if self.clock()>timestamp(request['valid_until']):
                raise ValueError('P2_DEMO_STALE_SIGNAL')
            computed=limit_plans(signal,snapshot,self.settings,self.clock())
            if request not in pair or len(pair)!=len(computed) or any(
                    any(r.get(k)!=c.get(k) for k in ('symbol','side','price','sl','tp','volume','expires_at','pending_policy'))
                    for r,c in zip(pair,computed)):
                raise ValueError('P2_DEMO_PAIR_INVALID')
            if timestamp(request['expires_at'])>self.clock()+timedelta(hours=1):
                raise ValueError('P2_DEMO_PENDING_POLICY_INVALID')
            reserved={r['client_key'] for r in pair if pending_confirmed(r,self.evidence(r))}
            return not check_limit_pair(self,pair,snapshot,self.settings,reserved=reserved)['blockers']
        s, m = self.settings, self.source.module
        from .engine import account_mode_allowed
        if not account_mode_allowed(snapshot,s) or not all(snapshot[k] for k in ('hedging', 'connected', 'trade_allowed')):
            raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
        if snapshot['server'] != s.expected_server or snapshot['symbol'] != s.broker_symbol or snapshot['currency'] != 'USD':
            raise ValueError('P2_DEMO_ACCOUNT_OR_TERMINAL_INVALID')
        if snapshot['pending_orders'] or any(p['signal_key'] != request['signal_key'] for p in snapshot['positions']):
            raise ValueError('P2_DEMO_EXPOSURE_LIMIT')
        if not 0 <= (self.clock() - timestamp(snapshot['quote_at'])).total_seconds() <= float(s.max_quote_age_seconds):
            raise ValueError('P2_DEMO_STALE_QUOTE')
        if self.clock() > timestamp(request['valid_until']):
            raise ValueError('P2_DEMO_STALE_SIGNAL')
        side = m.ORDER_TYPE_BUY if request['side'] == 'BUY' else m.ORDER_TYPE_SELL
        direction = 1 if request['side'] == 'BUY' else -1
        bid, ask = number(snapshot['bid'], positive=True), number(snapshot['ask'], positive=True)
        price = ask if direction == 1 else bid
        exit_price = bid if direction == 1 else ask
        if ask < bid or ask - bid > number(s.max_spread):
            raise ValueError('P2_DEMO_SPREAD_LIMIT')
        if request.get('entry_context'):
            # A fresh executable quote is judged against the provider's entry,
            # not against a stale intermediate quote. Recompute protection/risk
            # before admitting it; changed capped protection needs a new plan.
            from trading_app.p2.demo.engine import plans
            pair = self.pairs.get(request['signal_key'])
            if not pair or request not in pair:
                raise ValueError('P2_DEMO_PAIR_NOT_PREPARED')
            signal = dict(request['entry_context'], key=request['signal_key'],
                          side=request['side'], valid_until=request['valid_until'],
                          targets={r['allocation']:r['tp'] for r in pair})
            layout = request.get('group_layout')
            signal['trades_per_group'] = 3 if layout else 2
            if layout:
                signal['provider_targets'] = dict(enumerate(layout['provider_prices'], 1))
            if request.get('equity_sizing'):
                signal['equity_sizing'] = request['equity_sizing']
            computed = plans(signal, snapshot, s, self.clock())
            expected = next((r for r in computed if r['allocation'] == request['allocation']), None)
            if expected is None or len(computed) != len(pair):
                raise ValueError('P2_DEMO_PAIR_INVALID')
            if any(request[k] != expected[k] for k in ('symbol','side','volume','sl','tp')):
                raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
        elif abs(price - number(request['price'])) > number(s.slippage_buffer):
            # Legacy durable requests have no original entry bounds to validate.
            raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
        lot = number(request['volume'], positive=True)
        from trading_app.p2.demo.equity_sizing import request_lots, exceeds_cap
        if (request['symbol'] != s.broker_symbol or lot != request_lots(s,snapshot,request) or
                not number(snapshot['volume_min']) <= lot <= number(snapshot['volume_max']) or lot % number(snapshot['volume_step'])):
            raise ValueError('P2_DEMO_VOLUME_INVALID')
        raw = m.symbol_info(s.broker_symbol)
        market_fill(raw,product=hasattr(self,'product_binding'))
        tick = number(snapshot['tick_size'], positive=True)
        sl, tp = number(request['sl'], positive=True), number(request['tp'], positive=True)
        if (sl % tick or tp % tick or direction * (exit_price-sl) <= 0 or
                direction * (exit_price-sl) < number(snapshot['stops_distance']) or
                direction * (tp-exit_price) < number(snapshot['stops_distance']) or
                direction * (tp-price) <= number(s.slippage_buffer)):
            raise ValueError('P2_DEMO_PROTECTION_INVALID')
        pair = self.pairs.get(request['signal_key'])
        if pair is None:
            raise ValueError('P2_DEMO_PAIR_NOT_PREPARED')
        risk = number(s.cost_buffer_usd); margin = Decimal(0)
        state = self.read()
        for plan in pair:
            previous = state['attempts'].get(plan['client_key'])
            if previous:
                evidence = self.evidence(plan)
                if not confirmed(plan, evidence):
                    raise ValueError('P2_DEMO_FIRST_LEG_NOT_PROTECTED')
                start = float(evidence['price'])
            else:
                start = float(price + direction * number(s.slippage_buffer))
                needed = m.order_calc_margin(side, s.broker_symbol, float(plan['volume']), start)
                if needed is None:
                    raise ValueError('P2_DEMO_BROKER_CALCULATION_UNAVAILABLE')
                margin += number(needed)
            loss = m.order_calc_profit(side, s.broker_symbol, float(plan['volume']), start, float(plan['sl']))
            if loss is None or signed(loss) >= 0:
                raise ValueError('P2_DEMO_BROKER_CALCULATION_UNAVAILABLE')
            risk -= signed(loss)
        if exceeds_cap(s,risk):
            raise ValueError('P2_DEMO_COMBINED_RISK_LIMIT')
        if margin + risk > number(snapshot['margin_free']):
            raise ValueError('P2_DEMO_COMBINED_MARGIN_LIMIT')
        checked = getattr(m.order_check(self.native_request(request, snapshot)), 'retcode', None) == 0
        if checked:
            self.checked_snapshot = (request, snapshot)
        return checked

    def native_request(self, request, snapshot):
        m = self.source.module
        if request.get('entry_kind')=='LIMIT':
            return native_limit_request(m,request,self.source)
        return {'action': m.TRADE_ACTION_DEAL, 'symbol': self.settings.broker_symbol,
                'volume': float(request['volume']),
                'price': float(snapshot['ask' if request['side']=='BUY' else 'bid']
                               if request.get('entry_context') else request['price']),
                'type': m.ORDER_TYPE_BUY if request['side'] == 'BUY' else m.ORDER_TYPE_SELL,
                'sl': float(request['sl']), 'tp': float(request['tp']),
                'deviation': int(number(self.settings.slippage_buffer) / number(snapshot['point'], positive=True)),
                'type_filling': market_fill(m.symbol_info(request['symbol']),product=hasattr(self,'product_binding')), 'type_time': m.ORDER_TIME_GTC,
                'magic': 26091801, 'comment': 'p2:' + request['client_key'][:24]}

    def authorize_unsent_entry(self):
        """Used only before the native send intent; a denied grant cannot have placed this leg."""
        try:
            self.authorized()
        except ValueError as error:
            if str(error)!='PRODUCT_GRANT_UNAVAILABLE':
                raise
            from .quote_guard import NoSendQuoteMove
            raise NoSendQuoteMove({'reason':'PRODUCT_GRANT_UNAVAILABLE'}) from error

    def _prepare_native_entry(self, request, *, pair_snapshot=None, locked_ledgers=None):
        if pair_snapshot is None:
            self.authorize_unsent_entry()
        if locked_ledgers is None:
            state, engine = self.read(), json.loads(self.engine_path.read_bytes())
        else:
            state, engine = locked_ledgers
        if request['client_key'] in state['attempts']:
            raise ValueError('P2_DEMO_ALREADY_ATTEMPTED')
        record = engine['signals'].get(request['signal_key'], {})
        if (engine['account_key'] != self.account_key() or engine['settings_digest'] != self.settings.digest or
                engine['halted'] or record.get('state') != 'SUBMITTING' or
                not any(leg['status'] == 'SUBMITTING' and leg['request'] == request for leg in record.get('legs', []))):
            raise ValueError('P2_DEMO_DURABLE_INTENT_REQUIRED')
        if self.clock() > timestamp(request['valid_until']):
            from .quote_guard import NoSendQuoteMove
            raise NoSendQuoteMove({'reason':'P2_DEMO_STALE_SIGNAL'})
        from trading_app.p2.demo.native_groups import NativeGroups
        try:
            if pair_snapshot is None:
                NativeGroups(self).admit(self.pairs[request['signal_key']],request)
                checked = self.check(request)
            else:
                checked = self.check(request, pair_snapshot=pair_snapshot)
        except ValueError as error:
            # The native send intent below has not been written. This typed
            # proof must never wrap an error from order_send or confirmation.
            if str(error) in {
                    'P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED', 'P2_DEMO_ENTRY_DISTANCE',
                    'P2_DEMO_STALE_QUOTE', 'P2_DEMO_STALE_SIGNAL', 'P2_DEMO_SPREAD_LIMIT',
                    'PRODUCT_GRANT_UNAVAILABLE',
                    'P2_DEMO_PROTECTION_INVALID', 'P2_DEMO_COMBINED_RISK_LIMIT',
                    'P2_DEMO_COMBINED_MARGIN_LIMIT', 'P2_STOP_DISTANCE_30_OR_MORE',
                    'P2_MANUAL_RISK_UNKNOWN', 'P2_GROUP_MARGIN_LIMIT', 'P2_GROUP_GROSS_RISK_LIMIT'}:
                from trading_app.p2.demo.quote_guard import NoSendQuoteMove
                raise NoSendQuoteMove(dict(reason=str(error), planned_price=request['price'],
                    **getattr(error,'diagnostics',{}))) from error
            raise
        if checked is not True:
            raise ValueError('P2_DEMO_BROKER_CHECK_REJECTED')
        if pair_snapshot is not None:
            # The caller rechecks combined funding and ownership for the actual
            # two native prices after both individual broker checks.
            snapshot = pair_snapshot
        elif request.get('entry_context') and request.get('entry_kind') != 'LIMIT':
            checked_request, snapshot = self.checked_snapshot
            if checked_request != request:
                raise ValueError('P2_DEMO_CHECK_REQUEST_MISMATCH')
            # Reserve using the just-checked executable price too. Existing
            # fills retain their immutable requests/evidence; only unsent
            # quote estimates change, never source, volume or protection.
            repriced = [dict(r,price=snapshot['ask' if r['side']=='BUY' else 'bid'])
                        if r['client_key'] not in state['attempts'] else r
                        for r in self.pairs[request['signal_key']]]
            try:
                NativeGroups(self).admit(repriced,next(r for r in repriced if r['allocation'] == request['allocation']))
            except ValueError as error:
                if str(error) in {'P2_GROUP_MARGIN_LIMIT','P2_GROUP_GROSS_RISK_LIMIT','P2_MANUAL_RISK_UNKNOWN'}:
                    from trading_app.p2.demo.quote_guard import NoSendQuoteMove
                    raise NoSendQuoteMove({'reason':str(error)}) from error
                raise
            if not 0 <= (self.clock()-timestamp(snapshot['quote_at'])).total_seconds() <= float(self.settings.max_quote_age_seconds):
                from trading_app.p2.demo.quote_guard import NoSendQuoteMove
                raise NoSendQuoteMove({'reason':'P2_DEMO_STALE_QUOTE'})
        else:
            snapshot = self.snapshot()
            # Pending orders also recheck funding after broker order_check.
            # A new manual position must not slip through the earlier preview.
            try:
                NativeGroups(self).admit(self.pairs[request['signal_key']],request)
            except ValueError as error:
                if str(error) in {'P2_GROUP_MARGIN_LIMIT','P2_GROUP_GROSS_RISK_LIMIT','P2_MANUAL_RISK_UNKNOWN'}:
                    from trading_app.p2.demo.quote_guard import NoSendQuoteMove
                    raise NoSendQuoteMove({'reason':str(error)}) from error
                raise
        native = self.native_request(request, snapshot)
        # Evidence/calculations can take time: refresh authorization/deadline
        # after reservation, still before recording any native send intent.
        if pair_snapshot is None:
            self.authorize_unsent_entry()
        if self.clock() > timestamp(request['valid_until']):
            from trading_app.p2.demo.quote_guard import NoSendQuoteMove
            raise NoSendQuoteMove({'reason':'P2_DEMO_STALE_SIGNAL'})
        attempt = {'request': request, 'attempted_at': self.clock().isoformat(), 'status': 'UNCERTAIN',
                   'order_ticket': None, 'position_id': None,
                   'submitted_price': str(native['price']), 'submitted_quote_at': snapshot['quote_at']}
        if request.get('entry_kind') != 'LIMIT':
            attempt['send_contract'] = dict(comment=native['comment'], magic=native['magic'],
                symbol=native['symbol'], type=native['type'], volume_initial=request['volume'],
                sl=request['sl'], tp=request['tp'])
        else:
            attempt['pending_send_contract'] = dict(native)
        return native, attempt, snapshot

    def submit(self, request):
        with WriterLock(self.path.with_suffix('.lock')):
            native, attempt, _ = self._prepare_native_entry(request)
            state = self.read()
            state['attempts'][request['client_key']] = attempt
            # The second journal protects even direct adapter calls and a crash
            # after the native side effect but before its response is persisted.
            atomic_json(self.path, state)
            send_error = None
            try:
                result = self.source.module.order_send(native)
            except Exception as error:
                # A timeout can follow a real fill. Never resend; use independent
                # history proof below, retaining the original error if unresolved.
                send_error = error
                result = None
            attempt['native_returned_at'] = self.clock().isoformat()
            attempt['retcode'] = getattr(result, 'retcode', None)
            attempt['order_ticket'] = getattr(result, 'order', 0) or None
            attempt['deal_ticket'] = getattr(result, 'deal', 0) or None
            atomic_json(self.path, state)
            return self._confirm_entry(state, request, attempt, send_error)

    def _pair_deadlines(self, prepared):
        deadlines = []
        for request, _, _, _ in prepared:
            self.operation_context.value = ('entry', request)
            self.authorize_unsent_entry()
            deadlines.append(min(timestamp(self.permit.expires_at), timestamp(request['valid_until'])))
        return deadlines

    def submit_entry_pair(self, pair):
        from .quote_guard import require_fresh_snapshot
        if not getattr(self, 'paired_entries', False):
            raise ValueError('PRODUCT_PAIR_DISPATCH_NOT_ENABLED')
        with self._operation('entry', pair[0]), WriterLock(self.path.with_suffix('.lock')):
            self.prepare_pair(pair)
            state = self.read()
            from .native_groups import NativeGroups
            groups = NativeGroups(self)
            stages = {'admission_started_at': self.clock().isoformat()}
            groups.admit(pair, pair[0], require_pair_reserved=True)
            stages['snapshot_started_at'] = self.clock().isoformat()
            snapshot = self._entry_snapshot(pair[0])
            # Read the executable quote after the slower broker history and
            # ownership checks. Both native requests use this checked tick.
            snapshot.update(self.quote_snapshot(require_fresh_quote=True))
            prepared = []
            stages['native_checks_started_at'] = self.clock().isoformat()
            engine_bytes = self.engine_path.read_bytes()
            locked_ledgers = state, json.loads(engine_bytes)
            for request in pair:
                self.operation_context.value = ('entry', request)
                native, attempt, snapshot = self._prepare_native_entry(request, pair_snapshot=snapshot, locked_ledgers=locked_ledgers)
                prepared.append((request, native, attempt, snapshot))
            repriced=[dict(request,price=str(native['price'])) for request,native,_,_ in prepared]
            stages['repriced_admission_started_at'] = self.clock().isoformat()
            groups.admit(repriced, repriced[0], require_pair_reserved=True)
            # Both requests are reserved and checked before either can enter MT5.
            # Refresh the short, request-specific grants after the slow pair checks.
            stages['grants_started_at'] = self.clock().isoformat()
            deadlines = self._pair_deadlines(prepared)
            if self.engine_path.read_bytes() != engine_bytes:
                raise ValueError('P2_DEMO_DURABLE_INTENT_REQUIRED')
            stages['grants_received_at'] = self.clock().isoformat()
            self._verify_identity()
            for request, _, attempt, snapshot in prepared:
                require_fresh_snapshot(snapshot, self.settings, self.clock())
                attempt['independent_pair']=True
                attempt['dispatch_stages'] = stages
                state['attempts'][request['client_key']] = attempt
            release = Event()
            dispatch = False

            def send(native):
                release.wait()
                if not dispatch:
                    return None, None, None
                started=self.clock().isoformat()
                try:
                    result=self.source.module.order_send(native)
                except Exception:
                    result=None
                return result,started,self.clock().isoformat()

            # Each admitted leg gets a sender before the shared release. The coordinator alone journals results.
            with ThreadPoolExecutor(max_workers=len(prepared)) as executor:
                try:
                    calls = {executor.submit(send, native): attempt for _, native, attempt, _ in prepared}
                    # One dispatch decision for both threads. No MT5 call can begin until
                    # both intents have been written and both grants and quotes still pass.
                    atomic_json(self.path, state)
                    try:
                        now = self.clock()
                        if self.engine_path.with_suffix('.stop').exists():
                            raise ValueError('OWNER_ENTRIES_STOPPED')
                        if now >= min(deadlines):
                            from .quote_guard import NoSendQuoteMove
                            raise NoSendQuoteMove({'reason':'PAIR_AUTHORIZATION_OR_ENTRY_WINDOW_EXPIRED'})
                        for _, _, _, snapshot in prepared:
                            require_fresh_snapshot(snapshot, self.settings, now)
                    except ValueError:
                        for request in pair:
                            del state['attempts'][request['client_key']]
                        atomic_json(self.path, state)
                        raise
                    dispatch = True
                finally:
                    release.set()
                for call in as_completed(calls):
                    attempt = calls[call]
                    try:
                        result,started,ended = call.result()
                    except Exception:
                        result,started,ended = None,None,None
                    attempt.update(native_started_at=started,native_returned_at=ended,
                                   retcode=getattr(result, 'retcode', None),
                                   order_ticket=getattr(result, 'order', None) or None,
                                   deal_ticket=getattr(result, 'deal', None) or None)
                    atomic_json(self.path, state)
            return [self._confirm_entry(state, request, attempt)
                    for request, _, attempt, _ in prepared]

    def _confirm_entry(self, state, request, attempt, send_error=None):
        # A successful retcode alone is insufficient: check actual broker
        # deals, position size and server-side SL/TP for this allocation.
        evidence = self.evidence(request)
        # Broker history may lag the send response. Retry reads only, never
        # order_send.
        for delay in (0.1, 0.2, 0.4):
            if evidence['status'] != 'UNKNOWN':
                break
            time.sleep(delay)
            evidence = self.evidence(request)
        if send_error is not None and not (accepted(request, evidence)
                or request.get('entry_kind')=='LIMIT' and terminal_confirmed(request,evidence)):
            raise send_error
        if evidence.get('recovered_order_ticket'):
            attempt['order_ticket'] = evidence['recovered_order_ticket']
            attempt['response_recovered'] = True
        attempt['position_id'] = evidence.get('position_id')
        attempt['evidence'] = evidence
        attempt['initial_confirmation'] = {k: evidence.get(k) for k in
            ('status', 'reason', 'history_lookup', 'history_error_code')}
        attempt['protection_verified'] = confirmed(request,evidence)
        attempt['status'] = evidence['status']
        attempt['evidence_checked_at'] = self.clock().isoformat()
        atomic_json(self.path, state)
        return evidence

    def evidence(self, request, *, ledger=None, snapshot_positions=None, snapshot_deals=None):
        self.source.check_identity()
        # A whole-account scan already holds one validated ledger. The locked
        # writer or end-of-snapshot version check protects it. Broker history
        # and identity are still read live for each request.
        state = self.read() if ledger is None else ledger
        attempt = state['attempts'].get(request['client_key'])
        unknown = {'status': 'UNKNOWN', 'client_key': request['client_key']}
        if (attempt and attempt['request']==request and attempt.get('independent_pair') and
                attempt.get('retcode')==10006 and not attempt.get('order_ticket') and not attempt.get('deal_ticket')):
            return dict(status='REJECTED',client_key=request['client_key'],rejection_verified=True,
                        reason='P2_BROKER_REQUEST_REJECTED',net_realized_usd='0',
                        broker_amounts_signed=dict.fromkeys(('profit','commission','swap','fee'),'0'))
        # INVALID_EXPIRATION is a definitive server rejection. Require its
        # persisted response and no returned order/deal; absence alone is never
        # proof. This does not classify timeouts or lost replies as rejections.
        if (attempt and attempt['request']==request and request.get('entry_kind')=='LIMIT'
                and attempt.get('retcode')==10022 and not attempt.get('order_ticket')
                and not attempt.get('deal_ticket')):
            return dict(status='REJECTED',client_key=request['client_key'],rejection_verified=True,
                        reason='P2_DEMO_INVALID_EXPIRATION',net_realized_usd='0',
                        broker_amounts_signed=dict.fromkeys(('profit','commission','swap','fee'),'0'))
        if not attempt or attempt['request'] != request:
            return unknown
        attempt = dict(attempt)  # Ticket discovery must not mutate the caller's ledger.
        recovered_ticket = None
        if not attempt.get('order_ticket'):
            if request.get('entry_kind')=='LIMIT':
                from .lost_pending import recover_ticket
            else:
                from .lost_entry import recover_ticket
            recovered_ticket = recover_ticket(self, request, attempt, state)
            if not recovered_ticket:
                return unknown
            attempt['order_ticket'] = recovered_ticket
        m = self.source.module
        if request.get('entry_kind')=='LIMIT':
            order_evidence=self.limit_evidence(request,attempt)
            if order_evidence is not None:
                if recovered_ticket and (pending_confirmed(request,order_evidence) or terminal_confirmed(request,order_evidence)):
                    order_evidence['recovered_order_ticket']=recovered_ticket
                return order_evidence
        lookup, lookup_error = 'ORDER_TICKET', None
        cached_deals = snapshot_deals
        if cached_deals is None and attempt.get('position_id'):
            cached_deals = m.history_deals_get(position=int(attempt['position_id']))
        if cached_deals is not None:
            lookup = 'POSITION'
            entries = [d for d in cached_deals if d.order == attempt['order_ticket']]
        else:
            entries = m.history_deals_get(ticket=int(attempt['order_ticket']))
        if entries is None or not entries:
            if entries is None:
                last_error = getattr(m, 'last_error', lambda: (None,))()
                lookup_error = last_error[0]
            # Some installed bridges reject valid order-ticket arguments. A
            # narrow UTC window plus EXACT order identity is an independent
            # lookup, never a guess based on nearest price/time or latest trade.
            cached_deals = None
            sent = timestamp(attempt['attempted_at'])
            end=timestamp(request['expires_at']) if request.get('entry_kind')=='LIMIT' else sent
            window = history_window(self.source,'history_deals_get',sent-timedelta(minutes=5), end+timedelta(minutes=5))
            lookup = 'ORDER_TIME_WINDOW'
            if window is None or len(window) > 10000:
                return unknown | {'reason': 'P2_DEMO_HISTORY_UNAVAILABLE',
                                  'history_lookup': lookup, 'history_error_code': lookup_error}
            entries = [d for d in window if d.order == attempt['order_ticket']]
        if len(entries) != 1:
            return unknown | {'reason': 'P2_DEMO_OPENING_DEAL_NOT_UNIQUE',
                              'history_lookup': lookup, 'history_error_code': lookup_error}
        entry = entries[0]
        expected_side = m.ORDER_TYPE_BUY if request['side'] == 'BUY' else m.ORDER_TYPE_SELL
        if (entry.order != attempt['order_ticket'] or entry.entry != 0 or entry.type != expected_side or
                entry.symbol != request['symbol'] or entry.magic != 26091801 or
                number(entry.volume) != number(request['volume']) or entry.position_id <= 0):
            return unknown
        attempt['position_id'] = entry.position_id
        # No write here: callers may hold the ledger lock. The mapping is persisted
        # with an explicit read-only reconcile, or immediately after a send.
        deals = cached_deals if cached_deals is not None else m.history_deals_get(position=int(entry.position_id))
        positions = m.positions_get() if snapshot_positions is None else snapshot_positions
        if deals is None or positions is None or len(deals) > 100 or len({d.ticket for d in deals}) != len(deals):
            return unknown
        if any(d.position_id != entry.position_id or d.symbol != request['symbol'] or d.entry not in (0, 1) for d in deals):
            return unknown
        opening = [d for d in deals if d.entry == 0]; closing = [d for d in deals if d.entry == 1]
        if len(opening) != 1 or opening[0].ticket != entry.ticket or any(d.type != 1-expected_side for d in closing):
            return unknown
        if any(number(d.volume)<=0 for d in closing):return unknown
        exit_volume = sum(number(d.volume) for d in closing)
        costs = {k: str(sum(signed(getattr(d, k, None)) for d in deals)) for k in ('profit', 'commission', 'swap', 'fee')}
        net = str(sum(signed(value) for value in costs.values()))
        present = [p for p in positions if p.identifier == entry.position_id]
        self.source.check_identity()
        base = {'submitted_price': attempt.get('submitted_price', request['price']),
                'client_key': request['client_key'], 'position_id': entry.position_id,
                'net_realized_usd': net, 'broker_amounts_signed': costs,
                'deal_tickets': sorted(d.ticket for d in deals),
                'history_lookup': lookup, 'history_error_code': lookup_error}
        if recovered_ticket:
            base['recovered_order_ticket'] = recovered_ticket
        from trading_app.p2.demo.exit_comparison import deal_chronology
        chronology=deal_chronology(entry, closing)
        from .account_history import utc_fill_time
        for effect in chronology.values():
            if effect:effect['at']=utc_fill_time(self.source,timestamp(effect['at'])).isoformat()
        base.update(chronology)
        from .partial_reduction import final_exit_by_tp
        base['closed_by_tp']=final_exit_by_tp(closing,getattr(m,'DEAL_REASON_TP',5))
        if not present and exit_volume == number(request['volume']):
            # A flat ticket proves the position closed. Reconciliation must also
            # distinguish our requested exit from a manual, TP or SL exit.
            base['exit_fills'] = [
                dict(ticket=d.ticket, order=d.order, volume=str(d.volume),
                     management_comment=getattr(d, 'comment', '') if getattr(d, 'magic', 0) == 26091801
                     and str(getattr(d, 'comment', '')).startswith('p2manage:') else '')
                for d in closing]
            return base | {'status': 'CLOSED', 'history_verified': True}
        if len(present) != 1:
            return unknown
        p = present[0]
        # A manual partial close is not an opening partial fill. Keep the full
        # immutable opening request, prove every exit against its position ID,
        # then manage only the exact positive remainder observed at the broker.
        if exit_volume:
            remaining=number(p.volume)
            if (remaining<=0 or remaining+exit_volume!=number(entry.volume)
                    or p.symbol!=entry.symbol or p.type!=expected_side
                    or number(p.price_open)!=number(entry.price)):
                return unknown
            base.update(history_verified=True,close=None,partial_reduction=dict(
                request_digest=fingerprint(request),position_id=int(entry.position_id),
                original_volume=request['volume'],closed_volume=str(exit_volume),remaining_volume=str(remaining)))
        raw=m.symbol_info(request['symbol'])
        step=getattr(raw,'trade_tick_size',0) or getattr(raw,'point',0)
        def canonical(name, value):
            if name in ('sl','tp') and number(value)>0:
                from trading_app.p2.demo.management_execution import broker_price
                try:value=broker_price(value,step)
                except ValueError:pass  # Preserve real mismatches for reconciliation.
            return request[name] if number(value) == number(request[name]) else str(number(value))
        from trading_app.p2.demo.management_execution import protection
        expected=protection(self,request)
        if expected!={k:request[k] for k in ('sl','tp')}:
            base['managed_protection']=dict(expected,client_key=request['client_key'])
        evidence = base | {'status': 'FILLED', 'side': 'BUY' if p.type == m.ORDER_TYPE_BUY else 'SELL',
                       'symbol': p.symbol, 'volume': canonical('volume', p.volume), 'price': str(number(p.price_open)),
                       'sl': canonical('sl', p.sl), 'tp': canonical('tp', p.tp)}
        from trading_app.p2.demo.protection_drift import attach
        return attach(self,request,attempt,evidence,expected)

    def limit_evidence(self,request,attempt):
        """Exact ticket + unchanged native contract; absence alone proves nothing."""
        m=self.source.module
        unknown={'status':'UNKNOWN','client_key':request['client_key']}
        live=m.orders_get()
        if live is None:
            return unknown
        matching=[o for o in live if o.ticket==attempt['order_ticket']]
        if matching:
            if len(matching)!=1 or not verify_limit_order(m,matching[0],request,self.source):
                return unknown
            o=matching[0]
            if o.state!=m.ORDER_STATE_PLACED or number(o.volume_current)!=number(request['volume']):
                return unknown | {'reason':'P2_DEMO_PARTIAL_PENDING_REQUIRES_REVIEW'}
            return {'status':'PENDING','client_key':request['client_key'],'pending_verified':True,
                    'net_realized_usd':'0','broker_amounts_signed':dict.fromkeys(('profit','commission','swap','fee'),'0')}
        history=m.history_orders_get(ticket=int(attempt['order_ticket']))
        if not history:
            history=history_window(self.source,'history_orders_get',timestamp(attempt['attempted_at'])-timedelta(minutes=5),
                                         timestamp(request['expires_at'])+timedelta(minutes=5))
            if history is not None:
                history=[o for o in history if o.ticket==attempt['order_ticket']] if len(history)<=10000 else None
        if history is None or len(history)!=1 or history[0].ticket!=attempt['order_ticket']:
            return unknown | {'reason':'P2_DEMO_PENDING_HISTORY_UNAVAILABLE'}
        o=history[0]
        if o.state==m.ORDER_STATE_FILLED:
            from trading_app.p2.demo.pending import verify_filled_limit_order
            if not verify_filled_limit_order(m,o,request,self.source):
                return unknown | {'reason':'P2_DEMO_FILLED_LIMIT_CONTRACT_MISMATCH'}
            # Fill may be hours after placement. Main deal lookup uses the entire
            # bounded resting lifetime, then exact order and position identity.
            return None
        if not verify_limit_order(m,o,request,self.source):
            return unknown | {'reason':'P2_DEMO_PENDING_CONTRACT_MISMATCH'}
        statuses={m.ORDER_STATE_CANCELED:'CANCELED',m.ORDER_STATE_EXPIRED:'EXPIRED',m.ORDER_STATE_REJECTED:'REJECTED'}
        if o.state not in statuses or getattr(o,'position_id',0)!=0 or number(o.volume_current)!=number(request['volume']):
            return unknown
        deals=history_window(self.source,'history_deals_get',timestamp(attempt['attempted_at'])-timedelta(minutes=5),
                                  timestamp(request['expires_at'])+timedelta(minutes=5))
        if deals is None or len(deals)>10000 or any(d.order==attempt['order_ticket'] for d in deals):
            return unknown
        self.source.check_identity()
        return {'status':statuses[o.state],'client_key':request['client_key'],'history_verified':True,
                'net_realized_usd':'0','broker_amounts_signed':dict.fromkeys(('profit','commission','swap','fee'),'0')}

    def cancel(self,request):
        with WriterLock(self.path.with_suffix('.lock')):
            self.authorized(management=True)
            if not self.pending_enabled or request.get('pending_policy')!=POLICY:
                raise ValueError('P2_DEMO_PENDING_NOT_APPROVED')
            state=self.read(); attempt=state['attempts'].get(request['client_key'])
            engine=json.loads(self.engine_path.read_text())
            record=engine['signals'].get(request['signal_key'],{})
            if (not attempt or attempt['request']!=request or engine['account_key']!=self.account_key()
                    or record.get('state')!='CANCELING'
                    or not any(l['request']==request for l in record.get('legs',[]))):
                raise ValueError('P2_DEMO_DURABLE_INTENT_REQUIRED')
            evidence=self.evidence(request)
            if not pending_confirmed(request,evidence):
                return evidence
            if attempt.get('cancel_attempted_at'):
                raise ValueError('P2_DEMO_CANCEL_ALREADY_ATTEMPTED')
            snapshot=self.snapshot()
            raw=self.source.module.symbol_info(request['symbol'])
            freeze=number(getattr(raw,'trade_freeze_level',0))*number(snapshot['point'])
            quote=number(snapshot['ask' if request['side']=='BUY' else 'bid'])
            if freeze and abs(quote-number(request['price']))<=freeze:
                raise ValueError('P2_DEMO_PENDING_FROZEN')
            # The intent survives a lost response. Never resend REMOVE on restart.
            attempt['cancel_attempted_at']=self.clock().isoformat()
            atomic_json(self.path,state)
            self.authorized(management=True)
            lost_response=False
            try:
                result=self.source.module.order_send({'action':self.source.module.TRADE_ACTION_REMOVE,
                                                       'order':int(attempt['order_ticket'])})
                attempt['cancel_retcode']=getattr(result,'retcode',None)
            except Exception:
                # REMOVE may have succeeded before the transport failed. Never
                # send it twice: exact history (or a verified racing fill) is the
                # only evidence that permits the sequence to continue.
                lost_response=True
                attempt['cancel_response_lost']=True
            atomic_json(self.path,state)
            evidence=self.evidence(request)
            for delay in (0.1,0.2,0.4):
                if terminal_confirmed(request,evidence) or confirmed(request,evidence):
                    break
                time.sleep(delay)
                evidence=self.evidence(request)
            attempt['evidence']=evidence; attempt['status']=evidence['status']
            attempt['position_id']=evidence.get('position_id')
            atomic_json(self.path,state)
            if lost_response and not (terminal_confirmed(request,evidence) or confirmed(request,evidence)):
                raise ValueError('P2_DEMO_CANCEL_UNCONFIRMED')
            return evidence

    def reconcile(self):
        from trading_app.p2.demo.management_execution import refresh,read
        refresh(self)
        if any(a['status']=='ATTEMPTED' for a in read(self)['actions'].values()):
            raise ValueError('P2_MANAGEMENT_UNCONFIRMED')
        with WriterLock(self.path.with_suffix('.lock')):
            state = self.read()
            _, by_position = self._closed_deals_by_position(state)
            positions = self.source.module.positions_get() if by_position else None
            for attempt in state['attempts'].values():
                evidence = self._ledger_evidence(attempt, state, positions, by_position)
                attempt['evidence'] = evidence
                if evidence.get('recovered_order_ticket') and (accepted(attempt['request'], evidence)
                        or terminal_confirmed(attempt['request'],evidence)):
                    attempt['order_ticket'] = evidence['recovered_order_ticket']
                    attempt['response_recovered'] = True
                if confirmed(attempt['request'],evidence):attempt['protection_verified']=True
                attempt['position_id'] = evidence.get('position_id')
                attempt['status'] = evidence['status']
                if attempt.get('replacement_close') and evidence['status']=='CLOSED':
                    attempt['replacement_close']['status']='CLOSED'
            self.source.check_identity()
            if state != self.read():
                atomic_json(self.path, state)
            return state

    def manage(self,request,operation,key,deadline):
        # Serialize amendments with entry admission across the final native send.
        # Releasing the writer lock between risk validation and submission would
        # let another entry spend the same account capacity.
        with WriterLock(self.path.with_suffix('.lock')):
            return self._manage(request,operation,key,deadline)

    def _manage(self,request,operation,key,deadline):
        from trading_app.p2.demo.management_execution import read,refresh,ManagementPreflightRejected
        refresh(self)
        previous=read(self)['actions'].get(key,{})
        if (previous.get('status')=='RETRY_PENDING'
                and self.clock()<timestamp(previous['next_retry_at'])):
            return 'RETRY_PENDING'
        # Bound each dispatch; later heartbeats can retry a proven rejection.
        # The original channel deadline is never extended by this loop.
        for attempt in range(3):
            refresh(self)
            try:
                outcome=self._manage_once(request,operation,key,deadline)
            except ManagementPreflightRejected as error:
                # Rebuild against a new snapshot only with proof this invocation
                # never sent. Keep the original deadline and bounded dispatch.
                if str(error)=='PRODUCT_GRANT_UNAVAILABLE':
                    # This invocation has positive evidence that order_send was never called.
                    return 'P2_MANAGEMENT_WAITING_GRANT'
                if (str(error)!='P2_MANAGEMENT_QUOTE_STALE' or attempt==2
                        or self.engine_path.with_suffix('.stop').exists()):raise
                continue
            if outcome!='RETRY_PENDING' or attempt==2:return outcome
            action=read(self)['actions'][key]
            delay=max(0,(timestamp(action['next_retry_at'])-self.clock()).total_seconds())
            if self.clock()+timedelta(seconds=delay)>=timestamp(deadline):return outcome
            time.sleep(delay)
        return outcome

    def _manage_once(self,request,operation,key,deadline):
        """One durable, account-owned close/modification; never resend uncertainty."""
        from trading_app.p2.demo.management_execution import (path,read,prepare,refresh,
            ManagementPreflightRejected,ManagementPositionClosed,UNSENT_RUNNER_REJECTIONS,check_send_time)
        with WriterLock(path(self).with_suffix('.lock')):
            try:state,native,action=prepare(self,request,operation,key,deadline,record_rejections=True)
            except ManagementPositionClosed:
                return 'ALREADY_CLOSED'
            except ValueError as error:
                if str(error)=='P2_DEMO_STALE_QUOTE':
                    raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE') from error
                if str(error) in UNSENT_RUNNER_REJECTIONS:
                    raise ManagementPreflightRejected(str(error)) from error
                raise
            if native is None:
                if action:atomic_json(path(self),state)
                previous=state['actions'][key]['status']
                if previous=='ATTEMPTED':raise ValueError('P2_MANAGEMENT_UNCONFIRMED')
                return previous
            action['status']='ATTEMPTED';action['send_count']=action.get('send_count',0)+1
            atomic_json(path(self),state)
        send_started=False
        try:
            # Recheck revocation after durable intent storage, immediately before
            # submission. Any interruption remains conservatively reconcilable.
            self.authorized(management=True);self.management_guard()
            check_send_time(self,deadline,action['quote_at'])
            from .entry_stop_recovery import final_quote
            final_quote(self,request,action,native)
            # Save the executable quote/decision used by the final no-send gate.
            if action.get('entry_stop_decision'):
                with WriterLock(path(self).with_suffix('.lock')):
                    state=read(self);state['actions'][key].update(
                        entry_stop_decision=action['entry_stop_decision'],quote_at=action['quote_at'])
                    atomic_json(path(self),state)
            send_started=True
            response_missing=False
            try:
                result=self.source.module.order_send(native)
            except Exception:
                # A lost reply is not proof of rejection. The durable intent already
                # exists: inspect the exact position/history below, without resending.
                result=None
                response_missing=True
            with WriterLock(path(self).with_suffix('.lock')):
                state=read(self);state['actions'][key]['retcode']=getattr(result,'retcode',None)
                if action['kind'] == 'CLOSE' and result is not None:
                    for field in ('deal', 'order'):
                        ticket = getattr(result, field, 0)
                        if isinstance(ticket, int) and ticket > 0:
                            state['actions'][key]['broker_' + field] = ticket
                if response_missing:state['actions'][key]['response_missing']=True
                atomic_json(path(self),state)
            for delay in (0,.1,.2,.4):
                if delay:time.sleep(delay)
                refresh(self)
                status=read(self)['actions'][key]['status']
                if status in ('CONFIRMED','SUPERSEDED_CLOSED'):return status
            from trading_app.p2.demo.management_retry import defer_rejection
            if defer_rejection(self,request,key):return 'RETRY_PENDING'
            raise ValueError('P2_MANAGEMENT_UNCONFIRMED')
        except BaseException as error:
            if not send_started and isinstance(error,ManagementPositionClosed):
                # This stack proves no native send happened. Settle only this
                # target, so its still-open sibling can receive its own update.
                with WriterLock(path(self).with_suffix('.lock')):
                    state=read(self);saved=state['actions'][key]
                    saved.update(status='SUPERSEDED_CLOSED',confirmed_at=self.clock().isoformat())
                    saved['send_count']-=1
                    saved.setdefault('unsent_checks',[]).append(dict(
                        reason=str(error),at=self.clock().isoformat(),native_send_attempted=False))
                    atomic_json(path(self),state)
                return 'SUPERSEDED_CLOSED'
            grant_missing = isinstance(error,ValueError) and str(error)=='PRODUCT_GRANT_UNAVAILABLE'
            if not send_started and (grant_missing or isinstance(error,ManagementPreflightRejected)
                    and str(error) in ('P2_MANAGEMENT_EXPIRED','P2_MANAGEMENT_QUOTE_STALE')):
                # ATTEMPTED is written before sending to survive process death.
                # Only this same stack can prove the send never happened. Save
                # that proof before allowing the controller to continue; never
                # infer it later merely from a missing broker response.
                try:
                    with WriterLock(path(self).with_suffix('.lock')):
                        state=read(self);saved=state['actions'][key]
                        saved['status']=('P2_MANAGEMENT_WAITING_GRANT' if grant_missing else
                                         'NOT_SENT_EXPIRED' if str(error)=='P2_MANAGEMENT_EXPIRED'
                                         else 'NOT_SENT_QUOTE_STALE')
                        saved['send_count']-=1
                        saved.setdefault('unsent_checks',[]).append(dict(
                            reason=str(error),at=self.clock().isoformat(),native_send_attempted=False))
                        atomic_json(path(self),state)
                except BaseException:
                    atomic_json(self.engine_path.with_suffix('.stop'),{'stopped':True})
                    raise
                if grant_missing:
                    raise ManagementPreflightRejected(str(error)) from error
                raise
            atomic_json(self.engine_path.with_suffix('.stop'),{'stopped':True})
            raise

    def replacement_attempted(self,incoming_key):
        return any(a.get('replacement_close',{}).get('incoming_key')==incoming_key for a in self.read()['attempts'].values())

    def close_for_replacement(self,request,incoming_key):
        """Close only a ledger-owned position ticket; uncertain sends never retry."""
        from trading_app.p2.demo.replacement import preview, POLICY
        with WriterLock(self.path.with_suffix('.lock')):
            self.authorized()
            if not self.replacement_enabled:raise ValueError('P2_DEMO_REPLACEMENT_NOT_APPROVED')
            state=self.read();attempt=state['attempts'].get(request['client_key'])
            engine=json.loads(self.engine_path.read_text());tx=engine.get('replacements',{}).get(incoming_key,{})
            old=engine['signals'].get(request['signal_key'],{})
            if (not attempt or attempt['request']!=request or engine['account_key']!=self.account_key() or
                engine['settings_digest']!=self.settings.digest or engine['halted'] or
                tx.get('policy')!=POLICY or tx.get('state')!='CLOSING' or tx.get('old_signal')!=request['signal_key'] or
                tx.get('incoming',{}).get('key')!=incoming_key or old.get('state')!='CLOSING_FOR_REPLACEMENT' or
                not any(l['request']==request for l in old.get('legs',[]))):
                raise ValueError('P2_DEMO_DURABLE_INTENT_REQUIRED')
            evidence=self.evidence(request)
            if evidence.get('status')=='CLOSED' and terminal_confirmed(request,evidence):return evidence
            if attempt.get('replacement_close'):
                raise ValueError('P2_DEMO_REPLACEMENT_CLOSE_ALREADY_ATTEMPTED')
            if not confirmed(request,evidence):raise ValueError('P2_DEMO_REPLACEMENT_EXPOSURE_UNKNOWN')
            if self.clock()>=timestamp(tx['incoming']['valid_until']):raise ValueError('P2_DEMO_STALE_SIGNAL')
            snapshot=self.snapshot()
            already_closing=any(a.get('replacement_close',{}).get('incoming_key')==incoming_key for a in state['attempts'].values())
            preview_requests,projected,_=preview(tx['incoming'],old,snapshot,self.settings,self.clock(),require_losing=not already_closing)
            if self.check_pair(preview_requests,projected,self.settings)['blockers']:
                raise ValueError('P2_DEMO_REPLACEMENT_CHECK_REJECTED')
            m=self.source.module;positions=m.positions_get()
            if positions is None:raise ValueError('P2_DEMO_EXPOSURE_UNKNOWN')
            owned=[p for p in positions if p.identifier==evidence['position_id']]
            if len(owned)!=1:raise ValueError('P2_DEMO_REPLACEMENT_EXPOSURE_UNKNOWN')
            p=owned[0]
            owned_ids={a.get('position_id') for a in state['attempts'].values()
                       if a['request']['signal_key']==request['signal_key']}
            if any(p.identifier not in owned_ids for p in positions):
                raise ValueError('P2_DEMO_REPLACEMENT_EXPOSURE_UNKNOWN')
            from trading_app.p2.demo.management_execution import protection
            targets=protection(self,request)
            if (p.ticket<=0 or p.symbol!=request['symbol'] or number(p.volume)!=number(evidence['volume']) or
                p.type!=(m.ORDER_TYPE_BUY if request['side']=='BUY' else m.ORDER_TYPE_SELL) or
                number(p.sl)!=number(targets['sl']) or number(p.tp)!=number(targets['tp'])):
                raise ValueError('P2_DEMO_REPLACEMENT_EXPOSURE_UNKNOWN')
            raw=m.symbol_info(request['symbol']);freeze=number(getattr(raw,'trade_freeze_level',0))*number(snapshot['point'])
            quote=number(snapshot['bid' if request['side']=='BUY' else 'ask'])
            if freeze and any(abs(quote-number(v))<=freeze for v in (p.sl,p.tp)):
                raise ValueError('P2_DEMO_REPLACEMENT_POSITION_FROZEN')
            filling=market_fill(raw,product=hasattr(self,'product_binding'))
            native={'action':m.TRADE_ACTION_DEAL,'symbol':request['symbol'],'position':int(p.ticket),
                'volume':float(p.volume),'type':m.ORDER_TYPE_SELL if request['side']=='BUY' else m.ORDER_TYPE_BUY,
                'price':float(quote),'deviation':int(number(self.settings.slippage_buffer)/number(snapshot['point'],positive=True)),
                'type_filling':filling,'type_time':m.ORDER_TIME_GTC,
                'magic':26091801,'comment':'p2close:'+incoming_key[:20]}
            if getattr(m.order_check(native),'retcode',None)!=0:raise ValueError('P2_DEMO_REPLACEMENT_CLOSE_REJECTED')
            self.authorized()
            if (self.clock()>=timestamp(tx['incoming']['valid_until']) or
                not 0<=(self.clock()-timestamp(snapshot['quote_at'])).total_seconds()<=float(self.settings.max_quote_age_seconds)):
                raise ValueError('P2_DEMO_STALE_SIGNAL')
            attempt['replacement_close']={'incoming_key':incoming_key,'attempted_at':self.clock().isoformat(),
                'position_ticket':int(p.ticket),'status':'UNCERTAIN'}
            atomic_json(self.path,state)
            result=m.order_send(native)
            attempt['replacement_close']['retcode']=getattr(result,'retcode',None);atomic_json(self.path,state)
            evidence=self.evidence(request)
            for delay in (.1,.2,.4):
                if evidence.get('status')=='CLOSED' and terminal_confirmed(request,evidence):break
                time.sleep(delay);evidence=self.evidence(request)
            attempt.update(evidence=evidence,status=evidence['status'])
            attempt['replacement_close']['status']=evidence['status'];atomic_json(self.path,state)
            return evidence
