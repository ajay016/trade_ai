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

    def test_release_check_fails_until_gates_are_implemented(self):
        with patch('operations.management.commands.product_readiness.readiness_report',return_value={'release_ready':False}):
            with self.assertRaises(CommandError):call_command('product_readiness',require_release=True,stdout=io.StringIO())


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class ReadinessAccessTests(TestCase):
    def test_root_only_readiness_and_honest_blockers(self):
        User=get_user_model();customer=User.objects.create_user('customer','customer@example.test');root=User.objects.create_superuser('root','root@example.test')
        self.assertEqual(self.client.get('/api/v1/root/readiness/').status_code,401)
        self.client.force_login(customer);self.assertEqual(self.client.get('/api/v1/root/readiness/').status_code,403)
        self.client.force_login(root);response=self.client.get('/api/v1/root/readiness/')
        self.assertFalse(response.json()['release_ready'])
        self.assertFalse(response.json()['execution_connected'])
        self.assertEqual(response.json()['checks'][0]['status'],'pass')
        self.assertIn('no-store',response['Cache-Control'])
