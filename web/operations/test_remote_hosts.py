from datetime import timedelta
import hashlib
import hmac
import json
from uuid import uuid4
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from worker_gateway.models import HostConnection, Credential
from worker_gateway.security import Rejected, signature, verify
from .test_provisioning import PreparationFixtures
from .remote_hosts import invite, revoke, enroll_host, sync
from . import enrollment, provisioning
from .models import BrokerEnrollment, AccountRuntimeControl

@override_settings(ACCOUNT_FINGERPRINT_KEY='test-only-key-for-the-remote-host-integration',
                   WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode())
class RemoteClaimTests(PreparationFixtures, TransactionTestCase):
    fixture_local_node = "local-pc"

    def setUp(self):
        super().setUp()
        from django.conf import settings
        invite_token = invite(self.root, self.h.pk).split('.')[1]
        key = enroll_host(self.h.pk, invite_token)
        self.worker = Credential.objects.get(pk=key['key_id']).worker_id
        for account, login in ((self.a, '12345'), (self.b, '12346')):
            raw = json.dumps([account.broker.lower(), account.server.lower(), login]).encode()
            account.identity_fingerprint = hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(), raw, hashlib.sha256).hexdigest()
            account.save()
            provisioning.prepare(self.root, account.pk, self.template.pk)
            enrollment.enroll(self.user, account.pk, login, 'fixture-password')

    def claim(self, account):
        body = json.dumps(dict(action='credentials', account=str(account.pk))).encode()
        return sync(self.h.pk, self.worker, body)

    def finish_check(self, account, status='DEMO_LOGIN_VERIFIED'):
        job = self.claim(account)
        self.assertEqual(job['status'], 'VERIFY')
        result = dict(status=status, orders_sent=0, snapshot=dict(positions=0, pending=0))
        sync(self.h.pk, self.worker, json.dumps(dict(action='observation', account=job['account'],
            version=job['version'], token=job['token'], result=result)).encode())
        return job

    def interrupt_recheck(self):
        for account in (self.a, self.b):
            self.finish_check(account)
        BrokerEnrollment.objects.filter(pk__in=[self.a.pk, self.b.pk]).update(next_attempt_at=timezone.now())
        self.finish_check(self.a, 'ENROLLMENT_CHECK_FAILED')
        self.assertEqual(BrokerEnrollment.objects.get(pk=self.a.pk).code, 'ENROLLMENT_CHECK_FAILED')

    def test_periodic_verification_leaves_a_turn_for_a_transient_retry(self):
        self.interrupt_recheck()
        self.assertEqual(self.claim(self.a), {'status':'IDLE'})  # Backoff is still mandatory.
        self.assertEqual(self.claim(self.b), {'status':'IDLE'})
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(next_attempt_at=timezone.now()-timedelta(seconds=2))
        self.assertEqual(self.claim(self.b), {'status':'IDLE'})
        self.finish_check(self.a)
        self.assertEqual(self.claim(self.b)['status'], 'VERIFY')

    def test_only_verified_dedicated_slots_can_restore_a_saved_login(self):
        self.assertNotIn('restore_verified_login', self.finish_check(self.a))
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(next_attempt_at=timezone.now())
        self.assertIs(self.claim(self.a)['restore_verified_login'],True)

    def test_paired_activity_requires_current_lease_revision_and_publisher(self):
        from unittest.mock import patch
        from .models import RuntimeControlEvent
        from .account_activity import activities
        from .remote_runtime import record_runtime
        from .services import acquire_lease
        from worker_gateway.models import Worker
        self.finish_check(self.a)
        agent=Worker.objects.create(host_agent_id=self.worker,label='runtime')
        agent.accounts.add(self.a)
        now=timezone.now()
        lease=acquire_lease(self.a,agent.pk,at=now)
        control=AccountRuntimeControl.objects.create(account=self.a,desired='running',revision=5)
        RuntimeControlEvent.objects.create(account=self.a,actor=self.root,action='resume',
                                           request_id=uuid4(),revision=5,source='web',reason='test')
        account=str(self.a.pk)
        observed=dict(account_id=account,epoch=lease.epoch,state='RUNNING',heartbeat_at=now.isoformat())
        for invalid in (dict(epoch=True),dict(epoch=lease.epoch+1),dict(account_id=str(self.b.pk)),
                        dict(heartbeat_at=(now-timedelta(seconds=46)).isoformat()),dict(secret='private')):
            record_runtime(self.a.pk,self.worker,5,{**observed,**invalid},now)
        record_runtime(self.a.pk,uuid4(),5,observed,now)
        lease.refresh_from_db()
        self.assertIsNone(lease.remote_status)
        expires=lease.expires_at
        record_runtime(self.a.pk,self.worker,5,observed,now)
        lease.refresh_from_db()
        self.assertEqual(lease.remote_status,dict(observed,revision=5))
        self.assertEqual(lease.expires_at,expires)
        publisher=dict(state='COLLECTING',heartbeat_at=now.isoformat(),routes={'chat':1})
        with patch('operations.account_activity.read_private',return_value=publisher), \
                patch('operations.publisher_setup.reviewed_routes',return_value=({}, {self.a.pk:{1}},set(),[])):
            def status():
                return activities([self.a],include_access=False)[account]
            self.assertTrue(status()['execution_connected'])
            self.assertFalse(status()['resume_pending'])
            publisher['routes']={}
            self.assertEqual(status()['state'],'Waiting for Telegram publisher')
            publisher['routes']={'chat':1}
            control.revision=6
            control.save()
            self.assertFalse(status()['execution_connected'])
            lease.expires_at=now
            lease.save()
            self.assertIsNone(acquire_lease(self.a,agent.pk).remote_status)

    def test_remote_failure_after_115s_is_recorded_instead_of_reclaimed(self):
        from unittest.mock import patch
        job = self.claim(self.a)
        later = timezone.now() + timedelta(seconds=118)
        with patch('django.utils.timezone.now', return_value=later):
            row = BrokerEnrollment.objects.get(pk=self.a.pk)
            self.assertGreater(row.lease_until, later)
            sync(self.h.pk, self.worker, json.dumps(dict(action='observation', account=job['account'],
                 version=job['version'], token=job['token'],
                 result={'status':'ENROLLMENT_TIMEOUT','orders_sent':0})).encode())
            row.refresh_from_db()
            self.assertEqual(row.code,'ENROLLMENT_TIMEOUT')
            self.assertIsNone(row.token)
            self.assertGreater(row.next_attempt_at, later)

    def test_missing_retry_does_not_block_other_accounts_indefinitely(self):
        self.interrupt_recheck()
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(next_attempt_at=timezone.now()-timedelta(minutes=1))
        self.assertEqual(self.claim(self.b)['status'], 'VERIFY')

    def test_retry_leaves_spare_capacity_for_routine_checks(self):
        self.interrupt_recheck()
        self.h.concurrency = 2
        self.h.save(update_fields=['concurrency'])
        self.assertEqual(self.claim(self.b)['status'], 'VERIFY')
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(next_attempt_at=timezone.now())
        self.assertEqual(self.claim(self.a)['status'], 'VERIFY')

    def test_simultaneous_requests_share_one_host_budget_and_release_after_finish(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        barrier = Barrier(2, timeout=10)
        def request(account):
            try:
                barrier.wait()
                return self.claim(account)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = list(pool.map(request, (self.a, self.b)))
        self.assertCountEqual([j['status'] for j in jobs], ['VERIFY', 'IDLE'])
        held = jobs.index({'status':'IDLE'})
        account = (self.a, self.b)[held]
        self.assertFalse(BrokerEnrollment.objects.get(pk=account.pk).token)
        job = jobs[1-held]
        result = dict(status='DEMO_LOGIN_VERIFIED', orders_sent=0, snapshot=dict(positions=0,pending=0))
        sync(self.h.pk, self.worker, json.dumps(dict(action='observation', account=job['account'],
            version=job['version'], token=job['token'], result=result)).encode())
        self.assertEqual(self.claim(account)['status'], 'VERIFY')

    def test_expired_lease_does_not_consume_a_check(self):
        self.assertEqual(self.claim(self.a)['status'], 'VERIFY')
        self.assertEqual(self.claim(self.b), {'status':'IDLE'})
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(lease_until=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.claim(self.b)['status'], 'VERIFY')

    def test_host_can_allow_two_checks_without_duplicate_claims(self):
        self.h.concurrency = 2
        self.h.save(update_fields=['concurrency'])
        self.assertEqual(self.claim(self.a)['status'], 'VERIFY')
        self.assertEqual(self.claim(self.a), {'status':'IDLE'})
        self.assertEqual(self.claim(self.b)['status'], 'VERIFY')


@override_settings(ACCOUNT_FINGERPRINT_KEY='test-only-key-for-the-remote-host-integration',
                   WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode())
class RemoteHostTests(PreparationFixtures,TestCase):
    fixture_local_node = "local-pc"
    def test_slow_terminal_cleanup_preserves_polling_and_limits_parallel_shutdowns(self):
        from concurrent.futures import Future
        from unittest.mock import Mock
        from .remote_agent import Agent
        agent = object.__new__(Agent)
        agent.state = agent.health_task = None
        agent.releases = {}
        agent.release_pool = Mock()
        agent.release_pool.submit.side_effect = lambda *args: Future()
        active = str(uuid4())
        releases = [{'account':str(uuid4()), 'revision':str(uuid4())} for _ in range(3)]
        agent.post = Mock(return_value={'accounts':[active], 'trial_releases':releases})
        agent.process = Mock()
        agent.cycle()
        agent.cycle()
        self.assertEqual(agent.release_pool.submit.call_count, 2)
        self.assertEqual(set(agent.releases), {entry['account'] for entry in releases[:2]})
        self.assertEqual(agent.process.call_count, 2)
        agent.process.assert_called_with(active)

    def test_downgrade_with_new_exposure_reports_it_and_keeps_managing(self):
        from unittest.mock import Mock, patch
        from .remote_agent import Agent
        account = str(uuid4())
        agent = object.__new__(Agent)
        agent.checks = {}
        agent.post = Mock()
        for facts in ({'positions':1,'pending':0}, {'positions':0,'pending':1}):
            with patch('operations.remote_agent.assigned_path'), patch('operations.remote_agent.snapshot', return_value=facts):
                agent.release_trial(account, str(uuid4()), 'downgrade')
            agent.post.assert_called_once_with('heartbeat', account=account, observation=facts)
            agent.post.reset_mock()

    def test_imported_release_observes_external_process_and_checks_again_before_confirmation(self):
        from unittest.mock import Mock, patch
        from .remote_agent import Agent
        agent = object.__new__(Agent)
        agent.children, agent.checks = {}, {}
        agent.post = Mock(return_value={'status':'RELEASE_AUTHORIZED'})
        args = (str(uuid4()),str(uuid4()),'trial',r'C:\Broker\terminal64.exe')
        for evidence, expected in (([False],[]),([True,False],['claim_trial_import']),
                ([True,True],['claim_trial_import','confirm_trial_import'])):
            with patch('operations.terminal_process.imported_terminal_absent',side_effect=evidence), patch(
                    'operations.terminal_process.stop_terminal') as terminate:
                agent.release_import(*args)
                self.assertEqual([call.args[0] for call in agent.post.call_args_list],expected)
                terminate.assert_not_called()
            agent.post.reset_mock()

    def redeem(self):
        invitation=invite(self.root,self.h.pk)
        self.token=invitation.split('.')[1]
        key=enroll_host(self.h.pk,self.token)
        self.worker=Credential.objects.get(pk=key['key_id']).worker_id
        return key

    def post(self,**data):
        return sync(self.h.pk,self.worker,json.dumps(data).encode())

    def test_deleted_remote_account_holds_only_cleanup_until_worker_cycle_confirms(self):
        import os
        from concurrent.futures import Future
        from unittest.mock import Mock, patch
        from trading.account_removal import confirm_removal, process_deletions
        from . import remote_agent
        from .host_setup import machine_counts, machines_with_counts
        from .models import TerminalCleanup, TerminalSlot
        from .test_terminal_profile import make_profile

        self.redeem()
        self.h.capacity = 1
        self.h.save(update_fields=['capacity'])
        self.template.broker = '*'
        self.template.save(update_fields=['broker'])
        provisioning.prepare(self.root, self.a.pk, self.template.pk)
        account = str(self.a.pk)
        target = self.folder / 'terminals' / self.a.pk.hex / 'terminal64.exe'
        target.parent.mkdir(parents=True)
        target.write_bytes(b'fixture')
        workspace = self.folder / 'workspaces' / account
        workspace.mkdir(parents=True)
        peer = self.folder / 'terminals' / self.b.pk.hex
        peer.mkdir()
        roaming = self.folder / 'roaming'
        profile = make_profile(roaming, target)
        other = make_profile(roaming, peer / 'terminal64.exe')
        config = self.folder / 'configs' / (account + '.json')
        config.parent.mkdir()
        config.write_text('{}')
        def counts():
            row = machine_counts(machines_with_counts().get(pk=self.h.pk))
            return tuple(row[key] for key in ('in_use','reserved','cleaning','available','cleanup_overdue'))

        self.assertEqual(counts(), (1,0,0,0,False))
        from types import SimpleNamespace
        from .account_configuration import write_manifest
        from .models import AccountManifestCleanup
        confirm_removal(self.root, self.a, self.a.label, schedule=False)
        with self.settings(ACCOUNT_RUNTIME_ROOT=self.folder / 'linux'):
            central = write_manifest(SimpleNamespace(manifest={'binding': {'account_id': account}}),
                                     account + '.json')
            with self.captureOnCommitCallbacks(execute=True):
                process_deletions()
                self.assertTrue(central.exists())
            self.assertFalse(central.exists() or AccountManifestCleanup.objects.exists())
        self.assertTrue(config.exists() and target.exists())
        self.assertEqual(counts(), (0,0,1,0,False))
        self.assertEqual(self.h.used_slots(), 1)
        TerminalCleanup.objects.update(retry_at=timezone.now()-timedelta(minutes=3))
        self.assertEqual(counts(), (0,0,1,0,True))
        agent = object.__new__(remote_agent.Agent)
        agent.state = agent.health_task = None
        agent.release_reported = True
        agent.releases, agent.checks, agent.next_start, agent.next_observe = {}, {}, {}, {}
        process = Mock()
        process.poll.return_value = None
        agent.children = {account: ('fixture', process)}
        agent.post = lambda action, **fields: self.post(action=action, **fields)
        # Keep the real agent and sync handler on the same test transaction.
        def inline(fn, *args):
            future = Future()
            future.set_result(fn(*args))
            return future
        agent.release_pool = Mock()
        agent.release_pool.submit.side_effect = inline
        with (patch.dict(os.environ, APPDATA=str(roaming)), patch.object(remote_agent, 'ROOT', self.folder),
              patch.object(remote_agent, 'TERMINALS', target.parent.parent),
              patch('operations.terminal_process.stop_terminal') as stop):
            agent.cycle()
            agent.cycle()
        process.terminate.assert_called_once()
        process.wait.assert_called_once()
        stop.assert_called_once_with(target)
        self.assertTrue(peer.is_dir() and other.is_dir())
        self.assertFalse(config.exists() or target.parent.exists() or workspace.exists() or profile.exists())
        self.assertFalse(TerminalCleanup.objects.exists() or TerminalSlot.objects.filter(host=self.h).exists())
        self.assertEqual(counts(), (0,0,0,1,False))

    def test_remote_profile_failure_withholds_confirmation_until_reclaimed(self):
        import os
        from unittest.mock import patch
        from trading.account_removal import confirm_removal, process_deletions
        from . import remote_agent
        from .models import TerminalCleanup, TerminalSlot
        from .test_terminal_profile import make_profile

        self.redeem()
        provisioning.prepare(self.root, self.a.pk, self.template.pk)
        account = str(self.a.pk)
        target = self.folder / 'terminals' / self.a.pk.hex / 'terminal64.exe'
        roaming = self.folder / 'roaming'
        profile = make_profile(roaming, target)
        marker = profile / 'origin.txt'
        marker.write_text(str(self.folder), encoding='utf-16')
        confirm_removal(self.root, self.a, self.a.label, schedule=False)
        process_deletions()
        item, = self.post(action='list')['cleanups']
        agent = object.__new__(remote_agent.Agent)
        agent.children, agent.checks, agent.next_start, agent.next_observe = {}, {}, {}, {}
        agent.post = lambda action, **fields: self.post(action=action, **fields)
        with (patch.dict(os.environ, APPDATA=str(roaming)), patch.object(remote_agent, 'ROOT', self.folder),
              patch.object(remote_agent, 'TERMINALS', target.parent.parent),
              patch('operations.terminal_process.stop_terminal')):
            with self.assertRaisesRegex(ValueError, 'another installation'):
                agent.cleanup(account, item)
            self.assertEqual(TerminalCleanup.objects.get().issue, 'files')
            self.assertFalse(TerminalSlot.objects.get(pk=item['slot']).enabled)
            self.assertTrue(marker.is_file())
            marker.write_text(str(target.parent), encoding='utf-16')
            TerminalCleanup.objects.update(retry_at=timezone.now())
            agent.cleanup(account, item)
        self.assertFalse(profile.exists() or TerminalCleanup.objects.exists())
        self.assertFalse(TerminalSlot.objects.filter(pk=item['slot']).exists())

    def test_remote_terminal_removal_requires_current_claim_and_retries_failure(self):
        from .models import TerminalCleanup, TerminalSlot
        from trading.account_removal import confirm_removal, process_deletions
        self.redeem()
        provisioning.prepare(self.root,self.a.pk,self.template.pk)
        slot=self.a.terminalpreparation.slot_id
        self.assertTrue(confirm_removal(self.root,self.a,self.a.label,schedule=False))
        process_deletions()
        request=dict(account=str(self.a.pk),slot=str(slot))
        self.assertEqual(self.post(action='list')['cleanups'],[request])
        with self.assertRaises(Rejected):
            self.post(action='confirm_cleanup',claim='stale',**request)
        claim=self.post(action='claim_cleanup',**request)['claim']
        self.assertNotIn('cleanups',self.post(action='list'))
        self.assertEqual(self.post(action='cleanup_failed',claim=claim,**request)['status'],'RETRY')
        self.assertFalse(TerminalSlot.objects.get(pk=slot).enabled)
        TerminalCleanup.objects.update(retry_at=timezone.now())
        current=self.post(action='claim_cleanup',**request)['claim']
        with self.assertRaises(Rejected):
            self.post(action='confirm_cleanup',claim=claim,**request)
        self.assertEqual(self.post(action='confirm_cleanup',claim=current,**request)['status'],'REMOVED')
        self.assertFalse(TerminalSlot.objects.filter(pk=slot).exists())
        self.assertFalse(TerminalCleanup.objects.exists())

    def test_remote_agent_cleans_only_the_claimed_terminal_and_its_runtime_files(self):
        from unittest.mock import Mock, patch
        from . import remote_agent
        agent=object.__new__(remote_agent.Agent)
        agent.post=Mock(return_value={'status':'CLEANUP_AUTHORIZED','claim':'a'})
        agent.children,agent.checks,agent.next_start,agent.next_observe={},{},{},{}
        account=str(self.a.pk)
        terminal=self.folder/'terminals'/self.a.pk.hex/'terminal64.exe'
        terminal.parent.mkdir(parents=True)
        terminal.write_bytes(b'fixture')
        workspaces=self.folder/'workspaces'
        (workspaces/account).mkdir(parents=True)
        peer=workspaces/str(self.b.pk)
        peer.mkdir()
        with patch.object(remote_agent,'ROOT',self.folder),patch.object(remote_agent,'TERMINALS',terminal.parent.parent),patch(
                'operations.terminal_process.stop_terminal') as stop:
            agent.cleanup(account,{'slot':str(uuid4())})
        stop.assert_called_once_with(terminal)
        self.assertFalse(terminal.parent.exists() or (workspaces/account).exists())
        self.assertTrue(peer.exists())
        self.assertEqual([call.args[0] for call in agent.post.call_args_list],['claim_cleanup','confirm_cleanup'])
        self.assertEqual(agent.post.call_args.kwargs['claim'],'a')

    def test_imported_cleanup_is_never_sent_as_a_private_slot(self):
        from trading.account_removal import confirm_removal, process_deletions
        from .models import TerminalPreparation
        self.redeem()
        provisioning.prepare(self.root,self.a.pk,self.template.pk)
        TerminalPreparation.objects.filter(pk=self.a.pk).update(code='EXISTING_OBSERVER_PREPARED')
        request = dict(account=str(self.a.pk), slot=str(self.a.terminalpreparation.slot_id))
        confirm_removal(self.root,self.a,self.a.label,schedule=False)
        process_deletions()
        listing = self.post(action='list')
        self.assertNotIn('cleanups',listing)
        self.assertEqual(listing['runtime_cleanups'],[request])
        proof = self.post(action='claim_cleanup',**request)
        self.assertTrue(proof['runtime_only'])
        self.assertEqual(self.post(action='confirm_cleanup',claim=proof['claim'],**request)['status'],'REMOVED')

    def test_remote_deletion_never_requests_credentials_or_a_login(self):
        from .models import AccountConfiguration
        from trading.account_removal import confirm_removal, process_deletions
        from worker_gateway.models import HostCheck
        from django.conf import settings
        self.redeem()
        account=str(self.a.pk)
        raw=json.dumps([self.a.broker.lower(),self.a.server.lower(),'12345']).encode()
        self.a.identity_fingerprint=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),raw,hashlib.sha256).hexdigest()
        self.a.save()
        provisioning.prepare(self.root,self.a.pk,self.template.pk)
        enrollment.enroll(self.user,self.a.pk,'12345','test-only-password')
        login=self.post(action='credentials',account=account)
        result=dict(status='DEMO_LOGIN_VERIFIED',orders_sent=0,snapshot=dict(positions=0,pending=0))
        self.post(action='observation',account=account,version=login['version'],token=login['token'],result=result)
        cfg=AccountConfiguration.objects.create(account=self.a,actor=self.root,state='APPROVED',digest='a'*64,
            manifest={},enrollment_version=login['version'])
        slot = self.a.terminalpreparation.slot_id
        confirm_removal(self.root,self.a,self.a.label,schedule=False)
        listing = self.post(action='list')
        self.assertNotIn(account,listing['accounts'])
        self.assertNotIn('deletion_checks',listing)
        self.assertFalse(HostCheck.objects.exists())
        with self.assertRaises(Rejected):
            self.post(action='credentials',account=account)
        process_deletions()
        self.assertEqual(self.post(action='list')['cleanups'],[dict(account=account,slot=str(slot))])

    def test_scope_rotation_replay_and_revocation(self):
        key=self.redeem()
        with self.assertRaises(Rejected):
            enroll_host(self.h.pk,self.token)
        path=f'/v1/hosts/{self.h.pk}/sync/'
        def headers():
            stamp=str(int(timezone.now().timestamp())); nonce=uuid4().hex
            return {'x-worker-key':key['key_id'],'x-worker-timestamp':stamp,'x-worker-nonce':nonce,
                'x-worker-signature':signature(key['secret'],key['key_id'],'POST',path,stamp,nonce,b'{}')}
        h=headers()
        self.assertEqual(verify(h,'POST',path,b'{}',self.h.pk,'host.sync'),self.worker)
        with self.assertRaises(Rejected): verify(h,'POST',path,b'{}',self.h.pk,'host.sync')
        with self.assertRaises(Rejected): verify(headers(),'POST',path,b'{}',self.a.pk,'native.authorize')
        with self.assertRaises(Rejected): verify(headers(),'POST',path,b'{}',uuid4(),'host.sync')
        self.redeem()
        with self.assertRaises(Rejected): verify(headers(),'POST',path,b'{}',self.h.pk,'host.sync')
        revoke(self.root,self.h.pk)
        with self.assertRaises(Rejected): self.post(action='list')

    def test_host_key_rollover_survives_a_lost_response_and_preserves_account_identity(self):
        original=self.redeem()
        key=Credential.objects.get(pk=original['key_id'])
        key.expires_at=timezone.now()+timedelta(days=6)
        key.save(update_fields=['expires_at'])
        def send(action,pk):
            return sync(self.h.pk,self.worker,json.dumps({'action':action}).encode(),credential_id=pk)
        first=send('rotate',key.pk)
        self.assertEqual(first,send('rotate',key.pk))
        self.assertEqual(send('list',first['key_id']),{'accounts':[]})
        with self.assertRaises(Rejected): send('list',key.pk)
        self.assertEqual(HostConnection.objects.get(host=self.h).worker_id,self.worker)

    def test_expired_invitation_and_customer_denied(self):
        with self.assertRaises(PermissionDenied):
            invite(self.user,self.h.pk)
        token=invite(self.root,self.h.pk).split('.')[1]
        HostConnection.objects.filter(host=self.h).update(invitation_expires=timezone.now()-timedelta(seconds=1))
        with self.assertRaises(Rejected): enroll_host(self.h.pk,token)

    @override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True)
    def test_remote_real_directory_error_blocks_activation_until_verified(self):
        from django.conf import settings
        from django.urls import reverse
        self.redeem()
        login='12345'
        self.a.owner=self.root
        self.a.environment='live'
        self.a.server='Exness-MT5Real24'
        raw=json.dumps([self.a.broker.lower(),self.a.server.lower(),login]).encode()
        self.a.identity_fingerprint=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),raw,hashlib.sha256).hexdigest()
        self.a.save()
        provisioning.prepare(self.root,self.a.pk,self.template.pk)
        enrollment.enroll(self.root,self.a.pk,login,'test-only-password')
        account=str(self.a.pk)
        self.client.force_login(self.root)
        def activate():
            return self.client.post(reverse('account-automation',args=[account]),{'action':'activate'},
                                    HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        def state():
            return self.client.get(reverse('account-activity',args=[account])).json()
        self.assertEqual(activate().status_code,409)
        job=self.post(action='credentials',account=account)
        self.assertEqual(BrokerEnrollment.objects.get(pk=account).code,'LIVE_LOGIN_CHECKING')
        self.assertEqual(state()['access_notice']['title'],'Verifying MT5 login')
        self.post(action='observation',account=account,version=job['version'],token=job['token'],
                  result={'status':'PORTABLE_DIRECTORY_UNAVAILABLE','orders_sent':0})
        row=BrokerEnrollment.objects.get(pk=account)
        self.assertIsNotNone(row.next_attempt_at)
        blocked=activate()
        self.assertEqual(blocked.status_code,409)
        self.assertIn('Broker server lookup failed',blocked.json()['error'])
        self.assertIn('scheduled',enrollment.connect_once(self.root,account)['reason'])
        self.assertEqual(BrokerEnrollment.objects.get(pk=account).next_attempt_at,row.next_attempt_at)
        notice=state()['access_notice']
        self.assertTrue(notice['verification_required'] and notice['blocked'])
        self.assertIn('Exness-MT5Real24',notice['message'])
        self.assertFalse(notice['can_resume'])
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a).exists())
        self.h.heartbeat_at=timezone.now()-timedelta(minutes=5)
        self.h.save(update_fields=['heartbeat_at'])
        self.assertEqual(state()['access_notice']['title'],'Waiting for a connection')
        self.assertIn('reconnect',enrollment.connect_once(self.root,account)['reason'])
        self.post(action='list')
        BrokerEnrollment.objects.filter(pk=account).update(next_attempt_at=None)
        job=self.post(action='credentials',account=account)
        self.post(action='observation',account=account,version=job['version'],token=job['token'],
                  result={'status':'LIVE_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':0,'pending':0}})
        with self.settings(NATIVE_GRANTS_ENABLED=False):
            self.assertIn('WEB_NATIVE_GRANTS_ENABLED',state()['access_notice']['message'])
        recovered=state()
        self.assertTrue(recovered['login_verified'])
        self.assertTrue(recovered['access_notice']['blocked'])
        self.assertIn('broker preset', recovered['access_notice']['message'])
        self.assertFalse(recovered['activated'])
        # Restoring the login clears the directory failure. A matching policy
        # is a separate prerequisite for offering the activation action.
        from .models import BrokerAutomationPreset
        BrokerAutomationPreset.objects.create(template=self.template, actor=self.root,
                                              server=self.a.server.lower(), policy={})
        self.assertFalse(state()['access_notice']['blocked'])
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a,desired='running').exists())
        BrokerEnrollment.objects.filter(pk=account).update(code='DEMO_LOGIN_VERIFIED')
        self.assertFalse(state()['login_verified'])
        self.assertEqual(activate().status_code,409)

    def rejected_first_login(self, code='BROKER_LOGIN_REJECTED'):
        from django.conf import settings
        self.redeem()
        raw = json.dumps([self.a.broker.lower(), self.a.server.lower(), '12345']).encode()
        self.a.pending_fingerprint = hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(), raw, hashlib.sha256).hexdigest()
        self.a.identity_fingerprint = None
        self.a.save()
        provisioning.prepare(self.root, self.a.pk, self.template.pk)
        enrollment.enroll(self.user, self.a.pk, '12345', 'fixture-password')
        key = str(self.a.pk)
        job = self.post(action='credentials', account=key)
        self.post(action='observation', account=key, version=job['version'], token=job['token'],
                  result={'status':code, 'orders_sent':0})
        return dict(account=key, slot=str(self.a.terminalpreparation.slot_id))

    def test_owner_cli_pauses_and_resumes_the_same_verification(self):
        from io import StringIO
        import json
        from django.core.management import call_command, CommandError
        key = self.rejected_first_login('MT5_CONNECTION_FAILED')['account']

        def invoke(action):
            output = StringIO()
            call_command('product_enrollment', action, user=self.root.username, account=key, stdout=output)
            result = json.loads(output.getvalue())
            self.assertEqual(result['orders_sent'], 0)
            return result['status']

        self.assertEqual(invoke('pause-verification'), 'VERIFICATION_PAUSED')
        self.assertNotIn(key, self.post(action='list')['accounts'])
        with self.assertRaises(CommandError):
            invoke('pause-verification')
        self.assertEqual(invoke('resume-verification'), 'REMOTE_VERIFICATION_PENDING')
        self.assertIn(key, self.post(action='list')['accounts'])

    def test_failed_login_can_pause_replace_resume_and_delete_during_a_check(self):
        from django.urls import reverse
        from trading.account_removal import process_deletions
        from .models import AccountDeletion
        request = self.rejected_first_login('MT5_CONNECTION_FAILED')
        key = request['account']
        url = reverse('account-connection', args=[key])
        self.client.force_login(self.root)
        page = self.client.get(url, secure=True)
        self.assertContains(page, 'Stop automatic checks')
        self.assertContains(page, 'Save replacement credentials')
        self.assertContains(page, reverse('account-removal', args=[key]))
        opts = dict(secure=True, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        with self.assertRaises(PermissionDenied):
            enrollment.set_retry_paused(type(self.user).objects.create_user('stranger', 'stranger@example.test'), self.a.pk, paused=True)
        BrokerEnrollment.objects.filter(pk=key).update(next_attempt_at=None)
        stale = self.post(action='credentials', account=key)
        paused = self.client.post(url, {'action':'pause-verification'}, **opts)
        self.assertContains(paused, 'Resume verification')
        self.assertNotIn(key, self.post(action='list')['accounts'])
        with self.assertRaises(Rejected):
            self.post(action='observation', account=key, version=stale['version'], token=stale['token'],
                      result={'status':'MT5_CONNECTION_FAILED','orders_sent':0})
        resumed = self.client.post(url, {'action':'resume-verification'}, **opts)
        self.assertContains(resumed, 'Stop automatic checks')
        self.assertIn(key, self.post(action='list')['accounts'])
        self.client.post(url, {'action':'pause-verification'}, **opts)
        change = {'action':'enroll','login':'12345','password':'replacement-test'}
        saved = self.client.post(url, change, **opts)
        self.assertNotContains(saved, change['password'])
        new = self.post(action='credentials', account=key)
        self.assertNotEqual(new['version'], stale['version'])
        self.assertEqual(new['credentials']['password'], change['password'])
        url = reverse('account-removal', args=[key])
        self.assertEqual(self.client.post(url, {'confirmation':'wrong'}, **opts).status_code, 400)
        self.assertEqual(self.client.post(url, {'confirmation':self.a.label}, **opts).status_code, 202)
        self.assertTrue(AccountDeletion.objects.filter(pk=key).exists())
        with self.assertRaises(Rejected):
            self.post(action='observation', account=key, version=new['version'], token=new['token'],
                      result={'status':'MT5_CONNECTION_FAILED','orders_sent':0})
        process_deletions()
        self.assertEqual(self.post(action='list')['cleanups'], [request])

    def report_job(self):
        from reporting.collection import collect_worker_tick
        key = self.rejected_first_login('MT5_CONNECTION_FAILED')['account']
        BrokerEnrollment.objects.filter(pk=key).update(next_attempt_at=None)
        job = self.post(action='credentials', account=key)
        self.post(action='observation', account=key, version=job['version'], token=job['token'],
                  result={'status':'DEMO_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':0,'pending':0}})
        self.a.refresh_from_db()
        self.assertEqual(collect_worker_tick(self.a, self.root)['status'], 'REMOTE_REQUESTED')
        self.assertEqual(collect_worker_tick(self.a, self.root)['status'], 'NOT_DUE')
        facts = dict(server=self.a.server, login='12345', mode=0, positions=0, pending=0,
                     terminal=self.a.terminalpreparation.slot.terminal_path)
        ping = dict(action='heartbeat', account=key, observation=facts)
        self.assertEqual(self.post(**ping), {'status':'OBSERVED'})
        page = self.post(**ping, reporting=1)['report']
        self.assertNotIn('report', self.post(**ping, reporting=1))
        data = dict(schema=1, collection_id=str(uuid4()), observed_at=timezone.now().isoformat(),
                    window_start=page['start'], window_end=page['end'], positions=[], deals=[],
                    account=dict(login=12345, server=self.a.server, currency='USD', environment='demo',
                                 balance=100, equity=100, profit=0, margin=0, margin_free=100, credit=0))
        return dict(action='report', account=key, token=page['token'], capture=data)

    def test_periodic_login_yields_to_due_capture_then_runs_on_the_next_poll(self):
        from unittest.mock import patch
        from reporting.models import CollectionProgress
        body = self.report_job()
        self.assertEqual(self.post(**body)['status'], 'REPORT_IMPORTED')
        account = body['account']
        p = CollectionProgress.objects.get(account_id=account)
        due = p.next_due_at - timedelta(seconds=5)
        BrokerEnrollment.objects.filter(pk=account).update(next_attempt_at=due)
        # The remote agent asks for credentials first. IDLE lets it send the
        # observation now instead of waiting through another 30-second cycle.
        with patch('django.utils.timezone.now', return_value=due):
            self.assertEqual(self.post(action='credentials', account=account), {'status':'IDLE'})
            facts = dict(server=self.a.server, login='12345', mode=0, positions=0, pending=0,
                         terminal=self.a.terminalpreparation.slot.terminal_path)
            ping = dict(action='heartbeat', account=account, observation=facts, reporting=1)
            page = self.post(**ping)['report']
            self.assertNotIn('report', self.post(**ping))
            self.assertEqual(self.post(action='credentials', account=account), {'status':'IDLE'})
            body['token'] = page['token']
            body['capture'].update(collection_id=str(uuid4()), observed_at=due.isoformat(),
                                   window_start=page['start'], window_end=page['end'])
            self.assertEqual(self.post(**body)['status'], 'REPORT_IMPORTED')
        with patch('django.utils.timezone.now', return_value=due+timedelta(seconds=32)):
            self.assertEqual(self.post(action='credentials', account=account)['status'], 'VERIFY')

    def test_slow_reporting_cannot_starve_login_or_override_a_live_capture(self):
        from unittest.mock import patch
        from reporting.models import CollectionProgress
        body = self.report_job()
        account = body['account']
        p = CollectionProgress.objects.get(account_id=account)
        BrokerEnrollment.objects.filter(pk=account).update(next_attempt_at=timezone.now()-timedelta(minutes=3))
        self.assertEqual(self.post(action='credentials', account=account), {'status':'IDLE'})
        with patch('django.utils.timezone.now', return_value=p.next_due_at+timedelta(seconds=1)):
            self.assertEqual(self.post(action='credentials', account=account)['status'], 'VERIFY')

    def test_late_report_precedes_scheduled_recheck_and_failed_capture_keeps_backoff(self):
        from reporting.models import CollectionProgress
        body = self.report_job()
        account = body['account']
        self.assertEqual(self.post(**body)['status'], 'REPORT_IMPORTED')
        now = timezone.now()
        BrokerEnrollment.objects.filter(pk=account).update(next_attempt_at=now)
        CollectionProgress.objects.filter(account_id=account).update(
            succeeded_at=now-timedelta(seconds=85), next_due_at=now-timedelta(seconds=25))
        self.assertEqual(self.post(action='credentials', account=account), {'status':'IDLE'})
        CollectionProgress.objects.filter(account_id=account).update(
            status='COLLECTION_FAILED',failure_count=1,next_due_at=now+timedelta(seconds=5))
        facts = dict(server=self.a.server, login='12345', mode=0, positions=0, pending=0,
                     terminal=self.a.terminalpreparation.slot.terminal_path)
        self.assertNotIn('report', self.post(action='heartbeat',account=account,observation=facts,reporting=1))
        self.assertEqual(self.post(action='credentials',account=account)['status'], 'VERIFY')

    def test_due_request_yields_only_until_bounded_login_deadline(self):
        from reporting.models import CollectionProgress
        body = self.report_job()
        self.assertEqual(self.post(**body)['status'], 'REPORT_IMPORTED')
        account = body['account']
        now = timezone.now()
        CollectionProgress.objects.filter(account_id=account).update(status='REMOTE_REQUESTED')
        BrokerEnrollment.objects.filter(pk=account).update(next_attempt_at=now)
        self.assertEqual(self.post(action='credentials', account=account), {'status':'IDLE'})
        BrokerEnrollment.objects.filter(pk=account).update(next_attempt_at=now-timedelta(seconds=91))
        self.assertEqual(self.post(action='credentials', account=account)['status'], 'VERIFY')

    def test_new_credentials_do_not_wait_for_the_previous_reporting_cursor(self):
        body = self.report_job()
        enrollment.enroll(self.user, self.a.pk, '12345', 'fixture-replacement')
        self.assertEqual(self.post(action='credentials', account=body['account'])['status'], 'VERIFY')
        with self.assertRaises(Rejected):
            self.post(**body)

    def test_normal_heartbeat_does_not_request_a_report_early(self):
        from unittest.mock import patch
        from reporting.models import CollectionProgress
        body = self.report_job()
        self.assertEqual(self.post(**body)['status'], 'REPORT_IMPORTED')
        p = CollectionProgress.objects.get(account=self.a)
        facts = dict(server=self.a.server, login='12345', mode=0, positions=0, pending=0,
                     terminal=self.a.terminalpreparation.slot.terminal_path)
        with patch('django.utils.timezone.now', return_value=p.next_due_at-timedelta(seconds=1)):
            self.assertNotIn('report', self.post(action='heartbeat', account=body['account'],
                             observation=facts, reporting=1))

    def test_remote_reporting_binds_login_imports_cashflow_and_fences_replay(self):
        from reporting.models import BrokerSnapshot, CollectionProgress, Deal
        body = self.report_job()
        for changed in ({'token':'invalid'}, {'account':str(self.b.pk)}):
            with self.assertRaises(Rejected):
                self.post(**{**body, **changed})
        body['capture']['deals'] = [dict(ticket=7, time_msc=int((timezone.now()-timedelta(hours=1)).timestamp()*1000),
            type=2, entry=0, position_id=0, symbol='', volume=0, price=0, profit=100, commission=0, swap=0, fee=0)]
        self.assertEqual(self.post(**body)['status'], 'REPORT_IMPORTED')
        self.assertEqual(CollectionProgress.objects.get(account=self.a).status, 'CAUGHT_UP')
        self.assertEqual(BrokerSnapshot.objects.get(account=self.a).balance, 100)
        self.assertEqual(Deal.objects.get(account=self.a).kind, 'cashflow')
        with self.assertRaises(Rejected):
            self.post(**body)
        self.assertFalse(AccountRuntimeControl.objects.exists())

    def test_wrong_login_does_not_advance_coverage_or_change_verification(self):
        from reporting.models import BrokerSnapshot, CollectionProgress
        body = self.report_job()
        body['capture']['account']['login'] += 1
        self.assertEqual(self.post(**body)['status'], 'REPORT_FAILED')
        self.assertIsNone(CollectionProgress.objects.get(account=self.a).covered_until)
        self.assertFalse(BrokerSnapshot.objects.exists())
        self.assertEqual(BrokerEnrollment.objects.get(pk=self.a.pk).code, 'DEMO_LOGIN_VERIFIED')

    def test_report_page_shrinks_without_gaps_and_bounds_gateway_payload(self):
        from .remote_agent import report_page
        from unittest.mock import patch
        now = timezone.now()
        cursor = now - timedelta(hours=1)
        request = dict(start=(now-timedelta(days=1)).isoformat(), end=now.isoformat(),
                       cursor=cursor.isoformat(), clock='utc')
        with patch('reporting.mt5_source.capture', side_effect=[{'pad':'a'*66000},
                {'pad':'a'*66000}, {'fits':True}]) as capture:
            self.assertEqual(report_page(None, 'test', request), {'fits':True})
        self.assertEqual(capture.call_args.args[2:], (cursor, cursor+timedelta(minutes=30)))
        self.assertTrue(capture.call_args.kwargs['portable'])

    def test_remote_capture_rejected_after_password_change(self):
        from reporting.models import BrokerSnapshot
        body = self.report_job()
        enrollment.enroll(self.user, self.a.pk, '12345', 'fixture-updated')
        with self.assertRaises(Rejected):
            self.post(**body)
        self.assertFalse(BrokerSnapshot.objects.exists())

    def test_replacement_refresh_keeps_private_slot_until_confirmed(self):
        from django.core.exceptions import ValidationError
        request = self.rejected_first_login()
        account = request['account']
        self.assertNotIn('cleanups', self.post(action='list'))
        self.assertEqual(self.post(action='credentials', account=account)['status'], 'IDLE')
        enrollment.enroll(self.user, self.a.pk, '12345', 'replacement')
        self.assertEqual(self.post(action='list'), {'accounts':[], 'cleanups':[request]})
        with self.assertRaises(Rejected):
            self.post(action='credentials', account=account)
        with self.assertRaises(Rejected):
            self.post(action='claim_cleanup', account=account, slot=str(uuid4()))
        proof = self.post(action='claim_cleanup', **request)
        with self.assertRaises(ValidationError):
            enrollment.enroll(self.user, self.a.pk, '12345', 'another')
        with self.assertRaises(Rejected):
            self.post(action='claim_cleanup', **request)
        self.assertEqual(self.post(action='cleanup_failed', claim=proof['claim'], **request)['status'], 'RETRY')
        self.assertEqual(self.post(action='list'), {'accounts':[]})
        BrokerEnrollment.objects.filter(pk=account).update(lease_until=timezone.now()-timedelta(seconds=1))
        current = self.post(action='claim_cleanup', **request)
        with self.assertRaises(Rejected):
            self.post(action='confirm_cleanup', claim=proof['claim'], **request)
        self.post(action='confirm_cleanup', claim=current['claim'], **request)
        self.assertEqual(self.post(action='list'), {'accounts':[account]})
        job = self.post(action='credentials', account=account)
        self.assertTrue(job['initial_login'])
        self.assertEqual(job['credentials']['password'], 'replacement')
        self.post(action='observation', account=account, version=job['version'], token=job['token'],
                  result={'status':'DEMO_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':0,'pending':0}})
        self.a.refresh_from_db()
        self.assertEqual(str(self.a.accountworker.slot_id), request['slot'])
        self.assertTrue(self.a.accountworker.slot.enabled)
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a).exists())
        with self.assertRaises(Rejected):
            self.post(action='claim_cleanup', **request)

    def test_failed_directory_only_rebuilds_once(self):
        request = self.rejected_first_login('DIRECTORY_WIZARD_TIMEOUT')
        self.assertEqual(self.post(action='list')['cleanups'], [request])
        proof = self.post(action='claim_cleanup', **request)
        self.post(action='confirm_cleanup', claim=proof['claim'], **request)
        BrokerEnrollment.objects.filter(pk=self.a.pk).update(next_attempt_at=None)
        job = self.post(action='credentials', account=request['account'])
        self.post(action='observation', account=request['account'], version=job['version'], token=job['token'],
                  result={'status':'DIRECTORY_WIZARD_TIMEOUT', 'orders_sent':0})
        self.assertNotIn('cleanups', self.post(action='list'))

    def test_any_prior_verification_protects_terminal_from_refresh(self):
        self.rejected_first_login()
        self.a.brokerenrollment.events.create(code='DEMO_LOGIN_VERIFIED')
        enrollment.enroll(self.user, self.a.pk, '12345', 'replacement')
        self.assertNotIn('cleanups', self.post(action='list'))

    def test_first_login_is_account_bound_and_stays_stopped(self):
        from django.conf import settings
        self.redeem()
        self.assertEqual(self.post(action='list'), {'accounts': []})
        login='12345'
        raw=json.dumps([self.a.broker.lower(),self.a.server.lower(),login]).encode()
        self.a.identity_fingerprint=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),raw,hashlib.sha256).hexdigest()
        self.a.save()
        provisioning.prepare(self.root,self.a.pk,self.template.pk)
        enrollment.enroll(self.user,self.a.pk,login,'test-only-password')
        account=str(self.a.pk)
        self.assertEqual(self.post(action='list')['accounts'],[account])
        with self.assertRaises(Rejected): self.post(action='credentials',account=str(self.b.pk))
        job=self.post(action='credentials',account=account)
        self.assertEqual(job['credentials']['login'],login)
        self.assertNotEqual(job['key'],settings.ACCOUNT_FINGERPRINT_KEY)
        self.assertFalse(AccountRuntimeControl.objects.filter(account=self.a,desired='running').exists())
        result={'status':'DEMO_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':0,'pending':0}}
        self.post(action='observation',account=account,version=job['version'],token=job['token'],result=result)
        self.assertEqual(BrokerEnrollment.objects.get(pk=self.a.pk).code,'DEMO_LOGIN_VERIFIED')
        with self.assertRaises(Rejected):
            self.post(action='observation',account=account,version=job['version'],token=job['token'],result=result)
        self.assertEqual(self.post(action='work',account=account,running=''),{'action':'idle'})
        from .account_credentials import create
        from worker_gateway.security import cipher
        key=Credential.objects.get(pk=create(self.root,self.a.pk)['key_id'])
        self.assertEqual(key.worker.host_agent_id,self.worker)
        def account_auth():
            body=b'{}'
            path=f'/v1/accounts/{account}/native-grant/'
            ts=str(int(timezone.now().timestamp()))
            nonce=uuid4().hex
            secret=cipher().decrypt(key.encrypted_secret.encode()).decode()
            h={'x-worker-key':str(key.pk),'x-worker-timestamp':ts,'x-worker-nonce':nonce,
               'x-worker-signature':signature(secret,key.pk,'POST',path,ts,nonce,body)}
            return verify(h,'POST',path,body,self.a.pk,'native.authorize')
        self.assertEqual(account_auth(),key.worker_id)
        self.redeem()
        with self.assertRaises(Rejected): account_auth()
        replacement=create(self.root,self.a.pk)
        self.assertNotEqual(replacement['key_id'],str(key.pk))

    def test_diagnostics_accept_only_the_assigned_account_and_known_error_codes(self):
        from django.conf import settings
        from .server_health import request_check
        self.redeem()
        raw = json.dumps([self.a.broker.lower(), self.a.server.lower(), '12345']).encode()
        self.a.identity_fingerprint = hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(), raw, hashlib.sha256).hexdigest()
        self.a.save()
        provisioning.prepare(self.root, self.a.pk, self.template.pk)
        enrollment.enroll(self.user,self.a.pk,'12345','test-only-password')
        account = str(self.a.pk)
        item = request_check(self.root, self.h.pk)
        facts = dict(agent='1.4',python='3.13.17',open_accounts=[account],template_sha256=None)
        for invalid in ({str(uuid4()):'desktop'},{account:'private text'},{account:[]},[]):
            with self.assertRaises(Rejected):
                self.post(action='health_report',challenge=str(item.challenge),
                          facts=dict(facts,observation_issues=invalid))
        facts['observation_issues'] = {account:'timeout'}
        self.post(action='health_report', challenge=str(item.challenge), facts=facts)
        item.refresh_from_db()
        self.assertEqual(item.facts, facts)

    def test_observation_issues_clear_only_after_successful_heartbeat(self):
        from pathlib import Path
        from unittest.mock import Mock, patch
        from .remote_agent import Agent
        agent = object.__new__(Agent)
        agent.observation_issues = {}
        account = str(self.a.pk)
        target = Path(self.a.pk.hex) / 'terminal64.exe'
        agent.post = Mock(side_effect=OSError('gateway unavailable'))
        with patch('operations.remote_agent.subprocess.CREATE_NO_WINDOW', 0, create=True), \
                patch('operations.remote_agent.subprocess.run') as run:
            run.return_value = Mock(returncode=54,stderr='private message')
            agent.observe(account, target)
            self.assertEqual(agent.observation_issues,{account:'timeout'})
            agent.post.assert_not_called()
            run.return_value = Mock(returncode=0,stdout='{"pending":0}')
            with self.assertRaises(OSError):
                agent.observe(account, target)
            self.assertEqual(agent.observation_issues,{account:'gateway'})
            agent.post.side_effect = None
            agent.post.return_value = {}
            agent.observe(account, target)
            self.assertEqual(agent.observation_issues,{})
            agent.post.assert_called_with('heartbeat',account=account,observation={'pending':0},reporting=1)

    def test_authenticated_worker_health_check_is_scoped_fresh_and_read_only(self):
        from .server_health import request_check
        from .models import ServerHealthCheck
        self.redeem()
        item = request_check(self.root, self.h.pk)
        self.assertEqual(request_check(self.root, self.h.pk).challenge, item.challenge)
        challenge = self.post(action='list')['health_check']
        self.assertEqual(challenge, str(item.challenge))
        facts = dict(agent='1.1',python='3.13.17',open_accounts=[],template_sha256=None)
        with self.assertRaises(Rejected):
            self.post(action='health_report',challenge=str(uuid4()),facts=facts)
        self.assertEqual(self.post(action='health_report',challenge=challenge,facts=facts), {'status':'RECORDED'})
        self.assertNotIn('health_check',self.post(action='list'))
        self.assertEqual(ServerHealthCheck.objects.get(pk=self.h.pk).facts, facts)
