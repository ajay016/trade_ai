from datetime import timedelta
import hashlib
import hmac
import json
from uuid import uuid4
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from django.utils import timezone
from worker_gateway.models import HostConnection, Credential
from worker_gateway.security import Rejected, signature, verify
from .test_provisioning import PreparationFixtures
from .remote_hosts import invite, revoke, enroll_host, sync
from . import enrollment, provisioning
from .models import BrokerEnrollment, AccountRuntimeControl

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
