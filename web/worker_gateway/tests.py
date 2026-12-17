import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from cryptography.fernet import Fernet
from django.test import TransactionTestCase, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db import DatabaseError
from fastapi.testclient import TestClient
from trading.models import TradingAccount
from operations.models import ExecutionCommand, CommandTransition
from operations.services import request_simulation
from .api import app
from .models import Worker, Credential, Nonce, SecurityEvent
from .security import issue_key, signature, revoke


class GatewayConnectionsTests(TransactionTestCase):
    def test_bursts_share_bounded_database_sessions_across_request_loops(self):
        import asyncio
        from threading import Barrier
        from django.db import connections
        from . import api

        def probe(sync=None):
            with connections['default'].cursor() as cursor:
                cursor.execute("SELECT pg_backend_pid(), current_setting('application_name'), "
                               "setting::int FROM pg_settings WHERE name = 'idle_session_timeout'")
                result = cursor.fetchone()
                if sync:
                    sync.wait(timeout=15)
                return result

        async def burst(fn, count):
            return await asyncio.gather(*(api.run_database_call(fn) for _ in range(count)))

        size = api.DATABASE_WORKERS
        self.assertLessEqual(size * 3, 24)
        with patch.dict(connections.settings['default']), ThreadPoolExecutor(max_workers=size) as pool, \
                patch.object(api, '_database_threads', pool):
            api.configure_private_server()
            try:
                ready = Barrier(size)
                initial = asyncio.run(burst(lambda: probe(ready), size))
                self.assertEqual(len(set(initial)), size)
                self.assertEqual({r[1:] for r in initial}, {('tradehum_gateway', 60000)})
                for _ in range(3):
                    replies = asyncio.run(burst(probe, 100))
                    self.assertTrue(set(replies).issubset(initial))
            finally:
                end = Barrier(size)
                def close():
                    connections.close_all()
                    end.wait(timeout=15)
                asyncio.run(burst(close, size))


@override_settings(WORKER_GATEWAY_ENABLED=True,WORKER_ALLOWED_HOSTS=['testserver'],
                   WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode(),WORKER_ALLOW_LOOPBACK_HTTP=False)
class GatewayTests(TransactionTestCase):
    def setUp(self):
        self.owner=get_user_model().objects.create_superuser('owner','owner@example.test')
        self.a=TradingAccount.objects.create(owner=self.owner,label='Fixture A',broker='Fixture')
        self.b=TradingAccount.objects.create(owner=self.owner,label='Fixture B',broker='Fixture')
        self.worker=Worker.objects.create(label='Fixture worker');self.worker.accounts.add(self.a)
        self.key,self.secret=issue_key(self.worker,['commands.read','simulation.execute'])
        batch,_=request_simulation(self.owner,uuid.uuid4(),'close_all','Only synthetic gateway testing')
        self.command=batch.commands.get(account=self.a)
        self.path=f'/v1/accounts/{self.a.pk}/commands/'
        self.execute=f'/v1/accounts/{self.a.pk}/simulate/'

    def headers(self,path=None,method='GET',body=b'',stamp=None,nonce=None,key=None,secret=None):
        key=key or self.key;secret=secret or self.secret;stamp=str(stamp or int(time.time()));nonce=nonce or uuid.uuid4().hex
        return {'x-worker-key':str(key.id),'x-worker-timestamp':stamp,'x-worker-nonce':nonce,
                'x-worker-signature':signature(secret,key.id,method,path or self.path,stamp,nonce,body),'content-type':'application/json'}

    def send(self,path=None,method='GET',body=b'',headers=None,base='https://testserver'):
        path=path or self.path
        with TestClient(app,base_url=base) as c:return c.request(method,path,content=body,headers=headers or self.headers(path,method,body))

    def run_command(self,mode='ok',path=None,command=None):
        body=json.dumps({'command_id':str(command or self.command.pk),'mode':mode},separators=(',',':')).encode()
        return self.send(path or self.execute,'POST',body)

    def test_signed_read_and_simulation_cannot_send_real_orders(self):
        r=self.send();self.assertEqual(r.status_code,200);self.assertTrue(r.json()['simulated_only'])
        self.assertEqual(len(r.json()['commands']),1)
        r=self.run_command();self.assertEqual(r.status_code,200);self.assertEqual(r.json()['state'],'acknowledged');self.assertEqual(r.json()['orders_sent'],0)
        self.assertNotIn(self.secret,SecurityEvent.objects.values().__str__())

    def test_modified_body_path_query_method_rejected(self):
        body=b'{"command_id":"'+str(self.command.pk).encode()+b'","mode":"ok"}'
        headers=self.headers(self.execute,'POST',body)
        self.assertEqual(self.send(self.execute,'POST',body+b' ',headers).status_code,401)
        for target in [self.path+'?extra=1',self.path.replace(str(self.a.pk),str(self.b.pk))]:
            self.assertEqual(self.send(target,headers=self.headers()).status_code,401)
        self.assertEqual(self.send(headers=self.headers(method='POST')).status_code,401)

    def test_nonce_replay_rejected_and_fresh_nonce_command_retry_idempotent(self):
        headers=self.headers();self.assertEqual(self.send(headers=headers).status_code,200);self.assertEqual(self.send(headers=headers).status_code,409)
        self.assertEqual(self.run_command().json()['state'],'acknowledged');self.assertEqual(self.run_command().json()['state'],'acknowledged')
        self.assertEqual(CommandTransition.objects.filter(command=self.command,state='dispatching').count(),1)

    def test_old_future_and_malformed_timestamps(self):
        for stamp in [int(time.time())-100,int(time.time())+100]:self.assertEqual(self.send(headers=self.headers(stamp=stamp)).status_code,401)
        h=self.headers();h['x-worker-timestamp']='nan';self.assertEqual(self.send(headers=h).status_code,401)

    def test_scopes_and_account_assignment(self):
        self.assertEqual(self.send(f'/v1/accounts/{self.b.pk}/commands/').status_code,403)
        Credential.objects.filter(pk=self.key.pk).update(scopes=['commands.read'])
        self.assertEqual(self.run_command().status_code,403)
        self.worker.accounts.clear();self.assertEqual(self.send().status_code,403)

    def test_revocation_rotation_and_expiry(self):
        new,secret=issue_key(self.worker,['commands.read'])
        revoke(self.key.pk);self.assertEqual(self.send().status_code,401)
        self.assertEqual(self.send(headers=self.headers(key=new,secret=secret)).status_code,200)
        Credential.objects.filter(pk=new.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.send(headers=self.headers(key=new,secret=secret)).status_code,401)

    def test_disabled_worker_and_gateway(self):
        self.worker.active=False;self.worker.save();self.assertEqual(self.send().status_code,401)
        with override_settings(WORKER_GATEWAY_ENABLED=False):self.assertEqual(self.send().status_code,503)

    def test_https_host_and_forwarded_header_rules(self):
        self.assertEqual(self.send(base='http://testserver').status_code,400)
        h=self.headers();h['x-forwarded-proto']='https'
        self.assertEqual(self.send(headers=h,base='http://testserver').status_code,400)
        self.assertEqual(self.send(base='https://attacker.example').status_code,400)

    def test_duplicate_headers_body_limit_and_content_type(self):
        headers=list(self.headers().items());headers.append(('x-worker-key',str(self.key.id)))
        self.assertEqual(self.send(headers=headers).status_code,400)
        self.assertEqual(self.send(self.execute,'POST',b'x'*65537).status_code,413)
        h=self.headers(self.execute,'POST',b'{}');h['content-type']='text/plain'
        self.assertEqual(self.send(self.execute,'POST',b'{}',h).status_code,415)

    def test_wrong_target_non_simulation_and_invalid_body(self):
        other=ExecutionCommand.objects.get(batch=self.command.batch,account=self.b)
        self.assertEqual(self.run_command(command=other.pk).status_code,400)
        self.command.batch.simulated=False;self.command.batch.save()
        self.assertEqual(self.run_command().status_code,400)
        self.assertEqual(self.send(self.execute,'POST',b'[]').status_code,400)

    def test_failures_stay_local_and_uncertain_is_not_resent(self):
        self.assertEqual(self.run_command('lost_ack').json()['state'],'uncertain')
        self.assertEqual(self.run_command('ok').json()['state'],'uncertain')
        self.assertEqual(CommandTransition.objects.filter(command=self.command,state='dispatching').count(),1)
        self.worker.accounts.add(self.b)
        other=ExecutionCommand.objects.get(batch=self.command.batch,account=self.b)
        self.assertEqual(self.run_command(path=f'/v1/accounts/{self.b.pk}/simulate/',command=other.pk).json()['state'],'acknowledged')

    def test_no_send_rejection_and_exception_codes(self):
        self.assertEqual(self.run_command('reject').json()['code'],'SIMULATION_REJECTED_NO_SEND')
        self.worker.accounts.add(self.b)
        other=ExecutionCommand.objects.get(batch=self.command.batch,account=self.b)
        self.assertEqual(self.run_command('crash',f'/v1/accounts/{self.b.pk}/simulate/',other.pk).json()['state'],'uncertain')

    def test_database_failure_is_sanitized(self):
        with patch('worker_gateway.api.verify',side_effect=DatabaseError('private database password')):
            r=self.send();self.assertEqual(r.status_code,503);self.assertNotIn('password',r.text)

    def test_business_failure_consumes_nonce(self):
        body=b'{}';h=self.headers(self.execute,'POST',body)
        self.assertEqual(self.send(self.execute,'POST',body,h).status_code,400)
        self.assertEqual(self.send(self.execute,'POST',body,h).status_code,409)

    def test_persistent_rate_limit(self):
        from .models import RequestBudget
        RequestBudget.objects.create(credential=self.key,scope='commands.read',requests=120,window_started=timezone.now())
        self.assertEqual(self.send().status_code,429)

    def test_other_scope_traffic_cannot_starve_commands(self):
        from .models import RequestBudget
        Credential.objects.filter(pk=self.key.pk).update(requests=360,window_started=timezone.now())
        for scope in ('runtime.lease','signals.consume','native.authorize'):
            RequestBudget.objects.create(credential=self.key,scope=scope,requests=120,window_started=timezone.now())
        self.assertEqual(self.send().status_code,200)
        self.assertEqual(RequestBudget.objects.get(credential=self.key,scope='commands.read').requests,1)

    def test_scope_window_resets_and_concurrent_last_slot_is_bounded(self):
        from .models import RequestBudget
        budget=RequestBudget.objects.create(credential=self.key,scope='commands.read',requests=120,
                    window_started=timezone.now()-timedelta(seconds=61))
        self.assertEqual(self.send().status_code,200)
        budget.refresh_from_db();self.assertEqual(budget.requests,1)
        budget.requests=119;budget.save(update_fields=['requests'])
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:self.send().status_code,range(2)))
        self.assertEqual(sorted(results),[200,429])

    def test_concurrent_nonce_replay_has_one_winner(self):
        headers=self.headers()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:self.send(headers=headers).status_code,range(2)))
        self.assertEqual(sorted(results),[200,409])
        self.assertEqual(Nonce.objects.count(),1)

    def test_concurrent_separate_accounts_and_retried_command(self):
        self.worker.accounts.add(self.b)
        other=ExecutionCommand.objects.get(batch=self.command.batch,account=self.b)
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(self.run_command);b=pool.submit(self.run_command,'ok',f'/v1/accounts/{self.b.pk}/simulate/',other.pk)
            self.assertEqual(a.result().json()['state'],'acknowledged');self.assertEqual(b.result().json()['state'],'acknowledged')
        with ThreadPoolExecutor(max_workers=2) as pool:
            states=list(pool.map(lambda _:self.run_command().json()['state'],range(2)))
        self.assertEqual(states,['acknowledged','acknowledged'])
        self.assertEqual(CommandTransition.objects.filter(command=self.command,state='dispatching').count(),1)

    def test_concurrent_first_dispatch_only_runs_once(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:self.run_command(),range(2)))
        self.assertEqual([r.status_code for r in results],[200,200])
        self.command.refresh_from_db();self.assertEqual(self.command.state,'acknowledged')
        self.assertEqual(CommandTransition.objects.filter(command=self.command,state='dispatching').count(),1)

    def test_encrypted_secret_and_expired_nonce_cleanup(self):
        from django.core.management import call_command
        import io
        self.assertNotIn(self.secret,self.key.encrypted_secret)
        self.send()
        Nonce.objects.create(credential=self.key,value=uuid.uuid4().hex,expires_at=timezone.now()-timedelta(seconds=1))
        call_command('worker_nonce_cleanup',stdout=io.StringIO())
        self.assertEqual(Nonce.objects.count(),1)
        with override_settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            self.assertEqual(self.send().status_code,503)
