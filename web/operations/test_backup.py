from django.test import override_settings
import io
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch, Mock
from django.conf import settings
from django.core import signing
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase, override_settings
from django.contrib.auth import get_user_model
from . import backup
from .readiness import readiness_report


class BackupGuardTests(SimpleTestCase):
    @override_settings(DEBUG=True)
    def test_local_config_rejects_other_host_database_port(self):
        baseline=dict(settings.DATABASES['default'])
        for changed in ({'HOST':'remote.example'},{'PORT':'5433'},{'NAME':'trading_ledger'}):
            with patch.object(settings,'DATABASES',{'default':dict(baseline,**changed)}):
                with self.assertRaises(CommandError):backup.local_config()

    @override_settings(DEBUG=True)
    def test_standard_port_named_product_database_is_allowed(self):
        baseline=dict(settings.DATABASES['default'],HOST='127.0.0.1',PORT='5432',NAME='product_platform')
        with patch.object(settings,'DATABASES',{'default':baseline}):
            self.assertEqual(backup.local_config()['port'],'5432')

    @override_settings(DEBUG=False)
    def test_production_database_never_touched_by_local_drill(self):
        with self.assertRaises(CommandError):backup.local_config()

    def test_archive_path_rejects_parent_traversal_and_unrelated_file(self):
        for value in (backup.BACKUPS/'../ledger.dump',backup.BACKUPS/'existing.dump',settings.BASE_DIR/'.env'):
            with self.assertRaises(CommandError):backup.archive_path(value)

    def test_signed_manifest_and_bytes_must_both_match(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(backup,'BACKUPS',Path(directory)):
            path=Path(directory)/('product_20261101T000000_'+uuid.uuid4().hex+'.dump')
            path.write_bytes(b'fixture-not-an-actual-pg-dump')
            manifest={'archive':path.name,'sha256':backup.digest(path),'database':'product_platform','inventory':{}}
            path.with_suffix('.manifest').write_text(signing.Signer(salt='product-local-backup-v1').sign_object(manifest),encoding='utf-8')
            self.assertEqual(backup.read_manifest(path)[1],manifest)
            path.write_bytes(b'changed')
            with self.assertRaises(CommandError):backup.read_manifest(path)
            path.with_suffix('.manifest').write_text('unsigned',encoding='utf-8')
            with self.assertRaises(CommandError):backup.read_manifest(path)

    def test_subprocess_password_is_not_in_arguments_and_errors_are_sanitized(self):
        config={'host':'127.0.0.1','port':'55438','user':'fixture','password':'fixture-secret'}
        with patch.object(Path,'is_file',return_value=True),patch.object(backup.subprocess,'run',return_value=Mock(returncode=0)) as run:
            backup.pg_tool(Path('.'),'pg_dump',config,'fixture-db')
            self.assertNotIn('fixture-secret',' '.join(run.call_args.args[0]))
            self.assertEqual(run.call_args.kwargs['env']['PGPASSWORD'],'fixture-secret')
            run.return_value=Mock(returncode=1,stderr=b'password=fixture-secret')
            with self.assertRaises(CommandError) as caught:backup.pg_tool(Path('.'),'pg_dump',config)
            self.assertNotIn('fixture-secret',str(caught.exception))

    def test_database_outage_is_reported_without_secret_details(self):
        with patch('operations.readiness.connection') as database:
            database.cursor.side_effect=DatabaseError('secret-connection-string')
            result=readiness_report()
            self.assertEqual(result['checks'][0]['status'],'blocked')
            self.assertNotIn('secret-connection-string',str(result))

    @override_settings(EXN_API_BASE_URL='https://api.exness-api.com', EXN_API_KEY='test-key',
                       EXN_PRIVATE_KEY='12'*32)
    @patch('trading.exness_report.http.client.HTTPSConnection')
    def test_signed_report_check_classifies_transport_errors_and_closes_connection(self, connection):
        from trading.exness_report import read_page, ReportUnavailable
        conn = connection.return_value
        for status, reason in [(401, 'authentication'), (403, 'access'), (429, 'rate_limit'), (503, 'provider')]:
            conn.getresponse.return_value.status = status
            with self.assertRaisesMessage(ReportUnavailable, reason):
                read_page(0, 5, limit=1)
        self.assertEqual(conn.close.call_count, 4)
        conn.getresponse.return_value.read.assert_not_called()
        method, path = conn.request.call_args.args
        self.assertEqual((method, path), ('GET', '/v1/partnership/reports/clients/accounts?limit=1&offset=0'))
        self.assertNotIn(settings.EXN_PRIVATE_KEY, str(conn.request.call_args))
        conn.getresponse.side_effect = OSError('private transport detail')
        with self.assertRaisesMessage(ReportUnavailable, 'network'):
            read_page(0, 5, limit=1)
        with override_settings(EXN_API_BASE_URL='https://example.invalid'):
            with self.assertRaisesMessage(ReportUnavailable, 'configuration'):
                read_page(0, 5, limit=1)
        self.assertEqual(conn.request.call_count, 5)

    def test_release_check_fails_until_gates_are_implemented(self):
        with patch('operations.management.commands.product_readiness.readiness_report',return_value={'release_ready':False}):
            with self.assertRaises(CommandError):call_command('product_readiness',require_release=True,stdout=io.StringIO())


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class ReadinessAccessTests(TestCase):
    @override_settings(NOWPAYMENTS_ENVIRONMENT='sandbox', SIGNAL_FALLBACK_MODE='demo')
    def test_trading_report_distinguishes_prerequisites_from_connected_accounts(self):
        import json
        User = get_user_model()
        root = User.objects.create_superuser('owner', 'owner@example.test')
        customer = User.objects.create_user('customer', 'customer@example.test')
        from .test_fleet import account
        account(customer, 101)
        with self.assertRaises(CommandError):
            call_command('product_readiness', trading=True, owner=customer.username)
        out = io.StringIO()
        with patch('operations.management.commands.product_signal_collector.readiness',
                   return_value=('prepared', 'private-secret')):
            call_command('product_readiness', trading=True, owner=root.username, stdout=out)
        data = json.loads(out.getvalue())
        self.assertEqual(data['collector_prerequisites'], 'prepared')
        self.assertEqual(data['states'], {'Disabled':1})
        self.assertEqual(data['listening'], 0)
        self.assertEqual(data['nowpayments_environment'], 'sandbox')
        self.assertNotIn('private-secret', out.getvalue())
        self.assertNotIn(customer.email, out.getvalue())

    @override_settings(LOCAL_COMPOSE_CONTAINER=True)
    def test_local_report_uses_host_publisher_and_shows_only_known_failure_codes(self):
        from .test_fleet import account
        from .readiness import trading_report
        owner = get_user_model().objects.create_superuser('owner', 'owner@example.test')
        first, second = account(owner, 101), account(owner, 102)
        blocked = dict(state='Needs attention', requested_state='running', execution_connected=False)
        rows = {str(first.pk): dict(blocked, worker_reason='ACCOUNT_TERMINAL_BUILD_CHANGED'),
                str(second.pk): dict(blocked, worker_reason='private-error')}
        with patch('operations.management.commands.product_signal_collector.readiness') as check, \
             patch('operations.account_activity.publisher_snapshot',return_value=({},True,{123})), \
             patch('operations.account_activity.activities',return_value=rows):
            result = trading_report(owner)
        check.assert_not_called()
        self.assertEqual(result['collector_prerequisites'], 'managed_on_local_windows_host')
        self.assertTrue(result['publisher_heartbeat_fresh'])
        self.assertEqual(result['collecting_streams'], 1)
        self.assertEqual(result['requested_running'], 2)
        self.assertEqual(result['listening'], 0)
        self.assertEqual(result['worker_issues'], {'ACCOUNT_TERMINAL_BUILD_CHANGED': 1})
        self.assertNotIn('private-error', str(result))

    @patch('trading.exness_report.read_page')
    def test_partner_check_cli_and_panel_are_read_only_and_owner_scoped(self, read):
        User = get_user_model()
        root = User.objects.create_superuser('owner', 'owner@example.test')
        customer = User.objects.create_user('customer', 'customer@example.test')
        url = '/help/exness/'
        self.client.force_login(customer)
        self.assertNotContains(self.client.get('/help/'), 'Check Exness connection')
        self.assertEqual(self.client.post(url).status_code, 403)
        with self.assertRaises(CommandError):
            call_command('product_readiness', check_exness=True, owner=customer.username)
        self.client.force_login(root)
        self.assertContains(self.client.get('/help/'), 'Check Exness connection')
        self.assertEqual(self.client.get(url).status_code, 405)
        read.assert_not_called()
        uid = str(uuid.uuid4())
        read.return_value = {'totals': {'count': 3}, 'data': [
            {'client_uid': uid, 'client_account': '76543210', 'platform': 'mt5'}]}
        response = self.client.post(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertTrue(response.json()['ok'])
        self.assertNotContains(response, uid)
        self.assertNotContains(response, '76543210')
        read.assert_called_once_with(0, 5, limit=1)
        output = io.StringIO()
        call_command('product_readiness', check_exness=True, owner=root.username, stdout=output)
        self.assertEqual(output.getvalue().strip(), response.json()['detail'])

    @patch('trading.exness_report.read_page')
    def test_empty_report_malformed_report_and_safe_failure_guidance(self, read):
        from trading.exness_report import ReportUnavailable
        from operations.readiness import check_partner_report
        root = get_user_model().objects.create_superuser('owner', 'owner@example.test')
        read.return_value = {'totals': {'count': 0}, 'data': []}
        self.assertIn('has no accounts', check_partner_report(root)['detail'])
        for reply in ({}, {'totals': {'count': 2}, 'data': []},
                      {'totals': {'count': 1}, 'data': [{'client_account': '9999', 'platform': 'mt5', 'client_uid': 'abcd'}]}):
            read.return_value = reply
            self.assertFalse(check_partner_report(root)['ok'])
        for reason, expected in [('authentication','key pair'), ('network','connectivity'),
                                 ('access','permission'), ('rate_limit','Wait'), ('private raw error','unreadable')]:
            read.side_effect = ReportUnavailable(reason)
            with self.assertRaisesMessage(CommandError, expected):
                call_command('product_readiness', check_exness=True, owner=root.username)

    def test_root_only_readiness_and_honest_blockers(self):
        User=get_user_model();customer=User.objects.create_user('customer','customer@example.test');root=User.objects.create_superuser('root','root@example.test')
        self.assertEqual(self.client.get('/api/v1/root/readiness/').status_code,401)
        self.client.force_login(customer);self.assertEqual(self.client.get('/api/v1/root/readiness/').status_code,403)
        self.client.force_login(root);response=self.client.get('/api/v1/root/readiness/')
        self.assertFalse(response.json()['release_ready'])
        self.assertFalse(response.json()['execution_connected'])
        self.assertEqual(response.json()['checks'][0]['status'],'pass')
        self.assertIn('no-store',response['Cache-Control'])
