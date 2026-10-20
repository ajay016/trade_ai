"""Prospective reports never reset trading state or turn old trades into new ones."""
from datetime import timedelta
import json
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.storage.journal import atomic_json
from trading_app.services.p2_demo_acceptance import begin_window,build,window_path
import test_p2_demo_acceptance as fixtures


class WindowTests(TestCase):
    def setUp(self):
        self.f=fixtures.AcceptanceTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root,self.p,self.raw=self.f.build_fixture()
        self.now=self.f.now
        self.c=self.f.controller | {'controller_version':'signal-risk-5','owner_approved':True}
        atomic_json(self.p['report'],self.c)
        mock=patch('trading_app.services.p2_workflow_acceptance.source_digest',return_value='test-source-digest')
        mock.start();self.addCleanup(mock.stop)

    def begin(self):
        return begin_window(self.root,now=self.now)

    def test_requires_explicit_begin_and_cannot_backfill_or_reset_start(self):
        with self.assertRaisesRegex(ValueError,'WINDOW_NOT_STARTED'):
            build(self.root,now=self.now,current=True)
        first=self.begin()
        saved=window_path(self.root).read_bytes()
        second=begin_window(self.root,now=self.now+timedelta(days=1))
        self.assertEqual(first,second)
        self.assertEqual(window_path(self.root).read_bytes(),saved)
        self.assertEqual(first['started_at'],self.now.isoformat())

    def test_legacy_reports_and_execution_files_are_preserved(self):
        _,oldpage=build(self.root,now=self.now)
        paths=[self.p[k] for k in ('engine','ledger','report','pending_approval')]
        paths += [self.raw,oldpage,oldpage.with_name('report.json'),oldpage.with_name('observations.json')]
        before={p:p.read_bytes() for p in paths}
        self.begin()
        report,page=build(self.root,now=self.now,current=True)
        self.assertEqual(page.parent.name,'acceptance_current')
        self.assertEqual(report['observation_scope'],'CURRENT_RELEASE_PROSPECTIVE')
        self.assertEqual(report['orders_sent'],0)
        self.assertFalse(report['trading_approved'])
        for path,value in before.items():self.assertEqual(path.read_bytes(),value)

    def test_legacy_decision_mismatch_is_kept_in_legacy_not_new_window(self):
        row=next(iter(self.f.rows.values()))
        row['observation']['observed_at']=(self.now-timedelta(minutes=2)).isoformat()
        row['demo_decision']={'outcome':'REJECTED','settings_digest':'older-settings'}
        self.raw.write_text(json.dumps({'rows':[row]})+'\n',encoding='utf-8')
        old,_=build(self.root,now=self.now)
        self.assertIn('DECISION_SETTINGS_MISMATCH',old['issues'])
        self.begin()
        new,_=build(self.root,now=self.now,current=True)
        self.assertNotIn('DECISION_SETTINGS_MISMATCH',new['issues'])
        self.assertEqual(new['signal_timeline'],[])
        self.assertEqual(new['status'],'INSUFFICIENT_OBSERVATIONS')

    def test_publication_before_start_receipt_after_start_is_counted(self):
        row=next(iter(self.f.rows.values()))
        row['observation']['published_at']=(self.now-timedelta(seconds=60)).isoformat()
        row['observation']['observed_at']=self.now.isoformat()
        self.raw.write_text(json.dumps({'rows':[row]})+'\n',encoding='utf-8')
        self.begin()
        new,_=build(self.root,now=self.now,current=True)
        self.assertEqual(new['counts']['live_initials'],1)
        self.assertEqual(new['signal_timeline'][0]['receipt_delay_seconds'],60)

    def test_old_closed_pairs_do_not_count_but_legacy_exposure_still_blocks(self):
        self.f.pair(legacy=True)
        atomic_json(self.p['engine'],self.f.engine);atomic_json(self.p['ledger'],self.f.native)
        self.begin()
        new,_=build(self.root,now=self.now,current=True)
        self.assertEqual(new['pairs']['complete_closed_pairs'],0)
        self.assertEqual(new['phase_realized_net_usd'],'0')
        self.assertEqual(new['legacy_realized_net_usd'],'9.0')
        self.f.native['attempts']['signal1']['status']='FILLED'
        self.f.native['attempts']['signal1']['evidence']['status']='FILLED'
        atomic_json(self.p['ledger'],self.f.native)
        new,_=build(self.root,now=self.now,current=True)
        self.assertEqual(new['legacy_active_attempts'],1)
        self.assertIn('LEGACY_OPEN_OR_PENDING_EXPOSURE_REMAINS',new['missing_evidence'])

    def test_current_window_does_not_hide_account_integrity_faults(self):
        self.begin()
        self.f.native['attempts']['unmapped']={
            'request':{'client_key':'unmapped'},'attempted_at':(self.now-timedelta(days=1)).isoformat(),
            'status':'UNKNOWN','evidence':{}}
        atomic_json(self.p['ledger'],self.f.native)
        new,_=build(self.root,now=self.now,current=True)
        self.assertEqual(new['status'],'FAIL')
        self.assertIn('UNMAPPED_NATIVE_ATTEMPT',new['issues'])

    def test_new_decision_mismatch_still_fails_and_new_pairs_count(self):
        row=next(iter(self.f.rows.values()))
        row['observation']['observed_at']=self.now.isoformat()
        row['demo_decision']={'outcome':'REJECTED','settings_digest':'wrong-settings'}
        self.raw.write_text(json.dumps({'rows':[row]})+'\n',encoding='utf-8')
        self.f.pair()
        atomic_json(self.p['engine'],self.f.engine);atomic_json(self.p['ledger'],self.f.native)
        self.begin()
        result,_=build(self.root,now=self.now,current=True)
        self.assertEqual(result['pairs']['complete_closed_pairs'],1)
        self.assertEqual(result['phase_realized_net_usd'],'9.0')
        self.assertIn('DECISION_SETTINGS_MISMATCH',result['issues'])
        self.assertEqual(result['status'],'FAIL')

    def test_changing_source_retry_is_bounded(self):
        with patch('trading_app.services.p2_demo_acceptance.begin_window_once',
                   side_effect=ValueError('P2_ACCEPTANCE_SOURCE_CHANGING')) as call, \
             patch('trading_app.services.p2_demo_acceptance.time.sleep') as wait:
            with self.assertRaisesRegex(ValueError,'SOURCE_CHANGING'):self.begin()
        self.assertEqual(call.call_count,3)
        self.assertEqual(wait.call_count,2)
        self.assertFalse(window_path(self.root).exists())

    def test_observer_clock_cannot_move_before_window(self):
        self.begin()
        with self.assertRaisesRegex(ValueError,'START_IN_FUTURE'):
            build(self.root,now=self.now-timedelta(seconds=1),current=True)

    def test_account_and_policy_changes_cannot_silently_reset_window(self):
        from trading_app.p2.demo.controller import seal,unseal
        self.begin()
        before=window_path(self.root).read_bytes()
        secret=self.p['key'].read_bytes()
        policy=unseal(self.p['pending_approval'],secret)
        atomic_json(self.p['pending_approval'],seal(policy | {'approved_at':self.now.isoformat()},secret))
        with self.assertRaisesRegex(ValueError,'CONFIGURATION_CHANGED'):self.begin()
        self.assertEqual(before,window_path(self.root).read_bytes())
        atomic_json(self.p['pending_approval'],seal(policy,secret))
        self.f.engine['account_key']='different-account'
        atomic_json(self.p['engine'],self.f.engine)
        with self.assertRaisesRegex(ValueError,'WINDOW_ACCOUNT_CHANGED'):
            build(self.root,now=self.now,current=True)

    def test_release_mismatch_stops_health_credit_not_history(self):
        self.begin()
        atomic_json(self.p['report'],self.c | {'controller_version':'signal-risk-4'})
        result,_=build(self.root,now=self.now,current=True)
        self.assertEqual(result['controller_state'],'RELEASE_NOT_RUNNING')
        self.assertEqual(result['observed_market_dates'],0)

    def test_stale_failed_unapproved_or_halted_controller_cannot_begin(self):
        for changes in ({'last_error':'P2_FAULT'},{'owner_approved':False},
                        {'heartbeat_at':(self.now-timedelta(minutes=1)).isoformat()},
                        {'controller_version':'signal-risk-4'}):
            with self.subTest(changes=changes):
                atomic_json(self.p['report'],self.c | changes)
                with self.assertRaisesRegex(ValueError,'CONTROLLER_NOT_READY'):self.begin()
                self.assertFalse(window_path(self.root).exists())
        atomic_json(self.p['report'],self.c)
        self.p['engine'].with_suffix('.stop').touch()
        with self.assertRaisesRegex(ValueError,'CONTROLLER_NOT_READY'):self.begin()
        self.assertTrue(self.p['engine'].with_suffix('.stop').exists())

    def test_tampered_manifest_is_rejected_without_overwrite(self):
        self.begin()
        path=window_path(self.root);data=json.loads(path.read_text())
        data['value']['started_at']=(self.now-timedelta(days=30)).isoformat()
        atomic_json(path,data);before=path.read_bytes()
        with self.assertRaisesRegex(ValueError,'APPROVAL_INVALID'):
            build(self.root,now=self.now,current=True)
        self.assertEqual(path.read_bytes(),before)

    def test_restart_preserves_original_window_and_observations(self):
        self.begin()
        first,_=build(self.root,now=self.now,current=True)
        later=self.now+timedelta(minutes=1)
        atomic_json(self.p['report'],self.c | {'started_at':later.isoformat(),
            'heartbeat_at':later.isoformat(),'last_reconciled_at':later.isoformat()})
        second,_=build(self.root,now=later,current=True)
        self.assertEqual(first['phase_started_at'],second['phase_started_at'])
        self.assertEqual(sum(second['day_samples'].values()),2)

    def test_new_window_cli_starts_reporting_only_and_is_idempotent(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from trading_app.services.p2_demo_acceptance import main
        with patch('trading_app.services.p2_demo_acceptance.Path.cwd',return_value=self.root), \
             patch('trading_app.services.p2_demo_acceptance.datetime') as clock,redirect_stdout(StringIO()):
            clock.now.return_value=self.now
            self.assertEqual(main(['--begin-window']),0)
            saved=window_path(self.root).read_bytes()
            self.assertEqual(main(['--begin-window']),0)
            self.assertEqual(saved,window_path(self.root).read_bytes())
