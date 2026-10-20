"""Long mixed controller lifecycles and injected faults; fake broker only."""
import json
from unittest import TestCase
from unittest.mock import patch

import test_p2_stop_distance as fixtures


class ReliabilitySequences(TestCase):
    def setUp(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.f = fixture.f
        self.f.c.expires_at = None

    def healthy(self):
        f = self.f
        f.c.status('CONNECTED_IDLE')
        self.assertIsNone(f.c.execution_error)
        self.assertFalse(f.c.engine.read()['halted'])
        self.assertIsNone(json.loads(f.c.report_path.read_text())['last_error'])

    def finish(self, source, mid):
        f = self.f
        f.m.raw.bid = 3007
        f.m.raw.ask = 3007.2
        f.emit('Close TP1 here and move SL to entry', mid, reply_to_message_id=source)
        f.emit('Close TP2 here', mid+1, reply_to_message_id=source)
        self.assertFalse(f.n.positions, f.decision(mid+1))
        self.healthy()

    def test_ten_cycles_extra_entries_amends_closes_restart_and_next_signal(self):
        f = self.f
        for cycle in range(10):
            with self.subTest(cycle=cycle):
                mid = cycle*20+1
                f.m.raw.bid = 3000.8
                f.m.raw.ask = 3001
                first = f.emit('OPEN GOLD BUYS', mid)
                f.detail(mid=mid+1, reply=mid, sl=2976)
                self.assertEqual(len(f.n.positions), 2, f.decision(mid))
                parent = {p.identifier for p in f.n.positions}
                self.assertTrue(all(p.sl == 2981 for p in f.n.positions))
                extra = f.emit('OPEN EXTRA GOLD BUYS', mid+2, reply_to_message_id=mid+1)
                f.detail(mid=mid+3, reply=mid+2)
                self.assertEqual(len(f.n.positions), 4, f.decision(mid+2))
                f.m.raw.bid = 3007
                f.m.raw.ask = 3007.2
                f.emit('Move SL to 3003', mid+4, reply_to_message_id=mid+3)
                self.assertTrue(all(p.sl == 3003 for p in f.n.positions if p.identifier not in parent))
                f.emit('Close TP1 here', mid+5, reply_to_message_id=mid+1)
                self.assertEqual(len(f.n.positions), 3, f.decision(mid+5))
                runner = next(p for p in f.n.positions if p.identifier in parent)
                self.assertEqual(runner.sl, runner.price_open)
                f.emit('Close TP2 here', mid+6, reply_to_message_id=mid+1)
                f.emit('Close this here', mid+7, reply_to_message_id=mid+3)
                self.assertFalse(f.n.positions, f.decision(mid+7))
                self.healthy()
                counts = len(f.n.sends), len(f.calls)
                # Recreate the controller against the same durable journals, then
                # redeliver old entries: neither allocation may be submitted twice.
                f.c = f.f.make_controller()
                f.c.expires_at = None
                f.c.persist([first, extra])
                self.assertEqual((len(f.n.sends), len(f.calls)), counts)
                self.healthy()
        self.assertEqual(len(f.n.sends), 40)
        self.assertEqual(len(f.b.read()['attempts']), 40)

    def test_first_fill_transient_history_failure_then_both_legs_and_later_signal(self):
        f = self.f
        lookup = f.m.history_deals_get
        failures = []

        def history(*args, **kwargs):
            if len(f.n.sends) == 1 and len(failures) < 2:
                failures.append(True)
                return None
            return lookup(*args, **kwargs)

        with patch.object(f.m, 'history_deals_get', side_effect=history), \
                patch('trading_app.p2.demo.native_broker.time.sleep'):
            f.emit('OPEN GOLD BUYS', 1)
        self.assertEqual(len(failures), 2)
        self.assertEqual(len(f.n.sends), 2, f.decision(1))
        self.finish(1, 2)
        f.emit('OPEN GOLD BUYS', 4)
        self.assertEqual(len(f.n.sends), 4, f.decision(4))
        self.healthy()

    def test_ticket_history_api_failure_uses_exact_window_fallback_through_closes(self):
        f = self.f
        lookup = f.m.history_deals_get
        with patch.object(f.m, 'history_deals_get',
                          side_effect=lambda *a, **k: None if 'ticket' in k else lookup(*a, **k)):
            f.emit('OPEN GOLD BUYS', 1)
            self.assertEqual(len(f.n.sends), 2, f.decision(1))
            self.finish(1, 2)
            f.emit('OPEN GOLD BUYS', 4)
            self.assertEqual(len(f.n.sends), 4, f.decision(4))
            self.healthy()

    def test_monitor_outage_after_fill_recovers_and_accepts_management_and_next_entry(self):
        f = self.f
        f.emit('OPEN GOLD BUYS', 1)
        f.n.clock.sleep(6)
        with patch.object(f.m, 'account_info', return_value=None):
            f.c.status('CONNECTED_IDLE')
            self.assertFalse(f.c.engine.read()['halted'])
            self.assertEqual(json.loads(f.c.report_path.read_text())['mode'], 'WAITING_FOR_MT5')
        f.n.clock.sleep(6)
        f.m.raw.time_msc = int(f.n.clock.now().timestamp()*1000)
        self.healthy()
        self.finish(1, 2)
        f.emit('OPEN GOLD BUYS', 4)
        self.assertEqual(len(f.n.sends), 4, f.decision(4))
        self.healthy()

    def test_uncertain_second_fill_halts_without_resending_on_duplicate_or_restart(self):
        f = self.f
        f.n.behaviors = ['filled', 'lost_ack']
        first = f.emit('OPEN GOLD BUYS', 1)
        self.assertEqual(len(f.n.sends), 2)
        self.assertEqual(len(f.n.positions), 2)
        self.assertTrue(all(p.sl and p.tp for p in f.n.positions))
        self.assertTrue(f.c.engine.read()['halted'])
        f.c = f.f.make_controller()
        f.c.persist([first])
        f.emit('OPEN EXTRA GOLD BUYS', 2, reply_to_message_id=1)
        self.assertEqual(len(f.n.sends), 2)
        self.assertEqual(f.decision(2)['outcome'], 'SESSION_NOT_ACCEPTING_ORDERS')
