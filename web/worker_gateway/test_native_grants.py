import json
import time
from uuid import uuid4
from unittest.mock import patch
from cryptography.fernet import Fernet
from django.test import TransactionTestCase,override_settings
from django.db import DatabaseError
from fastapi.testclient import TestClient
from operations.test_native_authorization import NativeAuthorizationFixtures
from operations.models import NativeGrantEvent,PlatformControl,AccountOrderIntent
from .models import Worker,Credential
from .security import issue_key,signature,revoke
from .api import app


@override_settings(WORKER_GATEWAY_ENABLED=True,NATIVE_GRANTS_ENABLED=True,WORKER_ALLOWED_HOSTS=['testserver'],
                   WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode(),WORKER_ALLOW_LOOPBACK_HTTP=True)
class NativeGrantGatewayTests(NativeAuthorizationFixtures,TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.identity=Worker.objects.create(id=self.worker,label='Synthetic authorized worker')
        self.identity.accounts.add(self.a)
        self.key,self.secret=issue_key(self.identity,['native.authorize'])
        self.path=f'/v1/accounts/{self.a.pk}/native-grant/'

    def body(self,**changes):
        value=dict(epoch=3,operation='entry',request_digest='c'*64,account_key='a'*64,settings_digest='b'*64,
            identity=self.a.identity_fingerprint,terminal_path=self.approval.terminal_path)
        value.update(changes)
        return json.dumps(value,separators=(',',':')).encode()

    def headers(self,body,path=None):
        path=path or self.path;stamp=str(int(time.time()));nonce=uuid4().hex
        return {'content-type':'application/json','x-worker-key':str(self.key.pk),'x-worker-timestamp':stamp,
                'x-worker-nonce':nonce,'x-worker-signature':signature(self.secret,self.key.pk,'POST',path,stamp,nonce,body)}

    def send(self,body=None,headers=None,path=None,base='https://testserver'):
        body=self.body() if body is None else body;path=path or self.path
        with TestClient(app,base_url=base) as client:
            return client.post(path,content=body,headers=headers or self.headers(body,path))

    def test_signed_account_grant_does_not_create_an_order(self):
        response=self.send();self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['account_id'],str(self.a.pk))
        self.assertEqual(response.json()['request_digest'],'c'*64)
        self.assertEqual(AccountOrderIntent.objects.count(),0)
        self.assertEqual(NativeGrantEvent.objects.get().code,'NATIVE_SEND_GRANT_ISSUED')

    def test_explicit_entry_stop_reaches_worker_and_keeps_management_available(self):
        PlatformControl.objects.update(entries_blocked=True)
        result=self.send()
        self.assertEqual(result.status_code,409)
        self.assertEqual(result.json(),{'error':'OWNER_ENTRIES_STOPPED'})
        for operation in ('management','cancel'):
            self.assertEqual(self.send(self.body(operation=operation)).status_code,200)

    def test_nonce_body_scope_and_account_binding(self):
        body=self.body();headers=self.headers(body)
        self.assertEqual(self.send(body,headers).status_code,200)
        self.assertEqual(self.send(body,headers).status_code,409)
        self.assertEqual(self.send(body+b' ',self.headers(body)).status_code,401)
        self.assertEqual(self.send(path=f'/v1/accounts/{self.b.pk}/native-grant/').status_code,403)
        Credential.objects.filter(pk=self.key.pk).update(scopes=['commands.read'])
        self.assertEqual(self.send().status_code,403)

    def test_stolen_claimed_worker_and_wrong_epoch_not_accepted(self):
        self.assertEqual(self.send(self.body(worker=str(self.worker))).status_code,400)
        self.assertEqual(self.send(self.body(epoch=4)).status_code,409)
        self.assertEqual(self.send(self.body(operation=[])).status_code,409)
        other=Worker.objects.create(label='Wrong lease owner');other.accounts.add(self.a)
        self.key,self.secret=issue_key(other,['native.authorize'])
        self.assertEqual(self.send().status_code,409)

    def test_disabled_tls_revoked_key_and_duplicate_json(self):
        with override_settings(NATIVE_GRANTS_ENABLED=False):self.assertEqual(self.send().status_code,503)
        self.assertEqual(self.send(base='http://testserver').status_code,400)
        body=self.body()[:-1]+b',"epoch":3}'
        self.assertEqual(self.send(body).status_code,400)
        revoke(self.key.pk);self.assertEqual(self.send().status_code,401)

    def test_expired_customer_keeps_management_separate(self):
        self.sub.trial_end=self.now;self.sub.save()
        PlatformControl.objects.update(entries_blocked=True)
        self.assertEqual(self.send().status_code,409)
        self.assertEqual(self.send(self.body(operation='management')).status_code,200)

    def test_private_server_reuses_healthy_thread_connection_and_discards_failed_one(self):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import connections
        from .api import private_app, database_call

        def check():
            db = connections['default']
            def connection():
                with db.cursor() as cursor:
                    cursor.execute('SELECT 1')
                return db.connection
            with patch.dict(connections.settings['default']):
                self.assertIs(private_app(), app)
                self.assertEqual(db.settings_dict['CONN_MAX_AGE'], 30)
                self.assertTrue(db.settings_dict['CONN_HEALTH_CHECKS'])
                try:
                    first = database_call(connection)
                    self.assertIs(first, database_call(connection))
                    def failure():
                        raise DatabaseError('test database interruption')
                    with self.assertRaises(DatabaseError):
                        database_call(failure)
                    self.assertIsNone(db.connection)
                    self.assertIsNot(database_call(connection), first)
                finally:
                    connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(check).result()

    def test_group_authorization_binds_every_leg_and_honors_stop(self):
        value = json.loads(self.body())
        value.pop('request_digest')
        ds = value['request_digests'] = [c * 64 for c in 'cde']
        def submit():
            return self.send(json.dumps(value).encode())
        result = submit()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual([g['request_digest'] for g in result.json()['grants']], ds)
        self.assertEqual(NativeGrantEvent.objects.filter(code='NATIVE_SEND_GRANT_ISSUED').count(), 3)
        value['request_digests'] = [ds[0], ds[0]]
        self.assertEqual(submit().status_code, 409)
        value['request_digests'] = ds
        PlatformControl.objects.update(entries_blocked=True)
        self.assertEqual(submit().status_code, 409)
        self.assertEqual(NativeGrantEvent.objects.filter(code='NATIVE_SEND_GRANT_ISSUED').count(), 3)

    def test_database_failure_never_returns_cached_grant(self):
        self.assertEqual(self.send().status_code,200)
        with patch('operations.native_authorization._grant',side_effect=DatabaseError('private-error')):
            result=self.send()
        self.assertEqual(result.status_code,503)
        self.assertNotIn('private-error',result.text)
