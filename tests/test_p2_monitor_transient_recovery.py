"""Transient MT5 reads during periodic management must recover without restart."""
import json
from unittest import TestCase
from unittest.mock import patch
import test_p2_account_messages as fixtures
from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable


class MonitorTransientRecovery(TestCase):
    def setUp(self):
        self.a=fixtures.AccountMessageTests()
        self.a.environment=getattr(self,'environment','demo')
        self.a.setUp();self.addCleanup(self.a.doCleanups)
        self.f=self.a.f;self.c=self.a.session.controller
        self.a.send('OPEN GOLD BUYS',1)
        self.digest=self.f.b.settings.digest
        self.before=[vars(p).copy() for p in self.f.n.positions]

    def recover(self):
        self.assertIsNotNone(self.c.broker_error)
        self.assertIsNone(self.c.execution_error)
        self.assertFalse(self.c.engine.path.with_suffix('.stop').exists())
        self.assertEqual(self.before,[vars(p) for p in self.f.n.positions])
        self.assertEqual(json.loads(self.c.report_path.read_text())['mode'],'WAITING_FOR_MT5')
        self.f.clock.sleep(5.1)
        self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.c.status('CONNECTED_IDLE')
        self.assertIsNone(self.c.broker_error)
        self.assertIsNone(self.c.execution_error)
        self.assertEqual(self.digest,self.f.b.settings.digest)
        self.a.send('OPEN NEW GOLD SELLS',3)
        self.assertEqual(len(self.f.n.positions),4)

    def test_runner_identity_read_outage_retries_then_accepts_next_signal(self):
        with patch('trading_app.p2.demo.management_execution.protect_runner',side_effect=AccountInfoUnavailable()):
            self.c.status('CONNECTED_IDLE')
        self.recover()

    def test_condition_poll_read_outage_retries_then_accepts_next_signal(self):
        with patch('trading_app.p2.demo.workflow_execution.poll_conditions',side_effect=AccountInfoUnavailable()):
            self.c.status('CONNECTED_IDLE')
        self.recover()

    def test_group_sync_outage_does_not_fall_through_to_runner_management(self):
        self.c.last_reconciled=None
        with patch('trading_app.p2.demo.native_groups.NativeGroups.sync',side_effect=AccountInfoUnavailable()), \
                patch('trading_app.p2.demo.management_execution.protect_runner') as runner:
            self.c.status('CONNECTED_IDLE')
            runner.assert_not_called()
        self.recover()

    def test_native_uncertain_send_stop_is_never_cleared_as_transient(self):
        def uncertain(controller):
            controller.engine.stop()
            raise AccountInfoUnavailable()
        with patch('trading_app.p2.demo.management_execution.protect_runner',side_effect=uncertain):
            self.c.status('CONNECTED_IDLE')
        self.assertIsNotNone(self.c.execution_error)
        self.assertTrue(self.c.engine.path.with_suffix('.stop').exists())
        self.assertEqual(self.before,[vars(p) for p in self.f.n.positions])

    def test_receipts_during_outage_are_recorded_but_not_replayed(self):
        with patch('trading_app.p2.demo.management_execution.protect_runner',side_effect=AccountInfoUnavailable()):
            self.c.status('CONNECTED_IDLE')
        self.a.send('OPEN NEW GOLD SELLS',2)
        self.assertEqual(len(self.f.n.positions),2)
        self.recover()


class LiveModeMonitorTransientRecovery(MonitorTransientRecovery):
    environment='live'
