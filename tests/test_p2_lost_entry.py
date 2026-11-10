"""Lost replies recover by exact broker evidence, never by resubmission."""
from copy import deepcopy
from types import SimpleNamespace as Bag
from unittest import TestCase

import test_p2_native_broker as native_tests
from trading_app.p2.storage.journal import atomic_json


class LostEntryTests(TestCase):
    def setUp(self):
        self.f = native_tests.NativeBrokerTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.orders = []
        self.f.m.ORDER_STATE_FILLED = 4
        self.f.m.history_orders_get = lambda *args: tuple(self.orders)
        original = self.f.m.order_send
        def send(request):
            try:
                return original(request)
            finally:
                if self.f.positions:
                    self.orders.append(Bag(ticket=self.f.positions[-1].identifier, state=4,
                        comment=request['comment'], magic=request['magic'], symbol=request['symbol'],
                        type=request['type'], volume_initial=request['volume'], sl=request['sl'], tp=request['tp'],
                        time_setup_msc=int(self.f.clock.now().timestamp()*1000)))
        self.f.m.order_send = send

    def test_both_lost_replies_complete_pair_without_resend(self):
        self.f.behaviors = ['lost_ack', 'lost_ack']
        self.assertEqual(self.f.execute()['state'], 'OPEN_PAIR')
        self.assertEqual(len(self.f.sends), 2)
        for _ in range(3): self.f.broker.reconcile(); self.f.engine.reconcile(self.f.broker)
        self.assertEqual(len(self.f.sends), 2)
        self.assertTrue(all(a['response_recovered'] for a in self.f.broker.read()['attempts'].values()))

    def lost(self):
        self.f.behaviors = ['lost_ack']
        self.f.m.history_orders_get = lambda *args: None
        with self.assertRaises(TimeoutError): self.f.execute()
        self.f.m.history_orders_get = lambda *args: tuple(self.orders)
        return next(iter(self.f.broker.read()['attempts'].values()))['request']

    def test_restart_recovers_delayed_history_once(self):
        request = self.lost()
        broker = self.f.make_broker()
        broker.reconcile(); broker.reconcile()
        self.assertEqual(broker.evidence(request)['status'], 'FILLED')
        self.assertEqual(len(self.f.sends), 1)

    def test_empty_responses_recover_without_resubmitting(self):
        send = self.f.m.order_send
        def empty(request):
            send(request)
            return None
        self.f.m.order_send = empty
        self.assertEqual(self.f.execute()['state'], 'OPEN_PAIR')
        self.assertEqual(len(self.f.sends), 2)

    def test_fill_closed_before_recovery_is_proven_without_reopening(self):
        request = self.lost(); self.f.close(0, 2)
        broker = self.f.make_broker()
        broker.reconcile(); broker.reconcile()
        attempt = broker.read()['attempts'][request['client_key']]
        self.assertEqual(attempt['status'], 'CLOSED')
        self.assertIsNotNone(attempt['order_ticket'])
        self.assertEqual(len(self.f.sends), 1)

    def test_collision_wrong_contract_old_time_and_missing_history_stay_unknown(self):
        request = self.lost(); good = deepcopy(self.orders[0])
        for field, value in [('magic', 0), ('symbol', 'OTHER'), ('type', 1),
                             ('volume_initial', .99), ('sl', 0), ('tp', 0),
                             ('time_setup_msc', good.time_setup_msc-600000), ('state', 3)]:
            self.orders[0] = deepcopy(good); setattr(self.orders[0], field, value)
            with self.subTest(field=field):
                self.assertEqual(self.f.broker.evidence(request)['status'], 'UNKNOWN')
        self.orders[:] = [good, deepcopy(good)]
        self.assertEqual(self.f.broker.evidence(request)['status'], 'UNKNOWN')
        self.orders.clear()
        self.assertEqual(self.f.broker.evidence(request)['status'], 'UNKNOWN')
        self.assertEqual(len(self.f.sends), 1)

    def test_comment_collision_in_ledger_is_not_adopted(self):
        request = self.lost(); state = self.f.broker.read()
        state['attempts'][request['client_key'][:24]+'collision'] = deepcopy(next(iter(state['attempts'].values())))
        atomic_json(self.f.broker.path, state)
        self.assertEqual(self.f.broker.evidence(request)['status'], 'UNKNOWN')

    def test_missing_protection_or_wrong_deal_still_blocks(self):
        request = self.lost()
        self.f.deals[0].magic = 0
        self.assertEqual(self.f.broker.evidence(request)['status'], 'UNKNOWN')
        self.f.deals[0].magic = 26091801
        self.f.positions[0].sl = 0
        from trading_app.p2.demo.engine import confirmed
        self.assertFalse(confirmed(request, self.f.broker.evidence(request)))
        self.assertEqual(len(self.f.sends), 1)
