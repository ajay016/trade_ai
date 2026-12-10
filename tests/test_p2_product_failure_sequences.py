"""Full receipt/controller/native sequences across outages and lost broker replies."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import test_p2_product_pending_sequences as fixtures
from trading_app.p2.demo.account_messages import process_once
from trading_app.p2.demo.management_execution import refresh,read
from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable


class ProductFailureSequences(TestCase):
    environment='demo'

    def setUp(self):
        self.p=fixtures.ProductPendingSequences();self.p.environment=self.environment
        self.p.setUp();self.addCleanup(self.p.doCleanups)
        self.f=self.p.f;self.c=self.p.c;self.a=self.p.a

    def test_lost_sltp_and_close_replies_exactly_once_then_next_signal(self):
        self.p.send(self.p.idea(),1)
        self.f.m.raw.bid=2999.7;self.f.m.raw.ask=2999.9
        self.p.pending.tick();self.c.status('CONNECTED_IDLE')
        self.f.m.raw.bid=3002;self.f.m.raw.ask=3002.2
        self.f.management_behavior='lost'
        job=self.a.job('Move SL to entry',2,1)
        self.a.client.claim.return_value=job;process_once(self.a.session,self.a.client)
        self.assertTrue(all(p.sl==p.price_open for p in self.f.n.positions))
        count=len(self.f.calls)
        process_once(self.a.session,self.a.client);self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.calls),count)
        self.p.send('Close TP1 here',3,1)
        self.assertEqual(len(self.f.n.positions),1)
        self.p.send('Close TP2 here',4,1)
        self.assertFalse(self.f.n.positions)
        self.f.management_behavior=None
        self.p.send('OPEN NEW GOLD SELLS',5)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertIsNone(self.c.execution_error)

    def test_unproven_send_never_retries_or_becomes_known_unsent_after_expiry(self):
        self.p.send('OPEN GOLD BUYS',10)
        self.f.m.raw.bid=3007;self.f.m.raw.ask=3007.2
        before=deepcopy([vars(p) for p in self.f.n.positions]);calls=[]
        def missing_reply(request):
            calls.append(dict(request));raise TimeoutError('synthetic result missing')
        with patch.object(self.f.m,'order_send',side_effect=missing_reply):
            self.a.send('Move SL to entry',11,10)
            self.assertIsNotNone(self.c.execution_error)
            self.f.clock.sleep(301)
            self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
            refresh(self.f.b);self.c.status('CONNECTED_IDLE')
            self.a.send('OPEN NEW GOLD SELLS',12)
        self.assertEqual(len(calls),1)
        self.assertEqual([vars(p) for p in self.f.n.positions],before)
        self.assertTrue(any(a['status']=='ATTEMPTED' for a in read(self.f.b)['actions'].values()))
        self.assertTrue(self.c.engine.read()['halted'])

    def test_three_minute_broker_read_outage_manual_close_and_fresh_management(self):
        self.outage_sequence(36)

    def test_fifteen_minute_outage_manual_close_and_fresh_signal_no_duplicate(self):
        self.outage_sequence(180)

    def outage_sequence(self, iterations):
        self.p.send('OPEN GOLD BUYS',20)
        original_ids={p.identifier for p in self.f.n.positions}
        tp1 = next(a['position_id'] for a in self.f.b.read()['attempts'].values()
                   if a['request']['allocation'] == 1)
        sends=len(self.f.n.sends)
        with patch.object(self.f.b.source,'check_identity',side_effect=AccountInfoUnavailable()):
            self.c.last_reconciled=None
            for index in range(iterations):
                self.f.clock.sleep(5.1);self.c.status('CONNECTED_IDLE')
                self.assertIsNone(self.c.execution_error)
                self.assertIsNotNone(self.c.broker_error)
                if index==5:
                    self.f.n.close(next(i for i,p in enumerate(self.f.n.positions) if p.identifier==tp1),5)
                    self.f.n.deals[-1].magic=0
                    self.f.n.deals[-1].time_msc=int(self.f.clock.now().timestamp()*1000)
                if index==10:self.a.send('OPEN EXTRA GOLD BUYS',21,20)
        self.assertEqual(len(self.f.n.sends),sends)
        self.f.clock.sleep(5.1);self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.f.m.raw.bid=3007;self.f.m.raw.ask=3007.2
        self.c.status('CONNECTED_IDLE')
        self.assertIsNone(self.c.broker_error);self.assertIsNone(self.c.execution_error)
        self.assertEqual(len(self.f.n.positions),1)
        self.assertIn(self.f.n.positions[0].identifier,original_ids)
        self.p.send('Move SL to entry',22,20)
        self.assertEqual(self.f.n.positions[0].sl,self.f.n.positions[0].price_open)
        self.p.send('Close TP2 here',23,20)
        self.assertFalse(self.f.n.positions)
        self.p.send('OPEN NEW GOLD SELLS',24)
        self.assertEqual(len(self.f.n.positions),2)


class LiveIdentityProductFailureSequences(ProductFailureSequences):
    environment='live'
