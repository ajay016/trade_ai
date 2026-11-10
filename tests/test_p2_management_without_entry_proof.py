"""Management must survive missing entry proof without weakening entry checks."""
from unittest import TestCase
from unittest.mock import patch
import test_p2_stop_distance as fixtures


class ManagementWithoutEntryProofTests(TestCase):
    def setUp(self):
        fixture=fixtures.StopLifecycleTests();fixture.setUp()
        self.addCleanup(fixture.doCleanups);self.f=fixture.f

    def test_open_details_proof_missing_close_tp1_entry_stop_tp2_next_signal(self):
        f=self.f
        f.emit('OPEN GOLD BUYS',1);f.detail(2)
        self.assertEqual(len(f.n.positions),2)
        f.c.proof_path.unlink()
        f.m.raw.bid=3007;f.m.raw.ask=3007.2
        f.emit('Close TP1 here and move SL to entry',3,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),1,f.decision(3))
        self.assertEqual(f.n.positions[0].sl,f.n.positions[0].price_open)
        f.emit('Close TP2 here',4,reply_to_message_id=2)
        self.assertFalse(f.n.positions,f.decision(4))
        self.assertFalse(f.c.engine.read()['halted'])
        f.emit('OPEN GOLD SELLS',5)
        self.assertEqual(len(f.n.sends),4,f.decision(5))
        self.assertTrue(f.c.proof_valid())

    def test_management_without_first_entry_gets_explicit_decision(self):
        f=self.f
        f.emit('TP 1 hit\n+ 40 pips profit\nMove sl to entry',1)
        self.assertTrue(f.decision(1).get('outcome'))
        self.assertEqual(len(f.n.sends),0)
        self.assertEqual(len(f.calls),0)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_missing_proof_does_not_bypass_management_authorization(self):
        f=self.f;f.emit('OPEN GOLD BUYS',1);f.c.proof_path.unlink()
        with patch.object(f.c,'guard',side_effect=ValueError('P2_TEST_AUTH_REJECTED')):
            f.emit('Close TP1 here',2,reply_to_message_id=1)
        self.assertEqual(len(f.n.positions),2)
        self.assertEqual(f.decision(2)['outcome'],'P2_TEST_AUTH_REJECTED')
        self.assertEqual(len(f.calls),0)

    def test_initial_full_entry_still_runs_validation_and_rejects_bad_price(self):
        f=self.f
        f.emit('NEW TRADE IDEA\nBUY GOLD @ 2900\nTP1: 3010\nTP2: 3020\nSL: 2880\nTrade accordingly and only trade with money you can afford to LOSE',1)
        self.assertEqual(len(f.n.sends),0)
        self.assertTrue(f.decision(1)['outcome'].startswith('REHEARSAL_'),f.decision(1))
        self.assertFalse(f.c.proof_path.exists())


class ProductManagementWithoutEntryProofTests(TestCase):
    def run_sequence(self, environment):
        import test_p2_account_controller as product
        from trading_app.p2.demo.account_session import AccountSession
        f=product.AccountControllerTests();f.environment=environment;f.setUp();self.addCleanup(f.doCleanups)
        with AccountSession(f.b.product_binding,f.root.parent,lambda _:f.c) as session:
            session.deliver([f.event('OPEN GOLD BUYS',1)])
            self.assertEqual(len(f.n.positions),2)
            f.c.proof_path.unlink()
            session.deliver([f.event('NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3020\nSL: 2998\nTrade accordingly and only trade with money you can afford to LOSE',2,reply_to_message_id=1)])
            self.assertEqual([p.sl for p in f.n.positions],[2998,2998],f.decision(2))
            f.m.raw.bid=3007;f.m.raw.ask=3007.2
            session.deliver([f.event('Close TP1 here and move SL to entry',3,reply_to_message_id=2)])
            self.assertEqual(len(f.n.positions),1,f.decision(3))
            self.assertEqual(f.n.positions[0].sl,f.n.positions[0].price_open)
            session.deliver([f.event('Close TP2 here',4,reply_to_message_id=2)])
            self.assertFalse(f.n.positions,f.decision(4))
            with self.assertRaisesRegex(ValueError,'FRESH_SHADOW_REQUIRED'):
                f.c.native_guard()
            session.deliver([f.event('OPEN GOLD SELLS',5)])
            self.assertEqual(len(f.n.sends),4,f.decision(5))
            self.assertFalse(f.c.engine.read()['halted'])
        with self.assertRaisesRegex(ValueError,'SESSION_NOT_ACTIVE'):
            f.b.management_authorization_guard()

    def test_product_demo_session_uses_management_specific_authorization(self):
        self.run_sequence('demo')

    def test_product_live_identity_simulated_same_path_no_real_orders(self):
        self.run_sequence('live')


class PendingManagementWithoutEntryProofTests(TestCase):
    def run_sequence(self, environment):
        import test_p2_product_pending_sequences as pending
        f=pending.ProductPendingSequences();f.environment=environment;f.setUp();self.addCleanup(f.doCleanups)
        f.send(f.idea(),1)
        self.assertEqual(len(f.pending.pending),2)
        f.c.proof_path.unlink()
        f.send('CANCEL',2,999)
        self.assertEqual(len(f.pending.pending),2)
        f.send('CANCEL',3,1)
        self.assertFalse(f.pending.pending)
        self.assertFalse(f.c.proof_path.exists())
        f.send('OPEN NEW GOLD SELLS',4)
        self.assertEqual(len(f.f.n.positions),2)
        self.assertTrue(f.c.proof_valid())
        f.send('Close this here',5,4)
        self.assertFalse(f.f.n.positions)

    def test_demo_pending_cancel_without_entry_proof_keeps_target_and_next_entry_checks(self):
        self.run_sequence('demo')

    def test_live_identity_pending_cancel_simulated_no_real_orders(self):
        self.run_sequence('live')
