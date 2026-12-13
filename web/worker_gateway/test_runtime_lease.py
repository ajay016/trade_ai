import json
import time
from uuid import uuid4
from cryptography.fernet import Fernet
from django.test import TransactionTestCase,override_settings
from fastapi.testclient import TestClient
from operations.test_native_authorization import NativeAuthorizationFixtures
from .models import Worker
from .security import issue_key,signature
from .api import app


@override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True,
    WORKER_ALLOWED_HOSTS=['testserver'],WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode())
class RuntimeGatewayTests(NativeAuthorizationFixtures,TransactionTestCase):
    def test_signed_rotation_is_private_idempotent_and_acknowledged_with_new_key(self):
        from datetime import timedelta
        from operations import account_configuration as config
        from operations.models import AccountConfiguration
        from .models import Credential
        with override_settings(ACCOUNT_RUNTIME_ROOT=self.folder/'runtime'):
            self.key.scopes=sorted({'native.authorize','signals.consume','runtime.lease'})
            self.key.expires_at=self.now+timedelta(hours=12);self.key.save()
            manifest=dict(version=1,binding=dict(account_id=str(self.a.pk),identity_fingerprint=self.a.identity_fingerprint,
                terminal_path=self.approval.terminal_path),settings_digest='b'*64,
                settings=dict(broker_name=self.a.broker,expected_server=self.a.server),
                workspace=str(config.runtime_root()/'workspaces'),expires_at=self.approval.expires_at.isoformat(),key_id=str(self.key.pk))
            row=AccountConfiguration.objects.create(account=self.a,actor=self.root,manifest=manifest,digest=config.digest(manifest),
                enrollment_version=self.approval.enrollment_version,state='APPROVED',prepared_at=self.now,account_key='a'*64)
            self.approval.manifest_digest=row.digest;self.approval.save()
            result=self.send();self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(result.headers['cache-control'],'no-store')
            handover=result.json()['credential_rollover']
            self.assertEqual(self.send().json()['credential_rollover'],handover)
            previous,secret=self.key,self.secret
            self.key=Credential.objects.get(pk=handover['key_id']);self.secret=handover['secret']
            self.assertEqual(self.send().status_code,200)
            self.key,self.secret=previous,secret
            self.assertEqual(self.send().status_code,401)

    def setUp(self):
        super().setUp()
        self.identity=Worker.objects.create(pk=self.worker,label='runtime test');self.identity.accounts.add(self.a)
        self.key,self.secret=issue_key(self.identity,['runtime.lease'])

    def send(self,*,account=None,base='https://testserver',changes=None):
        path=f'/v1/accounts/{account or self.a.pk}/runtime-lease/'
        value=dict(epoch=3,settings_digest='b'*64,account_key='a'*64,
            identity=self.a.identity_fingerprint,terminal_path=self.approval.terminal_path)
        value.update(changes or {});body=json.dumps(value).encode()
        stamp=str(int(time.time()));nonce=uuid4().hex
        headers={'content-type':'application/json','x-worker-key':str(self.key.pk),'x-worker-timestamp':stamp,
            'x-worker-nonce':nonce,'x-worker-signature':signature(self.secret,self.key.pk,'POST',path,stamp,nonce,body)}
        with TestClient(app,base_url=base) as client:return client.post(path,content=body,headers=headers)

    def test_signed_lease_uses_authenticated_worker_and_exact_account(self):
        result=self.send();self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()['epoch'],3)
        self.assertEqual(self.send(account=self.b.pk).status_code,403)
        self.assertEqual(self.send(changes={'worker':str(uuid4())}).status_code,400)

    def test_mt5_wait_does_not_renew_or_disclose_other_denials(self):
        from operations.models import AccountWorker, AccountLease
        from django.utils import timezone
        previous = AccountLease.objects.get(pk=self.a.pk).expires_at
        observer = AccountWorker.objects.filter(pk=self.a.pk)
        observer.update(state='retry_wait', code='MT5_CONNECTION_FAILED')
        response = self.send()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {'error':'BROKER_OBSERVATION_STALE'})
        self.assertEqual(AccountLease.objects.get(pk=self.a.pk).expires_at, previous)
        self.assertEqual(self.send(changes={'identity':'f'*64}).json(), {'error':'COMMAND_NOT_READY'})
        observer.update(state='blocked', code='IDENTITY_MISMATCH')
        self.assertEqual(self.send().json(), {'error':'COMMAND_NOT_READY'})
        observer.update(state='observing', code='READ_ONLY_READY', last_success_at=timezone.now())
        self.assertEqual(self.send().json()['epoch'], 3)
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=timezone.now())
        self.assertEqual(self.send().json(), {'error':'RUNTIME_LEASE_EXPIRED'})
        self.assertEqual(self.send(changes={'epoch':2}).json(), {'error':'COMMAND_NOT_READY'})
        self.assertLessEqual(AccountLease.objects.get(pk=self.a.pk).expires_at, timezone.now())

    def test_disabled_scope_transport_and_expired_approval(self):
        self.assertEqual(self.send(base='http://testserver').status_code,400)
        with override_settings(NATIVE_GRANTS_ENABLED=False):self.assertEqual(self.send().status_code,503)
        self.approval.enabled=False;self.approval.save();self.assertEqual(self.send().status_code,409)
        self.key.scopes=['signals.consume'];self.key.save();self.assertEqual(self.send().status_code,403)
