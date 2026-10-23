"""Manual trades share funding, never execution ownership."""
from copy import deepcopy
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch
import test_p2_controller_stream as fixtures
import test_p2_account_movements as movements
from trading_app.p2.demo.controller import seal
from trading_app.p2.demo.manual_exposure import POLICY, observe
from trading_app.p2.demo.run_control import recover_halt
from trading_app.p2.storage.journal import atomic_json


class ManualTests(TestCase):
    def setUp(self):
        self.s=fixtures.ControllerStreamTests()
        with patch('test_p2_stop_distance.POLICY','EQUITY90_SL32_V1'):self.s.setUp()
        self.addCleanup(self.s.doCleanups);self.f=self.s.f
        b=self.f.b
        atomic_json(b.path.with_suffix('.manual.json'),seal(dict(policy=POLICY,
            account_key=b.account_key(),settings_digest=b.settings.digest,scope='owner_demo'),b.secret))
        self.manual=Bag(identifier=90001,ticket=90001,magic=0,comment='',symbol='XAUUSDm',
            type=1,volume=.02,price_open=3000.,sl=3020.,tp=2990.,profit=0.,swap=0.)
        self.f.n.positions.append(self.manual)

    def recover(self):
        f=self.f
        return recover_halt(f.b,f.c.settings,f.f.approval,f.f.secret,f.n.root/'recovery.json',f.n.clock.now)

    def test_full_sequence_with_manual_and_overlapping_groups(self):
        f=self.f;before=deepcopy(vars(self.manual));digest=f.c.settings.digest
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),4,[f.decision(i) for i in (1,2)])
        f.emit('NEW TRADE IDEA\nXAUUSD SELL 3000\nTP1 2995\nTP2 2990\nSL 3020',3,reply_to_message_id=2)
        self.s.price(2995,2995.2)
        f.emit('Close TP1 here and move SL to entry',4,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),4,f.decision(4))
        f.emit('Close TP2 here',5,reply_to_message_id=2)
        f.emit('Close this here',6,reply_to_message_id=1)
        self.assertEqual(f.n.positions,[self.manual],f.decision(6))
        f.emit('OPEN GOLD BUYS',7)
        self.assertEqual(len(f.n.sends),6,f.decision(7))
        self.assertEqual(vars(self.manual),before)
        self.assertEqual(f.c.settings.digest,digest)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_recovery_preserves_manual_and_owned(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);f.c.engine.stop()
        before=deepcopy([vars(p) for p in f.n.positions]);calls=deepcopy(f.calls)
        result=self.recover()
        self.assertEqual(result['open_position_count'],3)
        self.assertEqual(result['manual_exposure']['position_ids'],[90001])
        self.assertEqual([vars(p) for p in f.n.positions],before)
        self.assertEqual(f.calls,calls);self.assertEqual(len(f.n.sends),2)
        self.assertEqual(result['orders_sent_this_command'],0)

    def test_unknown_manual_stop_blocks_entry_but_allows_owned_close(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1)
        self.manual.sl=0
        f.emit('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),2,f.decision(2))
        f.emit('Close this here',3,reply_to_message_id=1)
        self.assertEqual(f.n.positions,[self.manual],f.decision(3))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_manual_gross_risk_and_free_margin_block_new_entry(self):
        f=self.f;self.manual.volume=2
        f.emit('OPEN GOLD SELLS',1)
        self.assertFalse(f.n.sends,f.decision(1))
        self.assertEqual(f.b.snapshot()['manual_exposure']['risk'],'4000.50')

    def test_unmapped_bot_or_other_ea_cannot_be_manual(self):
        for magic,comment in ((26091801,''),(77,''),(0,'p2_unknown')):
            with self.subTest(magic=magic,comment=comment):
                self.manual.magic=magic;self.manual.comment=comment
                result=observe(self.f.b,[self.manual],[],set(),set())
                self.assertTrue(result['unowned']);self.assertFalse(result['position_ids'])

    def test_manual_pending_is_reserved_without_ownership(self):
        order=Bag(ticket=90002,magic=0,comment='',symbol='XAUUSDm',type=3,
                  volume_current=.02,price_open=3010.,sl=3030.,tp=2990.)
        result=observe(self.f.b,[self.manual],[order],set(),set())
        self.assertEqual(result['order_tickets'],[90002]);self.assertTrue(result['risk_known'])
        self.assertGreater(float(result['pending_margin']),0)
        self.assertGreater(float(result['risk']),80)

    def test_missing_broker_exposure_and_calculation(self):
        with self.assertRaisesRegex(ValueError,'EXPOSURE_UNKNOWN'):
            observe(self.f.b,None,[],set(),set())
        with patch.object(self.f.m,'order_calc_profit',return_value=None):
            self.assertFalse(observe(self.f.b,[self.manual],[],set(),set())['risk_known'])

    def test_policy_is_bound_to_account_and_settings(self):
        with patch.object(self.f.b,'account_key',return_value='other'):
            with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):
                self.f.b.snapshot()

    def test_manual_change_during_pre_send_check_does_not_halt_or_send(self):
        f=self.f;check=f.m.order_check
        def changed(request):
            result=check(request)
            self.manual.sl=0
            return result
        with patch.object(f.m,'order_check',changed):f.emit('OPEN GOLD SELLS',1)
        self.assertFalse(f.n.sends,f.decision(1))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_manual_change_after_first_fill_preserves_it_without_second_send(self):
        f=self.f;check=f.b.check
        def changed(request):
            result=check(request)
            if len(f.n.sends)==1:self.manual.sl=0
            return result
        with patch.object(f.b,'check',changed):f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),1,f.decision(1))
        self.assertEqual(len(f.n.positions),2)
        self.assertFalse(f.c.engine.read()['halted'])
        self.assertEqual(self.manual.sl,0)

    def test_manual_risk_participates_in_equity_stop_selection(self):
        from trading_app.p2.demo.equity_stop import entry_stop
        snapshot=self.f.b.snapshot()
        snapshot.update(equity_usd='400',manual_exposure=dict(risk='300',risk_known=True))
        stop,audit=entry_stop('3040','3000','SELL',snapshot,'.02',self.f.c.settings)
        self.assertEqual(stop,3032);self.assertTrue(audit['capped'])
        snapshot['manual_exposure']['risk']='0'
        stop,audit=entry_stop('3040','3000','SELL',snapshot,'.02',self.f.c.settings)
        self.assertEqual(stop,3040);self.assertFalse(audit['capped'])

    def test_side_close_does_not_adopt_or_close_manual_ticket(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1)
        f.emit('Close gold sells',2,reply_to_message_id=1)
        self.assertEqual(f.n.positions,[self.manual],f.decision(2))
        self.assertEqual(vars(self.manual)['sl'],3020.)

    def test_manual_risk_unknown_recovery_does_not_force_liquidation(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);self.manual.sl=0;f.c.engine.stop()
        self.assertEqual(self.recover()['orders_sent_this_command'],0)
        f.c=f.f.make_controller();self.s.price(2998,2998.2)
        f.emit('Move SL to entry',2,reply_to_message_id=1)
        owned=[p for p in f.n.positions if p is not self.manual]
        self.assertTrue(all(p.sl==p.price_open for p in owned),f.decision(2))
        self.assertEqual(self.manual.sl,0)


class ManualMovementTests(movements.MovementTests):
    def test_manual_closing_while_armed_reconciles_without_resume(self):
        self.add_actual_case();self.check()
        self.broker.review_account_movements=False;self.broker.permit=object()
        self.deals.append(self.deal(10,1,5,magic=0))
        with patch('trading_app.p2.demo.manual_exposure.enabled',return_value=True):
            self.assertEqual(str(self.check('395.46')[1]),'-4.54')
            self.check('395.46')

    def test_deposit_or_other_ea_still_needs_resume(self):
        self.add_actual_case();self.check();self.broker.review_account_movements=False
        for kind,magic in ((2,0),(1,99)):
            self.deals=self.deals[:3]+[self.deal(10,kind,5,magic=magic)]
            with patch('trading_app.p2.demo.manual_exposure.enabled',return_value=True):
                with self.assertRaisesRegex(ValueError,'REQUIRE_RESUME'):self.check('395.46')


class ManualPendingTests(TestCase):
    def test_owned_pending_cancellation_preserves_manual_pending_and_position(self):
        import test_p2_pending_native as pending
        from trading_app.p2.demo.controller import consent,bind_consent
        s=pending.PendingNativeTests();s.setUp();self.addCleanup(s.doCleanups)
        f=s.f;b=f.broker;b.max_active_groups=2;b.concurrency_guard=lambda:None
        approval=f.root/'approval.json'
        consent(approval,f.settings,b.secret,f.clock.now(),f.settings.digest)
        bind_consent(approval,f.settings,b.secret,b)
        atomic_json(b.path.with_suffix('.manual.json'),seal(dict(policy=POLICY,
            account_key=b.account_key(),settings_digest=b.settings.digest,scope='owner_demo'),b.secret))
        manual=Bag(ticket=99000,identifier=99000,type=1,magic=0,comment='',symbol='XAUUSDm',
                   volume=.01,price_open=3001.,sl=3005.,tp=2990.,profit=0.,swap=0.)
        order=Bag(ticket=99001,type=3,magic=0,comment='',symbol='XAUUSDm',
                  volume_current=.01,price_open=3010.,sl=3015.,tp=2990.)
        f.positions.append(manual);s.pending.append(order)
        result=s.execute();self.assertEqual(result['state'],'PENDING_PAIR')
        self.assertEqual(len(s.pending),3)
        f.engine.stop()
        result=recover_halt(b,f.settings,approval,b.secret,f.root/'recovery.json',f.clock.now)
        self.assertEqual(result['pending_order_count'],3)
        self.assertEqual(result['manual_exposure']['order_tickets'],[99001])
        # Exact native cancellation must never target the unrelated pending ticket.
        f.arm()
        self.assertEqual(f.engine.cancel_pending(s.row['key'],b,f.settings.digest),'SETTLED')
        self.assertEqual(s.pending,[order]);self.assertIn(manual,f.positions)


class ManualPolicyTests(TestCase):
    def test_policy_command_preserves_risk_and_is_idempotent(self):
        from trading_app.services.p2_manual_trades import enable
        from trading_app.p2.shadow.inputs import fingerprint
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);secret=b'x'*32
            (root/'.secrets/p2').mkdir(parents=True)
            p={k:root/(k+'.json') for k in ('key','approval','ledger')}
            p['key'].write_bytes(secret)
            native=dict(binding='demo',epoch='epoch',settings_digest='unchanged')
            atomic_json(p['ledger'],native)
            atomic_json(p['approval'],seal(dict(account_key=fingerprint(['demo','epoch']),settings_digest='unchanged'),secret))
            before=p['approval'].read_bytes(),p['ledger'].read_bytes()
            with patch('trading_app.services.p2_manual_trades.paths',return_value=p),patch('trading_app.services.p2_manual_trades.draft',return_value=Bag(digest='unchanged')):
                self.assertEqual(enable(root)['orders_sent'],0)
                first=p['ledger'].with_suffix('.manual.json').read_bytes()
                enable(root)
                self.assertEqual(first,p['ledger'].with_suffix('.manual.json').read_bytes())
                from trading_app.p2.storage.journal import WriterLock
                with WriterLock(root/'.secrets/p2/demo.lock'):
                    with self.assertRaises(Exception):enable(root)
            self.assertEqual(before,(p['approval'].read_bytes(),p['ledger'].read_bytes()))
