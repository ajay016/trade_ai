import copy
import json
import uuid
from datetime import datetime, timedelta, timezone as tz
from types import SimpleNamespace
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import timezone
from . import test_broker_import as broker_tests
from . import test_outcomes as outcome_tests
from .broker_import import import_capture
from .history_clock import offset, query_window, utc_stamp
from .models import Deal, DealClockCorrection
from .deal_clock import effective_deals
from .mt5_source import capture


class HistoryClockTests(SimpleTestCase):
    def test_both_dst_seasons_and_ambiguous_fall_back(self):
        for at,hours in [(datetime(2026,7,1,tzinfo=tz.utc),3),(datetime(2026,11,9,tzinfo=tz.utc),2)]:
            self.assertEqual(offset(at),timedelta(hours=hours))
            self.assertEqual(utc_stamp(int((at+timedelta(hours=hours)).timestamp()*1000),'icmarkets-server'),at)
        ambiguous=datetime(2026,11,1,8,30,tzinfo=tz.utc)
        with self.assertRaisesMessage(ValueError,'AMBIGUOUS'):
            utc_stamp(int(ambiguous.timestamp()*1000),'icmarkets-server')
        with self.assertRaises(ValueError):query_window(ambiguous,ambiguous,'guess')


class ClockCaptureTests(broker_tests.CaptureTests):
    def test_recent_server_time_is_captured_with_raw_time_preserved(self):
        expected=self.end-timedelta(seconds=1)
        raw=self.mt.history_deals_get.return_value[0]
        raw.time_msc=int((expected+offset(expected)).timestamp()*1000)
        outside=copy.copy(raw);outside.ticket+=10
        outside.time_msc=int((self.end+offset(self.end)).timestamp()*1000)+1
        self.mt.history_deals_get.return_value=[raw,outside]
        result=capture(self.mt,'terminal64.exe',self.start,self.end,lambda p:True,source_clock='icmarkets-server')
        self.assertEqual(result['schema'],2)
        self.assertEqual(result['deals'][0]['time_msc'],raw.time_msc)
        self.assertEqual(len(result['deals']),1)
        self.mt.history_deals_get.assert_called_once_with(*query_window(self.start,self.end,'icmarkets-server'))


class ClockImportTests(broker_tests.BrokerImportTests):
    def test_corrected_utc_day_controls_filter_sort_and_export(self):
        at=(timezone.now()-timedelta(days=2)).replace(hour=23,minute=30,second=0,microsecond=0)
        end=at+timedelta(hours=5)
        self.data.update(window_start=(at-timedelta(days=1)).isoformat(),window_end=end.isoformat(),observed_at=end.isoformat(),positions=[])
        self.data['deals']=self.data['deals'][:1]
        self.data['deals'][0]['time_msc']=int(at.timestamp()*1000)
        corrected=self.server_capture();legacy=copy.deepcopy(corrected)
        legacy.pop('source_clock');legacy['schema']=1;legacy['collection_id']=str(uuid.uuid4())
        import_capture(self.account,legacy);import_capture(self.account,corrected)
        self.client.force_login(self.owner)
        filters=dict(account=str(self.account.pk),start=str(at.date()),end=str((at+timedelta(days=1)).date()),page_size=10,sort='time')
        response=self.client.get('/api/v1/reports/',filters).json()
        self.assertEqual(response['count'],1);self.assertEqual(response['rows'][0]['occurred_at'],at.isoformat())
        export=self.client.get('/api/v1/reports/export/',filters)
        self.assertEqual(export.status_code,200);self.assertIn(at.isoformat(),export.content.decode())
        filters.update(start=str((at+timedelta(days=1)).date()),end=str((at+timedelta(days=2)).date()))
        self.assertEqual(self.client.get('/api/v1/reports/',filters).json()['count'],0)

    def server_capture(self):
        report=copy.deepcopy(self.data);report.update(schema=2,source_clock='icmarkets-server',collection_id=str(uuid.uuid4()))
        # Fixture rows are old enough for the historic raw-UTC import to exist.
        for row in report['deals']:
            at=datetime.fromtimestamp(row['time_msc']/1000,tz.utc)
            row['time_msc']=int((at+offset(at)).timestamp()*1000)
        return report

    def test_new_import_stores_utc_and_is_idempotent(self):
        report=self.server_capture();snapshot,count,_=import_capture(self.account,report)
        self.assertEqual(count,2);self.assertEqual(snapshot.source_clock,'icmarkets-server')
        self.assertEqual(Deal.objects.get(source_id='mt5:100').occurred_at,
            datetime.fromtimestamp(self.data['deals'][0]['time_msc']/1000,tz.utc))
        report['collection_id']=str(uuid.uuid4());self.assertEqual(import_capture(self.account,report)[1],0)

    def test_legacy_rows_preserved_with_separate_verified_correction_and_export(self):
        # Shift fixture earlier so both the old raw and corrected rows are inside the captured day.
        for r in self.data['deals']:r['time_msc']-=4*3600000
        corrected=self.server_capture();legacy=copy.deepcopy(corrected)
        legacy.pop('source_clock');legacy['schema']=1;legacy['collection_id']=str(uuid.uuid4())
        import_capture(self.account,legacy)
        before=list(Deal.objects.order_by('source_id').values('id','occurred_at','digest'))
        import_capture(self.account,corrected)
        self.assertEqual(before,list(Deal.objects.order_by('source_id').values('id','occurred_at','digest')))
        self.assertEqual(DealClockCorrection.objects.count(),2)
        self.assertEqual(effective_deals().get(source_id='mt5:100').report_at,
            datetime.fromtimestamp(self.data['deals'][0]['time_msc']/1000,tz.utc))
        self.client.force_login(self.owner)
        response=self.client.get('/api/v1/reports/',{'account':str(self.account.pk),'page_size':10,'sort':'time'})
        self.assertEqual(response.status_code,200)
        expected=effective_deals().get(source_id='mt5:100').report_at.isoformat()
        self.assertIn(expected,[r['occurred_at'] for r in response.json()['rows']])
        corrected['collection_id']=str(uuid.uuid4());import_capture(self.account,corrected)
        self.assertEqual(DealClockCorrection.objects.count(),2)
        changed=copy.deepcopy(corrected);changed['collection_id']=str(uuid.uuid4());changed['deals'][0]['profit']+=1
        with self.assertRaises(ValidationError):import_capture(self.account,changed)
        self.assertEqual(before,list(Deal.objects.order_by('source_id').values('id','occurred_at','digest')))

    def test_collect_uses_account_manifest_clock(self):
        self.standalone_fixture()
        module='reporting.management.commands.product_report_collect.'
        from django.core.management import call_command, CommandError
        config=SimpleNamespace(manifest={'source_clock':'icmarkets-server'})
        with patch('operations.models.AccountConfiguration.objects') as manager, patch(module+'subprocess.run') as run:
            manager.filter.return_value.order_by.return_value.first.return_value=config
            run.return_value=SimpleNamespace(returncode=2,stdout=json.dumps({'status':'WAITING_FOR_MT5'}))
            with self.assertRaises(CommandError):call_command('product_report_collect',account=str(self.account.pk),terminal_path='fixture')
            argv=run.call_args.args[0];self.assertEqual(argv[argv.index('--source-clock')+1],'icmarkets-server')

    def test_collect_portable_flag_comes_from_bound_terminal_preparation(self):
        self.standalone_fixture()
        from django.core.management import call_command,CommandError
        for portable in (True,False):
            with patch('operations.models.TerminalPreparation.objects') as prep, \
                 patch('reporting.management.commands.product_report_collect.subprocess.run') as run:
                prep.filter.return_value.values_list.return_value.first.return_value=('fixture','PREPARED' if portable else 'EXISTING_OBSERVER_PREPARED')
                run.return_value=SimpleNamespace(returncode=2,stdout=json.dumps({'status':'WAITING_FOR_MT5'}))
                with self.assertRaises(CommandError):call_command('product_report_collect',account=str(self.account.pk),terminal_path='./fixture')
                self.assertEqual('--portable' in run.call_args.args[0],portable)
                prep.filter.assert_called_once_with(account_id=str(self.account.pk))

    def test_collect_refuses_different_managed_terminal_before_launch(self):
        from django.core.management import call_command,CommandError
        with patch('operations.models.TerminalPreparation.objects') as prep, \
             patch('reporting.management.commands.product_report_collect.subprocess.run') as run:
            prep.filter.return_value.values_list.return_value.first.return_value=('bound-terminal','PREPARED')
            with self.assertRaisesMessage(CommandError,'TERMINAL_PATH_MISMATCH'):
                call_command('product_report_collect',account=str(self.account.pk),terminal_path='different-terminal')
            run.assert_not_called()


class ClockOutcomeTests(outcome_tests.OutcomeTests):
    def test_open_and_closed_projection_accepts_normalized_server_history(self):
        self.native_open()
        self.capture.update(schema=2,source_clock='icmarkets-server')
        for row in self.capture['deals']:
            at=datetime.fromtimestamp(row['time_msc']/1000,tz.utc)
            row['time_msc']=int((at+offset(at)).timestamp()*1000)
        self.apply()
        from .models import SignalOutcome
        self.assertEqual(SignalOutcome.objects.get().state,'OPEN')
