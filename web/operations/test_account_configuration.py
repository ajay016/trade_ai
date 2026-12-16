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

    @override_settings(NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True)
    def test_resume_renews_expired_exact_policy_once_without_starting_or_sending(self):
        from uuid import uuid4
        from .runtime_controls import control
        from .models import ConfigurationEvent
        row=self.approve(self.prepare(self.stage()))
        # Move only the expiry into the past, preserving a valid historical digest.
        expiry=self.now-timedelta(hours=1)
        row.manifest['expires_at']=expiry.isoformat();row.digest=service.digest(row.manifest);row.save()
        AccountExecutionApproval.objects.filter(pk=self.a.pk).update(expires_at=expiry,manifest_digest=row.digest)
        AccountRuntimeControl.objects.create(account=self.a,desired='running')
        request=uuid4()
        before=dict(row.manifest)
        for _ in range(2):
            event=control(self.user,self.a.pk,'resume',request,'Renew expired permission',source='web',own_account=True)
        successor=AccountConfiguration.objects.get(account=self.a,state='APPROVED')
        self.assertGreater(timezone.datetime.fromisoformat(successor.manifest['expires_at']),self.now)
        self.assertEqual({k:v for k,v in successor.manifest.items() if k!='expires_at'},
                         {k:v for k,v in before.items() if k!='expires_at'})
        self.assertEqual(ConfigurationEvent.objects.filter(action='resume_renew').count(),1)
        self.assertEqual(event.action,'resume')
        self.assertFalse(AccountProcess.objects.filter(state__in=['RUNNING','STARTING']).exists())
        self.assertLessEqual(AccountLease.objects.get(pk=self.a.pk).expires_at,timezone.now())

    @override_settings(NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True)
    def test_expired_resume_rejects_unpaid_revoked_tampered_or_changed_identity(self):
        from uuid import uuid4
        from .runtime_controls import control
        row=self.approve(self.prepare(self.stage()))
        expiry=self.now-timedelta(hours=1)
        row.manifest['expires_at']=expiry.isoformat();row.digest=service.digest(row.manifest);row.save()
        AccountExecutionApproval.objects.filter(pk=self.a.pk).update(expires_at=expiry,manifest_digest=row.digest)
        AccountRuntimeControl.objects.create(account=self.a,desired='running')
        cases=('unpaid','revoked','tampered','identity','key_expired')
        from django.db import transaction
        for case in cases:
            with self.subTest(case=case),transaction.atomic():
                if case=='unpaid':
                    self.sub.trial_end=self.now-timedelta(days=1);self.sub.save()
                elif case=='revoked':AccountExecutionApproval.objects.filter(pk=self.a.pk).update(enabled=False)
                elif case=='tampered':AccountConfiguration.objects.filter(pk=row.pk).update(manifest={**row.manifest,'settings':{'changed':True}})
                elif case=='identity':type(self.a).objects.filter(pk=self.a.pk).update(identity_fingerprint='e'*64)
                else:type(self.key).objects.filter(pk=self.key.pk).update(expires_at=expiry)
                with self.assertRaises(ValidationError):
                    control(self.user,self.a.pk,'resume',uuid4(),'Recovery',source='web',own_account=True)
                self.assertEqual(AccountConfiguration.objects.filter(state='APPROVED').count(),1)
                transaction.set_rollback(True)

    def test_real_permission_renewal_uses_the_same_exact_policy_path_without_orders(self):
        self.a.environment='live';self.a.save()
        self.value['binding']['environment']='live'
        BrokerEnrollment.objects.filter(account=self.a).update(code='LIVE_LOGIN_VERIFIED')
        self.test_resume_renews_expired_exact_policy_once_without_starting_or_sending()

    @override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True)
    def test_owner_cold_start_reissues_exact_expired_manifest_only_for_running_intent(self):
        from .account_supervisor import Supervisor
        self.a.owner=self.root
        self.a.save(update_fields=['owner'])
        row=self.approve(self.prepare(self.stage()))
        expiry=self.now-timedelta(hours=1)
        row.manifest['expires_at']=expiry.isoformat()
        row.digest=service.digest(row.manifest)
        row.save()
        approval=AccountExecutionApproval.objects.get(pk=self.a.pk)
        approval.expires_at=expiry
        approval.manifest_digest=row.digest
        approval.save()
        control=AccountRuntimeControl.objects.create(account=self.a,desired='stopped')
        def inspect(path):
            value=json.loads(path.read_bytes())
            return dict(account_id=str(self.a.pk),settings_digest=value['settings_digest'],
                        identity=value['binding']['identity_fingerprint'],terminal_path=value['binding']['terminal_path'],
                        expires_at=value['expires_at'],key_id=value['key_id'],manifest_digest=service.digest(value))
        supervisor=Supervisor(self.h.pk,self.runtime/'configs',inspector=inspect)
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_EXECUTION_APPROVAL_REQUIRED'):
            supervisor.prepared(self.a.pk,self.h,self.now)
        control.desired='running';control.save()
        path,_=supervisor.prepared(self.a.pk,self.h,self.now)
        approval.refresh_from_db()
        self.assertGreater(approval.expires_at,self.now)
        self.assertEqual(json.loads(path.read_bytes()),{**row.manifest,'expires_at':approval.expires_at.isoformat()})
        self.assertFalse(AccountProcess.objects.filter(account=self.a).exists())

    def test_opt_in_renewal_keeps_settings_and_pins_existing_worker_and_key(self):
        from .approval_renewal import renew_if_delegated
        from .models import BrokerAutomationPreset
        preset=BrokerAutomationPreset.objects.create(template=self.template,server=self.a.server,
            actor=self.root,policy={'sample':'reviewed'},renew_while_active=True)
        row=self.approve(self.prepare(self.stage()))
        approval=AccountExecutionApproval.objects.get(pk=self.a.pk)
        old_expiry=approval.expires_at
        renew_if_delegated(self.a,approval,self.key.worker_id,self.now)
        self.assertEqual(approval.expires_at,old_expiry)
        row.renewal_preset=preset
        row.renewal_policy_digest=service.digest(preset.policy)
        row.save()
        renew_if_delegated(self.a,approval,self.worker,self.now)
        self.assertEqual(approval.expires_at,old_expiry)
        preset.policy={'sample':'changed'};preset.save()
        renew_if_delegated(self.a,approval,self.key.worker_id,self.now)
        self.assertEqual(approval.expires_at,old_expiry)
        preset.policy={'sample':'reviewed'};preset.save()
        renew_if_delegated(self.a,approval,self.key.worker_id,self.now)
        self.assertGreater(approval.expires_at,old_expiry)
        self.assertLessEqual(approval.expires_at,self.key.expires_at)
        path=self.runtime/'configs'/f'{self.a.pk}.{approval.manifest_digest}.json'
        manifest=json.loads(path.read_bytes())
        self.assertEqual(manifest.pop('expires_at'),approval.expires_at.isoformat())
        self.assertEqual(manifest,{k:v for k,v in row.manifest.items() if k!='expires_at'})
        self.assertEqual(AccountConfiguration.objects.filter(state='APPROVED').count(),1)
        renew_if_delegated(self.a,approval,self.key.worker_id,self.now)
        self.assertEqual(AccountConfiguration.objects.count(),2)

    def test_broker_wide_policy_is_owner_scoped_and_contains_no_account_identity(self):
        from .automation import install_broker_policy, PRESET_FIELDS
        policy=dict(version=1,settings={'broker_name':self.a.broker},settings_digest='a'*64,
            providers={'-123':'fxtradingvision_vip'},origin='https://localhost:8443',source_clock='utc',retention_days=30)
        self.assertEqual(set(policy),set(PRESET_FIELDS))
        with self.assertRaises(PermissionDenied):
            install_broker_policy(self.user,self.template.pk,json.dumps(policy))
        with patch('operations.gateway_tls.status',return_value={'origin':policy['origin']}), patch.object(service,'inspect_manifest') as inspect:
            preset=install_broker_policy(self.root,self.template.pk,json.dumps(policy),renew=True)
            inspect.assert_called_once()
            self.assertTrue(preset.renew_while_active)
            self.assertEqual(preset.server,'*')
            self.assertEqual(preset.policy,policy)
            with self.assertRaises(ValidationError):
                install_broker_policy(self.root,self.template.pk,json.dumps(dict(policy,key_id='unexpected')))
        self.assertFalse(AccountExecutionApproval.objects.exists())

    def test_one_reviewed_server_family_keeps_demo_and_real_settings(self):
        from .automation import preset_for
        from .models import BrokerAutomationPreset
        policy = dict(version=1, settings={'broker_name':self.a.broker,'expected_server':'Fixture-Trial14'},
                      settings_digest='a'*64,providers={'-123':'fxtradingvision_vip'},
                      origin='https://localhost:8443',source_clock='utc',retention_days=10)
        preset = BrokerAutomationPreset.objects.create(template=self.template, actor=self.root,
                                                       server='fixture-trial14', policy=policy)
        for environment, server in [('demo','Fixture-Trial17'), ('live','Fixture-Real7')]:
            self.a.environment, self.a.server = environment, server
            self.assertEqual(preset_for(self.a), preset)
        self.a.server = 'Other-Real7'
        with self.assertRaises(ValidationError):
            preset_for(self.a)
        self.assertFalse(AccountExecutionApproval.objects.exists())

    def test_shared_base_publishes_distinct_server_and_default_policies(self):
        from .automation import publish_preset,preset_for
        from .provisioning import import_template
        from .models import BrokerAutomationPreset
        self.a.owner=self.root;self.a.save()
        self.value.update(version=1,providers={'-123':'fxtradingvision_vip'},origin='https://localhost:8443',
                          source_clock='utc',retention_days=30)
        row=self.approve(self.prepare(self.stage()))
        base=import_template(self.root,self.h.pk,'*',self.exe)
        with patch('operations.gateway_tls.status',return_value={'origin':self.value['origin']}),patch.object(service,'inspect_manifest'):
            with self.assertRaises(PermissionDenied):publish_preset(self.user,row,scope='base-default')
            exact=publish_preset(self.root,row,scope='base-server')
            shared=publish_preset(self.root,row,scope='base-default')
        self.assertEqual(exact.template,base)
        self.assertEqual(exact.server,self.a.server.casefold())
        self.assertEqual(shared.server,'*')
        expected=dict(self.value['settings'],broker_name='*',expected_server='*')
        self.assertEqual(shared.policy['settings'],expected)
        self.b.broker='New Company';self.b.server='NewCompany-Demo';self.b.save()
        # Model this account as prepared from the shared installation.
        from .provisioning import prepare
        prepare(self.root,self.b.pk,base.pk)
        self.assertEqual(preset_for(self.b),shared)
        self.assertEqual(BrokerAutomationPreset.objects.count(),2)

    def test_publisher_reload_requests_are_scoped_to_route_changes(self):
        from .managed_host import request_publisher_reload
        path=self.folder/'routes.json'
        marker=path.with_suffix('.reload')
        with patch('operations.managed_host.reviewed_routes',return_value=({'-123':7},{},set(),[])):
            request_publisher_reload(path,{'-123':7},self.now+timedelta(days=1))
            self.assertFalse(marker.exists())
            request_publisher_reload(path,{'-123':8},self.now+timedelta(days=1))
            self.assertTrue(marker.exists())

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

    @override_settings(REMOTE_WORKER_ORIGIN='https://localhost:8443')
    def test_publisher_uses_only_reviewed_streams_and_never_account_scopes(self):
        from .publisher_setup import prepare as prepare_publisher, prepared_publisher
        from worker_gateway.models import Credential
        self.assertEqual(prepared_publisher(), ('waiting_for_routes',None))
        self.value.update(providers={'-123':'fxtradingvision_vip'},origin='https://localhost:8443')
        row=self.prepare(self.stage())
        self.approve(row)
        service.routes(self.root,self.a.pk,row.pk,row.digest)
        with self.assertRaises(PermissionDenied):
            prepare_publisher(self.user,validator=lambda *_:None)
        from .models import LiveSignalRoute
        valid=LiveSignalRoute.objects.get(account=self.a)
        self.assertEqual(prepared_publisher(), ('waiting_for_owner',None))
        with self.settings(REMOTE_WORKER_ORIGIN='https://different.invalid'):
            self.assertEqual(prepared_publisher(), ('gateway_mismatch',None))
        self.assertFalse(Credential.objects.filter(scopes=['signals.publish']).exists())
        LiveSignalRoute.objects.create(account=self.b,stream=valid.stream,enabled=True,actor=self.root)
        for _ in range(2):
            result=prepare_publisher(self.root,validator=lambda *_:None)
            self.assertEqual(result['unavailable_accounts'],[str(self.b.pk)])
            self.assertFalse(result['collector_started'])
            key=Credential.objects.get(pk=result['key_id'])
            self.assertEqual(key.scopes,['signals.publish'])
            self.assertFalse(key.worker.accounts.exists())
        self.assertEqual(Credential.objects.filter(scopes=['signals.publish']).count(),1)
        status,(mapping,prepared_key)=prepared_publisher()
        self.assertEqual(status,'prepared')
        self.assertEqual(mapping,result['routes'])
        self.assertEqual(prepared_key.pk,key.pk)
        key.worker.accounts.add(self.b)
        self.assertEqual(prepared_publisher(),('scope_mismatch',None))
        key.worker.accounts.remove(self.b)
        key.active=False
        key.save(update_fields=['active'])
        self.assertEqual(prepared_publisher(),('waiting_for_owner',None))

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

    def test_failure_is_not_misreported_as_missing_close_history(self):
        row = self.approve(self.prepare(self.stage()))
        for code in ('ACCOUNT_TERMINAL_UNAVAILABLE','ACCOUNT_REMOTE_CHECK_FAILED',
                     'ACCOUNT_TERMINAL_IPC_UNAVAILABLE','P2_DEMO_TERMINAL_ALGO_TRADING_OFF',
                     'ACCOUNT_PRIVATE_TEXT', 'password', None, []):
            with self.subTest(code=code):
                checked=service.reconcile(self.root,self.a.pk,row.pk,runner=lambda *_:{'status':code})
                expected = code if code in ('ACCOUNT_TERMINAL_UNAVAILABLE','ACCOUNT_REMOTE_CHECK_FAILED',
                    'ACCOUNT_TERMINAL_IPC_UNAVAILABLE','P2_DEMO_TERMINAL_ALGO_TRADING_OFF') else 'ACCOUNT_RECONCILIATION_BLOCKED'
                self.assertEqual(checked.code,expected)
                self.assertEqual(checked.recovery_result['failure_code'],expected)
                self.assertEqual(checked.events.latest('pk').code,expected)
        # A claimed success still requires the original full proof.
        result = self.recovery_result()
        del result['close_evidence']
        checked = service.reconcile(self.root,self.a.pk,row.pk,runner=lambda *_:result)
        self.assertEqual(checked.code,'ACCOUNT_CLOSE_RECOVERY_EVIDENCE_REQUIRED')
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a,desired='running').exists())
