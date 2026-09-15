"""Offline rotation/checkpoint tests; no user clients or native broker calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch
import json

from trading_app.services.p2_capture_loop import run,read_state,folder_for,save,validate_config
from trading_app.services.p2_capture_selftest import FakeClock,FakeQuoteSource
from trading_app.p2.shadow.quote_capture import capture


class CaptureLoopTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);(self.root/'pyproject.toml').touch();self.calls=0

    def runner(self,root,**kwargs):
        self.calls+=1;ident=f'20260915T120000Z-{self.calls:08x}'
        kwargs['on_started'](ident)
        return {'run_id':ident,'started_at':'2026-09-15T12:00:00+00:00',
                'ended_at':'2026-09-15T12:00:01+00:00','issues':[],'quotes_exported':True}

    def test_rotation_persists_linked_runs_and_complete_resume_is_noop(self):
        r=run(self.root,segments=3,runner=self.runner)
        self.assertEqual(len(r['run_ids']),3);self.assertEqual(r['phase'],'COMPLETE')
        saved=read_state(folder_for(self.root,r['loop_id']))
        self.assertEqual(len(saved['attempts']),3)
        again=run(self.root,loop_id=r['loop_id'],runner=self.runner)
        self.assertEqual(again['run_ids'],r['run_ids']);self.assertEqual(self.calls,3)

    def test_failed_attempt_is_not_silently_retried_or_counted_clean(self):
        def fail(root,**kwargs):raise RuntimeError('failure before START')
        with self.assertRaises(RuntimeError):run(self.root,segments=2,runner=fail)
        r=run(self.root,loop_id='latest',runner=self.runner)
        self.assertEqual(self.calls,1);self.assertEqual(r['phase'],'COMPLETE_WITH_REVIEW')
        self.assertEqual(r['attempts'][0]['state'],'INTERRUPTED_REQUIRES_REVIEW')

    def test_bad_quote_segment_stops_rotation_until_explicit_resume(self):
        def stale(root, **kwargs):
            return self.runner(root, **kwargs) | {'issues': ['STALE_QUOTE'], 'quotes_exported': False}
        with self.assertRaisesRegex(ValueError, 'QUOTES_REQUIRE_REVIEW'):
            run(self.root, segments=3, runner=stale)
        saved = read_state(folder_for(self.root, 'latest'))
        self.assertEqual(self.calls, 1)
        self.assertEqual(saved['phase'], 'STOPPED_REQUIRES_REVIEW')
        self.assertEqual(saved['attempts'][0]['state'], 'COMPLETED')
        resumed = run(self.root, loop_id='latest', runner=self.runner)
        self.assertEqual(self.calls, 3)
        self.assertEqual(resumed['phase'], 'COMPLETE_WITH_REVIEW')
        self.assertEqual(resumed['attempts'][0]['quote_issues'], ['STALE_QUOTE'])

    def test_interrupted_link_is_inspected_and_other_latest_is_not_used(self):
        def fail(root,**kwargs):kwargs['on_started']('20260915T120000Z-12345678');raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):run(self.root,segments=2,runner=fail)
        with patch('trading_app.services.p2_capture_loop.materialize',return_value={'issues':['INTERRUPTED_CAPTURE']}) as inspect:
            r=run(self.root,loop_id='latest',runner=self.runner)
        self.assertEqual(inspect.call_args.args[0].name,'20260915T120000Z-12345678')
        self.assertIn('INTERRUPTED_CAPTURE',r['attempts'][0]['quote_issues'])

    def test_changed_scenario_stops_before_next_capture(self):
        def runner(root,**kwargs):
            result=self.runner(root,**kwargs)
            return result
        with patch('trading_app.services.p2_capture_loop.load_scenario',side_effect=[{'version':1},{'version':1},{'version':2}]):
            with self.assertRaisesRegex(ValueError,'SCENARIO_CHANGED'):
                run(self.root,segments=2,scenario_file='data/p2/market/test.json',runner=runner)
        self.assertEqual(self.calls,1)

    def test_bounds_rejected_before_capture_and_hash_tamper_rejected(self):
        for kw in ({'segments':25},{'segments':24,'seconds':3600,'interval':.1},{'seconds':0}):
            with self.assertRaises(ValueError):run(self.root,runner=self.runner,**kw)
        self.assertEqual(self.calls,0)
        run(self.root,segments=1,runner=self.runner)
        p=folder_for(self.root,'latest')/'state.json';w=json.loads(p.read_text())
        w['state']['config']['segments']=2;p.write_text(json.dumps(w))
        with self.assertRaisesRegex(ValueError,'STATE_INVALID'):read_state(p.parent)

    def test_actual_capture_start_callback_precedes_first_sample(self):
        clock=FakeClock();source=FakeQuoteSource(clock);seen=[];original=source.poll
        def poll():self.assertEqual(len(seen),1);return original()
        source.poll=poll
        r=capture(source,self.root/'data/p2/market',seconds=2,interval=1,stop=Event(),
                  clock=clock.now,monotonic=lambda:clock.seconds,sleep=clock.sleep,on_started=seen.append)
        self.assertEqual(seen,[r['run_id']]);self.assertTrue(source.closed)
