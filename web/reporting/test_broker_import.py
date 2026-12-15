import copy
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import uuid
from unittest.mock import Mock, patch
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.db import connections
from django.test import TestCase, TransactionTestCase, SimpleTestCase, override_settings
from django.utils import timezone
from trading.models import TradingAccount
from .models import BrokerSnapshot, Deal
from .broker_import import import_capture, owner_report_account, fingerprint
from .mt5_source import capture, CaptureError, ACCOUNT_FIELDS, POSITION_FIELDS, DEAL_FIELDS


def fixture_report():
    end=timezone.now()-timedelta(seconds=2)
    return {'schema':1,'collection_id':str(uuid.uuid4()),'observed_at':end.isoformat(),
        'window_start':(end-timedelta(days=1)).isoformat(),'window_end':end.isoformat(),
        'account':dict(login=123456,server='Fixture-Demo',currency='USD',balance=1010,equity=1015,
            profit=5,margin=20,margin_free=995,credit=0,environment='demo'),
        'positions':[dict(ticket=500,identifier=400,symbol='XAUUSD',type=0,volume=.02,price_open=4000,
            price_current=4002.5,sl=3980,tp=4010,profit=5,swap=0,time_msc=int((end-timedelta(hours=1)).timestamp()*1000))],
        'deals':[dict(ticket=100,time_msc=int((end-timedelta(hours=2)).timestamp()*1000),type=1,entry=1,
            position_id=99,symbol='XAUUSD',volume=.02,price=4000,profit=12,commission=-1,swap=-.5,fee=-.5),
            dict(ticket=101,time_msc=int((end-timedelta(hours=3)).timestamp()*1000),type=2,entry=0,
            position_id=0,symbol='',volume=0,price=0,profit=1000,commission=0,swap=0,fee=0)]}


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class BrokerImportTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.owner=U.objects.create_superuser('owner','owner@example.test')
        self.other=U.objects.create_user('other','other@example.test')
        self.data=fixture_report()
        self.account=owner_report_account(self.owner,'Fixture',self.data)

    def test_history_snapshot_and_accounting_totals(self):
        snap,count,created=import_capture(self.account,self.data)
        self.assertTrue(created);self.assertEqual(count,2)
        self.assertEqual(snap.trading_net,Decimal('10'));self.assertEqual(snap.cashflow,1000)
        self.assertEqual(len(snap.positions),1);self.assertEqual(snap.balance,1010)
        self.assertEqual(set(Deal.objects.values_list('origin',flat=True)),{'unknown'})
        self.account.refresh_from_db();self.assertEqual(self.account.status,'not_connected')

    def test_mt5_binary_float_noise_normalizes_without_accepting_nonfinite_amounts(self):
        self.data['deals'][0]['price']=4000.0010000000002
        self.data['positions'][0]['price_open']=3999.9999999999995
        snapshot,_,_=import_capture(self.account,self.data)
        self.assertEqual(snapshot.positions[0]['price_open'],'4000')
        self.assertEqual(snapshot.trading_net,10)

    def test_broker_corrections_are_retained_separately_from_trade_profit(self):
        correction=copy.deepcopy(self.data['deals'][1]);correction.update(ticket=102,type=5,profit=0)
        self.data['deals'].append(correction)
        snapshot,count,_=import_capture(self.account,self.data)
        self.assertEqual(count,3);self.assertEqual(snapshot.trading_net,10)
        row=Deal.objects.get(source_id='mt5:102');self.assertEqual(row.kind,'adjust');self.assertEqual(row.cashflow,0)
        self.data['collection_id']=str(uuid.uuid4());correction.update(ticket=103,profit=-3)
        snapshot,count,_=import_capture(self.account,self.data)
        self.assertEqual(snapshot.trading_net,10);self.assertEqual(snapshot.cashflow,997)

    def test_identical_retry_and_overlapping_capture_do_not_duplicate_deals(self):
        first,_,_=import_capture(self.account,self.data)
        second,count,created=import_capture(self.account,copy.deepcopy(self.data))
        self.assertEqual(first.pk,second.pk);self.assertEqual(count,0);self.assertFalse(created)
        self.data['collection_id']=str(uuid.uuid4())
        self.assertEqual(import_capture(self.account,self.data)[1],0)
        self.assertEqual(Deal.objects.count(),2);self.assertEqual(BrokerSnapshot.objects.count(),2)

    def test_changed_capture_and_deal_roll_back_whole_batch(self):
        import_capture(self.account,self.data)
        self.data['account']['balance']=999
        with self.assertRaises(ValidationError):import_capture(self.account,self.data)
        self.data['collection_id']=str(uuid.uuid4());self.data['deals'][0]['profit']=999
        # New row before the changed row also rolls back.
        extra=copy.deepcopy(self.data['deals'][1]);extra['ticket']=102;self.data['deals'].insert(0,extra)
        with self.assertRaises(ValidationError):import_capture(self.account,self.data)
        self.assertEqual(Deal.objects.count(),2);self.assertEqual(BrokerSnapshot.objects.count(),1)

    def test_wrong_login_server_environment_never_import(self):
        for name,value in [('login',999999),('server','Other-Demo'),('environment','live')]:
            data=copy.deepcopy(self.data);data['account'][name]=value
            with self.assertRaises(ValidationError):import_capture(self.account,data)
        self.assertEqual(Deal.objects.count(),0)

    def test_missing_fingerprint_is_not_bound_from_masked_login(self):
        self.account.identity_fingerprint=None;self.account.save()
        with self.assertRaises(ValidationError):import_capture(self.account,self.data)

    def test_owner_registration_is_explicit_root_only_and_does_not_grant_access(self):
        from billing.models import Subscription
        self.assertEqual(owner_report_account(self.owner,'Fixture',self.data).pk,self.account.pk)
        with self.assertRaises(ValidationError):owner_report_account(self.other,'Fixture',self.data)
        self.account.owner=self.other;self.account.save()
        with self.assertRaises(ValidationError):owner_report_account(self.owner,'Fixture',self.data)
        self.assertEqual(Subscription.objects.count(),0)

    def test_unknown_raw_fields_and_bad_money_are_rejected(self):
        for mutate in [lambda d:d['account'].update(password='secret'),lambda d:d.update(raw_log='secret'),
            lambda d:d['account'].update(balance='NaN'),lambda d:d['account'].update(equity='Infinity'),
            lambda d:d['account'].update(margin=-1),lambda d:d['positions'][0].update(volume=-1),
            lambda d:d['deals'][0].update(profit='.000000001')]:
            data=copy.deepcopy(self.data);mutate(data)
            with self.assertRaises(ValidationError):import_capture(self.account,data)
        self.assertFalse(BrokerSnapshot.objects.exists())

    def test_invalid_dates_duplicate_rows_and_unsupported_accounting_fail_closed(self):
        cases=[lambda d:d.update(observed_at='2026-01-01'),
            lambda d:d.update(observed_at=(timezone.now()+timedelta(days=1)).isoformat()),
            lambda d:d['deals'].append(copy.deepcopy(d['deals'][0])),
            lambda d:d['positions'].append(copy.deepcopy(d['positions'][0])),
            lambda d:d['deals'][0].update(type=7),lambda d:d['deals'][0].update(time_msc=2**62),
            lambda d:d['deals'][0].update(entry=99),lambda d:d['deals'][1].update(commission=-1)]
        for mutate in cases:
            data=copy.deepcopy(self.data);mutate(data)
            with self.assertRaises(ValidationError):import_capture(self.account,data)
        self.assertEqual(Deal.objects.count(),0)

    def test_half_open_interval_and_size_limits(self):
        data=copy.deepcopy(self.data);data['deals'][0]['time_msc']=int(timezone.datetime.fromisoformat(data['window_end']).timestamp()*1000)+1
        with self.assertRaises(ValidationError):import_capture(self.account,data)
        data=copy.deepcopy(self.data);data['positions']*=1001
        with self.assertRaises(ValidationError):import_capture(self.account,data)

    def test_empty_success_replaces_current_positions_older_capture_does_not(self):
        first,_,_=import_capture(self.account,self.data)
        data=copy.deepcopy(self.data);data['collection_id']=str(uuid.uuid4());data['positions']=[]
        data['observed_at']=(timezone.now()-timedelta(seconds=1)).isoformat()
        latest,_,_=import_capture(self.account,data)
        data['collection_id']=str(uuid.uuid4());data['observed_at']=first.occurred_at.isoformat()
        import_capture(self.account,data)
        self.assertEqual(BrokerSnapshot.objects.filter(account=self.account).first().pk,latest.pk)
        self.assertEqual(latest.positions,[])

    def test_snapshot_api_scope_staleness_and_no_controller_claim(self):
        import_capture(self.account,self.data)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/api/v1/broker-snapshots/').json()['snapshots'],[])
        self.assertEqual(self.client.get('/api/v1/broker-snapshots/',{'account':str(self.account.pk)}).status_code,404)
        self.client.force_login(self.owner)
        response=self.client.get('/api/v1/broker-snapshots/')
        self.assertIn('no-store',response['Cache-Control'])
        data=response.json();self.assertFalse(data['controller_health_verified']);self.assertFalse(data['execution_connected'])
        self.assertFalse(data['snapshots'][0]['stale'])
        self.assertNotIn('123456',json.dumps(data))
        BrokerSnapshot.objects.update(occurred_at=timezone.now()-timedelta(minutes=5))
        self.assertTrue(self.client.get('/api/v1/broker-snapshots/').json()['snapshots'][0]['stale'])
        self.client.logout();self.assertEqual(self.client.get('/api/v1/broker-snapshots/').status_code,401)

    def test_command_retries_and_failure_leave_no_partial_registration(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'report.json';path.write_text(json.dumps(self.data),encoding='utf-8')
            output=StringIO();call_command('product_report_import',file=str(path),account=str(self.account.pk),stdout=output)
            self.assertEqual(json.loads(output.getvalue())['new_deals'],2)
            output=StringIO();call_command('product_report_import',file=str(path),account=str(self.account.pk),stdout=output)
            self.assertEqual(json.loads(output.getvalue())['status'],'REPORT_ALREADY_IMPORTED')
            self.data['deals'][0]['type']=7;self.data['account']['login']=777777
            path.write_text(json.dumps(self.data),encoding='utf-8')
            with self.assertRaises(CommandError):call_command('product_report_import',file=str(path),register_owner_account=True,owner='owner',broker='Fixture')
            self.assertEqual(TradingAccount.objects.count(),1)
            path.write_text('{"schema":1,"schema":1}',encoding='utf-8')
            with self.assertRaises(CommandError):call_command('product_report_import',file=str(path),account=str(self.account.pk))

    def test_collect_checks_owner_before_starting_read_client(self):
        with patch('reporting.management.commands.product_report_collect.subprocess.run') as run:
            with self.assertRaises(CommandError):
                call_command('product_report_collect',terminal_path='fixture',register_owner_account=True,owner='missing',broker='Fixture')
            run.assert_not_called()

    def test_import_relative_path_is_repo_relative_not_manage_py_directory(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'report.json';path.write_text(json.dumps(self.data),encoding='utf-8')
            with override_settings(BASE_DIR=Path(folder)/'web'):
                output=StringIO()
                call_command('product_report_import',file='report.json',account=str(self.account.pk),stdout=output)
            self.assertEqual(json.loads(output.getvalue())['new_deals'],2)

    def standalone_fixture(self):
        # These command tests intercept subprocess.run. Resolve the Windows
        # prerequisite in the fixture, independent of the developer's venv.
        root = Path(self.enterContext(TemporaryDirectory()))
        python = root / 'venv/Scripts/python.exe'
        python.parent.mkdir(parents=True)
        python.touch()
        self.enterContext(override_settings(BASE_DIR=root / 'web'))

    def test_collect_without_windows_interpreter_stops_before_launch(self):
        with TemporaryDirectory() as root, override_settings(BASE_DIR=Path(root)/'web'), \
             patch('reporting.management.commands.product_report_collect.subprocess.run') as run:
            with self.assertRaisesMessage(CommandError, 'standalone capture is Windows-only'):
                call_command('product_report_collect', terminal_path='fixture', account=str(self.account.pk))
            run.assert_not_called()

    def test_collect_waiting_does_not_import_or_change_controller(self):
        self.standalone_fixture()
        module='reporting.management.commands.product_report_collect.'
        with patch(module+'subprocess.run',return_value=NS(returncode=2,stdout='{"status":"WAITING_FOR_MT5"}')) as run, patch(module+'call_command') as imported:
            with self.assertRaisesMessage(CommandError,'WAITING_FOR_MT5'):
                call_command('product_report_collect',terminal_path='fixture',account=str(self.account.pk))
            imported.assert_not_called()
            self.assertNotIn('WEB_SECRET_KEY',run.call_args.kwargs['env'])
            self.assertEqual(run.call_args.args[0][-2:],['--days','1'])

    def test_collect_success_uses_only_expected_private_capture_path(self):
        self.standalone_fixture()
        from django.conf import settings
        module='reporting.management.commands.product_report_collect.'
        path=settings.BASE_DIR.parent/'data/product_platform/broker_reports/fixture.json'
        payload={'status':'READ_ONLY_CAPTURED','file':str(path)}
        with patch(module+'subprocess.run',return_value=NS(returncode=0,stdout=json.dumps(payload))), patch(module+'call_command') as imported:
            call_command('product_report_collect',terminal_path='fixture',account=str(self.account.pk),stdout=StringIO())
            self.assertEqual(imported.call_args.kwargs['account'],str(self.account.pk))
            self.assertEqual(imported.call_args.args[0],'product_report_import')
        payload['file']=str(settings.BASE_DIR/'outside.json')
        with patch(module+'subprocess.run',return_value=NS(returncode=0,stdout=json.dumps(payload))), patch(module+'call_command') as imported:
            with self.assertRaises(CommandError):call_command('product_report_collect',terminal_path='fixture',account=str(self.account.pk))
            imported.assert_not_called()

    def test_collect_timeout_and_malformed_reply_do_not_import(self):
        self.standalone_fixture()
        import subprocess
        module='reporting.management.commands.product_report_collect.'
        for output in [NS(returncode=0,stdout='not-json'),NS(returncode=0,stdout='[]'),NS(returncode=2,stdout='{"status":"secret-raw-trace"}')]:
            with patch(module+'subprocess.run',return_value=output),patch(module+'call_command') as imported:
                with self.assertRaisesMessage(CommandError,'CAPTURE_UNAVAILABLE'):
                    call_command('product_report_collect',terminal_path='fixture',account=str(self.account.pk))
                imported.assert_not_called()
        with patch(module+'subprocess.run',side_effect=subprocess.TimeoutExpired('fixture',60)),patch(module+'call_command') as imported:
            with self.assertRaisesMessage(CommandError,'CAPTURE_UNAVAILABLE'):
                call_command('product_report_collect',terminal_path='fixture',account=str(self.account.pk))
            imported.assert_not_called()

    def test_collect_delegates_real_import_for_both_target_modes(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            python=root/'venv/Scripts/python.exe';python.parent.mkdir(parents=True);python.touch()
            path=root/'data/product_platform/broker_reports/fixture.json';path.parent.mkdir(parents=True)
            path.write_text(json.dumps(self.data),encoding='utf-8')
            result=NS(returncode=0,stdout=json.dumps({'status':'READ_ONLY_CAPTURED','file':str(path)}))
            with override_settings(BASE_DIR=root/'web'),patch('reporting.management.commands.product_report_collect.subprocess.run',return_value=result):
                output=StringIO()
                call_command('product_report_collect',terminal_path='fixture',register_owner_account=True,owner='owner',broker='Fixture',stdout=output)
                self.assertEqual(json.loads(output.getvalue())['new_deals'],2)
                output=StringIO()
                call_command('product_report_collect',terminal_path='fixture',account=str(self.account.pk),stdout=output)
                self.assertEqual(json.loads(output.getvalue())['new_deals'],0)


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
class ImportRaceTests(TransactionTestCase):
    def test_concurrent_import_is_one_snapshot_and_one_history(self):
        owner=get_user_model().objects.create_superuser('race','race@example.test')
        data=fixture_report();account=owner_report_account(owner,'Fixture',data)
        def run(_):
            try:return import_capture(account,data)[2]
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(run,range(3)))
        self.assertEqual(sum(results),1);self.assertEqual(Deal.objects.count(),2);self.assertEqual(BrokerSnapshot.objects.count(),1)


class CaptureTests(SimpleTestCase):
    def setUp(self):
        data=fixture_report();raw=data['account'];self.start=timezone.datetime.fromisoformat(data['window_start']);self.end=timezone.datetime.fromisoformat(data['window_end'])
        self.mt=Mock(spec=['initialize','terminal_info','account_info','positions_get','history_deals_get','shutdown','ACCOUNT_TRADE_MODE_DEMO','ACCOUNT_TRADE_MODE_REAL'])
        self.mt.ACCOUNT_TRADE_MODE_DEMO=0;self.mt.ACCOUNT_TRADE_MODE_REAL=2
        self.mt.initialize.return_value=True;self.mt.terminal_info.return_value=NS(connected=True)
        self.mt.account_info.return_value=NS(**{k:raw[k] for k in ACCOUNT_FIELDS},trade_mode=0)
        self.mt.positions_get.return_value=[NS(**r) for r in data['positions']]
        self.mt.history_deals_get.return_value=[NS(**r) for r in data['deals']]

    def test_already_running_capture_allowlists_data_and_disconnects_only_client(self):
        data=capture(self.mt,'terminal64.exe',self.start,self.end,lambda p:True)
        self.assertEqual(len(data['deals']),2);self.assertEqual(len(data['positions']),1)
        self.assertEqual(set(data['account']),set(ACCOUNT_FIELDS)|{'environment'})
        self.mt.shutdown.assert_called_once();self.mt.initialize.assert_called_once()

    def test_missing_terminal_does_not_initialize(self):
        with self.assertRaisesMessage(CaptureError,'WAITING_FOR_MT5'):
            capture(self.mt,'terminal64.exe',self.start,self.end,lambda p:False)
        self.mt.initialize.assert_not_called()

    def test_portable_capture_rejects_wrong_data_directory(self):
        terminal=Path('fixture-terminal/terminal64.exe').resolve()
        self.mt.terminal_info.return_value=NS(connected=True,path=str(terminal.parent),data_path=str(terminal.parent))
        capture(self.mt,terminal,self.start,self.end,lambda p:True,portable=True)
        self.mt.initialize.assert_called_with(str(terminal),timeout=10000,portable=True)
        self.mt.terminal_info.return_value.data_path=str(terminal.parent/'other')
        with self.assertRaisesMessage(CaptureError,'TERMINAL_PATH_MISMATCH'):
            capture(self.mt,terminal,self.start,self.end,lambda p:True,portable=True)

    def test_failed_read_is_not_an_empty_success(self):
        for method in ('positions_get','history_deals_get'):
            self.setUp();getattr(self.mt,method).return_value=None
            with self.assertRaisesMessage(CaptureError,'MT5_READ_FAILED'):
                capture(self.mt,'terminal64.exe',self.start,self.end,lambda p:True)
            self.mt.shutdown.assert_called_once()

    def test_account_switch_or_disconnect_rejects_capture(self):
        initial=self.mt.account_info.return_value
        changed=copy.copy(initial);changed.login+=1
        self.mt.account_info.side_effect=[initial,changed]
        with self.assertRaisesMessage(CaptureError,'ACCOUNT_CHANGED'):
            capture(self.mt,'terminal64.exe',self.start,self.end,lambda p:True)
        self.setUp();self.mt.terminal_info.return_value=NS(connected=False)
        with self.assertRaisesMessage(CaptureError,'MT5_DISCONNECTED'):
            capture(self.mt,'terminal64.exe',self.start,self.end,lambda p:True)

    def test_collector_has_no_order_or_login_calls(self):
        import ast
        source=Path(__file__).with_name('mt5_source.py').read_text(encoding='utf-8')
        tree=ast.parse(source)
        calls={n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='mt5'}
        self.assertEqual(calls,{'initialize','shutdown','terminal_info','account_info','positions_get','history_deals_get'})
