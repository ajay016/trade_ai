"""Quote changes between allocations must not invalidate an unsent reservation."""
from unittest import TestCase
from unittest.mock import patch
from copy import deepcopy

import test_p2_stop_distance as fixtures
from trading_app.p2.demo.native_groups import NativeGroups


class GroupQuoteRefreshTests(TestCase):
    def fixture(self):
        f = fixtures.StopLifecycleTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        return f.f

    def test_unsent_grant_denial_on_second_allocation_does_not_duplicate_first(self):
        f=self.fixture()
        original=f.b.authorized
        denied=[]
        def grant():
            if len(f.n.sends)==1 and not denied:
                denied.append(True)
                raise ValueError('PRODUCT_GRANT_UNAVAILABLE')
            return original()
        with patch.object(f.b,'authorized',side_effect=grant):
            f.emit('OPEN GOLD SELL',1)
        self.assertEqual(denied,[True])
        self.assertEqual(len(f.n.sends),2)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_moving_quote_between_legs_buy_sell_and_both_directions(self):
        for side in ('BUY', 'SELL'):
            for move in (-.175, -.05, .05, .306):
                with self.subTest(side=side, move=move):
                    f = self.fixture()
                    send = f.m.order_send
                    def moved(request):
                        result = send(request)
                        if len(f.n.sends) == 1:
                            f.m.raw.bid += move
                            f.m.raw.ask += move
                        return result
                    with patch.object(f.m, 'order_send', side_effect=moved):
                        f.emit('OPEN GOLD ' + side, 1)
                    self.assertEqual(len(f.n.sends), 2, f.decision(1))
                    self.assertFalse(f.c.engine.read()['halted'])
                    self.assertEqual(NativeGroups(f.b).sync()['status'], 'RECONCILED')
                    for order in f.n.sends:
                        self.assertLessEqual(abs(order['price'] - order['sl']), 20.000001)
                    f.emit('Close TP1 here', 2, reply_to_message_id=1)
                    f.emit('Close TP2 here', 3, reply_to_message_id=1)
                    self.assertFalse(f.n.positions)
                    f.c = f.f.make_controller()
                    f.emit('OPEN GOLD ' + side, 4)
                    self.assertEqual(len(f.n.sends), 4, f.decision(4))

    def pending_second(self):
        """Stop before second preparation; preserve the real first-leg journal."""
        f = self.fixture()
        prepare = f.b.prepare_pair
        saved = []
        def intercept(pair):
            if f.n.sends:
                saved.append(deepcopy(pair))
                raise RuntimeError('test pause before second preparation')
            prepare(pair)
        with patch.object(f.b, 'prepare_pair', side_effect=intercept):
            f.emit('OPEN GOLD BUY', 1)
        # Restore precisely the pre-error engine state in this invented fixture.
        from trading_app.p2.storage.journal import atomic_json
        state = f.c.engine.read()
        state['halted'] = False
        next(iter(state['signals'].values()))['state'] = 'SUBMITTING'
        atomic_json(f.b.engine_path, state)
        f.b.engine_path.with_suffix('.stop').unlink(missing_ok=True)
        return f, saved[0]

    def revised(self, f, pair):
        from trading_app.p2.demo.stop_distance import select
        r = pair[1]
        r['price'] = str(float(r['price']) + .05)
        sl, audit = select(r['stop_audit']['provider_sl'], r['price'], r['side'], '.001')
        r.update(sl=str(sl), stop_audit=audit)
        return pair

    def test_changed_volume_target_source_deadline_or_direction_still_rejected(self):
        for field, value in (('volume', '.04'), ('tp', '3050'), ('signal_key', 'other'),
                             ('valid_until', '2099-01-01T00:00:00+00:00'), ('side', 'SELL'),
                             ('sl', '2900')):
            with self.subTest(field=field):
                f, pair = self.pending_second()
                pair = self.revised(f, pair)
                pair[1][field] = value
                adapter = NativeGroups(f.b)
                before = adapter.path.read_bytes()
                with self.assertRaisesRegex(ValueError, 'P2_GROUP_REQUEST_CHANGED'):
                    adapter.refresh_unsent(pair)
                self.assertEqual(adapter.path.read_bytes(), before)
                self.assertEqual(len(f.n.sends), 1)

    def test_forged_audit_and_first_leg_change_rejected(self):
        for kind in ('audit', 'first'):
            with self.subTest(kind=kind):
                f, pair = self.pending_second()
                pair = self.revised(f, pair)
                if kind == 'audit':
                    pair[1]['stop_audit']['provider_sl'] = '2900'
                else:
                    pair[0]['sl'] = '2900'
                with self.assertRaisesRegex(ValueError, 'P2_GROUP_REQUEST_CHANGED'):
                    NativeGroups(f.b).refresh_unsent(pair)
                self.assertEqual(len(f.n.sends), 1)

    def test_existing_uncertain_second_attempt_cannot_be_repriced(self):
        from trading_app.p2.storage.journal import atomic_json
        f, pair = self.pending_second()
        state = f.b.read()
        state['attempts'][pair[1]['client_key']] = dict(request=pair[1], status='UNCERTAIN')
        atomic_json(f.b.path, state)
        with self.assertRaisesRegex(ValueError, 'P2_GROUP_REQUEST_CHANGED'):
            NativeGroups(f.b).refresh_unsent(self.revised(f, pair))
        self.assertEqual(len(f.n.sends), 1)

    def test_refresh_write_failure_cannot_send_second_leg(self):
        f, pair = self.pending_second()
        adapter = NativeGroups(f.b)
        before = adapter.path.read_bytes()
        with patch('trading_app.p2.demo.native_groups.atomic_json', side_effect=OSError('disk fault')):
            with self.assertRaises(OSError):
                f.b.prepare_pair(self.revised(f, pair))
        self.assertEqual(adapter.path.read_bytes(), before)
        self.assertEqual(len(f.n.sends), 1)

    def test_crash_after_refresh_recovers_unsent_leg_without_reentry(self):
        from trading_app.p2.demo.run_control import recover_halt
        f, pair = self.pending_second()
        adapter = NativeGroups(f.b)
        before = adapter.store().exposure(adapter.store().read())
        f.b.prepare_pair(self.revised(f, pair))
        after = adapter.store().exposure(adapter.store().read())
        self.assertGreaterEqual(after['risk'], before['risk'])
        self.assertGreaterEqual(after['margin'], before['margin'])
        f.n.close(0, 5)
        with patch('trading_app.p2.demo.run_control.bind_consent'):
            result = recover_halt(f.b, f.b.settings, f.f.approval, f.f.secret,
                                  f.n.root/'recover.json', f.n.clock.now)
        self.assertEqual(result['status'], 'P2_DEMO_RESTART_CHECK_PASSED')
        self.assertEqual(adapter.sync()['risk'], '0')
        self.assertEqual(len(f.n.sends), 1)
