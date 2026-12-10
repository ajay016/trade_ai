"""Pending signals through product receipt/session/controller and native grants."""
from datetime import timedelta
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import test_p2_account_messages as fixtures
from p2_replay_pending import PendingAPI
from trading_app.p2.demo.account_adapter import AccountFeatures
from trading_app.p2.demo.account_messages import process_once
from trading_app.p2.demo.account_session import AccountSession


class ProductPendingSequences(TestCase):
    def setUp(self):
        for target,value in [('test_p2_account_messages.PROVIDER','fxtradingvision_vip'),
                             ('test_p2_account_controller.PROVIDER','fxtradingvision_vip'),
                             ('test_p2_demo.DemoTests.signal_age_seconds','300')]:
            p=patch(target,value,create=True);p.start();self.addCleanup(p.stop)
        with patch('test_p2_account_controller.AccountFeatures',side_effect=lambda **kw:AccountFeatures(**kw,pending_enabled=True)):
            self.a=fixtures.AccountMessageTests()
            self.a.environment=getattr(self,'environment','demo')
            self.a.setUp()
        self.addCleanup(self.a.doCleanups)
        self.f=self.a.f;self.c=self.a.session.controller;self.pending=PendingAPI(self.f)
        self.digest=self.f.b.settings.digest

    def send(self,text,mid,reply=None):
        self.a.send(text,mid,reply)
        self.assertEqual(self.f.b.settings.digest,self.digest)
        self.assertIsNone(self.c.execution_error)

    def idea(self):
        return ('NEW TRADE IDEA\nXAUUSD BUY LIMIT 3000\nTP 1 3005\nTP 2 3010\nSL @ 2982\n'
                'Trade accordingly and only trade with money you can afford to LOSE')

    def assert_overlapping_orders(self, text, action, expected_state):
        from threading import Barrier
        both_sends = Barrier(2, timeout=4)
        original = self.f.m.order_send
        targets = []
        def delayed(request):
            self.assertEqual(request['action'], action)
            targets.append(request['tp'])
            both_sends.wait()
            return original(request)
        with patch.object(self.f.m, 'order_send', side_effect=delayed):
            self.send(text, 180)
        self.assertEqual(len(set(targets)), 2)
        attempts = self.f.b.read()['attempts']
        self.assertEqual([item['status'] for item in attempts.values()], [expected_state] * 2)

    def test_market_pair_dispatch_overlaps(self):
        self.assert_overlapping_orders('OPEN NEW GOLD SELLS', self.f.m.TRADE_ACTION_DEAL, 'FILLED')

    def test_limit_pair_dispatch_overlaps(self):
        self.assert_overlapping_orders(self.idea(), 5, 'PENDING')

    def test_pending_duplicate_wrong_target_cancel_and_next_open(self):
        job=self.a.job(self.idea(),1);self.a.client.claim.return_value=job
        process_once(self.a.session,self.a.client)
        self.assertEqual(len(self.pending.pending),2)
        process_once(self.a.session,self.a.client)
        self.assertEqual(len(self.pending.pending),2)
        self.send('CANCEL',2,999)
        self.assertEqual(len(self.pending.pending),2)
        self.send('CANCEL',3,1)
        self.assertEqual(self.pending.pending,[])
        self.assertTrue(all(v['status']=='CANCELED' for v in self.f.b.read()['attempts'].values()))
        self.send('OPEN NEW GOLD SELLS',4)
        self.assertEqual(len(self.f.n.positions),2)
        self.send('Close this here',5,4)
        self.assertFalse(self.f.n.positions)
        self.assertIn('cancel',[op for op,_ in self.f.f.calls])

    def test_rejected_second_pending_allocation_can_cancel_survivor_then_trade(self):
        original=self.f.m.order_send
        def reject_second(request):
            if request['action']==5 and self.pending.pending:
                return SimpleNamespace(retcode=10022,order=0,deal=0)
            return original(request)
        with patch.object(self.f.m,'order_send',side_effect=reject_second):
            self.send(self.idea(),40)
        self.assertEqual(len(self.pending.pending),1)
        self.send('CANCEL',41,999)
        self.assertEqual(len(self.pending.pending),1)
        self.send('CANCEL',42,40)
        self.assertFalse(self.pending.pending)
        self.send('OPEN NEW GOLD SELLS',43)
        self.assertEqual(len(self.f.n.positions),2)
        self.send('Close this here',44,43)
        self.assertFalse(self.f.n.positions)

    def test_pending_fill_overlap_tp1_entry_stop_tp2_targets_only_filled_group(self):
        self.send(self.idea(),10)
        self.f.m.raw.bid=2999.7;self.f.m.raw.ask=2999.9
        self.pending.tick();self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions),2)
        self.f.m.raw.bid=3002;self.f.m.raw.ask=3002.2
        self.send('OPEN NEW GOLD SELLS',11)
        self.assertEqual(len(self.f.n.positions),4)
        parent_ids={p.identifier for p in self.f.n.positions if p.type==0}
        self.send('Close TP1 here and move SL to entry',12,10)
        remaining=[p for p in self.f.n.positions if p.identifier in parent_ids]
        self.assertEqual(len(remaining),1)
        self.assertEqual(remaining[0].sl,remaining[0].price_open)
        self.send('Close TP2 here',13,10)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertFalse(parent_ids & {p.identifier for p in self.f.n.positions})
        self.send('Close this here',14,11)
        self.assertFalse(self.f.n.positions)

    def test_pending_session_restart_and_lost_cancel_ack_do_not_duplicate(self):
        job=self.a.job(self.idea(),30);self.a.client.claim.return_value=job
        process_once(self.a.session,self.a.client)
        tickets=[o.ticket for o in self.pending.pending]
        self.a.session.__exit__(None,None,None)
        self.f.b=self.f.f.make();self.c=self.f.make()
        self.a.session=AccountSession(self.f.f.binding,self.f.f.root,lambda _:self.c)
        self.a.session.__enter__();self.addCleanup(self.a.session.__exit__,None,None,None)
        process_once(self.a.session,self.a.client)
        self.assertEqual([o.ticket for o in self.pending.pending],tickets)
        self.assertEqual(len(self.f.n.sends),2)
        original=self.f.m.order_send;removes=[]
        def lost(request):
            result=original(request)
            if request['action']==8:
                removes.append(request['order']);raise TimeoutError('test lost cancellation acknowledgement')
            return result
        with patch.object(self.f.m,'order_send',side_effect=lost):self.send('CANCEL',31,30)
        self.assertEqual(sorted(removes),sorted(tickets))
        self.assertFalse(self.pending.pending)
        self.send('OPEN NEW GOLD SELLS',32)
        self.assertEqual(len(self.f.n.positions),2)

    def test_expired_pending_does_not_fill_or_block_next_signal(self):
        self.send(self.idea(),20)
        self.f.clock.sleep(3601)
        self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.f.m.raw.bid=2999.7;self.f.m.raw.ask=2999.9
        self.pending.tick()
        # Renew only the test controller's lifetime; no operational policy changes.
        self.c.expires_at=(self.f.clock.now()+timedelta(hours=1)).isoformat()
        self.c.status('CONNECTED_IDLE')
        self.assertFalse(self.f.n.positions)
        self.assertFalse(self.pending.pending)
        self.send('OPEN NEW GOLD SELLS',21)
        self.assertEqual(len(self.f.n.positions),2)

    def test_filled_pending_restart_old_queued_stop_rejected_fresh_stop_and_close_work(self):
        self.send(self.idea(),50)
        self.f.m.raw.bid=2999.7;self.f.m.raw.ask=2999.9
        self.pending.tick();self.c.status('CONNECTED_IDLE')
        before={p.identifier for p in self.f.n.positions}
        before_stops={p.identifier:p.sl for p in self.f.n.positions}
        old=self.a.job('Move SL to entry',51,50)
        self.a.session.__exit__(None,None,None)
        self.f.clock.sleep(30)
        self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.f.b=self.f.f.make();self.c=self.f.make()
        self.a.session=AccountSession(self.f.f.binding,self.f.f.root,lambda _:self.c)
        self.a.session.__enter__();self.addCleanup(self.a.session.__exit__,None,None,None)
        # A redelivered receipt gets a new queue lease but retains publication
        # and observation times. It cannot masquerade as a new instruction.
        old['lease_until']=(self.f.clock.now()+timedelta(seconds=30)).isoformat()
        self.a.client.claim.return_value=old;process_once(self.a.session,self.a.client)
        # Subclasses use a different initial stop. An expired receipt must
        # preserve whichever protection was actually installed, not a literal.
        self.assertEqual({p.identifier:p.sl for p in self.f.n.positions},before_stops)
        self.f.m.raw.bid=3002;self.f.m.raw.ask=3002.2
        self.send('Move SL to entry',52,50)
        self.assertEqual({p.identifier for p in self.f.n.positions},before)
        self.assertTrue(all(p.sl==p.price_open for p in self.f.n.positions))
        self.send('Close this here',53,50);self.assertFalse(self.f.n.positions)
        self.send('OPEN NEW GOLD SELLS',54);self.assertEqual(len(self.f.n.positions),2)


class LiveIdentityProductPendingSequences(ProductPendingSequences):
    environment='live'
