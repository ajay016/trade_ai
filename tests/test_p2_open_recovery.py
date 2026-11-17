"""Recover owned positions without liquidation, resubmission or risk changes."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import test_p2_controller_stream as fixtures
from trading_app.p2.demo.run_control import recover_halt
from trading_app.p2.storage.journal import atomic_json


class OpenRecoveryTests(TestCase):
    def setUp(self):
        self.s=fixtures.ControllerStreamTests();self.s.setUp()
        self.addCleanup(self.s.doCleanups);self.f=self.s.f

    def recover(self):
        f=self.f
        return recover_halt(f.b,f.c.settings,f.f.approval,f.f.secret,
                            f.n.root/'recovery.json',f.n.clock.now)

    def stop(self):
        self.f.c.engine.stop()

    def test_overlapping_open_pairs_recover_then_manage_correct_group(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(f.n.positions),4)
        requests=deepcopy([a['request'] for a in f.b.read()['attempts'].values()])
        digest=f.c.settings.digest;self.stop()
        before=(len(f.n.sends),len(f.calls))
        result=self.recover()
        self.assertEqual(result['open_position_count'],4)
        self.assertFalse(result['orders_enabled'])
        self.assertEqual((len(f.n.sends),len(f.calls)),before)
        self.assertEqual([a['request'] for a in f.b.read()['attempts'].values()],requests)
        self.assertEqual(f.c.settings.digest,digest)
        f.c=f.f.make_controller()
        self.s.price(2995,2995.2)
        f.emit('Close TP1 here and move SL to entry',3,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),3,f.decision(3))
        f.emit('Close TP2 here',4,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),2,f.decision(4))
        f.emit('Close this here',5,reply_to_message_id=1)
        self.assertFalse(f.n.positions)
        f.emit('OPEN GOLD BUYS',6)
        self.assertEqual(len(f.n.sends),6,f.decision(6))

    def test_disabled_terminal_algo_trading_blocks_recovery_with_specific_reason(self):
        f=self.f
        self.stop()
        actual=f.b.snapshot
        def disabled(**options):
            return dict(actual(**options),terminal_algo_trading=False,trade_allowed=False)
        with patch.object(f.b,'snapshot',side_effect=disabled):
            with self.assertRaisesRegex(ValueError,'P2_DEMO_TERMINAL_ALGO_TRADING_OFF'):
                self.recover()
        self.assertFalse(f.n.sends)

    def test_missing_protection_keeps_halt(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        f.n.positions[0].sl=0
        with self.assertRaises(ValueError):self.recover()
        self.assertTrue(f.c.engine.path.with_suffix('.stop').exists())
        self.assertEqual(len(f.n.sends),2)

    def test_manual_tighter_stop_recovers_without_amendment_or_duplicate(self):
        for side in ('SELLS','BUYS'):
            with self.subTest(side=side):
                s=fixtures.ControllerStreamTests();s.setUp()
                try:
                    f=s.f;f.emit('OPEN GOLD '+side,1)
                    p=f.n.positions[1];p.sl=p.price_open
                    f.c.engine.stop();before=deepcopy(f.n.sends),deepcopy(f.calls)
                    report=recover_halt(f.b,f.c.settings,f.f.approval,f.f.secret,
                                       f.n.root/'recovery.json',f.n.clock.now)
                    self.assertEqual(report['open_position_count'],2)
                    self.assertEqual((f.n.sends,f.calls),before)
                    self.assertEqual(p.sl,p.price_open)
                    self.assertFalse(f.c.engine.read()['halted'])
                    self.assertTrue(any(l.get('observed_sl_tightening') for r in
                        f.c.engine.read()['signals'].values() for l in r['legs']))
                finally:s.doCleanups()

    def test_manual_wider_stop_or_changed_tp_still_blocks(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        p=f.n.positions[1];original=p.sl
        p.sl=original+1
        with self.assertRaises(ValueError):self.recover()
        p.sl=p.price_open;p.tp+=1
        with self.assertRaises(ValueError):self.recover()
        self.assertEqual(len(f.n.sends),2)

    def test_manual_tighter_stop_without_verified_initial_fill_still_blocks(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        for p in f.n.positions:p.sl=p.price_open
        native=f.b.read()
        for a in native['attempts'].values():a['protection_verified']=False
        atomic_json(f.b.path,native)
        state=f.c.engine.read()
        for r in state['signals'].values():
            for l in r['legs']:l['status']='UNKNOWN'
        atomic_json(f.c.engine.path,state)
        with self.assertRaises(ValueError):self.recover()
        self.assertEqual(len(f.n.sends),2)

    def test_orphan_native_attempt_keeps_halt(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        state=f.c.engine.read();state['signals'].clear();atomic_json(f.c.engine.path,state)
        with self.assertRaisesRegex(ValueError,'RECONCILIATION_REQUIRED'):self.recover()
        self.assertTrue(f.c.engine.path.with_suffix('.stop').exists())

    def test_changed_engine_request_keeps_halt(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        state=f.c.engine.read();next(iter(state['signals'].values()))['legs'][0]['request']['volume']='0.99'
        atomic_json(f.c.engine.path,state)
        with self.assertRaises(ValueError):self.recover()
        self.assertTrue(f.c.engine.path.with_suffix('.stop').exists())

    def test_uncertain_management_blocks_recovery(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        with patch.object(f.b,'reconcile',side_effect=ValueError('P2_MANAGEMENT_UNCONFIRMED')):
            with self.assertRaisesRegex(ValueError,'MANAGEMENT_UNCONFIRMED'):self.recover()
        self.assertTrue(f.c.engine.path.with_suffix('.stop').exists())

    def test_recovery_idempotent_no_orders_or_ledger_reset(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        self.recover();before=f.c.engine.read();native=f.b.read()
        self.recover()
        self.assertEqual(f.c.engine.read(),before)
        self.assertEqual(f.b.read(),native)
        self.assertEqual(len(f.n.sends),2)

    def test_unowned_position_does_not_get_adopted(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        manual=deepcopy(f.n.positions[0]);manual.identifier+=100000;manual.ticket+=100000
        f.n.positions.append(manual)
        with self.assertRaisesRegex(ValueError,'UNOWNED_EXPOSURE'):self.recover()
        self.assertTrue(f.c.engine.path.with_suffix('.stop').exists())
        self.assertEqual(len(f.n.sends),2)

    def test_incomplete_replacement_still_blocks(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.stop()
        state=f.c.engine.read();state['replacements']={'test':{'state':'CLOSING'}}
        atomic_json(f.c.engine.path,state)
        with self.assertRaisesRegex(ValueError,'RECONCILIATION_REQUIRED'):self.recover()
        self.assertTrue(f.c.engine.path.with_suffix('.stop').exists())

    def test_pending_pair_and_partial_activation_preserve_orders(self):
        import test_p2_pending_native as pending
        from trading_app.p2.demo.controller import consent,bind_consent
        for fill_first in (False,True):
            with self.subTest(fill_first=fill_first):
                fixture=pending.PendingNativeTests();fixture.setUp()
                try:
                    f=fixture.f;approval=f.root/'approval.json'
                    consent(approval,f.settings,f.broker.secret,f.clock.now(),f.settings.digest)
                    bind_consent(approval,f.settings,f.broker.secret,f.broker)
                    fixture.execute()
                    if fill_first:fixture.fill(fixture.pending[0])
                    f.engine.stop();before=deepcopy(fixture.calls)
                    r=recover_halt(f.broker,f.settings,approval,f.broker.secret,
                                   f.root/'recovery.json',f.clock.now)
                    self.assertEqual(r['open_position_count'],int(fill_first))
                    self.assertEqual(r['pending_order_count'],2-int(fill_first))
                    self.assertEqual(fixture.calls,before)
                    self.assertFalse(f.engine.read()['halted'])
                    fixture.execute()
                    self.assertEqual(fixture.calls,before)
                finally:fixture.doCleanups()

    def test_prior_proven_unsent_recovery_does_not_block_later_open_recovery(self):
        from trading_app.p2.demo.native_groups import NativeGroups
        f=self.f;admit=NativeGroups.admit
        def fail(adapter,pair,request):
            admit(adapter,pair,request)
            raise ValueError('injected before native intent')
        with patch.object(NativeGroups,'admit',fail):f.emit('OPEN GOLD SELLS',1)
        self.assertFalse(f.n.sends)
        self.recover()
        f.c=f.f.make_controller();f.emit('OPEN GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),2,f.decision(2))
        self.stop();self.recover()
        self.assertEqual(len(f.n.sends),2)
        self.assertFalse(f.c.engine.read()['halted'])
