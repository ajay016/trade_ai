"""Reviewed message variants and burst behavior; no external calls."""
from unittest import TestCase
from unittest.mock import patch

from test_p2_workflow import event, PROVIDER
from trading_app.p2.signals.workflow import understand
import test_p2_stop_distance as fixtures


class BurstMessageTests(TestCase):
    def test_saved_message_tick_replay_uses_vip_profile_and_has_no_halt(self):
        from datetime import datetime, timezone, timedelta
        import numpy as np
        from replay_p2_channel_sequence import replay
        start = datetime(2026, 10, 20, 14, tzinfo=timezone.utc)
        bodies = ['OPEN GOLD SELLS',
                  'NEW TRADE IDEA\nXAUUSD SELL 3000\nTP 2995\nTP 2 2990\nSL @ 3018\n'
                  'Trade accordingly and only trade with money you can afford to LOSE',
                  'OPEN EXTRA GOLD SELLSSS']
        rows = [dict(provider_id=PROVIDER, observation=dict(
            message_id=i+1, published_at=(start+timedelta(seconds=i*3)).isoformat(),
            text=body, caption=None, reply_to_message_id=1 if i==2 else None))
                for i, body in enumerate(bodies)]
        ticks = dict(time_msc=np.arange(int(start.timestamp()*1000),
                                       int(start.timestamp()*1000)+10000, 50),
                     bid=np.full(200, 3000.), ask=np.full(200, 3000.2))
        result = replay(rows, ticks)
        self.assertFalse(result['halted'], result['decisions'])
        self.assertEqual(result['simulated_allocations'], 4, result['decisions'])
        self.assertEqual(result['decisions'][1]['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual(result['actual_orders_sent'], 0)

    def test_quote_moves_after_first_fill_recheck_before_second_intent(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        f = fixture.f
        check = f.b.check
        failures = []
        def moved(request):
            if len(f.n.sends) == 1 and len(failures) < 2:
                failures.append(True)
                f.m.raw.bid = round(f.m.raw.bid + .04, 3)
                f.m.raw.ask = round(f.m.raw.ask + .04, 3)
                raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
            return check(request)
        with patch.object(f.b, 'check', side_effect=moved):
            f.emit('OPEN GOLD SELL', 1)
        self.assertEqual(len(failures), 2)
        self.assertEqual(len(f.n.sends), 2, f.decision(1))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_native_presend_quote_move_retries_second_without_duplicate(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        f = fixture.f
        check = f.b.check
        rejected = []
        def native_check(request):
            # submit() checks only after the second engine intent is persisted.
            record = next(iter(f.c.engine.read()['signals'].values()), {})
            if len(record.get('legs', [])) == 2 and not rejected:
                rejected.append(True)
                f.m.raw.bid += .03
                f.m.raw.ask += .03
                raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
            return check(request)
        with patch.object(f.b, 'check', side_effect=native_check):
            f.emit('OPEN GOLD SELLS', 1)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(len(f.n.sends), 2, f.decision(1))
        self.assertEqual(len(f.b.read()['attempts']), 2)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_repeated_price_moves_leave_known_partial_managed_then_next_signal(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        f = fixture.f
        check = f.b.check
        def moved(request):
            if len(f.n.sends) == 1:
                raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
            return check(request)
        with patch.object(f.b, 'check', side_effect=moved):
            f.emit('OPEN GOLD SELLS', 1)
        self.assertEqual(len(f.n.sends), 1)
        self.assertFalse(f.c.engine.read()['halted'])
        f.c.reconcile()
        self.assertFalse(f.c.engine.read()['halted'])
        f.emit('Close this here', 2, reply_to_message_id=1)
        self.assertFalse(f.n.positions)
        f.emit('OPEN GOLD SELLS', 3)
        self.assertEqual(len(f.n.sends), 3, f.decision(3))

    def test_first_native_no_send_does_not_poison_restart(self):
        from trading_app.p2.demo.run_control import recover_halt
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        f = fixture.f
        check = f.b.check
        def moved(request):
            record = next(iter(f.c.engine.read()['signals'].values()), {})
            if record.get('legs'):
                raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
            return check(request)
        with patch.object(f.b, 'check', side_effect=moved):
            f.emit('OPEN GOLD SELLS', 1)
        self.assertFalse(f.n.sends)
        f.c.reconcile()
        self.assertFalse(f.c.engine.read()['halted'])
        with patch('trading_app.p2.demo.run_control.bind_consent'):
            r = recover_halt(f.b, f.b.settings, f.f.approval, f.f.secret,
                             f.n.root/'recover.json', f.n.clock.now)
        self.assertEqual(r['status'], 'P2_DEMO_RESTART_CHECK_PASSED')
        f.c = f.f.make_controller()
        f.emit('OPEN GOLD SELLS', 2)
        self.assertEqual(len(f.n.sends), 2, f.decision(2))

    def test_untyped_error_after_send_is_not_retried(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        f = fixture.f
        submit = f.b.submit
        def failed_ack(request):
            submit(request)
            raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
        with patch.object(f.b, 'submit', side_effect=failed_ack):
            f.emit('OPEN GOLD SELLS', 1)
        self.assertEqual(len(f.n.sends), 1)
        self.assertTrue(f.c.engine.read()['halted'])

    def test_extra_emphasized_plural_and_explicit_basket_stops(self):
        for body, action, price in (
                ('OPEN EXTRA GOLD SELLSSS', 'ADD', None),
                ('ALL STOPLOSSES AT 3018 PLEASE!', 'AMEND_SL', '3018'),
                ('Move your gold stoplosses one last time to 3019\n'
                 'FINAL POINT OF SUPPORT.\nFrom here it’s either target or SL.',
                 'AMEND_SL', '3019')):
            with self.subTest(body=body):
                parsed = understand(event(1, body), PROVIDER)
                self.assertEqual(parsed.status, 'INTERPRETED')
                self.assertEqual([(o.action, o.price) for o in parsed.operations], [(action, price)])
                if action == 'AMEND_SL':
                    self.assertEqual(parsed.operations[0].scope, 'BASKET')

    def test_conditional_negated_and_other_asset_are_not_partial_actions(self):
        for body in (
                'IF gold keeps pumping and we hit a SL.\nWe should be safe with stoploss at 3019.',
                'DO NOT OPEN EXTRA GOLD SELLSSS',
                'IF IT RISES OPEN EXTRA GOLD SELLSSS',
                'ALL STOPLOSSES AT 3018 PLEASE\nUnless price falls',
                'ALL BITCOIN STOPLOSSES AT 3018 PLEASE',
                'Move your gold stoplosses one last time to 3019\nWait for confirmation'):
            self.assertEqual(understand(event(1, body), PROVIDER).status, 'UNSUPPORTED', body)

    def test_burst_parent_extra_third_entry_management_restart_and_next(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        f = fixture.f
        send = f.m.order_send
        def changing_quote(request):
            result = send(request)
            if 'position' not in request:
                f.m.raw.bid = round(f.m.raw.bid + .03, 3)
                f.m.raw.ask = round(f.m.raw.ask + .03, 3)
            return result
        with patch.object(f.m, 'order_send', side_effect=changing_quote):
            first = f.emit('OPEN GOLD SELLS', 1)
            extra = f.emit('OPEN EXTRA GOLD SELLSSS', 2, reply_to_message_id=1)
            self.assertEqual(len(f.n.sends), 4, f.decision(2))
            parent = {p.identifier for p in f.n.positions[:2]}
            f.emit('OPEN NEW GOLD SELLS!', 3)
            self.assertEqual(len(f.n.sends), 4, f.decision(3))
            self.assertFalse(f.c.engine.read()['halted'])
            f.emit('ALL STOPLOSSES AT 3018 PLEASE!', 4)
            self.assertTrue(all(p.sl == 3018 for p in f.n.positions), f.decision(4))
            f.m.raw.bid = 2996
            f.m.raw.ask = 2996.2
            f.emit('Close TP1 here and move SL to entry', 5, reply_to_message_id=1)
            self.assertEqual(len(f.n.positions), 3, f.decision(5))
            self.assertEqual(next(p for p in f.n.positions if p.identifier in parent).sl,
                             next(p for p in f.n.positions if p.identifier in parent).price_open)
            f.emit('Close TP2 here', 6, reply_to_message_id=1)
            f.c = f.f.make_controller()
            f.c.persist([first, extra])
            self.assertEqual(len(f.n.sends), 4)
            f.emit('OPEN NEW GOLD SELLS', 7)
            self.assertEqual(len(f.n.sends), 6, f.decision(7))
            self.assertFalse(f.c.engine.read()['halted'])
