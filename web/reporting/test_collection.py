from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import CommandError
from django.db import connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from .broker_import import owner_report_account, import_capture
from .collection import collect_tick
from .models import CollectionProgress, Deal
from .test_broker_import import fixture_report


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40, REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class CollectionTests(TransactionTestCase):
    def setUp(self):
        self.owner=get_user_model().objects.create_superuser('collector','collector@example.test')
        self.data=fixture_report()
        self.account=owner_report_account(self.owner,'Fixture',self.data)
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.terminal=Path(self.temp.name)/'terminal64.exe';self.terminal.touch()
        self.now=timezone.now()
        self.controller=patch('reporting.collection.import_workspace',return_value={}).start()
        self.addCleanup(patch.stopall)

    def captured(self, command, **kwargs):
        data=copy.deepcopy(self.data)
        import uuid
        data['collection_id']=str(uuid.uuid4())
        data['window_start']=kwargs['start'];data['window_end']=kwargs['end']
        data['observed_at']=timezone.now().isoformat()
        # Empty older pages are valid evidence; no fabricated broker outcomes.
        data['deals']=[r for r in data['deals'] if
                       datetime.fromisoformat(kwargs['start']).timestamp()*1000
                       <=r['time_msc']<datetime.fromisoformat(kwargs['end']).timestamp()*1000]
        snapshot,_,_=import_capture(self.account,data)
        kwargs['stdout'].write(json.dumps({'status':'REPORT_IMPORTED',
            'history_start':snapshot.window_start.isoformat(),'history_end':snapshot.window_end.isoformat()}))

    def tick(self, **kwargs):
        return collect_tick(self.account,self.owner,self.terminal,now=self.now,**kwargs)

    @patch('reporting.collection.call_command')
    def test_success_due_skip_overlap_no_duplicates(self, command):
        command.side_effect=self.captured
        self.assertEqual(self.tick()['status'],'CAUGHT_UP')
        self.assertEqual(self.tick()['status'],'NOT_DUE')
        self.assertEqual(command.call_count,1)
        p=CollectionProgress.objects.get();start=p.covered_from
        p.next_due_at=self.now-timedelta(seconds=1);p.save()
        self.now=timezone.now()
        self.assertEqual(self.tick()['status'],'CAUGHT_UP')
        self.assertEqual(Deal.objects.count(),2)
        self.assertEqual(CollectionProgress.objects.get().covered_from,start)

    @patch('reporting.collection.call_command')
    def test_absent_mt5_retries_without_advancing_and_imports_diagnostics(self, command):
        command.side_effect=CommandError('WAITING_FOR_MT5; no import')
        result=self.tick()
        self.assertEqual(result['status'],'WAITING_FOR_MT5')
        self.assertIsNone(CollectionProgress.objects.get().covered_until)
        self.controller.assert_called_once()
        command.side_effect=self.captured
        p=CollectionProgress.objects.get();p.next_due_at=None;p.save()
        self.assertEqual(self.tick()['failure_count'],0)

    @patch('reporting.collection.call_command')
    def test_wrong_account_or_partial_failure_does_not_advance_cursor(self, command):
        command.side_effect=CommandError('private source account data')
        result=self.tick()
        self.assertEqual(result['status'],'COLLECTION_FAILED')
        self.assertNotIn('private',str(result))
        self.assertIsNone(CollectionProgress.objects.get().covered_until)

    @patch('reporting.collection.call_command')
    def test_changed_controller_logs_do_not_block_broker_collection(self, command):
        command.side_effect=self.captured
        self.controller.side_effect=ValidationError('Changed source')
        result=self.tick()
        self.assertEqual(result['status'],'CAUGHT_UP')
        self.assertEqual(result['controller_status'],'SOURCE_RETRY_REQUIRED')

    @patch('reporting.collection.call_command')
    def test_catchup_is_bounded_and_never_skips_an_outage(self, command):
        command.side_effect=self.captured
        old=self.now-timedelta(days=25)
        CollectionProgress.objects.create(account=self.account,covered_from=old-timedelta(days=7),covered_until=old)
        self.assertEqual(self.tick()['status'],'CATCHING_UP')
        self.assertEqual(CollectionProgress.objects.get().covered_until,old+timedelta(days=6))

    @patch('reporting.collection.call_command')
    def test_crash_after_import_replays_without_duplicate_deals(self, command):
        def interrupted(*args,**kwargs):
            self.captured(*args,**kwargs)
            raise RuntimeError('process died before checkpoint')
        command.side_effect=interrupted
        with self.assertRaises(RuntimeError):self.tick()
        self.assertIsNone(CollectionProgress.objects.get().covered_until)
        command.side_effect=self.captured
        self.assertEqual(self.tick()['status'],'CAUGHT_UP')
        self.assertEqual(Deal.objects.count(),2)

    @patch('reporting.collection.call_command')
    def test_unverified_result_cannot_advance_checkpoint(self, command):
        command.side_effect=lambda *a,**kw:kw['stdout'].write('{}')
        self.assertEqual(self.tick()['status'],'COLLECTION_FAILED')
        self.assertIsNone(CollectionProgress.objects.get().covered_until)

    def test_owner_binding_and_interval_validation(self):
        other=get_user_model().objects.create_superuser('other','other@example.test')
        with self.assertRaises(ValidationError):collect_tick(self.account,other,self.terminal)
        with self.assertRaises(ValidationError):self.tick(interval=1)
        self.assertFalse(CollectionProgress.objects.exists())

    @patch('reporting.collection.call_command')
    def test_missing_terminal_is_visible_wait_and_recovery_keeps_coverage(self, command):
        self.now -= timedelta(seconds=61)
        self.terminal.unlink()
        result=self.tick()
        self.assertEqual(result['status'],'TERMINAL_PATH_MISSING')
        self.assertEqual(result['orders_sent'],0)
        progress=CollectionProgress.objects.get()
        self.assertIsNone(progress.covered_until)
        self.assertEqual(progress.failure_count,1)
        command.assert_not_called()
        self.terminal.touch()
        self.now += timedelta(seconds=61)
        command.side_effect=self.captured
        self.assertEqual(self.tick()['status'],'CAUGHT_UP')
        self.assertEqual(CollectionProgress.objects.get().failure_count,0)

    @patch('reporting.collection.call_command')
    def test_clock_reversal_cannot_regress_coverage(self, command):
        future=self.now+timedelta(minutes=2)
        CollectionProgress.objects.create(account=self.account,covered_from=self.now-timedelta(days=7),covered_until=future)
        self.assertEqual(self.tick()['status'],'COLLECTION_FAILED')
        self.assertEqual(CollectionProgress.objects.get().covered_until,future)
        command.assert_not_called()

    @patch('reporting.collection.call_command')
    def test_attribution_failure_preserves_successful_accounting(self, command):
        def run(name,**kwargs):
            if name=='product_report_attribute':raise CommandError('changed ledger')
            self.captured(name,**kwargs)
            data=json.loads(kwargs['stdout'].getvalue());data['report_file']='fixture.json'
            kwargs['stdout'].seek(0);kwargs['stdout'].truncate()
            kwargs['stdout'].write(json.dumps(data))
        command.side_effect=run
        result=self.tick()
        self.assertEqual(result['status'],'CAUGHT_UP')
        self.assertEqual(result['attribution_status'],'SOURCE_RETRY_REQUIRED')
        self.assertIsNotNone(CollectionProgress.objects.get().covered_until)

    @patch('reporting.collection.call_command')
    def test_concurrent_ticks_do_not_launch_two_captures(self, command):
        import threading
        entered=threading.Event();release=threading.Event()
        def blocking(*args,**kwargs):
            entered.set();release.wait(5);self.captured(*args,**kwargs)
        command.side_effect=blocking
        def first():
            try:return self.tick()
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(first)
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(self.tick()['status'],'COLLECTOR_BUSY')
            finally:release.set()
            self.assertEqual(future.result()['status'],'CAUGHT_UP')
        self.assertEqual(command.call_count,1)

    def test_owner_distinguishes_old_capture_from_current_reporting(self):
        from django.template.loader import render_to_string
        from django.test import RequestFactory
        from .views import controller_workspace
        from operations.readiness import trading_report
        request = RequestFactory().get('/')
        request.user = self.owner
        progress = CollectionProgress.objects.create(account=self.account, status='CAUGHT_UP',
            succeeded_at=self.now-timedelta(hours=6))
        with patch('django.utils.timezone.now',return_value=self.now), \
             patch('operations.management.commands.product_signal_collector.readiness',return_value=('prepared', None)):
            for seconds, overdue in ((None,False),(150,False),(151,True),(-20,False)):
                with self.subTest(seconds=seconds):
                    progress.next_due_at = self.now-timedelta(seconds=seconds) if seconds is not None else None
                    progress.save()
                    data = json.loads(controller_workspace(request).content)
                    self.assertEqual(data['collections'][0]['status'],'CAUGHT_UP')
                    self.assertIs(data['collections'][0]['overdue'],overdue)
                    self.assertEqual(trading_report(self.owner)['broker_reports_overdue'],int(overdue))
                    html = render_to_string('portal/controller_evidence.html',
                        {'request': request, 'controller_data': data})
                    self.assertEqual('Broker report overdue' in html,overdue)
        progress.refresh_from_db()
        self.assertEqual(progress.status,'CAUGHT_UP')

    def test_collection_status_owner_only(self):
        CollectionProgress.objects.create(account=self.account,status='WAITING_FOR_MT5')
        self.client.force_login(self.owner)
        from django.test import RequestFactory
        from .views import controller_workspace
        request=RequestFactory().get('/');request.user=self.owner
        result=json.loads(controller_workspace(request).content)
        self.assertEqual(result['collections'][0]['status'],'WAITING_FOR_MT5')
        other=get_user_model().objects.create_user('customer','customer@example.test')
        request.user=other
        self.assertEqual(controller_workspace(request).status_code,403)
