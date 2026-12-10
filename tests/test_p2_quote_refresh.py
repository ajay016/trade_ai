"""Bounded current-quote refresh and source-bound decision evidence."""
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import test_p2_native_broker as fixtures
from trading_app.p2.demo.quote_guard import quote_facts,DecisionRejected


class QuoteRefreshTests(TestCase):
    def setUp(self):
        self.f=fixtures.NativeBrokerTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)

    def test_execution_applies_two_seconds_not_general_recorder_tolerance(self):
        f=self.f; f.m.raw.time_msc-=3000
        with patch('trading_app.p2.demo.native_checks.time.sleep',side_effect=f.clock.sleep) as sleep:
            with self.assertRaises(DecisionRejected) as error: f.broker.snapshot()
        self.assertEqual(str(error.exception),'P2_DEMO_STALE_QUOTE')
        self.assertEqual(sleep.call_count,10)
        self.assertGreater(error.exception.diagnostics['quote_age_seconds'],2)
        self.assertEqual(error.exception.diagnostics['refresh_reads'],10)
        self.assertFalse(f.sends)

    def test_fresh_quote_after_one_read_wait_is_used_without_relaxing_limit(self):
        f=self.f; f.m.raw.time_msc-=3000
        def wait(seconds):
            f.clock.sleep(seconds);f.m.raw.time_msc=int(f.clock.now().timestamp()*1000)
        with patch('trading_app.p2.demo.native_checks.time.sleep',side_effect=wait):
            facts=f.broker.snapshot()
        self.assertEqual(facts['quote_quality'],'OK')
        self.assertEqual(f.broker.last_quote_diagnostics['refresh_reads'],1)
        self.assertGreater(f.broker.last_quote_diagnostics['initial_quote_age_seconds'],2)
        self.assertLessEqual(f.broker.last_quote_diagnostics['quote_age_seconds'],2)

    def test_monitoring_stale_quote_does_not_wait_or_claim_fresh(self):
        f=self.f;f.m.raw.time_msc-=3000
        with patch('trading_app.p2.demo.native_checks.time.sleep') as sleep:
            facts=f.broker.snapshot(require_fresh_quote=False)
        self.assertEqual(facts['quote_quality'],'STALE_QUOTE');sleep.assert_not_called()

    def test_slow_reconciliation_refreshes_quote_at_snapshot_end(self):
        f=self.f;f.execute();original=f.broker.evidence
        def slow(request, **kwargs):
            f.clock.sleep(1.1); f.m.raw.time_msc=int(f.clock.now().timestamp()*1000)
            return original(request, **kwargs)
        f.broker.evidence=slow
        facts=f.broker.snapshot()
        from trading_app.p2.shadow.inputs import timestamp
        self.assertLessEqual((f.clock.now()-timestamp(facts['quote_at'])).total_seconds(),2)
        self.assertEqual(len(f.sends),2)

    def test_disconnection_is_not_retried_as_staleness(self):
        f=self.f;original=f.source.poll
        f.source.poll=lambda:original() | {'quality':'TERMINAL_DISCONNECTED'}
        with patch('trading_app.p2.demo.native_checks.time.sleep') as sleep:
            with self.assertRaisesRegex(ValueError,'TERMINAL_DISCONNECTED'): f.broker.snapshot()
        sleep.assert_not_called();self.assertFalse(f.sends)

    def test_wait_cannot_reset_receipt_age_or_create_execution_intent(self):
        f=self.f
        f.row['observation']['observed_at']=(f.clock.now()-timedelta(seconds=9.95)).isoformat()
        f.m.raw.time_msc-=3000
        def wait(seconds):
            f.clock.sleep(seconds);f.m.raw.time_msc=int(f.clock.now().timestamp()*1000)
        with patch('trading_app.p2.demo.native_checks.time.sleep',side_effect=wait):
            with self.assertRaisesRegex(ValueError,'STALE_SIGNAL'): f.execute()
        self.assertFalse(f.sends);self.assertFalse(f.engine.path.exists())

    def test_entry_rejection_persists_numeric_threshold_and_quote_with_source(self):
        import test_p2_demo_controller as controller_fixture
        c=controller_fixture.ControllerTests();c.setUp();self.addCleanup(c.doCleanups)
        c.rehearse();c.f.m.raw.bid=3005;c.f.m.raw.ask=3005.2
        c.controller.persist([c.event(2)])
        decision=next(r['demo_decision'] for r in c.journal.rows.values() if r['observation']['message_id']==2)
        self.assertEqual(decision['outcome'],'P2_DEMO_ENTRY_DISTANCE')
        self.assertEqual(float(decision['diagnostics']['checked_entry']),3005.3)
        self.assertEqual(float(decision['diagnostics']['max_entry_deviation']),2)
        self.assertIn('quote_at',decision['diagnostics'])
        self.assertFalse(c.f.sends)

    def test_refresh_then_execute_once_and_duplicate_does_not_resend(self):
        f=self.f;f.m.raw.time_msc-=3000
        def wait(seconds):
            f.clock.sleep(seconds);f.m.raw.time_msc=int(f.clock.now().timestamp()*1000)
        with patch('trading_app.p2.demo.native_checks.time.sleep',side_effect=wait):
            self.assertEqual(f.execute()['state'],'OPEN_PAIR')
        f.execute();self.assertEqual(len(f.sends),2)
