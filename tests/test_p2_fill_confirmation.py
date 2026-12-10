"""Regression for real bridge ticket-query failure; every send here is fake."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_p2_native_broker as fixtures
import test_p2_demo_continuous as recovery_fixtures
from trading_app.p2.storage.journal import atomic_json


class FillConfirmationTests(TestCase):
    def setUp(self):
        self.f = fixtures.NativeBrokerTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def ticket_failure(self, *, window=None):
        f = self.f
        original = f.m.history_deals_get
        calls = []
        def history(*args, **kwargs):
            calls.append((args, kwargs))
            if 'ticket' in kwargs:
                return None
            if args and window is not None:
                return window()
            return original(*args, **kwargs)
        f.m.history_deals_get = history
        f.m.last_error = lambda: (-2, 'private native error text')
        return calls

    def test_actual_failure_shape_still_opens_exactly_two_protected_allocations(self):
        calls = self.ticket_failure()
        f = self.f
        send = f.m.order_send
        def large_ticket(request):
            result = send(request)
            large = 2**40 + result.order
            f.positions[-1].identifier = large
            f.deals[-1].order = f.deals[-1].position_id = large
            result.order = large
            return result
        f.m.order_send = large_ticket
        self.assertEqual(f.execute()['state'], 'OPEN_PAIR')
        self.assertEqual(len(f.sends), 2)
        self.assertEqual([p.sl for p in f.positions], [2990, 2990])
        self.assertEqual([p.tp for p in f.positions], [3010, 3020])
        for attempt in f.broker.read()['attempts'].values():
            self.assertEqual(attempt['initial_confirmation']['history_error_code'], -2)
            self.assertEqual(attempt['initial_confirmation']['history_lookup'], 'ORDER_TIME_WINDOW')
        self.assertTrue(all((args[1]-args[0]).total_seconds() == 600 for args, _ in calls if args))
        self.assertNotIn('private native', f.broker.path.read_text())

    def test_fallback_recovers_closed_trade_and_preserves_real_costs(self):
        self.ticket_failure()
        f = self.f
        f.execute(); f.close(0, -11); f.close(0, 19)
        f.broker.reconcile()
        self.assertTrue(all(a['status'] == 'CLOSED' for a in f.broker.read()['attempts'].values()))
        self.assertEqual(f.broker.snapshot()['realized_net_usd'], '7.74')
        self.assertEqual(len(f.sends), 2)

    def test_delayed_history_retries_reads_without_duplicate_send(self):
        f = self.f
        original = f.m.history_deals_get
        delayed = [True]
        def history(*args, **kwargs):
            if delayed[0]:
                return ()
            return original(*args, **kwargs)
        f.m.history_deals_get = history
        with patch('trading_app.p2.demo.native_broker.time.sleep', side_effect=lambda _: delayed.__setitem__(0, False)) as sleep:
            self.assertEqual(f.execute()['state'], 'OPEN_PAIR')
        sleep.assert_called_once_with(0.1)
        self.assertEqual(len(f.sends), 2)

    def test_wrong_order_in_window_cannot_confirm_a_fill(self):
        def unrelated():
            deal = deepcopy(self.f.deals[0]); deal.order += 1000
            return [deal]
        self.ticket_failure(window=unrelated)
        with patch('trading_app.p2.demo.native_broker.time.sleep'), self.assertRaisesRegex(ValueError, 'UNCONFIRMED'):
            self.f.execute()
        self.assertEqual(len(self.f.sends), 1)
        self.assertTrue(self.f.engine.read()['halted'])

    def test_duplicate_opening_deals_are_not_accepted(self):
        self.ticket_failure(window=lambda: self.f.deals + [deepcopy(self.f.deals[0])])
        with patch('trading_app.p2.demo.native_broker.time.sleep'), self.assertRaisesRegex(ValueError, 'UNCONFIRMED'):
            self.f.execute()
        self.assertEqual(len(self.f.sends), 1)

    def test_unprotected_position_still_blocks_second_leg_after_fallback(self):
        self.ticket_failure(); self.f.behaviors = ['unprotected']
        with self.assertRaisesRegex(ValueError, 'UNCONFIRMED'):
            self.f.execute()
        self.assertEqual(len(self.f.sends), 1)


class PartialRecoveryTests(TestCase):
    def setUp(self):
        self.t = recovery_fixtures.ContinuousTests(); self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.f = self.t.f

    def partial(self):
        self.t.c.rehearse()
        original = self.f.m.history_deals_get
        self.f.m.history_deals_get = lambda *args, **kwargs: None
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            self.t.controller.persist([self.t.c.event(2)])
        self.f.m.history_deals_get = original
        self.assertEqual(len(self.f.sends), 1)

    def test_closed_single_leg_recovery_preserves_loss_and_never_resends(self):
        self.partial(); self.f.close(0, -20.47)
        result = self.t.recover()
        self.assertEqual(result['recovered_partial_pairs'], 1)
        self.assertGreater(float(result['loss_used_usd']), 20.47)
        state = self.t.controller.engine.read()
        record = next(iter(state['signals'].values()))
        self.assertEqual(record['state'], 'SETTLED')
        self.assertEqual(record['completion'], 'PARTIAL_PAIR_CLOSED')
        self.assertEqual(len(record['legs']), 1)
        self.assertFalse(state['halted'])
        self.t.recover()
        restarted = self.t.c.make_controller()
        restarted.reconcile()
        self.assertFalse(restarted.engine.read()['halted'])
        self.assertEqual(next(iter(restarted.engine.read()['signals'].values()))['state'], 'SETTLED')
        self.assertEqual(len(self.f.sends), 1)

    def test_open_partial_pair_cannot_resume(self):
        self.partial()
        with self.assertRaisesRegex(ValueError, 'P2_DEMO_RECONCILIATION_REQUIRED'):
            self.t.recover()
        self.assertTrue(self.t.controller.engine.read()['halted'])
        self.assertEqual(len(self.f.sends), 1)
        self.assertEqual(len(self.f.positions), 1)

    def test_missing_native_leg_mapping_cannot_resume(self):
        self.partial(); self.f.close(0, -20)
        engine = self.t.controller.engine
        state = engine.read()
        next(iter(state['signals'].values()))['legs'][0]['request']['client_key'] = 'unmatched'
        atomic_json(engine.path, state)
        with self.assertRaisesRegex(ValueError, 'RECONCILIATION_REQUIRED'):
            self.t.recover()
        self.assertTrue(engine.read()['halted'])
