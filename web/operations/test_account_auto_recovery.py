import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from datetime import timedelta
from unittest.mock import Mock,patch
from django.test import TestCase,override_settings
from django.core.exceptions import ValidationError
from .test_native_authorization import NativeAuthorizationFixtures
from .models import AccountProcess
from .account_configuration import digest
from .account_auto_recovery import recoverable_exit,reconcile


class AutomaticRecoveryTests(NativeAuthorizationFixtures,TestCase):
    def setUp(self):
        super().setUp();self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.config=override_settings(ACCOUNT_RUNTIME_ROOT=self.folder);self.config.enable();self.addCleanup(self.config.disable)
        self.workspace=self.folder/'workspaces'/str(self.a.pk);self.workspace.mkdir(parents=True)
        self.row=AccountProcess.objects.create(account=self.a,host=self.h,supervisor=uuid4(),revision=1,
            state='EXITED',code='PROCESS_EXIT_REVIEW_REQUIRED',exit_code=1)
        self.value=dict(state='FAILED',last_error='PRODUCT_GRANT_UNAVAILABLE',account_id=str(self.a.pk),epoch=3,
                        heartbeat_at=self.now.isoformat())
        self.manifest={'fixture':'not broker credentials'};self.path=self.folder/'manifest.json'
        self.path.write_text(json.dumps(self.manifest))
        self.approval.manifest_digest=digest(self.manifest);self.approval.save()
        self.proof=dict(status='ACCOUNT_RECONCILED_START_SEPARATELY',account_id=str(self.a.pk),
            account_key=self.approval.account_key,settings_digest=self.approval.settings_digest,orders_sent=0,
            open_position_count=2,pending_order_count=0,close_evidence=[],close_unresolved=0)
    def report(self,**changes):
        (self.workspace/'runtime.json').write_text(json.dumps(dict(self.value,**changes)))
    def test_recovery_requires_exact_fresh_runtime_failure_and_current_epoch(self):
        self.report();self.assertTrue(recoverable_exit(self.row,self.now))
        for change in (dict(state='RUNNING'),dict(last_error='P2_DEMO_RECONCILIATION_REQUIRED'),dict(epoch=2),
            dict(account_id=str(self.b.pk)),dict(heartbeat_at=(self.now-timedelta(minutes=2)).isoformat())):
            self.report(**change);self.assertFalse(recoverable_exit(self.row,self.now))
        self.report();self.row.recovery_attempts=3;self.assertFalse(recoverable_exit(self.row,self.now))
        self.row.recovery_attempts=0;self.row.exit_code=0;self.assertFalse(recoverable_exit(self.row,self.now))
    def test_confirmed_worker_exit_with_recent_healthy_report_allows_read_only_check(self):
        self.report(state='RUNNING',last_error=None)
        self.assertTrue(recoverable_exit(self.row,self.now))
        self.report(state='RUNNING',last_error=None,epoch=2)
        self.assertFalse(recoverable_exit(self.row,self.now))

    def test_health_for_budget_reset_requires_fresh_lease_and_exact_runtime_identity(self):
        from .account_auto_recovery import healthy_runtime
        from .models import AccountLease
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now+timedelta(seconds=30))
        self.report(state='RUNNING',last_error=None)
        self.assertTrue(healthy_runtime(self.row,self.now))
        self.report(state='RUNNING',last_error=None,heartbeat_at=(self.now+timedelta(milliseconds=10)).isoformat())
        with patch('operations.account_auto_recovery.timezone.now',return_value=self.now+timedelta(milliseconds=20)):
            self.assertTrue(healthy_runtime(self.row,self.now))
        for change in (dict(epoch=2),dict(account_id=str(self.b.pk)),dict(state='FAILED'),
                       dict(last_error='PRODUCT_GRANT_UNAVAILABLE'),dict(heartbeat_at=(self.now-timedelta(minutes=1)).isoformat())):
            values=dict(state='RUNNING',last_error=None);values.update(change);self.report(**values)
            self.assertFalse(healthy_runtime(self.row,self.now))
        self.report(state='RUNNING',last_error=None)
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now)
        self.assertFalse(healthy_runtime(self.row,self.now))

    def test_missing_invalid_or_secret_exception_text_cannot_authorize(self):
        self.assertFalse(recoverable_exit(self.row,self.now))
        (self.workspace/'runtime.json').write_text('[]')
        self.assertFalse(recoverable_exit(self.row,self.now))
        self.report(last_error='private connection details');self.assertFalse(recoverable_exit(self.row,self.now))

    def test_exit_reason_is_exact_account_epoch_safe_code_and_close_report_specific(self):
        from .account_auto_recovery import exit_reason
        self.report(last_error='OWNER_CLOSE_HISTORY_INVALID')
        self.assertEqual(exit_reason(self.row,self.now),'OWNER_CLOSE_HISTORY_INVALID')
        for change in (dict(last_error='private password here'),dict(epoch=2),dict(account_id=str(self.b.pk))):
            self.report(**change);self.assertEqual(exit_reason(self.row,self.now),'PROCESS_EXIT_REVIEW_REQUIRED')
        self.row.mode='close_all';self.report(last_error='OWNER_CLOSE_HISTORY_INVALID')
        self.assertEqual(exit_reason(self.row,self.now),'PROCESS_EXIT_REVIEW_REQUIRED')
        (self.workspace/'close_runtime.json').write_text(json.dumps(dict(self.value,last_error='OWNER_CLOSE_HISTORY_INVALID')))
        self.assertEqual(exit_reason(self.row,self.now),'OWNER_CLOSE_HISTORY_INVALID')
    def test_readonly_reconciliation_proof_exact_account_and_no_orders(self):
        runner=Mock(return_value=self.proof)
        result=reconcile(self.a.pk,self.path,'fixture-transport',runner=runner)
        self.assertEqual(result['open_position_count'],2)
        self.assertEqual(runner.call_args.args[0],'reconcile')
        for malformed in (None, [], 'ok'):
            runner.return_value = malformed
            with self.assertRaisesMessage(ValidationError, 'RECOVERY_BROKER_PROOF_INVALID'):
                reconcile(self.a.pk,self.path,'fixture',runner=runner)
        for changes in (dict(account_id=str(self.b.pk)),dict(orders_sent=1),dict(account_key='d'*64),dict(open_position_count=True)):
            runner.return_value=dict(self.proof,**changes)
            with self.assertRaises(ValidationError):reconcile(self.a.pk,self.path,'fixture',runner=runner)
    def test_uncertain_owner_close_and_changed_manifest_prevent_reconciliation(self):
        runner=Mock(return_value=dict(self.proof,close_unresolved=1))
        with self.assertRaises(ValidationError):reconcile(self.a.pk,self.path,'fixture',runner=runner)
        runner.return_value=self.proof
        reconcile(self.a.pk,self.path,'fixture',runner=runner)
        self.path.write_text('{}')
        with self.assertRaises(ValidationError):reconcile(self.a.pk,self.path,'fixture',runner=runner)

    def test_default_recovery_restores_terminal_before_proof_and_refreshes_observer(self):
        calls=[]
        with patch('operations.terminal_activation.prepare_terminal',side_effect=lambda *a,**k:calls.append(('terminal',k))), \
             patch('operations.account_configuration.read_only_command',side_effect=lambda *a:(calls.append(('proof',a[0])) or self.proof)), \
             patch('operations.fleet.request_recheck',side_effect=lambda *a,**k:calls.append(('observer',k))):
            reconcile(self.a.pk,self.path,'fixture')
        self.assertEqual(calls,[('terminal',{'recovery':True}),('proof','reconcile'),('observer',{'allow_inflight':True})])

    def test_failed_terminal_restore_never_reconciles_or_refreshes_evidence(self):
        with patch('operations.terminal_activation.prepare_terminal',side_effect=ValidationError('ACCOUNT_CONFIG_BINDING_INVALID')), \
             patch('operations.account_configuration.read_only_command') as read, \
             patch('operations.fleet.request_recheck') as refresh:
            with self.assertRaises(ValidationError):reconcile(self.a.pk,self.path,'fixture')
        read.assert_not_called();refresh.assert_not_called()

    def test_outer_terminal_timeout_remains_retryable_without_reconciliation_or_secret_output(self):
        import subprocess
        from .models import AccountLease,BrokerEnrollment
        from .terminal_activation import prepare_terminal
        manifest={'settings_digest':self.approval.settings_digest}
        self.approval.manifest_digest=digest(manifest);self.approval.save()
        slot=self.approval.slot;slot.terminal_path=str(self.folder/'terminal64.exe');slot.save()
        enrollment=BrokerEnrollment.objects.get(pk=self.a.pk)
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now)
        for error,expected in ((subprocess.TimeoutExpired('private-command',95,output='secret'),
                                'ACCOUNT_TERMINAL_PROBE_TIMEOUT'),
                               (OSError('private-path'),'ACCOUNT_TERMINAL_PREPARATION_UNCONFIRMED')):
            with self.subTest(error=type(error).__name__),override_settings(MT5_INSTALL_ROOT=self.folder), \
                 patch('operations.account_configuration.binding',return_value=(enrollment,slot,None,None)), \
                 patch('operations.terminal_activation.AccountConfiguration.objects') as configs, \
                 patch('operations.terminal_activation.subprocess.run',side_effect=error) as run:
                configs.filter.return_value.exists.return_value=True
                with self.assertRaisesMessage(ValidationError,expected) as raised:
                    prepare_terminal(self.a.pk,manifest,recovery=True)
                self.assertNotIn('private',str(raised.exception));self.assertNotIn('secret',str(raised.exception))
                payload=json.loads(run.call_args.kwargs['input'])
                self.assertTrue(payload['recovery']);self.assertEqual(payload['account'],str(self.a.pk))
                self.assertEqual(run.call_args.kwargs['timeout'],95)

    def test_inflight_observer_lease_is_preserved_when_recovery_requests_freshness(self):
        from .models import AccountWorker
        from .fleet import request_recheck
        worker=AccountWorker.objects.get(pk=self.a.pk)
        worker.lease_until=self.now+timedelta(minutes=1);worker.save()
        before=(worker.state,worker.code,worker.lease_until,worker.last_success_at)
        result=request_recheck(self.a.pk,allow_inflight=True)
        self.assertEqual((result.state,result.code,result.lease_until,result.last_success_at),before)
        with self.assertRaises(ValidationError):request_recheck(self.a.pk)
