"""Crossed-entry recovery on fake MT5 only; no account/network access."""
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch

import test_p2_management_execution as fixtures
from trading_app.p2.demo.entry_stop_recovery import POLICY
from trading_app.p2.demo.management_execution import read, path, protect_runner
from trading_app.p2.demo.workflow_execution import poll_conditions
from trading_app.p2.signals.synthetic import envelope, SELL
from trading_app.p2.storage.journal import atomic_json


class EntryStopRecoveryTests(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.b,self.c,self.m=self.f.b,self.f.c,self.f.m
        self.n=self.f.f.f;self.clock=self.n.clock
        self.quote(3012)
        def sleep(seconds):
            self.clock.sleep(seconds);self.m.raw.time_msc=int(self.clock.now().timestamp()*1000)
        self.addCleanup(patch.stopall)
        patch('trading_app.p2.demo.native_broker.time.sleep',side_effect=sleep).start()

    def quote(self,bid,ask=None):
        self.m.raw.bid=bid;self.m.raw.ask=bid+.2 if ask is None else ask
        self.m.raw.time_msc=int(self.clock.now().timestamp()*1000)

    def direct(self,key='x'):
        return self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2,entry_stop_policy=POLICY),key)

    def test_crossed_buy_closes_only_target_and_duplicate_never_resends(self):
        self.quote(3000.5);ticket=self.n.positions[1].ticket
        self.assertEqual(self.direct(),'CONFIRMED')
        self.assertEqual([p.ticket for p in self.n.positions],[self.f.calls[0]['position']-1])
        self.assertEqual(self.f.calls[0]['position'],ticket)
        self.assertEqual(read(self.b)['actions']['x']['kind'],'CLOSE')
        self.direct();self.assertEqual(len(self.f.calls),1)

    def test_favorable_quote_moves_stop_keeps_tp(self):
        tp=self.n.positions[1].tp
        self.assertEqual(self.direct(),'CONFIRMED')
        self.assertEqual(self.f.calls[0]['action'],6)
        self.assertEqual(self.n.positions[1].sl,self.n.positions[1].price_open)
        self.assertEqual(self.n.positions[1].tp,tp)

    def test_sell_uses_ask_and_each_allocation_actual_fill(self):
        self.n.close(0,1);self.n.close(0,1);self.c.reconcile()
        self.quote(3000.8)
        self.c.persist([replace(self.f.f.event(8),text=envelope(SELL.replace(' SELL LIMIT',' SELL')))])
        entry=self.n.positions[0].price_open
        self.quote(entry-.1,entry+.1)
        e=replace(self.f.f.event(9),text='Move SL to entry',reply_to_message_id=8)
        self.c.persist([e]);self.assertEqual(len(self.f.calls),2)
        self.assertFalse(self.n.positions)
        self.c.persist([e]);poll_conditions(self.c);self.assertEqual(len(self.f.calls),2)

    def test_one_allocation_crossed_other_still_favorable(self):
        self.m.spec.trade_stops_level=0
        self.m.spec.trade_freeze_level=0
        p=self.n.positions[1];p.price_open=3001.1
        for d in self.n.deals:
            if d.position_id==p.identifier and d.entry==0:d.price=3001.1
        self.quote(3001.05)
        self.f.update('Move SL to entry')
        self.assertEqual([r['action'] for r in self.f.calls],[6,1])
        self.assertEqual(len(self.n.positions),1)

    def test_exact_entry_is_crossed(self):
        self.quote(self.n.positions[1].price_open)
        self.direct();self.assertEqual(self.f.calls[0]['action'],1)

    def test_close_decision_rebuilt_if_price_recovers_during_preflight(self):
        self.quote(3000);original=self.m.order_check
        def check(r):
            result=original(r);self.quote(3005);return result
        with patch.object(self.m,'order_check',side_effect=check):self.direct()
        self.assertEqual(len(self.f.calls),1);self.assertEqual(self.f.calls[0]['action'],6)

    def test_price_crosses_during_amendment_preflight_closes_once(self):
        original=self.m.order_check
        def check(r):
            result=original(r);self.quote(3000);return result
        with patch.object(self.m,'order_check',side_effect=check):self.direct()
        self.assertEqual(len(self.f.calls),1);self.assertEqual(self.f.calls[0]['action'],1)

    def test_price_changes_after_durable_intent_rebuilds_without_duplicate(self):
        writes=[]
        def write(p,v):
            atomic_json(p,v)
            if p==path(self.b) and not writes and v.get('actions',{}).get('x',{}).get('status')=='ATTEMPTED':
                writes.append(1);self.quote(3000)
        with patch('trading_app.p2.demo.native_broker.atomic_json',side_effect=write):self.direct()
        self.assertEqual(len(self.f.calls),1)
        self.assertEqual(self.f.calls[0]['action'],1)
        self.assertEqual(read(self.b)['actions']['x']['send_count'],1)

    def test_too_close_but_not_crossed_waits_then_moves_stop(self):
        self.m.spec.trade_stops_level=100
        self.quote(3001.05)
        self.assertEqual(self.direct(),'RETRY_PENDING');self.assertFalse(self.f.calls)
        self.clock.sleep(5);self.quote(3005)
        self.assertEqual(self.direct(),'CONFIRMED');self.assertEqual(self.f.calls[0]['action'],6)

    def close_native(self,index):
        self.n.close(index,5);self.n.deals[-1].reason=5
        self.n.deals[-1].time_msc=int(self.clock.now().timestamp()*1000)

    def test_tp1_closes_after_intent_runner_still_updates_and_duplicate_never_sends(self):
        self.quote(3005)
        fired=[];first=self.n.positions[0].identifier;runner=self.n.positions[1].identifier
        runner_ticket=self.n.positions[1].ticket
        def write(p,v):
            atomic_json(p,v)
            if p==path(self.b) and not fired and any(a.get('status')=='ATTEMPTED' and a.get('position_id')==first for a in v.get('actions',{}).values()):
                fired.append(True);self.close_native(0)
        with patch('trading_app.p2.demo.native_broker.atomic_json',side_effect=write):
            event=self.f.update('TP 1 is hit\nMove sl to entry')
        actions=list(read(self.b)['actions'].values())
        first_action=next(a for a in actions if a.get('position_id')==first)
        self.assertEqual(first_action['status'],'SUPERSEDED_CLOSED')
        self.assertEqual(first_action['send_count'],0)
        self.assertFalse(first_action['unsent_checks'][-1]['native_send_attempted'])
        self.assertEqual(self.n.positions[0].identifier,runner)
        self.assertEqual(self.n.positions[0].sl,self.n.positions[0].price_open)
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())
        self.assertTrue(all(r['position']==runner_ticket for r in self.f.calls))
        count=len(self.f.calls);self.c.persist([event]);self.c.reconcile()
        self.assertEqual(len(self.f.calls),count)

    def test_closed_between_evidence_and_position_read_is_rechecked(self):
        from trading_app.p2.demo.management_execution import owned_position
        fired=[]
        def position(b,r,e):
            if not fired and read(b)['actions'].get('x',{}).get('status')=='ATTEMPTED':
                fired.append(True);self.close_native(1)
            return owned_position(b,r,e)
        with patch('trading_app.p2.demo.management_execution.owned_position',side_effect=position):
            self.assertEqual(self.direct(),'SUPERSEDED_CLOSED')
        self.assertFalse(self.f.calls)
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())

    def test_closure_during_preflight_never_creates_send_intent(self):
        original=self.m.order_check
        def check(r):
            result=original(r);self.close_native(1);return result
        with patch.object(self.m,'order_check',side_effect=check):
            self.assertEqual(self.direct(),'ALREADY_CLOSED')
        self.assertNotIn('x',read(self.b)['actions']);self.assertFalse(self.f.calls)

    def test_missing_position_without_close_history_never_claims_superseded(self):
        def write(p,v):
            atomic_json(p,v)
            if p==path(self.b) and v.get('actions',{}).get('x',{}).get('status')=='ATTEMPTED':
                self.n.positions[:]=self.n.positions[:1]
        with patch('trading_app.p2.demo.native_broker.atomic_json',side_effect=write):
            with self.assertRaises(ValueError):self.direct()
        self.assertNotEqual(read(self.b)['actions']['x']['status'],'SUPERSEDED_CLOSED')
        self.assertFalse(self.f.calls)

    def test_preflight_rejection_saved_then_crossed_quote_closes(self):
        original=self.m.order_check;checks=[]
        def check(r):
            if not checks:
                checks.append(1);self.quote(3000)
                return Bag(retcode=10016,comment='Invalid stops')
            return original(r)
        with patch.object(self.m,'order_check',side_effect=check):self.direct()
        a=read(self.b)['actions']['x']
        self.assertEqual(a['unsent_checks'][0]['retcode'],10016)
        self.assertEqual(a['unsent_checks'][0]['comment'],'Invalid stops')
        self.assertEqual(a['send_count'],1);self.assertEqual(a['kind'],'CLOSE')

    def test_permanent_rejection_does_not_close_or_retry(self):
        with patch.object(self.m,'order_check',return_value=Bag(retcode=10017,comment='Trading disabled')) as check:
            self.assertEqual(self.direct(),'P2_MANAGEMENT_CHECK_REJECTED')
            self.assertEqual(check.call_count,1)
        self.assertFalse(self.f.calls)

    def test_rejected_preview_does_not_write_retry_or_send(self):
        before=read(self.b);self.c.arm()
        with patch.object(self.m,'order_check',return_value=Bag(retcode=10016,comment='Invalid stops')):
            with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_CHECK_REJECTED'):
                self.c.preview_management(self.f.requests[2],dict(action='MOVE_SL_TO_ENTRY',
                    allocation=2,entry_stop_policy=POLICY),'preview',
                    (self.clock.now()+timedelta(seconds=10)).isoformat())
        self.assertEqual(read(self.b),before);self.assertFalse(self.f.calls)

    def test_missing_or_exception_preflight_is_logged_without_blind_close(self):
        with patch.object(self.m,'order_check',return_value=None):
            self.assertEqual(self.direct(),'P2_MANAGEMENT_CHECK_REJECTED')
        with patch.object(self.m,'order_check',side_effect=TimeoutError('private transport text')):
            self.assertEqual(self.direct('exception'),'P2_MANAGEMENT_CHECK_REJECTED')
        a=read(self.b)['actions']['exception']
        self.assertEqual(a['unsent_checks'][0]['error_type'],'TimeoutError')
        self.assertNotIn('private transport text',str(a));self.assertFalse(self.f.calls)

    def test_expired_retry_cannot_get_new_deadline(self):
        with patch.object(self.m,'order_check',return_value=Bag(retcode=10016,comment='Invalid stops')):
            self.assertEqual(self.direct(),'RETRY_PENDING')
        self.clock.sleep(11);self.quote(3000)
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_EXPIRED'):self.direct()
        self.assertFalse(self.f.calls)

    def test_lost_close_reply_with_effect_is_confirmed_once(self):
        self.quote(3000);self.f.behavior='lost'
        self.assertEqual(self.direct(),'CONFIRMED');self.direct()
        self.assertEqual(len(self.f.calls),1)

    def test_unknown_close_result_never_resends(self):
        self.quote(3000);self.f.behavior='lost_unconfirmed'
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_UNCONFIRMED'):self.direct()
        self.assertEqual(len(self.f.calls),1)
        with self.assertRaises(ValueError):self.direct()
        self.assertEqual(len(self.f.calls),1)

    def test_legacy_instruction_does_not_gain_close_permission(self):
        self.quote(3000)
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_STOP_DISTANCE'):
            self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertFalse(self.f.calls)

    def test_already_protected_does_not_send_close(self):
        self.direct();self.f.calls.clear()
        self.quote(3000)
        self.assertEqual(self.direct('new'),'ALREADY_PROTECTED');self.assertFalse(self.f.calls)

    def test_new_tp1_close_runner_crossed_closes_once(self):
        self.n.close(0,5);self.n.deals[-1].reason=5
        self.n.deals[-1].time_msc=int(self.clock.now().timestamp()*1000)
        self.quote(3000);self.c.reconcile();protect_runner(self.c)
        self.assertEqual(len(self.f.calls),1);self.assertEqual(self.f.calls[0]['action'],1)
        protect_runner(self.c);self.assertEqual(len(self.f.calls),1)

    def test_old_tp1_close_cannot_authorize_market_close(self):
        self.n.close(0,5);self.n.deals[-1].reason=5
        self.n.deals[-1].time_msc=int(self.clock.now().timestamp()*1000)
        self.clock.sleep(20);self.quote(3000);self.c.reconcile();protect_runner(self.c)
        self.assertFalse(self.f.calls)

    def test_temporary_close_send_rejection_retries_without_duplicate(self):
        self.quote(3000);original=self.m.order_send;calls=[]
        def send(r):
            calls.append(dict(r))
            if len(calls)==1:return Bag(retcode=10020)
            return original(r)
        with patch.object(self.m,'order_send',side_effect=send):
            self.assertEqual(self.direct(),'CONFIRMED');self.direct()
        self.assertEqual(len(calls),2);self.assertEqual(len(self.f.calls),1)

    def test_channel_expiry_and_newer_instruction_supersede_retry(self):
        with patch.object(self.m,'order_check',return_value=Bag(retcode=10016,comment='Invalid stops')):
            self.f.update('Move SL to entry')
        self.assertFalse(self.f.calls)
        self.f.update('Move TP2 to 3025',mid=4)
        count=len(self.f.calls);self.clock.sleep(15);self.quote(3000)
        poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),count)


class ProductEntryStopTests(TestCase):
    def test_shared_demo_and_real_adapter_close_only_owned_positions(self):
        import test_p2_account_controller as product
        for environment in ('demo','live'):
            with self.subTest(environment=environment):
                f=product.AccountControllerTests();f.environment=environment;f.setUp()
                try:
                    f.emit('OPEN GOLD BUYS',1)
                    self.assertEqual(len(f.n.positions),2)
                    tickets={p.ticket for p in f.n.positions}
                    entry=f.n.positions[0].price_open
                    f.m.raw.bid=entry-.5;f.m.raw.ask=entry-.3
                    e=f.emit('Move SL to entry',2,reply_to_message_id=1)
                    self.assertEqual({r['position'] for r in f.calls},tickets)
                    self.assertTrue(all(r['action']==1 for r in f.calls))
                    self.assertFalse(f.n.positions)
                    from trading_app.p2.demo.account_messages import recorded_decision
                    self.assertEqual(recorded_decision(f.c,e)['management'].count('ENTRY_STOP_CROSSED_CLOSE_CONFIRMED'),2)
                    f.c.persist([e]);f.c.reconcile();poll_conditions(f.c)
                    self.assertEqual(len(f.calls),2)
                    self.assertFalse(f.c.engine.read()['halted'])
                finally:f.doCleanups()
