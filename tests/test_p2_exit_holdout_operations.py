"""Collector orchestration failure tests. No native connection or orders."""
from datetime import timedelta
import json
from pathlib import Path
import unittest
from unittest.mock import patch, Mock

import test_p2_exit_holdout as fixtures
from trading_app.p2 import exit_holdout as m
from trading_app.services import p2_exit_holdout as cli


class OperationsTests(unittest.TestCase):
    setUp = fixtures.HoldoutTests.setUp

    def snapshot(self):
        return {str(p.relative_to(self.root)):p.read_bytes()
                for p in m.workspace(self.root).rglob('*') if p.is_file()
                and p.name != 'collection_attempt.json' and p.suffix != '.lock'}

    def result(self, now=None):
        return cli.operational_status(self.root,m.inspect(self.root),now=now or self.start+timedelta(hours=1))

    def download(self, process):
        context=Mock();context.Process.return_value=process
        return patch.object(cli.multiprocessing,'get_context',return_value=context)

    def process(self, **kwargs):
        p=Mock(pid=123,exitcode=0)
        p.is_alive.return_value=False
        for k,v in kwargs.items():setattr(p,k,v)
        return p

    def test_status_reports_backlog_without_source_connection(self):
        with patch.object(cli,'demo_health') as health:
            result=self.result()
        self.assertEqual(result['operations']['closed_pages_due'],11)
        self.assertEqual(result['operations']['state'],'READY_TO_COLLECT')
        self.assertFalse(result['operations']['native_connection_verified'])
        health.assert_called_once_with(self.root)
        self.assertFalse((m.workspace(self.root)/'evaluation.json').exists())

    def test_future_and_boundary_wait_do_not_need_healthy_demo(self):
        with patch.object(cli,'demo_health',side_effect=AssertionError('health')):
            for now in (self.start-timedelta(days=1),self.start+timedelta(minutes=5,seconds=4)):
                self.assertEqual(self.result(now)['operations']['state'],'WAITING_FOR_CLOSED_PAGE')
        with patch.object(cli,'demo_health'):
            self.assertEqual(self.result(self.start+timedelta(minutes=5,seconds=5))['operations']['closed_pages_due'],1)

    def test_blocked_launch_records_cause_preserves_cursor_and_runtime(self):
        runtime=self.root/'data/p2/demo/state.json';runtime.parent.mkdir(parents=True);runtime.write_bytes(b'unchanged')
        before=self.snapshot()
        with patch.object(cli.market,'clock',return_value=self.start+timedelta(hours=1)), \
             patch.object(cli,'demo_health',side_effect=ValueError('P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY')), \
             patch.object(cli.multiprocessing,'get_context',side_effect=AssertionError('child')):
            with self.assertRaisesRegex(ValueError,'DEMO_NOT_HEALTHY'):cli.download(self.root,'unused',1)
        self.assertEqual(before,self.snapshot());self.assertEqual(runtime.read_bytes(),b'unchanged')
        report=json.loads((self.root/m.REPORT/'report.json').read_bytes())
        self.assertEqual(report['operations']['state'],'BLOCKED_BY_DEMO_HEALTH')
        self.assertEqual(report['operations']['last_attempt']['error'],'P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY')

    def test_worker_error_is_preserved_instead_of_generic_failure(self):
        p=self.process(exitcode=2)
        p.join.side_effect=lambda _:cli.save_attempt(self.root,'FAILED',error='P2_HISTORY_TERMINAL_DISCONNECTED')
        with self.download(p),patch.object(cli,'demo_health'),patch.object(cli.market,'clock',return_value=self.start+timedelta(hours=1)):
            with self.assertRaisesRegex(ValueError,'P2_HISTORY_TERMINAL_DISCONNECTED'):cli.download(self.root,'unused',1)
        self.assertEqual(m.inspect(self.root)['collection']['pages'],0)
        p.terminate.assert_not_called()

    def test_worker_crash_without_diagnostic_has_explicit_fallback(self):
        p=self.process(exitcode=3)
        with self.download(p),patch.object(cli,'demo_health'),patch.object(cli.market,'clock',return_value=self.start+timedelta(hours=1)):
            with self.assertRaisesRegex(ValueError,'WORKER_FAILED'):cli.download(self.root,'unused',1)

    def test_timeout_terminates_only_owned_worker_and_keeps_cursor(self):
        p=self.process();p.is_alive.side_effect=[True,True,False]
        before=self.snapshot()
        with self.download(p),patch.object(cli,'demo_health'),patch.object(cli.market,'clock',return_value=self.start+timedelta(hours=1)):
            with self.assertRaisesRegex(ValueError,'WORKER_TIMEOUT'):cli.download(self.root,'unused',1)
        p.terminate.assert_called_once();p.kill.assert_not_called();self.assertEqual(before,self.snapshot())

    def test_interrupt_preserves_pages_and_stops_only_owned_worker(self):
        p=self.process();p.join.side_effect=[KeyboardInterrupt(),None];p.is_alive.side_effect=[True,False]
        with self.download(p),patch.object(cli,'demo_health'),patch.object(cli.market,'clock',return_value=self.start+timedelta(hours=1)):
            with self.assertRaises(KeyboardInterrupt):cli.download(self.root,'unused',1)
        self.assertEqual(self.result()['operations']['last_attempt']['state'],'INTERRUPTED')
        p.terminate.assert_called_once()

    def test_successful_retry_replaces_failed_attempt_without_refitting(self):
        cli.save_attempt(self.root,'FAILED',error='P2_HISTORY_TERMINAL_DISCONNECTED')
        with self.download(self.process()),patch.object(cli,'demo_health'),patch.object(cli.market,'clock',return_value=self.start+timedelta(hours=1)):
            result=cli.download(self.root,'unused',1)
        self.assertEqual(result['operations']['last_attempt']['state'],'FINISHED')
        self.assertIsNone(result['operations']['last_attempt']['error'])
        self.assertEqual(result['training_fits'],0);self.assertFalse(result['evaluation_started'])

    def test_budget_exhausted_does_not_spawn_or_require_demo(self):
        folder=m.workspace(self.root)/m.market.OUTPUT
        manifest=json.loads((folder/'manifest.json').read_bytes());manifest['state']='BUDGET_REACHED'
        m.atomic_json(folder/'manifest.json',manifest)
        with patch.object(cli,'demo_health',side_effect=AssertionError('health')),patch.object(cli.multiprocessing,'get_context',side_effect=AssertionError('child')):
            result=cli.download(self.root,'unused',1)
        self.assertEqual(result['operations']['state'],'BUDGET_REACHED')

    def test_completed_evaluation_status_never_calls_health(self):
        result=m.inspect(self.root);result.pop('evaluation_started');result['comparisons']=[]
        with patch.object(cli,'demo_health',side_effect=AssertionError('health')):
            self.assertEqual(cli.operational_status(self.root,result)['operations']['state'],'EVALUATION_ALREADY_STARTED')

    def test_preflight_does_not_reveal_arbitrary_exception_text(self):
        with patch.object(cli,'demo_health',side_effect=RuntimeError('private account details')):
            report=self.result()
        self.assertNotIn('private account',json.dumps(report))

    def test_worker_rechecks_health_before_next_batch(self):
        class FakeSource:
            def __init__(self,*args):pass
        with patch('trading_app.services.p2_market_bar_extension.BarSource',FakeSource), \
             patch.object(cli,'demo_health',side_effect=[None,ValueError('P2_EXIT_EXTENSION_DEMO_HEARTBEAT_STALE')]), \
             patch.object(m,'collect',return_value={'collection':{'state':'CHECKPOINTED'}}) as collect:
            with self.assertRaises(SystemExit):cli.worker(self.root,'unused',2)
        self.assertEqual(collect.call_count,1)
        saved=json.loads((m.workspace(self.root)/'collection_attempt.json').read_bytes())
        self.assertEqual(saved['error'],'P2_EXIT_EXTENSION_DEMO_HEARTBEAT_STALE')

    def test_process_start_failure_does_not_terminate_unstarted_process(self):
        p=self.process(pid=None);p.start.side_effect=OSError('private launch details')
        with self.download(p),patch.object(cli,'demo_health'),patch.object(cli.market,'clock',return_value=self.start+timedelta(hours=1)):
            with self.assertRaises(OSError):cli.download(self.root,'unused',1)
        p.terminate.assert_not_called()
        self.assertEqual(m.inspect(self.root)['collection']['pages'],0)


if __name__=='__main__':unittest.main()
