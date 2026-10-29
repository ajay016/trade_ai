"""A missing account response may pause monitoring, never authorize a resend."""
import json
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo_controller as fixtures
from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable, CaptureError


class BrokerRecoveryTests(TestCase):
    def setUp(self):
        self.fixture = fixtures.ControllerTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.c, self.f = self.fixture.controller, self.fixture.f
        self.fixture.rehearse()

    def status(self):
        self.c.status('CONNECTED_IDLE')
        return json.loads(self.c.report_path.read_text())

    def advance(self):
        self.f.clock.sleep(6)
        self.f.m.raw.time_msc = int(self.f.clock.now().timestamp()*1000)

    def test_idle_outage_retries_then_next_new_signal_executes(self):
        with patch.object(self.f.m, 'account_info', return_value=None) as read:
            report = self.status()
            self.assertEqual(report['mode'], 'WAITING_FOR_MT5')
            self.assertFalse(report['orders_enabled'])
            self.assertEqual(report['last_error'], 'P2_MT5_ACCOUNT_INFO_UNAVAILABLE')
            calls = read.call_count
            self.status()
            self.assertEqual(read.call_count, calls)  # No busy retry loop.
            self.assertFalse(self.c.engine.read()['halted'])
        self.advance()
        report = self.status()
        self.assertIsNone(report['last_error'])
        self.assertTrue(report['orders_enabled'])
        self.c.persist([self.fixture.event(2)])
        self.assertEqual(len(self.f.sends), 2)

    def test_outage_signal_is_saved_with_decision_and_never_replayed(self):
        event = self.fixture.event(2)
        with patch.object(self.f.m, 'account_info', return_value=None):
            self.c.persist([event])  # Outage discovered by proof check, before status.
            self.assertEqual(self.c.broker_error, 'P2_MT5_ACCOUNT_INFO_UNAVAILABLE')
        rows = list(self.c.journal.rows.values())
        self.assertEqual(len(rows), 2)
        self.assertIn('P2_MT5_ACCOUNT_INFO_UNAVAILABLE', json.dumps(rows[-1]))
        self.advance()
        self.status()
        self.c.persist([event])
        self.assertEqual(self.f.sends, [])
        self.c.persist([self.fixture.event(3)])
        self.assertEqual(len(self.f.sends), 2)

    def test_known_open_pair_survives_monitoring_outage_without_resend(self):
        self.c.persist([self.fixture.event(2)])
        with patch.object(self.f.m, 'account_info', return_value=None):
            self.status()
            self.assertFalse(self.c.engine.read()['halted'])
        self.advance()
        self.status()
        self.assertIsNone(self.c.execution_error)
        self.assertEqual(len(self.f.sends), 2)
        self.assertEqual(next(iter(self.c.engine.read()['signals'].values()))['state'], 'OPEN_PAIR')

    def test_post_send_account_loss_keeps_durable_halt_and_one_attempt(self):
        send = self.f.m.order_send
        def lose_identity(request):
            result = send(request)
            self.f.m.account_info = lambda: None
            return result
        self.f.m.order_send = lose_identity
        self.c.persist([self.fixture.event(2)])
        self.assertEqual(len(self.f.sends), 1)
        self.assertTrue(self.c.engine.read()['halted'])
        self.f.m.account_info = lambda: self.f.m.account
        self.advance()
        self.status()
        self.c.persist([self.fixture.event(3)])
        self.assertEqual(len(self.f.sends), 1)
        self.assertTrue(self.c.engine.read()['halted'])

    def test_wrong_account_after_outage_still_halts(self):
        with patch.object(self.f.m, 'account_info', return_value=None):
            self.status()
        self.f.m.account.login = 'another-private-login'
        self.advance()
        report = self.status()
        self.assertEqual(report['mode'], 'EXECUTION_PAUSED')
        self.assertEqual(report['last_error'], 'P2_MT5_IDENTITY_CHANGED')
        self.assertFalse(report['orders_enabled'])
        self.assertTrue(self.c.engine.read()['halted'])
        self.assertNotIn('another-private-login', json.dumps(report))

    def test_wrong_server_is_not_a_retryable_outage(self):
        self.f.m.account.server = 'other-server'
        self.assertEqual(self.status()['last_error'], 'P2_MT5_IDENTITY_MISMATCH')
        self.assertTrue(self.c.engine.read()['halted'])
        self.assertIsNone(self.c.broker_error)

    def test_adapter_distinguishes_missing_response_from_malformed_identity(self):
        with patch.object(self.f.m, 'account_info', return_value=None):
            with self.assertRaises(AccountInfoUnavailable):
                self.f.source.check_identity()
        self.f.m.account.currency = None
        with self.assertRaisesRegex(CaptureError, 'IDENTITY_MISMATCH'):
            self.f.source.check_identity()

    def test_persist_while_paused_keeps_retry_deadline_and_all_messages(self):
        with patch.object(self.f.m, 'account_info', return_value=None):
            self.status()
            deadline = self.c.broker_retry_at
            self.c.persist([self.fixture.event(2), self.fixture.event(3)])
        self.assertEqual(self.c.broker_retry_at, deadline)
        self.assertEqual(len(self.c.journal.rows), 3)
        self.assertEqual(self.f.sends, [])

    def test_later_account_read_missing_is_also_retryable(self):
        # The first identity/spec checks succeed; loss during the account snapshot
        # must not turn into an AttributeError or an invalid-number durable halt.
        with patch.object(self.f.m, 'account_info', side_effect=[self.f.m.account, self.f.m.account, None]):
            self.assertEqual(self.status()['mode'], 'WAITING_FOR_MT5')
        self.assertFalse(self.c.engine.read()['halted'])
