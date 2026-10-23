"""Confirmed adverse fill does not discard TP2; all remaining checks still apply."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import test_p2_controller_stream as fixtures
from trading_app.p2.storage.journal import atomic_json


class SlippageContinuationTests(TestCase):
    def setUp(self):
        self.s=fixtures.ControllerStreamTests()
        with patch('test_p2_stop_distance.POLICY','EQUITY90_SL32_V1'):self.s.setUp()
        self.addCleanup(self.s.doCleanups);self.f=self.s.f
        self.original=self.f.m.order_send

    def slipped_send(self,request):
        result=self.original(request)
        if 'position' not in request and len(self.f.n.sends)%2==1:
            # Reproduce 0.119 adverse units, with matching broker position/deal.
            delta=.119*(1 if request['type']==0 else -1)
            self.f.n.positions[-1].price_open=round(request['price']+delta,3)
            self.f.n.deals[-1].price=self.f.n.positions[-1].price_open
        return result

    def test_open_new_extra_details_management_and_next_signal(self):
        f=self.f;digest=f.c.settings.digest
        with patch.object(f.m,'order_send',self.slipped_send):
            f.emit('OPEN NEW GOLD SELLS',1)
            self.assertEqual(len(f.n.sends),2,f.decision(1))
            record=next(iter(f.c.engine.read()['signals'].values()))
            self.assertEqual(record['state'],'OPEN_PAIR')
            self.assertEqual(record['legs'][0]['adverse_slippage'],'0.119')
            f.emit('OPEN EXTRA GOLD SELLS',2)
            self.assertEqual(len(f.n.sends),4,f.decision(2))
            f.emit('NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2995\nTP2: 2990\nSL: 3020\nTrade accordingly and only trade with money you can afford to LOSE',3,reply_to_message_id=2)
            self.assertEqual(f.decision(3)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
            self.s.price(2998,2998.2)
            f.emit('Close TP1 here and move SL to entry',4,reply_to_message_id=3)
            f.emit('Close TP2 here',5,reply_to_message_id=3)
            self.assertEqual(len(f.n.positions),2,f.decision(5))
            f.emit('Close this here',6,reply_to_message_id=1)
            self.assertFalse(f.n.positions,f.decision(6))
            f.emit('OPEN NEW GOLD BUYS',7)
            self.assertEqual(len(f.n.sends),6,f.decision(7))
        self.assertEqual(f.c.settings.digest,digest)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_fresh_margin_rejection_after_slipped_fill_preserves_first(self):
        f=self.f
        def send(request):
            result=self.slipped_send(request)
            if len(f.n.sends)==1:f.m.account.margin_free=1
            return result
        with patch.object(f.m,'order_send',send):f.emit('OPEN NEW GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),1)
        record=next(iter(f.c.engine.read()['signals'].values()))
        self.assertEqual(record['state'],'OPEN_PARTIAL')
        self.assertNotEqual(record['completion'],'PARTIAL_PAIR_SLIPPAGE')
        self.assertFalse(f.c.engine.read()['halted'])

    def test_lost_ack_on_second_order_is_not_retried(self):
        f=self.f
        def send(request):
            result=self.slipped_send(request)
            if len(f.n.sends)==2:raise TimeoutError('synthetic second acknowledgement lost')
            return result
        with patch.object(f.m,'order_send',send):f.emit('OPEN NEW GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),2)
        f.c=f.f.make_controller();f.emit('OPEN NEW GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),2)

    def test_legacy_partial_is_never_backfilled_on_restart(self):
        f=self.f
        # Build the old durable one-fill state without invoking another send.
        f.emit('OPEN NEW GOLD SELLS',1)
        state=f.c.engine.read();record=next(iter(state['signals'].values()))
        second=record['legs'].pop();key=second['request']['client_key']
        native=f.b.read();attempt=native['attempts'].pop(key)
        f.n.positions[:]=[p for p in f.n.positions if p.identifier!=attempt['position_id']]
        f.n.deals[:]=[d for d in f.n.deals if d.position_id!=attempt['position_id']]
        f.m.account.balance+=.05;f.m.account.equity=f.m.account.balance
        atomic_json(f.b.path,native)
        record.update(state='OPEN_PARTIAL',completion='PARTIAL_PAIR_SLIPPAGE',unsent_allocations=[2])
        atomic_json(f.c.engine.path,state)
        before=deepcopy(f.n.sends)
        self.assertFalse(f.c.engine.reconcile(f.b)['halted'])
        self.assertEqual(f.n.sends,before)
