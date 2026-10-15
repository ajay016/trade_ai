"""Owner-requested cumulative-loss removal; fake brokers only, no MT5 access."""
from datetime import UTC, datetime
import json
from unittest import TestCase

import test_p2_demo_controller as controllers
import test_p2_pending_native as pending
from trading_app.p2.demo.run_control import recover_halt
from trading_app.services.p2_account_report import render


class LossGateRemovalTests(TestCase):
    def fixture(self):
        c = controllers.ControllerTests(); c.setUp()
        self.addCleanup(c.doCleanups)
        return c

    def test_rehearsal_and_both_native_allocations_ignore_old_budget(self):
        c = self.fixture(); original = c.f.broker.snapshot
        c.f.broker.snapshot = lambda **kw: dict(original(**kw), loss_used_usd='88.94')
        c.rehearse()  # The old $11.06 remaining allowance rejected this rehearsal.
        c.controller.persist([c.event(2)])
        self.assertEqual(len(c.f.sends), 2)
        self.assertEqual([r['volume'] for r in c.f.sends], [.01, .01])
        c.controller.status('CONNECTED_IDLE')
        report = json.loads(c.controller.report_path.read_text())
        self.assertEqual(report['cumulative_loss_gate'], 'REMOVED_BY_OWNER')
        self.assertEqual(report['loss_used_usd'], '88.94')
        self.assertEqual(report['max_combined_risk_usd'], c.settings.max_combined_risk_usd)

    def test_actual_loss_history_survives_recovery_restart_and_new_signal(self):
        c = self.fixture(); c.rehearse(); c.controller.persist([c.event(2)])
        # Establish sufficient equity through reconciled wins, not an unrecorded
        # balance injection. Gross losses can exceed $100 on a solvent account.
        c.f.close(0, 200); c.f.close(0, 200)
        c.controller.persist([c.event(3)])
        c.f.close(0, -60); c.f.close(0, -60)
        c.f.broker.reconcile()
        before = c.f.broker.read()
        loss = c.f.broker.snapshot()['loss_used_usd']
        self.assertGreater(float(loss), 100)
        c.controller.engine.stop()
        result = recover_halt(c.f.broker, c.settings, c.approval, c.secret,
                              c.root/'recovery.json', c.f.clock.now)
        self.assertEqual(result['status'], 'P2_DEMO_RESTART_CHECK_PASSED')
        self.assertEqual(result['loss_used_usd'], loss)
        self.assertEqual(c.f.broker.read(), before)
        self.assertEqual(len(c.f.sends), 4)  # Recovery cannot send.
        restarted = c.make_controller()
        restarted.persist([c.event(4)])
        self.assertEqual(len(c.f.sends), 6)
        self.assertGreaterEqual(float(c.f.broker.snapshot()['loss_used_usd']), float(loss))

    def test_pending_pair_ignores_history_but_preserves_protection(self):
        f = pending.PendingNativeTests(); f.setUp(); self.addCleanup(f.doCleanups)
        original = f.f.broker.snapshot
        f.f.broker.snapshot = lambda **kw: dict(original(**kw), loss_used_usd='1000')
        self.assertEqual(f.execute()['state'], 'PENDING_PAIR')
        self.assertEqual(len(f.calls), 2)
        self.assertEqual([r['volume'] for r in f.calls], [.01, .01])
        self.assertTrue(all(r['sl'] == 2990 for r in f.calls))

    def test_report_distinguishes_installed_policy_from_old_running_process(self):
        page = render({}, {}, datetime.now(UTC), controller={'controller_version':'resilient-execution-3'})
        self.assertIn('Removed by owner', page)
        self.assertIn('OLD_OR_UNKNOWN_RUNTIME', page)
        self.assertNotIn('USD; persists across restarts, no automatic reset', page)
