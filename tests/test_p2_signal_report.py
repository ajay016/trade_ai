import contextlib
from datetime import timedelta
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_p2_capture import settings
from test_p2_history import FakeHistory
from trading_app.p2.shadow.historical_replay import Scenario,reconstruct
from trading_app.p2.shadow.path_report import build_case,classify,display_points,timing_summary
from trading_app.p2.shadow.path_report_render import html_report
from trading_app.p2.shadow.synthetic import NOW,at,message,quote
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT,PROVIDER
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_history import choose,run as history_run
from trading_app.services.p2_historical_replay import run as replay_run
from trading_app.services.p2_signal_report import main,run


def fake_chart(case,path):
    path.write_bytes(b'FAKE_CHART_FOR_STORAGE_TEST')


class SignalReportTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);(self.root/'pyproject.toml').touch()
        self.path=self.root/'data/p2/raw/journal.jsonl'
        self.folder=self.root/'data/p2/reports/signal_paths'
        self.j=Journal(self.path,{CHAT:PROVIDER});self.j.commit([message()]);parse_journal(self.j,PROVIDER)
        for target,value in [('trading_app.services.p2_history.load_retention_days',10),
                             ('trading_app.services.p2_history.load_settings',settings()),
                             ('trading_app.p2.storage.journal.utcnow',NOW)]:
            p=patch(target,return_value=value);p.start();self.addCleanup(p.stop)

    def case(self,quotes):
        lifecycle=build_lifecycle(self.j,PROVIDER);row=choose(self.j,lifecycle,1)[0][0]
        outcome=reconstruct(row,lifecycle['events'],self.j,quotes,Scenario('ARCHIVE_DIAGNOSTIC','0','0','0'))
        outcome['coverage']={'issues':{},'max_observed_gap_seconds':1}
        return build_case(1,row,outcome,quotes,lifecycle,NOW+timedelta(seconds=60))

    def prepare(self):
        history_run(self.root,PROVIDER,command='collect',signals=1,before_seconds=2,after_seconds=30,source_factory=FakeHistory)
        replay_run(self.root,PROVIDER,'latest','archive','0','0')
        return run(self.root,PROVIDER,renderer=fake_chart)

    def test_sl_before_tp_later_touch_is_not_credited(self):
        case=self.case([quote(1,3000,3001),quote(2,2988,2989),quote(3,3020,3021)])
        self.assertEqual(case['outcome'],'SL_BEFORE_TP1')
        self.assertEqual([e['kind'] for e in case['events'] if e['kind'].startswith('SIM_')],['SIM_ENTRY','SIM_STOP','SIM_STOP'])
        self.assertEqual({e['target'] for e in case['later_target_touches']},{1,2})
        self.assertTrue(all(e['credited_as_exit'] is False for e in case['later_target_touches']))

    def test_tp1_then_moved_sl_and_later_tp2_are_distinct(self):
        case=self.case([quote(1,3000,3001),quote(2,3010,3011),quote(3,3005,3006),quote(4,3000,3001),quote(5,3020,3021)])
        self.assertEqual(case['outcome'],'TP1_THEN_SL')
        self.assertEqual(case['later_target_touches'][0]['target'],2)
        kinds=[e['kind'] for e in case['events']]
        self.assertIn('SIM_SL_CHANGE',kinds);self.assertNotIn('SIM_TP2',kinds)

    def test_both_targets_and_actual_receipt_separate(self):
        case=self.case([quote(1,3000,3001),quote(2,3010,3011),quote(3,3020,3021)])
        self.assertEqual(case['outcome'],'BOTH_TARGETS_COMPLETED')
        self.assertEqual(case['received_at'],self.j.rows[case['source_revision']]['observation']['observed_at'])
        self.assertIsNone(case['net_price_units']);self.assertFalse(case['later_target_touches'])
        self.assertTrue(all(e['timing_basis']=='COUNTERFACTUAL_NOT_ACTUAL_FILL' for e in case['events'] if e['kind'].startswith('SIM_')))

    def test_elapsed_overview_matches_events_and_keeps_unknown_stop(self):
        case=self.case([quote(1,3000,3001),quote(2,3010,3011),quote(3,3020,3021)])
        self.assertEqual([case['timing'][k+'_seconds'] for k in ('entry','tp1','tp2')],[1,2,3])
        self.assertIsNone(case['timing']['stop_seconds'])
        text=html_report({'run_id':'run','generated_at':at(0),'scenario':{},'cases':[case]})
        self.assertIn('All signals at a glance',text)
        self.assertIn('0.033',text)

    def test_timing_keeps_stopped_leg_and_later_touch_distinct(self):
        case=self.case([quote(1,3000,3001),quote(2,2988,2989),quote(3,3020,3021)])
        self.assertEqual(case['timing']['stop_seconds'],2)
        self.assertIsNone(case['timing']['tp2_seconds'])
        self.assertEqual(case['timing']['later_uncredited_tp2_seconds'],3)

    def test_ambiguous_branch_does_not_get_exact_overview_times(self):
        case=self.case([quote(1,3000,3001),quote(2,3020,3021)])
        case['outcome']='UNCERTAIN_PATH'
        result=timing_summary(case)
        self.assertEqual(result['timing_status'],'AMBIGUOUS_PATH')
        self.assertIsNone(result['entry_seconds']);self.assertIsNone(result['tp2_seconds'])

    def test_unfilled_open_cancelled_and_alternatives_stay_separate(self):
        self.assertEqual(self.case([quote(1,4000,4001)])['outcome'],'NO_ENTRY')
        self.assertEqual(self.case([quote(1,3000,3001)])['outcome'],'UNRESOLVED')
        self.assertEqual(classify({'status':'CANCELLED','legs':[]}), 'CANCELLED_BEFORE_ENTRY')
        self.assertEqual(classify({'status':'CLOSED_WITH_ALTERNATIVES','legs':[]}), 'UNCERTAIN_PATH')

    def test_display_extrema_preserves_spike_without_changing_events(self):
        points=display_points([quote(0,3000,3001),quote(1,2990,2991),quote(2,3050,3051),quote(3,3000,3001)],NOW)
        self.assertEqual(min(p[1] for p in points),2990)
        self.assertEqual(max(p[2] for p in points),3051)

    def test_html_escapes_untrusted_fields_and_has_no_external_resources(self):
        case=self.case([quote(1,3000,3001),quote(2,3020,3021)])
        case['replay_reason']='<script>SECRET()</script>'
        text=html_report({'run_id':'run','generated_at':at(0),'scenario':{},'cases':[case]})
        self.assertNotIn('<script>',text);self.assertIn('&lt;script&gt;',text)
        self.assertNotIn('https://',text);self.assertNotIn(str(CHAT),text)

    def test_build_check_and_source_redaction_remove_managed_files(self):
        result=self.prepare();self.assertTrue(result['saved_report_verified'])
        self.assertEqual(run(self.root,PROVIDER,command='check')['status'],'P2_SIGNAL_REPORT_VALID')
        (self.folder/'owner-note.txt').write_text('preserve unrelated file')
        saved=Journal(self.path,{},maintenance=True);saved.redact([next(iter(saved.rows.values()))['key']])
        self.assertFalse((self.folder/'index.html').exists());self.assertFalse((self.folder/'case_01.png').exists())
        self.assertTrue((self.folder/'owner-note.txt').exists())

    def test_expiration_removes_report(self):
        self.prepare();saved=Journal(self.path,{CHAT:PROVIDER})
        saved.expire(1,now=NOW+timedelta(days=20))
        self.assertFalse((self.folder/'report.json').exists())

    def test_provider_purge_removes_report(self):
        self.prepare();Journal(self.path,{},maintenance=True).purge_provider(PROVIDER)
        self.assertFalse((self.folder/'report.json').exists())

    def test_new_revision_removes_report(self):
        self.prepare();Journal(self.path,{CHAT:PROVIDER}).commit([message(2,20)])
        self.assertFalse((self.folder/'report.json').exists())

    def test_scenario_replacement_invalidates_report(self):
        self.prepare();replay_run(self.root,PROVIDER,'latest','archive','1','0')
        self.assertFalse((self.folder/'report.json').exists())

    def test_render_failure_and_tampering_leave_no_valid_index(self):
        self.prepare()
        (self.folder/'case_01.png').write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError,'INVALID_OR_MISSING'):
            run(self.root,PROVIDER,command='check')
        self.assertFalse((self.folder/'index.html').exists())
        def fail(case,path):
            path.write_bytes(b'partial');raise RuntimeError('render failed')
        with self.assertRaises(RuntimeError):run(self.root,PROVIDER,renderer=fail)
        self.assertFalse((self.folder/'case_01.png').exists())

    def test_startup_scrubs_incomplete_cache_without_binding(self):
        self.folder.mkdir(parents=True);(self.folder/'index.html').write_text('stale')
        Journal(self.path,{},maintenance=True)
        self.assertFalse((self.folder/'index.html').exists())

    def test_scrub_occurs_before_durable_mutation(self):
        self.prepare();saved=Journal(self.path,{CHAT:PROVIDER})
        original=saved._apply
        def inspect(tx):
            self.assertFalse((self.folder/'index.html').exists());original(tx)
        with patch.object(saved,'_apply',side_effect=inspect):saved.commit([message(2,20)])

    def test_private_cli_error_is_suppressed(self):
        stream=io.StringIO()
        with patch('trading_app.services.p2_signal_report.run',side_effect=RuntimeError('SECRET')),contextlib.redirect_stdout(stream):
            self.assertEqual(main(['build','--provider',PROVIDER]),2)
        self.assertNotIn('SECRET',stream.getvalue())

    def test_failed_privacy_scrub_prevents_source_commit(self):
        self.prepare();saved=Journal(self.path,{CHAT:PROVIDER});before=self.path.read_bytes()
        with patch('trading_app.p2.storage.journal.invalidate',side_effect=PermissionError('blocked')):
            with self.assertRaises(PermissionError):saved.commit([message(2,20)])
        self.assertEqual(self.path.read_bytes(),before)
        self.assertTrue(saved.failed)
