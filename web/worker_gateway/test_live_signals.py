import json
import time
from uuid import uuid4
from unittest.mock import patch
from cryptography.fernet import Fernet
from django.test import TransactionTestCase,override_settings
from fastapi.testclient import TestClient
from operations.test_live_signals import LiveFixtures,payload
from operations.models import LiveSignalReceipt,LiveSignalDelivery,SignalStream
from .models import Worker
from .security import issue_key,signature
from .api import app


@override_settings(WORKER_GATEWAY_ENABLED=True,LIVE_SIGNALS_ENABLED=True,WORKER_ALLOWED_HOSTS=['testserver'],
    WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode(),REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class LiveSignalGatewayTests(LiveFixtures,TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.collector=Worker.objects.create(id=self.publisher,label='Synthetic collector');self.collector.streams.add(self.stream)
        self.consumer=Worker.objects.create(id=self.worker,label='Synthetic consumer');self.consumer.accounts.add(self.a)
        self.pubkey,self.pubsecret=issue_key(self.collector,['signals.publish'])
        self.key,self.secret=issue_key(self.consumer,['signals.consume'])

    def send(self,path,value,*,publish=False,headers=None,base='https://testserver'):
        body=value if isinstance(value,bytes) else json.dumps(value).encode()
        key,secret=(self.pubkey,self.pubsecret) if publish else (self.key,self.secret)
        stamp=str(int(time.time()));nonce=uuid4().hex
        headers=headers or {'content-type':'application/json','x-worker-key':str(key.pk),'x-worker-timestamp':stamp,
            'x-worker-nonce':nonce,'x-worker-signature':signature(secret,key.pk,'POST',path,stamp,nonce,body)}
        with TestClient(app,base_url=base) as client:return client.post(path,content=body,headers=headers)

    def test_authenticated_publish_claim_ack_preserves_message_scope(self):
        self.assertEqual(self.send(f'/v1/streams/{self.stream.pk}/receipts/',payload(),publish=True).status_code,200)
        response=self.send(f'/v1/accounts/{self.a.pk}/message-claim/',{'epoch':self.lease.epoch})
        self.assertEqual(response.status_code,200,response.text);job=response.json()
        response=self.send(f'/v1/accounts/{self.a.pk}/message-ack/',dict(epoch=self.lease.epoch,
            delivery=job['delivery'],token=job['token'],outcome='RECORDED'))
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(LiveSignalDelivery.objects.get().state,'done')

    def test_empty_poll_budget_only_spends_remaining_time(self):
        from .api import remaining_poll_wait
        with patch('worker_gateway.api.monotonic', return_value=10):
            self.assertEqual(remaining_poll_wait(9.8), 0.55)
            self.assertEqual(remaining_poll_wait(9), 0.25)
            self.assertEqual(remaining_poll_wait(8), 0)

    def test_slow_empty_poll_skips_wait_and_records_only_timing(self):
        route = f'/v1/accounts/{self.a.pk}/message-claim/'
        with (patch('worker_gateway.api.monotonic', side_effect=[1.0, 2.6, 2.625]),
              self.assertLogs('worker_gateway.api', level='WARNING') as log):
            response = self.send(route, {'epoch':self.lease.epoch,'wait':True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status':'EMPTY','orders_sent':0})
        self.assertEqual([r.getMessage() for r in log.records],
                         ['Slow gateway request scope=signals.consume duration_ms=1625'])

    def test_committed_receipt_wakes_waiter_then_still_requires_a_signed_claim(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from operations.live_signals import claim
        empty = Event()
        def observed(*args, **kwargs):
            value = claim(*args, **kwargs)
            if value['status'] == 'EMPTY':
                empty.set()
            return value
        route = f'/v1/accounts/{self.a.pk}/message-claim/'
        with patch('operations.live_signals.claim', side_effect=observed), ThreadPoolExecutor(1) as executor:
            waiter = executor.submit(self.send, route, {'epoch':self.lease.epoch,'wait':True})
            self.assertTrue(empty.wait(4))
            posted = self.send(f'/v1/streams/{self.stream.pk}/receipts/',payload(),publish=True)
            self.assertEqual(posted.status_code, 200, posted.text)
            self.assertEqual(waiter.result(timeout=4).json(), {'status':'WAKE'})
        self.assertEqual(self.send(route, {'epoch':self.lease.epoch}).json()['status'], 'CLAIMED')

    def test_publisher_stream_scope_does_not_grant_account_or_other_stream_access(self):
        other=SignalStream.objects.create(name='other')
        self.assertEqual(self.send(f'/v1/streams/{other.pk}/receipts/',payload(),publish=True).status_code,403)
        self.assertEqual(self.send(f'/v1/accounts/{self.a.pk}/message-claim/',{'epoch':1},publish=True).status_code,403)
        self.assertEqual(self.send(f'/v1/accounts/{self.b.pk}/message-claim/',{'epoch':1}).status_code,403)

    def test_disabled_http_duplicate_fields_wrong_epoch_and_claimed_worker(self):
        path=f'/v1/streams/{self.stream.pk}/receipts/'
        with override_settings(LIVE_SIGNALS_ENABLED=False):self.assertEqual(self.send(path,payload(),publish=True).status_code,503)
        self.assertEqual(self.send(path,payload(),publish=True,base='http://testserver').status_code,400)
        self.assertEqual(self.send(path,b'{"kind":"new","kind":"delete"}',publish=True).status_code,400)
        path=f'/v1/accounts/{self.a.pk}/message-claim/'
        self.assertEqual(self.send(path,{'epoch':99}).status_code,409)
        self.assertEqual(self.send(path,{'epoch':1,'worker':str(self.worker)}).status_code,400)
        self.assertFalse(LiveSignalReceipt.objects.exists())

    def test_operator_can_register_channel_only_publisher_without_key_or_process(self):
        from io import StringIO
        from django.core.management import call_command
        from .models import Credential
        count=Credential.objects.count();output=StringIO()
        call_command('worker_key','create-publisher',label='New collector',stream=[self.stream.pk],stdout=output)
        worker=Worker.objects.get(label='New collector')
        self.assertEqual(worker.streams.get().pk,self.stream.pk);self.assertFalse(worker.accounts.exists())
        self.assertEqual(Credential.objects.count(),count)
        self.assertIn('no key or process started',output.getvalue())
