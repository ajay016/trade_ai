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

    def test_disabled_scope_transport_and_expired_approval(self):
        self.assertEqual(self.send(base='http://testserver').status_code,400)
        with override_settings(NATIVE_GRANTS_ENABLED=False):self.assertEqual(self.send().status_code,503)
        self.approval.enabled=False;self.approval.save();self.assertEqual(self.send().status_code,409)
        self.key.scopes=['signals.consume'];self.key.save();self.assertEqual(self.send().status_code,403)
