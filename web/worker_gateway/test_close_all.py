import json,time,hashlib
from uuid import uuid4
from cryptography.fernet import Fernet
from django.test import TransactionTestCase,override_settings
from fastapi.testclient import TestClient
from operations.test_native_authorization import NativeAuthorizationFixtures
from operations import close_all
from .models import Worker
from .security import issue_key,signature
from .api import app


@override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,LIVE_SIGNALS_ENABLED=True,
    WORKER_ALLOWED_HOSTS=['testserver'],WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode())
class CloseGatewayTests(NativeAuthorizationFixtures,TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.identity=Worker.objects.create(pk=self.worker,label='close test');self.identity.accounts.add(self.a)
        self.key,self.secret=issue_key(self.identity,['runtime.lease','native.authorize'])
        from operations.legacy_close_fixture import historical_close
        historical_close(self.root,uuid4(),'Test only',confirmed=True)
    def send(self,route,data,account=None,base='https://testserver'):
        path=f'/v1/accounts/{account or self.a.pk}/{route}/';body=json.dumps(data).encode()
        stamp=str(int(time.time()));nonce=uuid4().hex
        headers={'content-type':'application/json','x-worker-key':str(self.key.pk),'x-worker-timestamp':stamp,
            'x-worker-nonce':nonce,'x-worker-signature':signature(self.secret,self.key.pk,'POST',path,stamp,nonce,body)}
        with TestClient(app,base_url=base) as client:return client.post(path,content=body,headers=headers)
    def test_signed_claim_grant_ack_flow_and_no_cross_account(self):
        claim=self.send('close-claim',{'epoch':3});self.assertEqual(claim.status_code,200)
        job=claim.json()
        request={'action':8,'order':123}
        digest=hashlib.sha256((json.dumps(request,sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest()
        data=dict(epoch=3,command_id=job['command_id'],effect_id=str(uuid4()),request_digest=digest,request=request,
            account_key='a'*64,settings_digest='b'*64,identity=self.a.identity_fingerprint,terminal_path=self.approval.terminal_path)
        result=self.send('close-grant',data);self.assertEqual(result.status_code,200)
        self.assertEqual(self.send('close-grant',data).status_code,409)
        from django.utils import timezone
        ack=dict(epoch=3,command_id=job['command_id'],snapshot=dict(status='FLAT',positions=0,pending=0,
            unresolved=0,observed_at=timezone.now().isoformat()))
        self.assertEqual(self.send('close-ack',ack).status_code,200)
        self.assertEqual(self.send('close-claim',{'epoch':3}).json(),{'status':'EMPTY'})
        self.assertEqual(self.send('close-claim',{'epoch':3},account=self.b.pk).status_code,403)
    def test_http_extra_fields_bad_epoch_and_disabled_gate(self):
        self.assertEqual(self.send('close-claim',{'epoch':3},base='http://testserver').status_code,400)
        self.assertEqual(self.send('close-claim',{'epoch':3,'worker':str(uuid4())}).status_code,400)
        self.assertEqual(self.send('close-claim',{'epoch':2}).status_code,409)
        with override_settings(NATIVE_GRANTS_ENABLED=False):
            self.assertEqual(self.send('close-claim',{'epoch':3}).status_code,503)

    def test_signed_close_only_lease_works_without_live_signals_and_rejects_scope_escape(self):
        from operations.models import AccountLease,AccountRuntimeControl,ExecutionCommand
        from operations.runtime_controls import control
        from django.utils import timezone
        AccountLease.objects.filter(pk=self.a.pk).update(expires_at=timezone.now())
        AccountRuntimeControl.objects.filter(pk=self.a.pk).update(desired='stopped')
        control(self.root,self.a.pk,'close_only',uuid4(),'Fixture',source='cli')
        command=ExecutionCommand.objects.get(account=self.a,batch__simulated=False)
        body=dict(epoch=0,settings_digest='b'*64,account_key='a'*64,identity=self.a.identity_fingerprint,
                  terminal_path=self.approval.terminal_path,close_command=str(command.pk))
        with override_settings(LIVE_SIGNALS_ENABLED=False):
            result=self.send('close-lease',body);self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.send('close-lease',body,base='http://testserver').status_code,400)
        self.assertEqual(self.send('close-lease',body,account=self.b.pk).status_code,403)
        self.assertEqual(self.send('close-lease',dict(body,operation='entry')).status_code,400)
        self.assertEqual(self.send('close-lease',dict(body,close_command=None)).status_code,400)
