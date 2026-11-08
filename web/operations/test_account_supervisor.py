from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4
from django.test import TestCase,TransactionTestCase,override_settings
from django.utils import timezone
from django.core.exceptions import ValidationError
from worker_gateway.models import Worker
from worker_gateway.security import issue_key
from .test_native_authorization import NativeAuthorizationFixtures
from .models import AccountProcess,AccountRuntimeControl,AccountLease
from .account_supervisor import Supervisor,private_env,launch,host_lock
from .runtime_controls import control,status


class Child:
    pid=123456
    result=None
    def poll(self):return self.result


@override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True,
    WORKER_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=',REQUIRE_ROOT_MFA=False)
class AccountSupervisorTests(NativeAuthorizationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.host=self.approval.slot.host;self.host.capacity=3;self.host.concurrency=2;self.host.save()
        self.approval.manifest_digest='f'*64;self.approval.save()
        self.worker_record=Worker.objects.create(label='Dedicated synthetic account')
        self.worker_record.accounts.add(self.a)
        self.key,self.secret=issue_key(self.worker_record,{'native.authorize','signals.consume','runtime.lease'})
        self.config=dict(account_id=str(self.a.pk),settings_digest=self.approval.settings_digest,manifest_digest='f'*64,
            identity=self.approval.identity_fingerprint,terminal_path=self.approval.terminal_path,
            expires_at=(self.now+timedelta(minutes=4)).isoformat(),key_id=str(self.key.pk))
        self.child=Child();self.launched=[]
        def launcher(path,secret):self.launched.append((path,secret));return self.child
        self.supervisor=Supervisor(self.host.pk,Path(self.temp.name),inspector=lambda path:self.config,launcher=launcher)
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now)

    def request(self,action):
        return control(self.root,self.a.pk,action,uuid4(),'Synthetic process test',source='cli')

    def test_start_once_and_actual_handle_observed_without_readiness_claim(self):
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),1)
        result=status(self.root,self.a.pk)
        self.assertEqual(result['process']['state'],'RUNNING')
        self.assertTrue(result['process']['observation_fresh'])
        self.assertFalse(result['lease_active'])
        self.assertEqual(self.launched[0][1],self.secret)

    def test_close_only_uses_distinct_process_and_never_restarts_normal_trading(self):
        from .close_all import request
        self.request('stop');batch,_=request(self.root,uuid4(),'Emergency fixture',confirmed=True)
        command=batch.commands.get(account=self.a)
        closed=[]
        self.supervisor.close_launcher=lambda path,secret,cid:(closed.append(cid) or self.child)
        with override_settings(LIVE_SIGNALS_ENABLED=False):
            self.request('close_only');self.supervisor.step();self.supervisor.step()
        self.assertEqual(closed,[command.pk]);self.assertEqual(self.launched,[])
        self.assertEqual(AccountProcess.objects.get().mode,'close_all')
        self.child.result=0;self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(closed),1);self.assertEqual(self.launched,[])
        self.assertEqual(AccountRuntimeControl.objects.get(pk=self.a.pk).desired,'close_only')

    def test_close_only_stop_waits_for_owned_child_and_preserves_unknown_process(self):
        from .close_all import request
        self.request('stop');request(self.root,uuid4(),'Emergency fixture',confirmed=True)
        self.supervisor.close_launcher=lambda *args:self.child
        self.request('close_only');self.supervisor.step()
        self.request('stop');self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'STOPPING')
        self.supervisor.children.clear();self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'ORPHANED')

    def test_gateway_exit_backoff_readonly_proof_then_bounded_respawn(self):
        from unittest.mock import Mock
        self.supervisor.recovery=Mock()
        with patch('operations.account_auto_recovery.recoverable_exit',side_effect=lambda row,now:row.recovery_attempts<3):
            self.supervisor.step()
            for attempt in range(3):
                self.child.result=1;self.supervisor.step()
                self.assertEqual(AccountProcess.objects.get().state,'RECOVER_WAIT')
                self.supervisor.step();self.assertEqual(len(self.launched),attempt+1)
                AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
                self.child.result=None;self.supervisor.step()
                self.assertEqual(len(self.launched),attempt+2)
                self.assertEqual(AccountProcess.objects.get().recovery_attempts,attempt+1)
            self.child.result=1;self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),4)
        self.assertEqual(self.supervisor.recovery.call_count,3)
        self.assertEqual(AccountProcess.objects.get().state,'EXITED')

    def test_gateway_failure_before_first_heartbeat_still_requires_readonly_recovery(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.step();self.child.result=1
        self.child.signaldesk_diagnostic=BytesIO(b'PRODUCT_GRANT_UNAVAILABLE\n')
        self.supervisor.recovery=Mock()
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'RECOVER_WAIT')
        self.supervisor.recovery.assert_not_called()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.child.result=None;self.supervisor.step()
        self.supervisor.recovery.assert_called_once();self.assertEqual(len(self.launched),2)

    def test_child_error_capture_discards_raw_text_and_closes_private_buffer(self):
        from io import BytesIO
        from .account_supervisor import child_failure
        for raw,expected in [(b'PRODUCT_GRANT_UNAVAILABLE\n','PRODUCT_GRANT_UNAVAILABLE'),
                (b'password=private value',None),(b'x'*9000,None),(b'A'*70,None),(b'\xff',None)]:
            stream=BytesIO(raw);self.child.signaldesk_diagnostic=stream
            self.assertEqual(child_failure(self.child),expected);self.assertTrue(stream.closed)
            self.assertIsNone(child_failure(self.child))

    def test_kill_before_first_report_schedules_proof_but_unknown_effect_blocks_restart(self):
        from unittest.mock import Mock
        self.supervisor.step();self.child.result=1;self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'RECOVER_WAIT')
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_OWNER_CLOSE_UNRESOLVED'))
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED');self.assertEqual(len(self.launched),1)

    def test_recovery_failure_or_operator_stop_during_check_never_launches(self):
        self.supervisor.step();self.child.result=1
        with patch('operations.account_auto_recovery.recoverable_exit',return_value=True):self.supervisor.step()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        def stop_during_check(*args):self.request('stop')
        self.supervisor.recovery=stop_during_check
        self.supervisor.step();self.assertEqual(len(self.launched),1)
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED')

    def test_retry_budget_resets_only_after_five_minutes_of_confirmed_health(self):
        self.supervisor.step();AccountProcess.objects.update(recovery_attempts=3)
        with patch('operations.account_auto_recovery.healthy_runtime',return_value=True):
            self.supervisor.step();self.assertEqual(AccountProcess.objects.get().recovery_attempts,3)
            self.supervisor.healthy_since[self.a.pk]=timezone.now()-timedelta(minutes=6)
            self.supervisor.step();self.assertEqual(AccountProcess.objects.get().recovery_attempts,0)
        AccountProcess.objects.update(recovery_attempts=3)
        self.supervisor.healthy_since[self.a.pk]=timezone.now()-timedelta(minutes=6)
        with patch('operations.account_auto_recovery.healthy_runtime',return_value=False):self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().recovery_attempts,3)
        self.assertNotIn(self.a.pk,self.supervisor.healthy_since)

    def test_unknown_recovery_process_after_supervisor_loss_never_restarts(self):
        self.supervisor.step();self.supervisor.children.clear()
        AccountProcess.objects.update(state='RECOVERING')
        self.supervisor.step();self.assertEqual(AccountProcess.objects.get().state,'ORPHANED')
        self.assertEqual(len(self.launched),1)

    def test_host_loss_waits_for_lease_and_proof_without_adopting_saved_pid(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear()
        self.supervisor.recovery=Mock()
        self.supervisor.step();self.assertEqual(AccountProcess.objects.get().state,'ORPHANED')
        self.assertIsNotNone(AccountProcess.objects.get().next_recovery_at)
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=timezone.now()+timedelta(seconds=30))
        self.supervisor.step();self.supervisor.recovery.assert_not_called();self.assertEqual(len(self.launched),1)
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=timezone.now())
        self.supervisor.step();self.supervisor.recovery.assert_called_once()
        self.assertEqual(len(self.launched),2);self.assertEqual(AccountProcess.objects.get().recovery_attempts,1)

    def test_host_loss_unknown_send_or_still_owned_os_lock_prevents_launch(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear();self.supervisor.step()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_OWNER_CLOSE_UNRESOLVED'))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED');self.assertEqual(len(self.launched),1)
        self.assertEqual(self.supervisor.recovery.call_count,1)

    def test_cold_recovery_can_restore_before_observer_but_cannot_launch_until_fresh(self):
        from unittest.mock import Mock
        from .models import AccountWorker
        self.supervisor.step();self.supervisor.children.clear();self.supervisor.step()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        AccountWorker.objects.filter(pk=self.a.pk).update(last_success_at=self.now-timedelta(minutes=3))
        self.supervisor.recovery=Mock()
        self.supervisor.step()
        self.supervisor.recovery.assert_called_once()
        self.assertEqual(AccountProcess.objects.get().code,'RECOVERY_PROVED_WAITING_OBSERVATION')
        self.assertEqual(len(self.launched),1)
        self.supervisor.step();self.assertEqual(len(self.launched),1)
        AccountWorker.objects.filter(pk=self.a.pk).update(last_success_at=timezone.now())
        self.supervisor.step();self.assertEqual(len(self.launched),2)
        self.supervisor.recovery.assert_called_once()

    def test_operator_stop_during_host_loss_wait_cancels_automatic_launch(self):
        self.supervisor.step();self.supervisor.children.clear();self.supervisor.step()
        self.request('stop')
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step();self.assertEqual(len(self.launched),1)
        self.assertEqual(AccountProcess.objects.get().state,'ORPHANED')

    def test_start_on_running_worker_does_not_become_restart(self):
        self.supervisor.step();self.supervisor.step()
        revision=AccountProcess.objects.get().revision
        self.request('start');self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().revision,revision)
        self.assertEqual(AccountProcess.objects.get().state,'RUNNING')
        self.assertEqual(len(self.launched),1)

    def test_stop_fences_then_waits_for_child_does_not_close_or_kill(self):
        self.supervisor.step();self.request('stop');self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'STOPPING')
        self.child.result=0;self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'EXITED')
        self.supervisor.step();self.assertEqual(len(self.launched),1)

    def test_restart_waits_for_exit_and_new_revision_only(self):
        self.supervisor.step();self.request('restart');self.supervisor.step()
        self.assertEqual(len(self.launched),1)
        self.child.result=1;self.supervisor.step()
        self.assertEqual(len(self.launched),2)
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),2)

    def test_supervisor_loss_never_adopts_pid_or_launches_duplicate(self):
        self.supervisor.step();self.request('restart')
        other=Supervisor(self.host.pk,Path(self.temp.name),launcher=lambda *args:self.fail('duplicate'))
        other.step();other.step()
        self.assertEqual(AccountProcess.objects.get().state,'ORPHANED')
        self.assertEqual(len(self.launched),1)

    def test_wrong_account_policy_terminal_and_expired_config_blocked(self):
        for field,value in [('account_id',str(self.b.pk)),('settings_digest','d'*64),
            ('manifest_digest','e'*64),('identity','d'*64),('terminal_path','C:/other/terminal64.exe'),('expires_at',self.now.isoformat())]:
            original=self.config[field];self.config[field]=value
            with self.subTest(field=field),self.assertRaises(ValidationError):
                self.supervisor.prepared(self.a.pk,self.host,timezone.now())
            self.config[field]=original
        self.assertEqual(self.launched,[])

    def test_dedicated_scope_required_and_active_lease_not_stolen(self):
        self.worker_record.accounts.add(self.b)
        with self.assertRaisesMessage(ValidationError,'DEDICATED_ACCOUNT_CREDENTIAL_REQUIRED'):
            self.supervisor.prepared(self.a.pk,self.host,timezone.now())
        self.worker_record.accounts.remove(self.b)
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=timezone.now()+timedelta(seconds=20))
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_LEASE_BUSY'):
            self.supervisor.prepared(self.a.pk,self.host,timezone.now())

    def test_prelaunch_stale_observation_recovers_without_new_request(self):
        from .models import AccountWorker
        AccountWorker.objects.filter(pk=self.a.pk).update(last_success_at=self.now-timedelta(minutes=3))
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'WAITING')
        self.assertEqual(self.launched,[])
        AccountWorker.objects.filter(pk=self.a.pk).update(last_success_at=timezone.now())
        self.supervisor.step()
        self.assertEqual(len(self.launched),1)

    def test_approval_or_connection_failure_is_account_local_no_risk_change(self):
        self.approval.enabled=False;self.approval.save();self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED')
        self.approval.refresh_from_db();self.assertEqual(self.approval.settings_digest,'b'*64)
        self.assertFalse(self.approval.enabled);self.assertEqual(self.launched,[])

    def test_host_capacity_does_not_launch_next_account_or_evict_existing(self):
        self.supervisor.children[self.b.pk]=Child()
        AccountProcess.objects.create(account=self.b,host=self.host,supervisor=self.supervisor.identity,
            revision=1,state='RUNNING',code='TEST',pid=55)
        self.host.concurrency=1;self.host.capacity=1;self.host.save()
        self.supervisor.step();self.assertEqual(self.launched,[])
        self.assertIn(self.b.pk,self.supervisor.children)
        self.host.capacity=2;self.host.save()
        self.supervisor.step()
        self.assertEqual(set(self.supervisor.children),{self.a.pk,self.b.pk})

    def test_host_disabled_observes_children_and_fences_without_launch(self):
        self.supervisor.step();self.host.enabled=False;self.host.save()
        self.assertEqual(self.supervisor.step()['status'],'HOST_DISABLED')
        self.assertEqual(len(self.launched),1)

    def test_one_process_observation_error_does_not_stop_other_account(self):
        self.supervisor.step()
        AccountProcess.objects.create(account=self.b,host=self.host,supervisor=self.supervisor.identity,
            revision=1,state='RUNNING',code='TEST',pid=55)
        self.supervisor.children[self.b.pk]=Child()
        with patch.object(self.child,'poll',side_effect=OSError('private OS detail')):
            self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).state,'UNKNOWN')
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')
        self.assertEqual(len(self.launched),1)

    def test_child_environment_has_no_web_database_or_broker_secrets(self):
        with patch.dict('os.environ',{'DATABASE_URL':'secret','MT5_PASSWORD':'secret','SECRET_KEY':'secret'}):
            env=private_env()
        self.assertFalse(set(env)&{'DATABASE_URL','MT5_PASSWORD','SECRET_KEY'})
        with patch('operations.account_supervisor.subprocess.Popen') as popen:
            launch(Path(self.temp.name)/'config.json','private-test-secret')
            argv=popen.call_args.args[0]
            self.assertNotIn('private-test-secret',' '.join(argv))
            self.assertIn('--secrets-stdin',argv)
            self.assertEqual(popen.call_args.kwargs['env'],private_env())
            popen.return_value.signaldesk_diagnostic.close()

    @override_settings(WORKER_CA_FILE='C:/private/node-ca.pem')
    def test_only_explicit_product_ca_is_forwarded(self):
        with patch.dict('os.environ',{'SSL_CERT_FILE':'wrong.pem','PRODUCT_WORKER_CA_FILE':'untrusted.pem'}):
            env=private_env()
        self.assertEqual(env['PRODUCT_WORKER_CA_FILE'],'C:/private/node-ca.pem')
        self.assertNotIn('SSL_CERT_FILE',env)


class SupervisorConcurrencyTests(TransactionTestCase):
    def test_only_one_connection_owns_host_until_lock_release(self):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import connection
        host_id=uuid4()
        def acquire_elsewhere():
            try:
                with host_lock(host_id) as acquired:return acquired
            finally:connection.close()
        with ThreadPoolExecutor(max_workers=1) as pool:
            with host_lock(host_id) as acquired:
                self.assertTrue(acquired)
                self.assertFalse(pool.submit(acquire_elsewhere).result(timeout=5))
            self.assertTrue(pool.submit(acquire_elsewhere).result(timeout=5))
