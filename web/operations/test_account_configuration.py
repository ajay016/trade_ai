from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import json
from django.test import TestCase,override_settings,Client
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from django.utils import timezone
from worker_gateway.models import Worker
from worker_gateway.security import issue_key
from .test_entry_access import EntryAccessFixtures
from .models import AccountConfiguration,AccountExecutionApproval,AccountLease,AccountProcess,BrokerEnrollment,AccountRuntimeControl
from . import account_configuration as service


@override_settings(WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=')
class AccountConfigurationTests(EntryAccessFixtures,TestCase):
    def setUp(self):
        super().setUp()
        self.runtime=self.folder/'runtime'
        self.override=override_settings(ACCOUNT_RUNTIME_ROOT=self.runtime)
        self.override.enable();self.addCleanup(self.override.disable)
        AccountLease.objects.all().update(expires_at=self.now-timedelta(seconds=1))
        worker=Worker.objects.create(label='Configuration test');worker.accounts.add(self.a)
        self.key,_=issue_key(worker,{'native.authorize','signals.consume','runtime.lease'})
        self.value=dict(version=1,binding=dict(account_id=str(self.a.pk),identity_fingerprint=self.a.identity_fingerprint,
            terminal_path=self.a.terminalpreparation.slot.terminal_path),settings_digest='d'*64,
            settings=dict(broker_name=self.a.broker,expected_server=self.a.server),
            workspace=str(self.runtime/'workspaces'),expires_at=(self.now+timedelta(hours=1)).isoformat(),key_id=str(self.key.pk))

    def stage(self):return service.stage(self.root,self.a.pk,json.dumps(self.value),inspector=lambda value:None)
    def prepare(self,row,**kwargs):
        result=dict(status='ACCOUNT_PREPARED_NO_ORDERS',account_id=str(self.a.pk),settings_digest='d'*64,account_key='a'*64,orders_sent=0)
        return service.prepare(self.root,self.a.pk,row.pk,runner=kwargs.get('runner',lambda value,secret:result))
    def approve(self,row):return service.approve(self.root,self.a.pk,row.pk,row.digest)

    def test_reviewed_live_routes_are_idempotent_and_do_not_arm_trading(self):
        from .models import LiveSignalRoute,LiveSignalRouteChange,SignalRoute
        self.value['providers']={'-123':'fxtradingvision_vip'}
        row=self.prepare(self.stage())
        with self.assertRaises(ValidationError):
            service.routes(self.root,self.a.pk,row.pk,'wrong')
        for _ in range(2):
            result=service.routes(self.root,self.a.pk,row.pk,row.digest)
            self.assertEqual(result['orders_sent'],0)
        self.assertEqual(LiveSignalRoute.objects.filter(account=self.a,enabled=True).count(),1)
        self.assertEqual(LiveSignalRouteChange.objects.count(),1)
        self.assertFalse(SignalRoute.objects.exists())
        self.assertFalse(AccountExecutionApproval.objects.exists())

    def test_publisher_uses_only_reviewed_streams_and_never_account_scopes(self):
        from .publisher_setup import prepare as prepare_publisher
        from worker_gateway.models import Credential
        self.value.update(providers={'-123':'fxtradingvision_vip'},origin='https://localhost:8443')
        row=self.prepare(self.stage())
        self.approve(row)
        service.routes(self.root,self.a.pk,row.pk,row.digest)
        with self.assertRaises(PermissionDenied):
            prepare_publisher(self.user,validator=lambda *_:None)
        for _ in range(2):
            result=prepare_publisher(self.root,validator=lambda *_:None)
            self.assertFalse(result['collector_started'])
            key=Credential.objects.get(pk=result['key_id'])
            self.assertEqual(key.scopes,['signals.publish'])
            self.assertFalse(key.worker.accounts.exists())
        self.assertEqual(Credential.objects.filter(scopes=['signals.publish']).count(),1)

    def test_full_review_prepare_approve_export_revoke_no_start(self):
        row=self.stage();self.assertEqual(self.stage().pk,row.pk)
        self.assertFalse(AccountExecutionApproval.objects.exists())
        row=self.prepare(row);self.assertEqual(row.state,'PREPARED')
        row=self.approve(row);self.assertEqual(row.state,'APPROVED')
        approval=AccountExecutionApproval.objects.get();self.assertEqual(approval.manifest_digest,row.digest)
        path=service.export(self.root,self.a.pk,row.pk)
        self.assertEqual(json.loads(path.read_bytes()),self.value)
        self.assertFalse(AccountRuntimeControl.objects.exists());self.assertFalse(AccountProcess.objects.exists())
        self.assertEqual(call_command('product_account_configuration','list',owner='operator',account=str(self.a.pk),stdout=StringIO()),None)
        service.revoke(self.root,self.a.pk,row.pk);approval.refresh_from_db();self.assertFalse(approval.enabled)
        with self.assertRaisesMessage(ValidationError,'APPROVAL_REQUIRED'):service.export(self.root,self.a.pk,row.pk)

    def test_schema_validator_and_duplicate_json_never_bypassed(self):
        with patch('operations.account_configuration.inspect_config',side_effect=ValidationError('ACCOUNT_CONFIG_UNAVAILABLE')):
            with self.assertRaises(ValidationError):service.stage(self.root,self.a.pk,json.dumps(self.value))
        self.assertFalse(AccountConfiguration.objects.exists())
        for raw in ('{"x":1,"x":2}','NaN','x'*32769):
            with self.assertRaises(ValidationError):service.parse(raw)

    def test_wrong_account_path_identity_workspace_key_and_expiry(self):
        original=json.dumps(self.value)
        changes=[('workspace',str(self.folder/'other')),('key_id','not-uuid'),('expires_at',self.now.isoformat())]
        for key,value in changes:
            self.value=json.loads(original);self.value[key]=value
            with self.subTest(key=key),self.assertRaises(ValidationError):self.stage()
        for key,value in [('account_id',str(self.b.pk)),('identity_fingerprint','0'*64),('terminal_path','C:/wrong.exe')]:
            self.value=json.loads(original);self.value['binding'][key]=value
            with self.subTest(key=key),self.assertRaises(ValidationError):self.stage()

    def test_customer_and_cross_account_cannot_prepare(self):
        with self.assertRaises(PermissionDenied):service.stage(self.user,self.a.pk,json.dumps(self.value))
        row=self.stage()
        with self.assertRaises(AccountConfiguration.DoesNotExist):service.prepare(self.root,self.b.pk,row.pk)

    def test_active_lease_or_process_prevents_check(self):
        row=self.stage();AccountLease.objects.all().update(expires_at=self.now+timedelta(minutes=1))
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_MUST_BE_STOPPED'):self.prepare(row)
        AccountLease.objects.all().update(expires_at=self.now-timedelta(seconds=1))
        from uuid import uuid4
        for state in ['STARTING','RUNNING','STOPPING','UNKNOWN','ORPHANED']:
            AccountProcess.objects.update_or_create(account=self.a,defaults=dict(host=self.h,supervisor=uuid4(),revision=1,state=state,code='TEST'))
            with self.subTest(state=state),self.assertRaisesMessage(ValidationError,'ACCOUNT_MUST_BE_STOPPED'):self.prepare(row)

    def test_failure_and_untrusted_result_never_approve(self):
        row=self.stage()
        for runner in [lambda *a: {},lambda *a: dict(status='ACCOUNT_PREPARED_NO_ORDERS',orders_sent=True),lambda *a:1/0]:
            row=self.prepare(row,runner=runner);self.assertEqual(row.state,'FAILED')
            with self.assertRaisesMessage(ValidationError,'FRESH_PREPARATION_REQUIRED'):self.approve(row)

    def test_busy_check_then_late_result_and_revoke_are_fenced(self):
        row=self.stage()
        def during(*args):
            with self.assertRaisesMessage(ValidationError,'ACCOUNT_PREPARATION_BUSY'):self.prepare(row)
            service.revoke(self.root,self.a.pk,row.pk)
            return dict(status='ACCOUNT_PREPARED_NO_ORDERS',account_id=str(self.a.pk),settings_digest='d'*64,account_key='a'*64,orders_sent=0)
        with self.assertRaisesMessage(ValidationError,'PREPARATION_RESULT_EXPIRED'):self.prepare(row,runner=during)
        row.refresh_from_db();self.assertEqual(row.state,'REVOKED')

    def test_prepare_and_manifest_changes_invalidate_review(self):
        row=self.prepare(self.stage())
        with self.assertRaisesMessage(ValidationError,'REVIEWED_CONFIGURATION_REQUIRED'):
            service.approve(self.root,self.a.pk,row.pk,'e'*64)
        AccountConfiguration.objects.filter(pk=row.pk).update(prepared_at=self.now-timedelta(minutes=6))
        with self.assertRaisesMessage(ValidationError,'FRESH_PREPARATION_REQUIRED'):self.approve(row)
        AccountConfiguration.objects.filter(pk=row.pk).update(manifest=dict(row.manifest,providers={'1':'changed'}))
        with self.assertRaisesMessage(ValidationError,'CONFIGURATION_CHANGED'):self.approve(row)

    def test_changed_enrollment_and_revoked_credential_block_approval(self):
        from uuid import uuid4
        row=self.prepare(self.stage());self.key.active=False;self.key.save()
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_CONFIG_BINDING_INVALID'):self.approve(row)
        self.key.active=True;self.key.save()
        BrokerEnrollment.objects.filter(account=self.a).update(version=uuid4())
        with self.assertRaisesMessage(ValidationError,'CONFIGURATION_ENROLLMENT_CHANGED'):self.approve(row)

    def test_ui_owner_scope_csrf_and_actions_use_service(self):
        url=f'/controllers/accounts/{self.a.pk}/configuration/'
        self.client.force_login(self.user);self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.root);self.assertEqual(self.client.get(url).status_code,200)
        row=self.stage()
        with patch('operations.account_configuration.read_only_prepare') as call:
            self.assertEqual(self.client.post(url,dict(action='approve',configuration=row.pk,reviewed_digest=row.digest)).status_code,200)
            call.assert_not_called()
        secure=Client(enforce_csrf_checks=True);secure.force_login(self.root)
        self.assertEqual(secure.post(url,dict(action='revoke',configuration=row.pk)).status_code,403)

    def test_prepare_subprocess_credentials_not_arguments_or_errors(self):
        with patch('operations.account_configuration.subprocess.run') as run:
            run.return_value.returncode=1;run.return_value.stdout='private details'
            with self.assertRaisesMessage(ValidationError,'ACCOUNT_PREPARE_FAILED_CHECK_TERMINAL'):
                service.read_only_prepare(self.value,'private-transport')
            self.assertNotIn('private-transport',' '.join(run.call_args.args[0]))
            self.assertIn('private-transport',run.call_args.kwargs['input'])
            self.assertEqual(run.call_args.kwargs['timeout'],30)

    def recovery_result(self):
        return dict(status='ACCOUNT_RECONCILED_START_SEPARATELY',account_id=str(self.a.pk),
            settings_digest='d'*64,account_key='a'*64,orders_sent=0,open_position_count=2,pending_order_count=0,
            close_evidence=[],close_unresolved=0)

    def test_recovery_retires_orphan_only_after_read_only_proof_and_leaves_stopped(self):
        from uuid import uuid4
        row=self.approve(self.prepare(self.stage()))
        AccountProcess.objects.create(account=self.a,host=self.h,supervisor=uuid4(),revision=1,state='ORPHANED',code='TEST',pid=123)
        row=service.reconcile(self.root,self.a.pk,row.pk,runner=lambda *a:self.recovery_result())
        self.assertEqual(row.recovery_result['open_position_count'],2)
        process=AccountProcess.objects.get(account=self.a);self.assertEqual(process.state,'RECONCILED');self.assertIsNone(process.pid)
        self.assertFalse(AccountRuntimeControl.objects.filter(desired='running').exists())

    def test_failed_or_wrong_identity_recovery_cannot_retire_process(self):
        from uuid import uuid4
        row=self.approve(self.prepare(self.stage()))
        AccountProcess.objects.create(account=self.a,host=self.h,supervisor=uuid4(),revision=1,state='ORPHANED',code='TEST')
        for bad in [dict(self.recovery_result(),account_id=str(self.b.pk)),{},dict(self.recovery_result(),orders_sent=1)]:
            row=service.reconcile(self.root,self.a.pk,row.pk,runner=lambda *a:bad)
            self.assertEqual(row.recovery_result['status'],'ACCOUNT_RECONCILIATION_BLOCKED')
            self.assertEqual(AccountProcess.objects.get(account=self.a).state,'ORPHANED')

    def test_recovery_needs_stopped_state_expired_lease_and_current_approval(self):
        row=self.approve(self.prepare(self.stage()))
        AccountRuntimeControl.objects.create(account=self.a,desired='running')
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_MUST_BE_STOPPED'):
            service.reconcile(self.root,self.a.pk,row.pk,runner=lambda *a:self.fail('must not invoke'))
        AccountRuntimeControl.objects.update(desired='stopped')
        AccountLease.objects.all().update(expires_at=self.now+timedelta(minutes=1))
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_MUST_BE_STOPPED'):
            service.reconcile(self.root,self.a.pk,row.pk,runner=lambda *a:self.fail('must not invoke'))

    def test_start_cannot_race_in_progress_read_only_check(self):
        from uuid import uuid4
        from .runtime_controls import control
        row=self.stage()
        AccountConfiguration.objects.filter(pk=row.pk).update(check_until=self.now+timedelta(seconds=30))
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_PREPARATION_BUSY'):
            control(self.root,self.a.pk,'start',uuid4(),'Concurrent start',source='cli')

    def test_recovery_preserves_actionable_code_without_private_exception(self):
        row=self.approve(self.prepare(self.stage()))
        for error,expected in [(ValidationError('P2_MANAGEMENT_UNCONFIRMED'),'P2_MANAGEMENT_UNCONFIRMED'),
                               (RuntimeError('private broker password'),'ACCOUNT_RECONCILIATION_BLOCKED')]:
            def runner(*args):raise error
            checked=service.reconcile(self.root,self.a.pk,row.pk,runner=runner)
            self.assertEqual(checked.recovery_result['failure_code'],expected)
            self.assertNotIn('password',json.dumps(checked.recovery_result))
