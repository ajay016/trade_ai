"""Continuous supervision/restart tests; fake native calls only."""
import asyncio
from datetime import timedelta
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo_controller as fixtures
from trading_app.p2.demo.run_control import recover_halt, supervise
from trading_app.p2.storage.journal import Journal, atomic_json
from trading_app.services.p2_demo_run import paths, request_stop, run


class ContinuousTests(TestCase):
    def setUp(self):
        self.c = fixtures.ControllerTests(); self.c.setUp(); self.addCleanup(self.c.doCleanups)
        self.f, self.controller = self.c.f, self.c.controller
        self.controller.expires_at = None
        self.controller.stop_path = self.c.root/'stop_request.json'

    def recover(self):
        return recover_halt(self.f.broker, self.c.settings, self.c.approval, self.c.secret,
                            self.c.root/'recovery.json', self.f.clock.now)

    def test_continuous_can_execute_after_two_hours_with_short_native_permits(self):
        self.c.rehearse()
        self.f.clock.sleep(7200)
        self.f.m.raw.time_msc = int(self.f.clock.now().timestamp()*1000)
        permits = []
        send = self.f.m.order_send
        def capture(request):
            permits.append(self.f.broker.permit)
            return send(request)
        self.f.m.order_send = capture
        self.controller.persist([self.c.event(2)])
        self.assertEqual(len(self.f.sends), 2)
        from trading_app.p2.shadow.inputs import timestamp
        self.assertTrue(all(timestamp(p.expires_at) <= self.f.clock.now()+timedelta(seconds=30) for p in permits))
        self.controller.status('CONNECTED_IDLE')
        report = json.loads(self.controller.report_path.read_text())
        self.assertEqual(report['run_mode'], 'CONTINUOUS')
        self.assertIsNone(report['session_expires_at'])

    def test_graceful_stop_blocks_entry_without_creating_hard_halt(self):
        self.c.rehearse()
        atomic_json(self.controller.stop_path, {'requested_at': 'test'})
        self.controller.persist([self.c.event(2)])
        self.assertFalse(self.f.sends)
        self.assertFalse(self.controller.engine.read()['halted'])
        with self.assertRaisesRegex(ValueError, 'STOP_REQUESTED'): self.controller.guard()
        self.controller.status('STOPPED')
        self.assertFalse(json.loads(self.controller.report_path.read_text())['orders_enabled'])

    def test_stop_between_allocations_never_sends_second_and_halts_partial_pair(self):
        self.c.rehearse(); send = self.f.m.order_send
        def stop(request):
            response = send(request)
            atomic_json(self.controller.stop_path, {'requested_at': 'test'})
            return response
        self.f.m.order_send = stop
        self.controller.persist([self.c.event(2)])
        self.assertEqual(len(self.f.sends), 1)
        self.assertTrue(self.controller.engine.read()['halted'])

    def test_weekend_stale_quote_can_monitor_but_cannot_enter(self):
        self.c.rehearse(); self.f.clock.sleep(7200)
        self.controller.status('CONNECTED_IDLE')
        result = json.loads(self.controller.report_path.read_text())
        self.assertIsNone(result['last_error'])
        self.assertEqual(result['quote_quality'], 'STALE_QUOTE')
        self.assertFalse(result['orders_enabled'])
        self.controller.persist([self.c.event(2)])
        self.assertFalse(self.f.sends)
        decision = self.c.journal.rows[next(reversed(self.c.journal.rows))]['demo_decision']
        # Bounded quote refresh consumes the original deadline; it never sends
        # against the weekend's stale tick or renews the signal's validity.
        self.assertEqual(decision['outcome'], 'P2_DEMO_STALE_SIGNAL')

    def test_decision_survives_restart_and_is_redacted_with_source(self):
        self.c.rehearse(); self.controller.persist([self.c.event(2)])
        row = next(r for r in self.c.journal.rows.values() if r.get('demo_decision', {}).get('outcome') == 'OPEN_PAIR')
        reread = Journal(self.c.journal.path, self.c.journal.providers)
        self.assertEqual(reread.rows[row['revision']]['demo_decision'], row['demo_decision'])
        reread.redact([row['key']])
        self.assertNotIn(row['revision'], reread.rows)

    def test_restart_check_clears_empty_halt_without_resetting_ledger(self):
        self.controller.engine.stop(); before = self.f.broker.read()
        result = self.recover()
        self.assertEqual(result['status'], 'P2_DEMO_RESTART_CHECK_PASSED')
        self.assertFalse(self.controller.engine.read()['halted'])
        self.assertEqual(self.f.broker.read(), before)
        self.assertFalse(self.f.sends)

    def test_recovery_preserves_settled_attempts_losses_and_duplicate_prevention(self):
        self.c.rehearse(); self.controller.persist([self.c.event(2)])
        self.f.close(0, -11); self.f.close(0, -11)
        self.controller.engine.stop()
        before = self.f.broker.snapshot()['loss_used_usd']
        self.recover()
        self.assertEqual(self.f.broker.snapshot()['loss_used_usd'], before)
        self.assertEqual(len(self.f.broker.read()['attempts']), 2)
        self.c.make_controller().persist([self.c.event(2)])
        self.assertEqual(len(self.f.sends), 2)

    def test_recovery_preserves_verified_open_pair(self):
        self.c.rehearse(); self.controller.persist([self.c.event(2)])
        self.controller.engine.stop()
        before=len(self.f.sends)
        result=self.recover()
        self.assertEqual(result['open_position_count'],2)
        self.assertEqual(len(self.f.sends),before)
        self.assertFalse(self.controller.engine.read()['halted'])
        self.assertFalse(result['orders_enabled'])

    def test_recovery_preserves_losses_and_blocks_unfunded_entry(self):
        self.c.rehearse(); self.controller.persist([self.c.event(2)])
        self.f.close(0, -50); self.f.close(0, -50)
        self.controller.engine.stop()
        report = self.recover()
        self.assertFalse(report['orders_enabled'])
        self.assertLess(float(report['equity_usd']), 0)
        self.assertGreater(float(report['loss_used_usd']), 0)
        self.controller.persist([self.c.event(3)])
        self.assertEqual(len(self.f.sends), 2)
        latest = next(r for r in self.c.journal.rows.values() if r['observation']['message_id'] == 3)
        self.assertEqual(latest['demo_decision']['outcome'], 'P2_ACCOUNT_EQUITY_NOT_POSITIVE')

    def test_stop_command_only_requests_shutdown_not_halt(self):
        result = request_stop(self.c.root)
        self.assertEqual(result['status'], 'P2_DEMO_STOP_REQUESTED')
        self.assertTrue(paths(self.c.root)['stop_request'].exists())
        self.assertFalse(paths(self.c.root)['engine'].with_suffix('.stop').exists())

    def test_recovery_refuses_uncertain_send(self):
        self.c.rehearse(); self.f.behaviors = ['lost_ack']
        self.controller.persist([self.c.event(2)])
        with self.assertRaisesRegex(ValueError, 'RECONCILIATION_REQUIRED'): self.recover()
        self.assertTrue(self.controller.engine.read()['halted'])
        self.assertEqual(len(self.f.sends), 1)

    def test_recovery_refuses_missing_engine_after_submissions(self):
        self.c.rehearse(); self.controller.persist([self.c.event(2)])
        self.f.close(0, 9); self.f.close(0, 19)
        self.controller.engine.path.unlink(); self.controller.engine.stop()
        with self.assertRaisesRegex(ValueError, 'EXECUTION_STATE_MISSING'): self.recover()
        self.assertTrue(self.controller.engine.read()['halted'])

    def test_supervisor_cancels_waiting_source_and_runs_cleanup(self):
        async def check():
            stopped = asyncio.Event(); started = asyncio.Event(); cleaned = []
            async def fake_run(**kwargs):
                self.assertIsNone(kwargs['live_seconds'])
                started.set()
                try: await asyncio.Event().wait()
                finally: cleaned.append(True)
            controller = SimpleNamespace(run=fake_run, stopping=stopped.is_set, execution_error=None)
            task = asyncio.create_task(supervise(controller, None))
            await started.wait(); stopped.set()
            await asyncio.wait_for(task, 2)
            self.assertTrue(cleaned)
        asyncio.run(check())

    def test_parent_ctrl_c_requests_graceful_shutdown_without_halt(self):
        from dataclasses import asdict
        from trading_app.services.p2_demo_run import approve
        root = self.c.root; (root/'pyproject.toml').touch()
        atomic_json(root/'data/p2/demo/settings.proposed.json',
                    {'proposal': asdict(self.c.settings), 'settings_digest': self.c.settings.digest})
        approve(root, self.c.settings.digest)
        class Worker:
            exitcode = 0
            def __init__(worker): worker.alive=True; worker.calls=0
            def start(worker): pass
            def is_alive(worker): return worker.alive
            def join(worker, timeout=None):
                worker.calls += 1
                if worker.calls == 1: raise KeyboardInterrupt()
                worker.alive = False
                atomic_json(paths(root)['report'], {'state': 'STOPPED', 'orders_enabled': False})
        worker = Worker()
        with patch('trading_app.services.p2_demo_run.load_settings', return_value=self.f.source.settings), \
             patch('trading_app.services.p2_demo_run.load_recorder_settings'), \
             patch('trading_app.services.p2_demo_run.multiprocessing.get_context') as context:
            context.return_value.Process.return_value = worker
            result = run(root)
            self.assertIsNone(context.return_value.Process.call_args.kwargs['args'][4])
        self.assertEqual(result['state'], 'STOPPED')
        self.assertTrue(paths(root)['stop_request'].exists())
        self.assertFalse(paths(root)['engine'].with_suffix('.stop').exists())

    def test_parent_watchdog_kills_hung_worker_and_preserves_halt(self):
        from dataclasses import asdict
        from trading_app.services.p2_demo_run import approve
        root = self.c.root; (root/'pyproject.toml').touch()
        atomic_json(root/'data/p2/demo/settings.proposed.json',
                    {'proposal': asdict(self.c.settings), 'settings_digest': self.c.settings.digest})
        approve(root, self.c.settings.digest)
        class Worker:
            exitcode = None
            alive = True
            elapsed = 0
            def start(worker): pass
            def is_alive(worker): return worker.alive
            def join(worker, timeout=None): worker.elapsed += 100
            def terminate(worker): worker.alive=False; worker.exitcode=-1
        worker = Worker()
        with patch('trading_app.services.p2_demo_run.load_settings', return_value=self.f.source.settings), \
             patch('trading_app.services.p2_demo_run.load_recorder_settings'), \
             patch('trading_app.services.p2_demo_run.time.monotonic', side_effect=lambda: worker.elapsed), \
             patch('trading_app.services.p2_demo_run.multiprocessing.get_context') as context:
            context.return_value.Process.return_value = worker
            with self.assertRaisesRegex(RuntimeError, 'WORKER_FAILED'): run(root)
        self.assertTrue(paths(root)['engine'].with_suffix('.stop').exists())
        self.assertEqual(json.loads(paths(root)['report'].read_text())['state'], 'FAILED')

    def test_account_report_labels_continuous_mode_and_stale_status(self):
        from trading_app.services.p2_account_report import build
        from trading_app.p2.storage.journal import utcnow
        root = self.c.root; (root/'pyproject.toml').touch()
        atomic_json(root/'data/p2/reports/demo_controller.json', {
            'heartbeat_at': (utcnow()-timedelta(minutes=2)).isoformat(),
            'state': 'CONNECTED_IDLE', 'orders_enabled': True, 'run_mode': 'CONTINUOUS'})
        page = build(root).read_text(encoding='utf-8')
        self.assertIn('Until stopped (or a fault)', page)
        self.assertIn('STALE_PROCESS', page)
        self.assertIn('New orders enabled at page generation</th><td>False', page)
