from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from uuid import uuid4
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event
from time import monotonic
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


class ImmediateExecutor:
    """Deterministic completed jobs for single-account state-machine tests."""
    def submit(self,callback,*args):
        future=Future()
        try:future.set_result(callback(*args))
        except Exception as error:future.set_exception(error)
        return future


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
        self.supervisor=Supervisor(self.host.pk,Path(self.temp.name),inspector=lambda path:self.config,launcher=launcher,
            recovery_executor=ImmediateExecutor())
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=self.now)

    def request(self,action):
        return control(self.root,self.a.pk,action,uuid4(),'Synthetic process test',source='cli')

    def test_configuration_timeout_retries_without_launch_or_retry_budget_consumption(self):
        from unittest.mock import Mock
        self.supervisor.inspector=Mock(side_effect=ValidationError('ACCOUNT_CONFIG_CHECK_TIMEOUT'))
        self.supervisor.step()
        row=AccountProcess.objects.get(pk=self.a.pk)
        self.assertEqual(row.state,'RECOVER_WAIT');self.assertGreater(row.next_recovery_at,timezone.now())
        self.assertEqual(len(self.launched),0)
        for _ in range(3):self.supervisor.step()
        self.assertEqual(self.supervisor.inspector.call_count,1)
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).recovery_attempts,0)
        self.supervisor.inspector.side_effect=None;self.supervisor.inspector.return_value=self.config
        self.supervisor.recovery=Mock()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),1)

    def test_inspector_distinguishes_timeout_from_invalid_configuration(self):
        import subprocess
        from .account_supervisor import inspect_config
        with patch('operations.account_supervisor.subprocess.run',side_effect=subprocess.TimeoutExpired('fixture',15)):
            with self.assertRaisesRegex(ValidationError,'ACCOUNT_CONFIG_CHECK_TIMEOUT'):inspect_config(Path('fixture'))
        with patch('operations.account_supervisor.subprocess.run',return_value=Mock(returncode=1)):
            with self.assertRaisesRegex(ValidationError,'ACCOUNT_CONFIG_UNAVAILABLE'):inspect_config(Path('fixture'))

    def test_timeout_in_post_reconciliation_check_also_remains_retryable(self):
        self.supervisor.step()
        row=AccountProcess.objects.get(pk=self.a.pk)
        desired=AccountRuntimeControl.objects.get(pk=self.a.pk)
        future=Future();future.set_result(None)
        self.supervisor.recovery_jobs[self.a.pk]=future
        with patch.object(self.supervisor,'prepared',side_effect=ValidationError('ACCOUNT_CONFIG_CHECK_TIMEOUT')):
            self.assertFalse(self.supervisor._finish_recovery(row,desired,self.host))
        row.refresh_from_db()
        self.assertEqual((row.state,row.code),('RECOVER_WAIT','WAITING_FOR_BROKER_RECOVERY'))
        self.assertGreater(row.next_recovery_at,timezone.now())

    def test_readonly_timeout_and_temporary_postcheck_failures_retry_both_modes(self):
        from .account_supervisor import RECOVERY_WAIT_CODES
        for environment in ('demo', 'live'):
            self.a.environment=environment;self.a.save()
            for code in RECOVERY_WAIT_CODES:
                with self.subTest(environment=environment,code=code):
                    self.supervisor.step()
                    row=AccountProcess.objects.get(pk=self.a.pk)
                    desired=AccountRuntimeControl.objects.get(pk=self.a.pk)
                    future=Future();future.set_exception(ValidationError(code))
                    self.supervisor.recovery_jobs[self.a.pk]=future
                    before=len(self.launched)
                    self.assertFalse(self.supervisor._finish_recovery(row,desired,self.host))
                    row.refresh_from_db()
                    self.assertEqual((row.state,row.code),('RECOVER_WAIT','WAITING_FOR_BROKER_RECOVERY'))
                    self.assertGreater(row.next_recovery_at,timezone.now())
                    self.assertEqual(len(self.launched),before)

    def test_recovery_preserves_specific_blockers_and_sanitizes_unknown_errors(self):
        from .account_supervisor import recovery_failure_code
        for code in ('BROKER_IDENTITY_MISMATCH','RECOVERY_INTENT_CHANGED',
                     'P2_MANAGEMENT_UNCONFIRMED','ACCOUNT_OWNER_CLOSE_UNRESOLVED'):
            self.assertEqual(recovery_failure_code(ValidationError(code)),code)
        for error in (ValidationError('private password=value'),RuntimeError('private password=value')):
            with self.assertLogs('operations.account_supervisor',level='ERROR') as logs:
                self.assertEqual(recovery_failure_code(error),'ACCOUNT_AUTOMATIC_RECOVERY_BLOCKED')
            self.assertNotIn('password',' '.join(logs.output))

    def test_readonly_timeout_keeps_peer_running_then_recovers_once(self):
        self.recovering_with_peer()
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_READ_ONLY_CHECK_TIMEOUT'))
        self.supervisor.step()
        row=AccountProcess.objects.get(pk=self.a.pk)
        self.assertEqual(row.state,'RECOVER_WAIT')
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')
        self.assertEqual(len(self.launched),1)
        self.supervisor.recovery=Mock(return_value=None)
        AccountProcess.objects.filter(pk=self.a.pk).update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),2)

    def recovering_with_peer(self):
        self.supervisor.step();self.supervisor.children.pop(self.a.pk)
        AccountProcess.objects.filter(pk=self.a.pk).update(state='RECOVER_WAIT',next_recovery_at=timezone.now()-timedelta(seconds=1))
        AccountProcess.objects.create(account=self.b,host=self.host,supervisor=self.supervisor.identity,
            revision=1,state='RUNNING',code='TEST',pid=55)
        self.supervisor.children[self.b.pk]=Child()

    def test_slow_reconciliation_does_not_block_healthy_peer_or_host_ticks(self):
        self.recovering_with_peer();entered=Event();release=Event()
        def slow(*args):
            entered.set()
            if not release.wait(10):raise TimeoutError('synthetic stalled broker')
        self.supervisor.recovery=slow
        # Exercise the production thread wrapper, including connection cleanup.
        self.supervisor.recovery_executor=None
        try:
            started=monotonic();self.supervisor.step()
            self.assertLess(monotonic()-started,2)
            self.assertTrue(entered.wait(2))
            self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).state,'RECOVERING')
            for _ in range(3):
                self.supervisor.step()
                self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')
            self.assertEqual(len(self.launched),1)
            self.assertEqual(len(self.supervisor.recovery_jobs),1)
            # A fresh observation can be persisted by the host while recovery
            # is still waiting, without moving freshness limits or risk rules.
            from .models import AccountWorker
            observed=timezone.now()
            AccountWorker.objects.filter(pk=self.b.pk).update(last_success_at=observed)
            self.assertEqual(AccountWorker.objects.get(pk=self.b.pk).last_success_at,observed)
        finally:
            release.set()
            self.supervisor.recovery_executor.shutdown(wait=True)
        self.supervisor.step()
        self.assertEqual(len(self.launched),2)
        self.assertEqual(self.supervisor.recovery_jobs,{})

    def test_pending_recovery_stop_rechecked_before_launch(self):
        self.recovering_with_peer();future=Future()
        from unittest.mock import Mock
        self.supervisor.recovery_executor=Mock(submit=Mock(return_value=future))
        self.supervisor.step();self.request('stop');future.set_result(None)
        self.supervisor.step()
        self.assertEqual(len(self.launched),1)
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).code,'RECOVERY_INTENT_CHANGED')
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')

    def test_pending_recovery_approval_revocation_prevents_launch(self):
        self.recovering_with_peer();future=Future()
        from unittest.mock import Mock
        self.supervisor.recovery_executor=Mock(submit=Mock(return_value=future))
        self.supervisor.step();self.approval.enabled=False;self.approval.save()
        future.set_result(None);self.supervisor.step()
        self.assertEqual(len(self.launched),1)
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).code,'ACCOUNT_EXECUTION_APPROVAL_REQUIRED')
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')

    def test_executor_failure_does_not_stop_peer_supervision(self):
        self.recovering_with_peer()
        from unittest.mock import Mock
        self.supervisor.recovery_executor=Mock(submit=Mock(side_effect=RuntimeError('synthetic executor closed')))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).code,'RECOVERY_SCHEDULER_UNAVAILABLE')
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')
        self.assertEqual(len(self.launched),1)

    def test_pending_recovery_timeout_blocks_only_failed_account(self):
        self.recovering_with_peer();future=Future()
        from unittest.mock import Mock
        self.supervisor.recovery_executor=Mock(submit=Mock(return_value=future))
        self.supervisor.step();future.set_exception(ValidationError('ACCOUNT_OWNER_CLOSE_UNRESOLVED'))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),1)
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).state,'BLOCKED')
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')

    def test_peer_can_renew_lease_and_authorize_signal_while_recovery_waits(self):
        from .native_authorization import authorize
        from .provisioning import prepare
        from unittest.mock import Mock
        # This concurrency scenario uses two accounts; a one-account trial
        # correctly rejects the entry before it can test peer-worker isolation.
        self.sub.paid_through=timezone.now()+timedelta(days=30);self.sub.save()
        self.supervisor.step()
        prepare(self.root,self.b.pk,self.template.pk)
        from .models import AccountWorker
        AccountWorker.objects.filter(pk=self.b.pk).update(slot=self.b.terminalpreparation.slot)
        AccountRuntimeControl.objects.create(account=self.b,desired='running',revision=1)
        AccountProcess.objects.create(account=self.b,host=self.host,supervisor=self.supervisor.identity,
            revision=1,state='RECOVER_WAIT',next_recovery_at=timezone.now()-timedelta(seconds=1))
        # This second account's broker is deliberately pending. A's actual
        # authorization service still checks its own lease, identity and rules.
        future=Future();self.supervisor.recovery_executor=Mock(submit=Mock(return_value=future))
        prepared=self.supervisor.prepared
        with patch.object(self.supervisor,'prepared',side_effect=lambda account,*args,**kwargs:
                (Path(self.temp.name)/'pending.json','fixture') if account==self.b.pk else prepared(account,*args,**kwargs)):
            self.supervisor.step()
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=timezone.now()+timedelta(seconds=30))
        result=authorize(account_id=self.a.pk,worker=self.worker,epoch=3,operation='entry',request_digest='c'*64,
            account_key='a'*64,settings_digest='b'*64,identity=self.a.identity_fingerprint,
            terminal_path=self.approval.terminal_path)
        self.assertEqual(result['account_id'],str(self.a.pk))
        self.assertFalse(future.done())
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RECOVERING')

    def test_recovery_capacity_does_not_consume_attempt_until_slot_is_free(self):
        self.recovering_with_peer();self.host.concurrency=1;self.host.save()
        self.supervisor.recovery_jobs[uuid4()]=Future()
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).state,'RECOVER_WAIT')
        self.assertEqual(AccountProcess.objects.get(pk=self.a.pk).recovery_attempts,0)
        self.assertEqual(AccountProcess.objects.get(pk=self.b.pk).state,'RUNNING')

    def test_deletion_stops_only_the_currently_owned_worker_handle(self):
        from trading.account_removal import confirm_removal
        child = Mock()
        child.poll.side_effect = [None, 1]
        self.supervisor.children[self.a.pk] = child
        confirm_removal(self.root, self.a, self.a.label, schedule=False)
        self.supervisor.step()
        child.terminate.assert_called_once_with()
        self.supervisor.step()
        self.assertNotIn(self.a.pk, self.supervisor.children)
        self.assertFalse(self.launched)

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

    def test_long_known_gateway_outage_waits_without_exhausting_crash_budget(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.recovery=Mock()
        self.supervisor.step()
        AccountProcess.objects.update(recovery_attempts=3)
        for attempt in range(5):
            self.child.result=1
            self.child.signaldesk_diagnostic=BytesIO(b'PRODUCT_GRANT_UNAVAILABLE\n')
            self.supervisor.step()
            row=AccountProcess.objects.get()
            self.assertEqual(row.code,'WAITING_FOR_GATEWAY_RECOVERY')
            self.assertEqual(row.state,'RECOVER_WAIT')
            self.assertEqual(row.recovery_attempts,3)
            self.assertGreater((row.next_recovery_at-timezone.now()).total_seconds(),55)
            self.supervisor.step();self.assertEqual(len(self.launched),attempt+1)
            AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
            self.child.result=None;self.supervisor.step()
            self.assertEqual(len(self.launched),attempt+2)
            self.assertEqual(self.supervisor.recovery.call_count,attempt+1)
            self.assertEqual(AccountProcess.objects.get().recovery_attempts,3)

    def test_gateway_wait_never_bypasses_unknown_effects_or_operator_stop(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.step();self.child.result=1
        self.child.signaldesk_diagnostic=BytesIO(b'PRODUCT_GRANT_UNAVAILABLE\n')
        self.supervisor.step()
        self.supervisor.recovery=Mock(side_effect=ValidationError('P2_MANAGEMENT_UNCONFIRMED'))
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED')
        self.assertEqual(len(self.launched),1)

    def test_stop_during_gateway_wait_cancels_automatic_relaunch(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.step();self.child.result=1
        self.child.signaldesk_diagnostic=BytesIO(b'PRODUCT_GRANT_UNAVAILABLE\n')
        self.supervisor.step();self.request('stop')
        self.supervisor.recovery=Mock()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step()
        self.assertEqual(len(self.launched),1)
        self.supervisor.recovery.assert_not_called()
        self.request('stop');self.supervisor.step()
        self.assertEqual(len(self.launched),1)

    def test_new_mt5_read_wakes_expired_observation_without_waiting_a_minute(self):
        from io import BytesIO
        from unittest.mock import Mock
        from .models import AccountWorker
        self.supervisor.recovery = Mock()
        self.supervisor.step()
        self.child.result = 1
        self.child.signaldesk_diagnostic = BytesIO(b'PRODUCT_OBSERVATION_EXPIRED\n')
        observer = AccountWorker.objects.filter(pk=self.a.pk)
        observer.update(state='retry_wait', code='MT5_CONNECTION_FAILED')
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().code,'WAITING_FOR_MT5_OBSERVATION')
        self.supervisor.step()
        self.supervisor.recovery.assert_not_called()
        self.assertEqual(len(self.launched), 1)
        observer.update(state='observing', code='READ_ONLY_READY', last_success_at=timezone.now())
        self.child.result = None
        self.supervisor.step()
        self.supervisor.recovery.assert_called_once()
        self.assertEqual(len(self.launched), 2)
        self.assertEqual(AccountProcess.objects.get().recovery_attempts,0)

    def test_expired_lease_must_reconcile_and_respect_unknown_effects(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.recovery = Mock(side_effect=ValidationError('P2_MANAGEMENT_UNCONFIRMED'))
        self.supervisor.step()
        self.child.result = 1
        self.child.signaldesk_diagnostic = BytesIO(b'PRODUCT_LEASE_EXPIRED\n')
        self.supervisor.step()
        row = AccountProcess.objects.get()
        self.assertEqual(row.code,'WAITING_FOR_LEASE_RECOVERY')
        self.assertLessEqual(row.next_recovery_at,timezone.now()+timedelta(seconds=2))
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step()
        self.supervisor.recovery.assert_called_once()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED')
        self.assertEqual(len(self.launched),1)

    def test_broker_connection_failure_requires_readonly_terminal_recovery(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.recovery=Mock()
        self.supervisor.step()
        for reason in ('P2_MT5_CONNECTION_FAILED','P2_MT5_ACCOUNT_INFO_UNAVAILABLE','PRODUCT_BROKER_UNAVAILABLE'):
            self.child.result=1
            self.child.signaldesk_diagnostic=BytesIO((reason+'\n').encode())
            self.supervisor.step()
            row=AccountProcess.objects.get()
            self.assertEqual(row.code,'WAITING_FOR_BROKER_RECOVERY')
            self.assertEqual(row.recovery_attempts,0)
            AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
            self.child.result=None;self.supervisor.step()
        self.assertEqual(len(self.launched),4)
        self.assertEqual(self.supervisor.recovery.call_count,3)

    def test_offline_terminal_recheck_is_paced_without_launching(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.step();self.child.result=1
        self.child.signaldesk_diagnostic=BytesIO(b'PRODUCT_BROKER_UNAVAILABLE\n')
        self.supervisor.step()
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_TERMINAL_IPC_UNAVAILABLE'))
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step()
        row=AccountProcess.objects.get()
        self.assertEqual(row.state,'RECOVER_WAIT')
        self.assertEqual(row.code,'WAITING_FOR_BROKER_RECOVERY')
        self.assertGreater(row.next_recovery_at,timezone.now())
        self.assertEqual(len(self.launched),1)
        self.request('stop');self.supervisor.step()
        self.assertEqual(len(self.launched),1)

    def test_card_resume_waits_for_child_then_proves_recovery_before_one_replacement(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.recovery=Mock()
        self.request('resume');self.supervisor.step()
        self.assertEqual(len(self.launched),1);self.supervisor.recovery.assert_not_called()
        self.child.result=0;self.supervisor.step()
        self.assertEqual(len(self.launched),2);self.supervisor.recovery.assert_called_once()
        self.child.result=None;self.supervisor.step()
        self.assertEqual(len(self.launched),2)

    def test_card_resume_unknown_effect_blocks_and_stop_cancels_requested_recovery(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear()
        AccountProcess.objects.update(state='BLOCKED',code='UNKNOWN')
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_OWNER_CLOSE_UNRESOLVED'))
        self.request('resume');self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED');self.assertEqual(len(self.launched),1)
        self.supervisor.recovery.reset_mock();self.request('resume');self.request('stop')
        self.supervisor.step();self.supervisor.recovery.assert_not_called()

    def test_update_timeout_requeues_old_block_then_recovers_without_duplicate_launch(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear()
        AccountProcess.objects.update(state='BLOCKED',code='ACCOUNT_PORTABLE_START_NOT_CONFIRMED')
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_PORTABLE_START_NOT_CONFIRMED'))
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().code,'WAITING_FOR_BROKER_RECOVERY')
        for _ in range(4):
            AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
            self.supervisor.step()
            row=AccountProcess.objects.get()
            self.assertEqual(row.state,'RECOVER_WAIT');self.assertEqual(row.recovery_attempts,0)
            self.assertEqual(len(self.launched),1)
        self.supervisor.recovery=Mock()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),2);self.supervisor.recovery.assert_called_once()

    def test_old_startup_block_cannot_override_stop_or_identity_failure(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear();self.supervisor.recovery=Mock()
        AccountProcess.objects.update(state='BLOCKED',code='ACCOUNT_PORTABLE_START_NOT_CONFIRMED')
        self.request('stop');self.supervisor.step();self.supervisor.recovery.assert_not_called()
        self.assertEqual(len(self.launched),1)
        desired=AccountRuntimeControl.objects.get(account=self.a)
        desired.desired='running';desired.save()
        AccountProcess.objects.update(revision=desired.revision,code='ACCOUNT_TERMINAL_IDENTITY_MISMATCH')
        self.supervisor.step();self.supervisor.recovery.assert_not_called()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED');self.assertEqual(len(self.launched),1)

    def test_start_exit_retries_are_paced_then_reconcile_before_single_launch(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear()
        for code in ('ACCOUNT_TERMINAL_START_FAILED','ACCOUNT_PORTABLE_START_EXITED'):
            with self.subTest(code=code):
                AccountProcess.objects.update(state='BLOCKED',code=code)
                self.supervisor.recovery=Mock(side_effect=ValidationError(code))
                self.supervisor.step()
                self.assertEqual(AccountProcess.objects.get().state,'RECOVER_WAIT')
                self.supervisor.recovery.assert_not_called()
                AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
                self.supervisor.step()
                self.assertEqual(AccountProcess.objects.get().state,'RECOVER_WAIT')
                for _ in range(3):self.supervisor.step()
                self.supervisor.recovery.assert_called_once()
                self.assertEqual(len(self.launched),1)
        self.supervisor.recovery=Mock()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),2);self.supervisor.recovery.assert_called_once()
        self.approval.refresh_from_db();self.assertEqual(self.approval.settings_digest,'b'*64)

    def test_retryable_startup_failure_cannot_override_identity_build_or_unknown_effect(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear()
        for code in ('ACCOUNT_TERMINAL_IDENTITY_MISMATCH','ACCOUNT_TERMINAL_BUILD_CHANGED',
                     'ACCOUNT_OWNER_CLOSE_UNRESOLVED','ACCOUNT_TERMINAL_LOGIN_FAILED'):
            AccountProcess.objects.update(state='BLOCKED',code='ACCOUNT_TERMINAL_START_FAILED')
            self.supervisor.recovery=Mock(side_effect=ValidationError(code))
            self.supervisor.step()
            AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
            self.supervisor.step();self.supervisor.step()
            self.assertEqual(AccountProcess.objects.get().state,'BLOCKED')
            self.assertEqual(AccountProcess.objects.get().code,code)
            self.supervisor.recovery.assert_called_once();self.assertEqual(len(self.launched),1)

    def test_stop_prevents_legacy_start_failure_recovery(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear()
        AccountProcess.objects.update(state='BLOCKED',code='ACCOUNT_TERMINAL_START_FAILED')
        self.supervisor.recovery=Mock();self.request('stop');self.supervisor.step()
        self.supervisor.recovery.assert_not_called();self.assertEqual(len(self.launched),1)

    def test_terminal_lock_waits_then_reconciles_before_one_launch(self):
        from unittest.mock import Mock
        self.supervisor.step();self.supervisor.children.clear()
        AccountProcess.objects.update(state='BLOCKED',code='ACCOUNT_TERMINAL_SESSION_BUSY')
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_TERMINAL_SESSION_BUSY'))
        self.supervisor.step()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'RECOVER_WAIT')
        for _ in range(3):self.supervisor.step()
        self.assertEqual(self.supervisor.recovery.call_count,1)
        self.assertEqual(len(self.launched),1)
        self.supervisor.recovery.side_effect=None
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.step();self.supervisor.step()
        self.assertEqual(self.supervisor.recovery.call_count,2)
        self.assertEqual(len(self.launched),2)

    def test_kill_before_first_report_schedules_proof_but_unknown_effect_blocks_restart(self):
        from unittest.mock import Mock
        self.supervisor.step();self.child.result=1;self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'RECOVER_WAIT')
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_OWNER_CLOSE_UNRESOLVED'))
        self.supervisor.step()
        self.assertEqual(AccountProcess.objects.get().state,'BLOCKED');self.assertEqual(len(self.launched),1)

    def test_fifteen_offline_rechecks_preserve_budget_then_recover_once(self):
        from io import BytesIO
        from unittest.mock import Mock
        self.supervisor.step();self.child.result=1
        self.child.signaldesk_diagnostic=BytesIO(b'PRODUCT_BROKER_UNAVAILABLE\n')
        self.supervisor.step()
        self.supervisor.recovery=Mock(side_effect=ValidationError('ACCOUNT_TERMINAL_IPC_UNAVAILABLE'))
        for _ in range(15):
            AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
            self.supervisor.step()
            row=AccountProcess.objects.get()
            self.assertEqual(row.code,'WAITING_FOR_BROKER_RECOVERY')
            self.assertEqual(row.recovery_attempts,0)
            self.assertGreater(row.next_recovery_at,timezone.now())
            self.assertEqual(len(self.launched),1)
        self.supervisor.recovery=Mock()
        AccountProcess.objects.update(next_recovery_at=timezone.now()-timedelta(seconds=1))
        self.child.result=None;self.supervisor.step();self.supervisor.step()
        self.assertEqual(len(self.launched),2)
        self.supervisor.recovery.assert_called_once()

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

    def test_profiled_worker_uses_exit_preserving_entrypoint(self):
        with patch('operations.account_supervisor.subprocess.Popen') as popen:
            profile=Path(self.temp.name)/'worker.prof'
            launch(Path(self.temp.name)/'config.json','private-test-secret',profile=profile)
            argv=popen.call_args.args[0]
            self.assertEqual(argv[1:5],['-m','trading_app.services.p2_account_worker_profile','--profile-output',str(profile)])
            self.assertIn('run',argv);self.assertNotIn('cProfile',argv)
            self.assertNotIn('private-test-secret',' '.join(argv))
            popen.return_value.signaldesk_diagnostic.close()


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
