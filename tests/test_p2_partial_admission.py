"""Proved partial groups remain counted; unknown submissions still block."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import test_p2_controller_stream as fixtures
from trading_app.p2.demo.engine import verified_unsent_partial
from trading_app.p2.storage.journal import atomic_json


class PartialAdmissionTests(TestCase):
    def setUp(self):
        self.s=fixtures.ControllerStreamTests()
        with patch('test_p2_stop_distance.POLICY','EQUITY90_SL32_V1'):self.s.setUp()
        self.addCleanup(self.s.doCleanups);self.f=self.s.f

    def partial(self,legacy=False):
        f=self.f;original=f.m.order_send
        def send(request):
            result=original(request)
            if len(f.n.sends)==1:f.m.account.margin_free=1
            return result
        with patch.object(f.m,'order_send',send):f.emit('OPEN NEW GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),1,f.decision(1))
        f.m.account.margin_free=600
        state=f.c.engine.read();record=next(iter(state['signals'].values()))
        self.assertEqual(record['state'],'OPEN_PARTIAL')
        if legacy:
            record['completion']='PARTIAL_PAIR_SLIPPAGE'
            atomic_json(f.c.engine.path,state)
        return record

    def test_legacy_partial_allows_next_pair_when_slot_available_then_enforces_cap(self):
        f=self.f;self.partial(legacy=True)
        first=f.n.positions[0].identifier;digest=f.c.settings.digest
        f.emit('OPEN NEW GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),3,f.decision(2))
        self.assertEqual(len(f.n.positions),3)
        f.emit('OPEN NEW GOLD SELLS',3)
        self.assertEqual(len(f.n.sends),3)
        self.assertEqual(f.decision(3)['outcome'],'P2_GROUP_COUNT_LIMIT')
        self.s.price(2998,2998.2)
        f.emit('Close this here',4,reply_to_message_id=2)
        self.assertEqual([p.identifier for p in f.n.positions],[first],f.decision(4))
        f.emit('OPEN NEW GOLD BUYS',5)
        self.assertEqual(len(f.n.sends),5,f.decision(5))
        self.assertEqual(f.c.settings.digest,digest)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_quote_partial_survives_restart_and_allows_extra(self):
        f=self.f;self.partial();f.c=f.f.make_controller()
        f.emit('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),3,f.decision(2))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_unconfirmed_protection_and_missing_unsent_proof_block(self):
        f=self.f;record=self.partial()
        self.assertTrue(verified_unsent_partial(record,f.b))
        for changes in ({'completion':'UNKNOWN'},{'unsent_allocations':[]},{'state':'REQUIRES_REVIEW'}):
            self.assertFalse(verified_unsent_partial(dict(record,**changes),f.b))
        f.n.positions[0].sl=0
        self.assertFalse(verified_unsent_partial(record,f.b))

    def test_native_second_attempt_cannot_be_called_unsent(self):
        f=self.f;record=self.partial();native=f.b.read()
        attempt=deepcopy(next(iter(native['attempts'].values())))
        attempt['request'].update(client_key='unexpected-second',allocation=2)
        attempt['status']='UNCERTAIN';native['attempts']['unexpected-second']=attempt
        atomic_json(f.b.path,native)
        self.assertFalse(verified_unsent_partial(record,f.b))

    def test_uncertain_native_first_attempt_remains_blocked(self):
        f=self.f;record=self.partial();native=f.b.read()
        next(iter(native['attempts'].values()))['status']='UNCERTAIN'
        atomic_json(f.b.path,native)
        self.assertFalse(verified_unsent_partial(record,f.b))
