"""Partial manual exits through native evidence and the product account session."""
from copy import deepcopy
from decimal import Decimal as D
from unittest import TestCase
from unittest.mock import patch

import test_p2_native_broker as native
import test_p2_product_fix_parity as parity
from trading_app.p2.demo.account_session import AccountSession
from trading_app.p2.demo.account_messages import process_once
from trading_app.p2.demo.engine import confirmed
from trading_app.p2.demo.partial_reduction import final_exit_by_tp
from types import SimpleNamespace as Bag


def reduce(f, index=0, fraction='0.5'):
    position=f.positions[index]
    before=D(str(position.volume));closed=before*D(fraction)
    f.close(index, 1)
    f.deals[-1].volume=float(closed);f.deals[-1].magic=0;f.deals[-1].reason=0
    f.deals[-1].time_msc=int(f.clock.now().timestamp()*1000)
    position.volume=float(before-closed);f.positions.insert(index,position)
    return position


class NativePartialTests(TestCase):
    def setUp(self):
        self.f=native.NativeBrokerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.f.execute()
        self.request=next(iter(self.f.broker.read()['attempts'].values()))['request']

    def test_multiple_reductions_restart_idempotency_then_full_close(self):
        f=self.f;original=deepcopy(self.request)
        reduce(f);reduce(f)
        proof=f.broker.evidence(self.request)
        self.assertTrue(confirmed(self.request,proof));self.assertEqual(D(proof['volume']),D('.0025'))
        self.assertEqual(self.request,original)
        for broker in (f.broker,f.make_broker(),f.make_broker()):
            f.engine.reconcile(broker)
            self.assertEqual(broker.evidence(self.request),proof)
            self.assertEqual(len(f.sends),2)
        f.close(0,2);f.close(0,3)
        state=f.engine.reconcile(f.broker)
        self.assertEqual(next(iter(state['signals'].values()))['state'],'SETTLED')
        self.assertEqual(len(f.sends),2)

    def test_missing_duplicate_wrong_target_or_enlarged_history_not_accepted(self):
        f=self.f;reduce(f);deals=deepcopy(f.deals);positions=deepcopy(f.positions)
        for flaw in ('missing','duplicate','wrong_side','wrong_position','enlarged','wrong_entry'):
            with self.subTest(flaw=flaw):
                f.deals=deepcopy(deals);f.positions=deepcopy(positions)
                if flaw=='missing':f.deals.pop()
                if flaw=='duplicate':f.deals.append(deepcopy(f.deals[-1]))
                if flaw=='wrong_side':f.deals[-1].type=0
                if flaw=='wrong_position':f.deals[-1].position_id=999
                if flaw=='enlarged':f.positions[0].volume=.02
                if flaw=='wrong_entry':f.positions[0].price_open+=1
                self.assertFalse(confirmed(self.request,f.broker.evidence(self.request)))
                self.assertEqual(len(f.sends),2)

    def test_remainder_certificate_is_bound_to_request_and_position(self):
        reduce(self.f);proof=self.f.broker.evidence(self.request)
        for key,value in [('request_digest','bad'),('position_id',999),('closed_volume','0'),
                          ('remaining_volume','.004'),('original_volume','.02')]:
            bad=deepcopy(proof);bad['partial_reduction'][key]=value
            self.assertFalse(confirmed(self.request,bad),key)

    def test_final_tp_after_manual_exit_requires_last_deal_evidence(self):
        self.assertTrue(final_exit_by_tp([Bag(time_msc=1,reason=0),Bag(time_msc=2,reason=5)],5))
        for rows in ([Bag(time_msc=1,reason=5),Bag(time_msc=2,reason=0)],
                     [Bag(time_msc=1,reason=0),Bag(time_msc=1,reason=5)],
                     [Bag(reason=0),Bag(time_msc=2,reason=5)]):
            self.assertFalse(final_exit_by_tp(rows,5))


class ProductPartialTests(TestCase):
    def setUp(self):
        self.p=parity.ProductFixParityTests();self.p.setUp();self.addCleanup(self.p.doCleanups)
        # Synthetic broker supports small reductions; operational lot rules untouched.
        self.p.f.m.spec.volume_min=.001;self.p.f.m.spec.volume_step=.001

    def restart(self):
        p=self.p;f=p.f;p.a.session.__exit__(None,None,None)
        f.b=f.f.make();p.c=f.make()
        p.a.session=AccountSession(f.f.binding,f.f.root,lambda _:p.c)
        p.a.session.__enter__();self.addCleanup(p.a.session.__exit__,None,None,None)

    def test_overlap_restart_redelivery_details_and_exact_remainder_close(self):
        p=self.p;f=p.f;p.send('OPEN GOLD BUYS',1)
        job=deepcopy(p.a.client.claim.return_value)
        first={v.identifier for v in f.n.positions};reduce(f.n,0);reduce(f.n,1)
        remaining={v.identifier:v.volume for v in f.n.positions}
        self.restart();p.a.client.claim.return_value=job;process_once(p.a.session,p.a.client)
        self.assertEqual(len(f.n.sends),2);self.assertEqual({v.identifier:v.volume for v in f.n.positions},remaining)
        p.send('OPEN EXTRA GOLD BUYS',2,1);p.details(3,2)
        extra={v.identifier for v in f.n.positions}-first
        p.details(4,1)
        f.m.raw.bid=3007;f.m.raw.ask=3007.2
        p.send('Move SL to entry',5,1)
        self.assertTrue(all(v.sl==v.price_open for v in f.n.positions if v.identifier in first), (p.c.execution_error,p.a.client.acknowledge.call_args))
        p.send('Close this here',6,1)
        self.assertEqual({v.identifier for v in f.n.positions},extra)
        closes=[r for r in f.calls if r.get('position') in {i+1000 for i in first} and r.get('action')==1]
        self.assertEqual(len(closes),2)
        self.assertTrue(all(D(str(r['volume']))==D('.005') for r in closes))
        p.send('Close this here',7,2);p.send('OPEN NEW GOLD SELLS',8)
        self.assertEqual(len(f.n.positions),2,(p.c.execution_error,p.a.client.acknowledge.call_args));self.assertIsNone(p.c.execution_error)

    def test_lost_close_reply_after_manual_reduction_does_not_duplicate(self):
        p=self.p;f=p.f;p.send('OPEN GOLD BUYS',10);reduce(f.n)
        f.management_behavior='lost'
        p.send('Close this here',11,10)
        job=deepcopy(p.a.client.claim.return_value)
        self.assertFalse(f.n.positions)
        count=len(f.calls);self.restart();p.a.client.claim.return_value=job;process_once(p.a.session,p.a.client)
        self.assertEqual(len(f.calls),count)
        p.send('OPEN NEW GOLD SELLS',12)
        self.assertEqual(len(f.n.positions),2,(p.c.execution_error,p.a.client.acknowledge.call_args));self.assertIsNone(p.c.execution_error)

    def test_rejected_stop_retries_only_remaining_volume_then_consecutive_entry(self):
        p=self.p;f=p.f;p.send('OPEN GOLD BUYS',20)
        f.m.raw.bid=3007;f.m.raw.ask=3007.2;f.management_behavior='reject'
        p.send('Move SL to entry',21,20)
        reduce(f.n);f.management_behavior=None;f.clock.sleep(2)
        f.m.raw.time_msc=int(f.clock.now().timestamp()*1000)
        p.c.status('CONNECTED_IDLE')
        self.assertTrue(all(v.sl==v.price_open for v in f.n.positions),p.c.execution_error)
        p.send('OPEN NEW GOLD SELLS',22)
        self.assertEqual(len(f.n.positions),4);self.assertIsNone(p.c.execution_error)

    def test_conditional_close_survives_manual_reduction_without_reopening(self):
        p=self.p;f=p.f;p.send('OPEN GOLD BUYS',30)
        f.m.raw.bid=2999;f.m.raw.ask=2999.2
        p.send('Close around entry',31,30);reduce(f.n)
        f.clock.sleep(50);f.m.raw.bid=3007;f.m.raw.ask=3007.2
        f.m.raw.time_msc=int(f.clock.now().timestamp()*1000)
        p.c.status('CONNECTED_IDLE')
        self.assertFalse(f.n.positions,p.c.execution_error);self.assertEqual(len(f.n.sends),2)

    def test_manual_partial_tp1_then_broker_tp_moves_runner_to_entry(self):
        p=self.p;f=p.f;p.send('OPEN GOLD BUYS',40)
        # MT5 can return the runner first when both buy orders are submitted together.
        f.n.positions.sort(key=lambda position: position.tp, reverse=True)
        runner, first_target = f.n.positions
        self.assertLess(first_target.tp, runner.tp)
        tp1_index = f.n.positions.index(first_target)
        reduce(f.n, tp1_index)
        f.clock.sleep(1);f.n.close(tp1_index,5)
        f.n.deals[-1].reason=5;f.n.deals[-1].time_msc=int(f.clock.now().timestamp()*1000)
        f.m.raw.bid=3007;f.m.raw.ask=3007.2;f.m.raw.time_msc=int(f.clock.now().timestamp()*1000)
        p.c.status('CONNECTED_IDLE')
        self.assertEqual([position.identifier for position in f.n.positions], [runner.identifier])
        self.assertEqual(f.n.positions[0].sl,f.n.positions[0].price_open,p.c.execution_error)
        calls=len(f.calls);self.restart();p.c.status('CONNECTED_IDLE')
        self.assertEqual(len(f.calls),calls);self.assertEqual(len(f.n.sends),2)
        p.send('Close TP2 here',41,40);self.assertFalse(f.n.positions)


class LiveIdentityPartialTests(ProductPartialTests):
    """Same code with simulated real identity; never real-money orders."""
    def setUp(self):
        mode=patch('test_p2_account_messages.AccountMessageTests.environment','live',create=True)
        mode.start();self.addCleanup(mode.stop);super().setUp()
