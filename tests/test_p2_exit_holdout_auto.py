"""Automatic read-only acquisition gates; no native MT5 calls."""
from datetime import timedelta
import json
from unittest import TestCase, main
from unittest.mock import patch, Mock

import test_p2_exit_holdout as fixtures
from trading_app.p2 import exit_holdout as h
from trading_app.p2.storage.journal import WriterLock
from trading_app.services import p2_exit_holdout_auto as auto, p2_exit_holdout as collector


class AutoTests(TestCase):
    setUp=fixtures.HoldoutTests.setUp

    def enable(self):auto.configure(self.root,True,'fixture-automation')

    def test_default_disabled_does_not_inspect_or_connect(self):
        with patch.object(h,'inspect',side_effect=AssertionError('inspect')):
            self.assertEqual(auto.tick(self.root,'unused')['state'],'DISABLED')

    def test_mt5_closed_skips_download_without_touching_cursor(self):
        self.enable();before=h.inspect(self.root)
        with patch.object(auto,'terminal_running',return_value=False),patch.object(collector,'download',side_effect=AssertionError('download')):
            self.assertEqual(auto.tick(self.root,'unused')['state'],'WAITING_FOR_MT5')
        self.assertEqual(before,h.inspect(self.root))

    def test_running_terminal_uses_bounded_collector_with_recheck(self):
        self.enable();r=h.inspect(self.root);r['operations']={'state':'WAITING_FOR_CLOSED_PAGE'}
        with patch.object(auto,'terminal_running',return_value=True),patch.object(collector,'download',return_value=r) as download:
            result=auto.tick(self.root,'terminal')
        download.assert_called_once_with(self.root,'terminal',24,require_running=True)
        self.assertEqual(result['state'],'WAITING_FOR_CLOSED_PAGE')
        self.assertFalse(result['evaluation_started_by_command'])

    def test_demo_health_failure_is_reported_and_not_cleared(self):
        self.enable();runtime=self.root/'data/p2/demo/state.json';runtime.parent.mkdir(parents=True);runtime.write_text('halt')
        with patch.object(auto,'terminal_running',return_value=True),patch.object(collector,'download',side_effect=ValueError('P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY')):
            result=auto.tick(self.root,'terminal')
        self.assertEqual(result['state'],'BLOCKED');self.assertEqual(runtime.read_text(),'halt')
        self.assertTrue(auto.config(self.root)['enabled'])

    def test_duplicate_tick_does_not_connect_or_overwrite_status(self):
        self.enable()
        with WriterLock(h.workspace(self.root)/'automation_tick.lock'),patch.object(auto,'terminal_running',side_effect=AssertionError('terminal')):
            self.assertEqual(auto.tick(self.root,'unused')['state'],'AUTO_TICK_BUSY')
        self.assertIsNone(auto.status(self.root)['last_tick'])

    def test_manual_collector_busy_does_not_steal_lock(self):
        self.enable()
        with patch.object(auto,'terminal_running',return_value=True),patch.object(collector,'download',side_effect=RuntimeError('P2_ALREADY_RUNNING: busy')):
            self.assertEqual(auto.tick(self.root,'unused')['state'],'COLLECTOR_BUSY')

    def test_disable_preserves_scheduler_identity(self):
        self.enable();auto.configure(self.root,False)
        self.assertEqual(auto.config(self.root),{'enabled':False,'automation_id':'fixture-automation'})
        with patch.object(auto,'terminal_running',side_effect=AssertionError('terminal')):
            self.assertEqual(auto.tick(self.root,'unused')['state'],'DISABLED')

    def test_completed_window_and_budget_disable_without_evaluation(self):
        for state in ('WINDOW_QUERIED','BUDGET_REACHED'):
            self.enable();r=h.inspect(self.root);r['collection']['state']=state
            with patch.object(h,'inspect',return_value=r),patch.object(auto,'terminal_running',side_effect=AssertionError('terminal')):
                self.assertEqual(auto.tick(self.root,'unused')['state'],'FINISHED')
            self.assertFalse(auto.config(self.root)['enabled'])
            self.assertFalse((h.workspace(self.root)/'evaluation.json').exists())

    def test_consumed_evaluation_disables_collection(self):
        self.enable();r=h.inspect(self.root);r['evaluation_started']=True
        with patch.object(h,'inspect',return_value=r):
            self.assertEqual(auto.tick(self.root,'unused')['state'],'FINISHED')

    def test_connection_failure_can_retry_next_tick(self):
        self.enable();r=h.inspect(self.root);r['operations']={'state':'WAITING_FOR_CLOSED_PAGE'}
        with patch.object(auto,'terminal_running',return_value=True),patch.object(collector,'download',side_effect=[ValueError('P2_MT5_CONNECTION_FAILED'),r]):
            self.assertEqual(auto.tick(self.root,'unused')['state'],'BLOCKED')
            self.assertEqual(auto.tick(self.root,'unused')['state'],'WAITING_FOR_CLOSED_PAGE')

    def test_terminal_exits_before_worker_initialize(self):
        self.enable()
        class FakeSource:
            def __init__(self,*args):pass
            def initialize(self):raise AssertionError('must not initialize MT5')
        def collect(root,source):source.initialize()
        with patch('trading_app.services.p2_market_bar_extension.BarSource',FakeSource),patch.object(collector,'demo_health'),patch.object(h,'collect',side_effect=collect),patch.object(auto,'terminal_running',return_value=False):
            with self.assertRaises(SystemExit):collector.worker(self.root,'unused',1,True)
        saved=json.loads((h.workspace(self.root)/'collection_attempt.json').read_bytes())
        self.assertEqual(saved['error'],'P2_HOLDOUT_AUTO_MT5_NOT_RUNNING')

    def test_terminal_path_passed_as_data_not_shell_code(self):
        with patch.object(auto.subprocess,'run',return_value=Mock(returncode=0,stdout='True')) as run:
            self.assertTrue(auto.terminal_running("C:/odd';path/terminal64.exe"))
        command=run.call_args.args[0]
        self.assertNotIn("odd';path",str(command))
        self.assertIn("odd';path",run.call_args.kwargs['env']['P2_HOLDOUT_TERMINAL'])

    def test_status_reflects_enabled_schedule_without_native_query(self):
        self.enable()
        with patch.object(collector,'demo_health'):
            r=collector.operational_status(self.root,h.inspect(self.root),now=self.start+timedelta(hours=1))
        self.assertTrue(r['operations']['scheduler_installed']);self.assertTrue(r['operations']['automatic_collection_enabled'])

    def test_report_describes_scheduler_without_changing_frozen_manifest(self):
        self.enable();before=h.inspect(self.root)
        with patch.object(collector,'demo_health'):collector.publish_status(self.root)
        html=(self.root/h.REPORT/'index.html').read_text(encoding='utf-8')
        self.assertIn('A Codex collection schedule is configured',html)
        self.assertNotIn('No scheduler is installed',html)
        self.assertEqual(before,h.inspect(self.root))


if __name__=='__main__':main()
