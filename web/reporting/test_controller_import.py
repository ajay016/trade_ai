from datetime import timedelta
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.utils import timezone
from .controller_import import collect, import_workspace
from .models import ControllerEvidence


def fixture(root, at=None):
    at = at or timezone.now()-timedelta(seconds=3)
    files = {
        'reports/demo_controller.json': {'state':'FAILED','mode':'HALTED','heartbeat_at':at.isoformat(),
            'last_error':'P2_MANAGEMENT_EXPIRED','orders_enabled':False,'password':'NEVER_COPY'},
        'reports/demo_restart.json': {'checked_at':(at-timedelta(hours=1)).isoformat(),
            'status':'P2_DEMO_RESTART_CHECK_PASSED','balance_usd':'PRIVATE_BALANCE'},
        'demo/owner_demo/engine.json': {'halted':True,'halt_reason':'P2_MANAGEMENT_EXPIRED','signals':{'secret':'NEVER_COPY'}},
    }
    for name,value in files.items():
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value),encoding='utf-8')
    path=root/'logs/errors-1.jsonl';path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({'at':at.isoformat(),'operation':'demo_controller','error_type':'ValueError',
        'code_locations':['trading_app/p2/demo/controller.py:123','C:/private/password.txt','trading_app/../secret.py:1'],
        'message':'NEVER_COPY','os_error_number':5})+'\n',encoding='utf-8')
    return at


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class ControllerImportTests(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.at=fixture(self.root)
        self.owner=get_user_model().objects.create_superuser('root','root@example.test')
        self.customer=get_user_model().objects.create_user('customer')

    def read(self,path='/api/v1/root/controller-evidence/'):
        self.client.force_login(self.owner)
        return self.client.get(path)

    def test_full_import_separates_sources_and_replay(self):
        result=import_workspace(self.owner,self.root)
        self.assertEqual(result['new_rows'],4);self.assertEqual(result['orders_sent'],0)
        self.assertFalse(result['controller_changed'])
        self.assertEqual(import_workspace(self.owner,self.root)['new_rows'],0)
        response=self.read().json()
        self.assertEqual(response['summary'],'reported failure')
        self.assertEqual(response['last_recovery']['result'],'P2_DEMO_RESTART_CHECK_PASSED')
        self.assertEqual(response['last_status']['reason'],'P2_MANAGEMENT_EXPIRED')
        self.assertFalse(response['controls_enabled'])

    def test_source_files_not_written(self):
        before={p.relative_to(self.root):p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        import_workspace(self.owner,self.root)
        self.assertEqual(before,{p.relative_to(self.root):p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_privacy_and_path_allowlist(self):
        import_workspace(self.owner,self.root);text=self.read().content.decode()
        for value in ['NEVER_COPY','PRIVATE_BALANCE','private/password','../secret']:self.assertNotIn(value,text)
        self.assertIn('controller.py:123',text)

    def test_only_owner_can_import_or_read(self):
        with self.assertRaises(ValidationError):import_workspace(self.customer,self.root)
        import_workspace(self.owner,self.root)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/api/v1/root/controller-evidence/').status_code,403)
        self.assertEqual(self.client.get('/controllers/').status_code,403)
        other=get_user_model().objects.create_superuser('root2','root2@example.test')
        self.client.force_login(other)
        self.assertEqual(self.client.get('/api/v1/root/controller-evidence/').json()['count'],0)
        self.client.logout();self.assertEqual(self.client.get('/api/v1/root/controller-evidence/').status_code,401)
        self.owner.is_active=False;self.owner.save()
        with self.assertRaises(ValidationError):import_workspace(self.owner,self.root)

    def test_stale_and_missing_not_running(self):
        self.assertTrue(self.read().json()['stale'])
        fixture(self.root,timezone.now()-timedelta(days=1));import_workspace(self.owner,self.root)
        data=self.read().json();self.assertTrue(data['stale']);self.assertEqual(data['summary'],'unknown')
        self.assertEqual(data['last_status']['state'],'FAILED')

    def test_recovery_never_overwrites_status(self):
        import_workspace(self.owner,self.root)
        p=self.root/'reports/demo_restart.json';p.write_text(json.dumps({'checked_at':timezone.now().isoformat(),'status':'P2_DEMO_RESTART_CHECK_PASSED'}))
        import_workspace(self.owner,self.root)
        self.assertEqual(self.read().json()['summary'],'reported failure')

    def test_late_status_does_not_replace_newer(self):
        import_workspace(self.owner,self.root)
        fixture(self.root,self.at-timedelta(days=1));import_workspace(self.owner,self.root)
        self.assertEqual(self.read().json()['last_status']['occurred_at'],self.at.isoformat())

    def test_partial_log_tail_deferred_then_imported(self):
        p=self.root/'logs/errors-1.jsonl'
        data={'at':self.at.isoformat(),'operation':'demo_command','error_type':'OSError'}
        with p.open('a') as f:f.write(json.dumps(data))
        result=import_workspace(self.owner,self.root)
        self.assertIn('INCOMPLETE_LOG_TAIL',result['warnings']);self.assertEqual(result['new_rows'],4)
        with p.open('a') as f:f.write('\n')
        self.assertEqual(import_workspace(self.owner,self.root)['new_rows'],1)

    def test_malformed_complete_row_rolls_back(self):
        with (self.root/'logs/errors-1.jsonl').open('a') as f:f.write('{bad json}\n')
        with self.assertRaises(ValidationError):import_workspace(self.owner,self.root)
        self.assertEqual(ControllerEvidence.objects.count(),0)

    def test_missing_sources_are_visible(self):
        (self.root/'reports/demo_controller.json').unlink()
        result=import_workspace(self.owner,self.root)
        self.assertIn('MISSING_STATUS',result['warnings']);self.assertIsNone(self.read().json()['last_status'])

    def test_future_naive_and_duplicate_keys_rejected(self):
        p=self.root/'reports/demo_controller.json'
        for when in [(timezone.now()+timedelta(days=1)).isoformat(),'2026-01-01T00:00:00']:
            data={'heartbeat_at':when};p.write_text(json.dumps(data))
            with self.assertRaises(ValidationError):import_workspace(self.owner,self.root)
        p.write_text('{"state":"FAILED","state":"RUNNING"}')
        with self.assertRaises(ValidationError):import_workspace(self.owner,self.root)
        self.assertEqual(ControllerEvidence.objects.count(),0)

    def test_bounds_fail_without_partial_import(self):
        with patch('reporting.controller_import.MAX_BYTES',1):
            with self.assertRaises(ValidationError):import_workspace(self.owner,self.root)
        with patch('reporting.controller_import.MAX_ROWS',0):
            with self.assertRaises(ValidationError):import_workspace(self.owner,self.root)
        self.assertEqual(ControllerEvidence.objects.count(),0)

    def test_shared_noncontroller_logs_excluded_and_rotation_deduplicated(self):
        p=self.root/'logs/errors-1.jsonl';(self.root/'logs/errors-1.previous.jsonl').write_bytes(p.read_bytes())
        with p.open('a') as f:f.write(json.dumps({'at':self.at.isoformat(),'operation':'ml_training','error_type':'Error'})+'\n')
        self.assertEqual(import_workspace(self.owner,self.root)['new_rows'],4)

    def test_changed_source_read_refused(self):
        real=Path.open
        def changing(path,*args,**kwargs):
            if path == self.root/'reports/demo_controller.json' and args == ('rb',):
                with real(path,'ab') as f:f.write(b' ')
            return real(path,*args,**kwargs)
        with patch.object(Path,'open',changing):
            with self.assertRaisesMessage(ValidationError,'changed during read'):import_workspace(self.owner,self.root)
        self.assertEqual(ControllerEvidence.objects.count(),0)

    def test_pagination_and_append_only(self):
        import_workspace(self.owner,self.root)
        obj=ControllerEvidence.objects.first()
        with self.assertRaises(ValidationError):obj.save()
        with self.assertRaises(ValidationError):obj.delete()
        self.assertEqual(self.read('/api/v1/root/controller-evidence/?offset=-1').status_code,400)
        self.assertEqual(self.read('/api/v1/root/controller-evidence/?offset=100').json()['events'],[])

    def test_command_does_not_import_runtime(self):
        output=StringIO()
        with patch('reporting.management.commands.product_controller_collect.import_workspace', wraps=lambda owner,root:import_workspace(owner,self.root)):
            call_command('product_controller_collect',owner='root',stdout=output)
        self.assertEqual(json.loads(output.getvalue())['new_rows'],4)
        with self.assertRaises(CommandError):call_command('product_controller_collect',owner='missing')
        import ast
        source=Path(__file__).with_name('controller_import.py').read_text()
        modules=[node.module for node in ast.walk(ast.parse(source)) if isinstance(node,ast.ImportFrom)]
        self.assertFalse(any(m and ('trading_app' in m or 'MetaTrader' in m) for m in modules))
