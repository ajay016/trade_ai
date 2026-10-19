"""Startup transition with fake native responses; never connects to MT5."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo_controller as fixtures
from trading_app.p2.schemas import CaptureMode, MessageEventKind


class FirstSignalTests(TestCase):
    def setUp(self):
        self.f = fixtures.ControllerTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.c, self.native = self.f.controller, self.f.f

    def test_first_signal_validates_then_executes_once_across_restart(self):
        event = self.f.event()
        self.c.persist([event])
        row = next(iter(self.f.journal.rows.values()))
        self.assertEqual(row['demo_shadow']['status'], 'PASSED_REQUEST_CHECKS')
        self.assertEqual(row['demo_decision']['outcome'], 'OPEN_PAIR')
        self.assertEqual(self.c.evaluated, 1)
        self.assertEqual(len(self.native.sends), 2)
        self.c.persist([event])
        self.f.make_controller().persist([event])
        self.assertEqual(len(self.native.sends), 2)

    def test_failed_validation_sends_nothing_and_next_signal_can_execute(self):
        with patch.object(self.native.broker, 'check_pair', return_value={'blockers':['P2_TEST_REJECT']}):
            self.c.persist([self.f.event()])
        self.assertFalse(self.native.sends)
        self.assertFalse(self.c.proof_valid())
        self.c.persist([self.f.event(2)])
        self.assertEqual(len(self.native.sends), 2)
        first = next(r for r in self.f.journal.rows.values() if r['observation']['message_id']==1)
        self.assertEqual(first['demo_decision']['outcome'], 'REHEARSAL_REJECTED')

    def test_rejected_row_is_not_retried_when_later_batch_row_passes(self):
        original = self.native.broker.check_pair
        calls = []
        def check(*args, **kwargs):
            calls.append(1)
            return {'blockers':['P2_TEST_REJECT']} if len(calls)==1 else original(*args, **kwargs)
        with patch.object(self.native.broker, 'check_pair', side_effect=check):
            self.c.persist([self.f.event(), self.f.event(2)])
        decisions = {r['observation']['message_id']:r['demo_decision']['outcome']
                     for r in self.f.journal.rows.values()}
        self.assertEqual(decisions, {1:'REHEARSAL_REJECTED', 2:'OPEN_PAIR'})
        self.assertEqual(len(self.native.sends), 2)

    def test_slow_validation_does_not_refresh_receipt(self):
        original = self.native.broker.check_pair
        def slow(*args, **kwargs):
            result = original(*args, **kwargs)
            self.native.clock.sleep(float(self.f.settings.max_processing_age_seconds)+1)
            return result
        event = self.f.event()
        with patch.object(self.native.broker, 'check_pair', side_effect=slow):
            self.c.persist([event])
        self.assertFalse(self.native.sends)
        self.assertFalse(self.c.proof_valid())
        row = next(iter(self.f.journal.rows.values()))
        self.assertEqual(row['observation']['observed_at'], event.observed_at.isoformat())

    def test_price_change_after_validation_is_rechecked(self):
        original = self.c.check_rows
        def changed(rows):
            original(rows)
            self.native.m.raw.bid = 3008
            self.native.m.raw.ask = 3008.2
        with patch.object(self.c, 'check_rows', side_effect=changed):
            self.c.persist([self.f.event()])
        self.assertTrue(self.c.proof_valid())
        self.assertFalse(self.native.sends)
        self.assertNotEqual(next(iter(self.f.journal.rows.values()))['demo_decision']['outcome'], 'OPEN_PAIR')

    def test_stop_after_validation_prevents_execution(self):
        original = self.c.check_rows
        def stopped(rows):
            original(rows)
            self.c.engine.stop()
        with patch.object(self.c, 'check_rows', side_effect=stopped):
            self.c.persist([self.f.event()])
        self.assertFalse(self.native.sends)

    def test_lost_ack_on_first_signal_halts_without_resend(self):
        self.native.behaviors = ['lost_ack']
        event = self.f.event()
        self.c.persist([event])
        self.assertEqual(len(self.native.sends), 1)
        self.assertTrue(self.c.engine.read()['halted'])
        self.f.make_controller().persist([event, self.f.event(2)])
        self.assertEqual(len(self.native.sends), 1)

    def test_backfill_and_conflicting_batch_cannot_certify_startup(self):
        event = self.f.event(2)
        self.c.persist([self.f.event(capture_mode=CaptureMode.BACKFILL), event,
            replace(event, kind=MessageEventKind.EDIT, edited_at=self.native.clock.now(),
                    text=event.text.replace('2990','2989'))])
        self.assertFalse(self.c.proof_valid())
        self.assertFalse(self.native.sends)

    def test_crash_after_proof_does_not_replay_saved_signal_on_restart(self):
        event = self.f.event()
        with patch.object(self.c, 'execute_entry', side_effect=RuntimeError('invented crash before execution')):
            with self.assertRaises(RuntimeError):
                self.c.persist([event])
        self.assertTrue(self.c.proof_valid())
        self.f.make_controller().persist([event])
        self.assertFalse(self.native.sends)
