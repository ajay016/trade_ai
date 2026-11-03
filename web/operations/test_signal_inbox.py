from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
import json
import uuid
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError,PermissionDenied,ObjectDoesNotExist
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections
from django.test import TestCase,TransactionTestCase,override_settings
from django.utils import timezone
from .test_fleet import account
from .signal_inbox import route,ingest,import_batch,claim_replay,acknowledge_replay,replay_once
from .models import SignalStream,SignalEnvelope,SignalDelivery,SignalRouteChange


def message(number=1,kind='new',text='OPEN GOLD SELLS',reply=None):
    return {'event_key':str(uuid.uuid4()),'message_id':number,'kind':kind,'reply_to':reply,
            'text':text,'published_at':timezone.now().isoformat()}


class Fixtures:
    def setUp(self):
        self.root=get_user_model().objects.create_superuser('owner','owner@example.test')
        self.auser=get_user_model().objects.create_user('alice','alice@example.test')
        self.buser=get_user_model().objects.create_user('bob','bob@example.test')
        self.a=account(self.auser,1);self.b=account(self.buser,2)
        route(self.root,'replay',self.a.pk);route(self.root,'replay',self.b.pk)


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class InboxTests(Fixtures,TestCase):
    def test_full_sequence_and_account_isolation(self):
        rows=[message(),message(2,text='OPEN EXTRA GOLD SELLS'),
              message(3,text='SELL 4100 SL 4120 TP1 4095 TP2 4090',reply=2),
              message(4,text='Close TP1 and move SL to entry',reply=2),
              message(5,text='Move SL to 4101',reply=1),message(6,text='Close TP2',reply=2)]
        self.assertEqual(import_batch(self.root,'replay',json.dumps(rows).encode())['new_events'],6)
        for index,row in enumerate(rows,start=1):
            job=claim_replay(self.root,self.a.pk,'replay')
            self.assertEqual((job['sequence'],job['text'],job['reply_to']),(index,row['text'],row['reply_to']))
            acknowledge_replay(self.root,self.a.pk,job['delivery'],job['token'])
        self.assertIsNone(claim_replay(self.root,self.a.pk,'replay'))
        self.assertEqual(claim_replay(self.root,self.b.pk,'replay')['sequence'],1)
        self.assertEqual(SignalDelivery.objects.filter(account=self.b,state='replay_done').count(),0)

    def test_duplicate_changed_payload_and_atomic_batch_failure(self):
        row=message();self.assertEqual(ingest(self.root,'replay',row)['deliveries'],2)
        self.assertEqual(ingest(self.root,'replay',row)['status'],'ALREADY_RECORDED')
        with self.assertRaises(ValidationError):ingest(self.root,'replay',{**row,'text':'changed'})
        with self.assertRaises(ValidationError):import_batch(self.root,'replay',json.dumps([message(2),{}]).encode())
        self.assertEqual(SignalEnvelope.objects.count(),1)
        self.assertEqual(SignalStream.objects.get().sequence,1)

    def test_deleted_and_edited_message_history_is_preserved(self):
        first=message();ingest(self.root,'replay',first)
        ingest(self.root,'replay',message(1,'edit','Corrected SELL details'))
        ingest(self.root,'replay',message(1,'delete',''))
        ingest(self.root,'replay',message(2,text='Close this trade',reply=1))
        self.assertEqual(list(SignalEnvelope.objects.order_by('sequence').values_list('kind',flat=True)),['new','edit','delete','new'])
        self.assertEqual(SignalEnvelope.objects.first().text,first['text'])
        self.assertEqual(SignalEnvelope.objects.last().reply_to,1)
        original=SignalEnvelope.objects.first();original.text='overwrite'
        with self.assertRaises(ValidationError):original.save()
        with self.assertRaises(ValidationError):original.delete()

    def test_crash_recovery_cannot_overtake_or_accept_old_ack(self):
        ingest(self.root,'replay',message());ingest(self.root,'replay',message(2))
        now=timezone.now();old=claim_replay(self.root,self.a.pk,'replay',at=now)
        self.assertIsNone(claim_replay(self.root,self.a.pk,'replay',at=now+timedelta(seconds=29)))
        self.assertEqual(claim_replay(self.root,self.b.pk,'replay',at=now)['sequence'],1)
        new=claim_replay(self.root,self.a.pk,'replay',at=now+timedelta(seconds=31))
        self.assertEqual(new['sequence'],1);self.assertNotEqual(old['token'],new['token'])
        with self.assertRaises(ValidationError):acknowledge_replay(self.root,self.a.pk,old['delivery'],old['token'],at=now+timedelta(seconds=32))
        acknowledge_replay(self.root,self.a.pk,new['delivery'],new['token'],at=now+timedelta(seconds=32))
        acknowledge_replay(self.root,self.a.pk,new['delivery'],new['token'],at=now+timedelta(seconds=100))
        self.assertEqual(claim_replay(self.root,self.a.pk,'replay',at=now+timedelta(seconds=100))['sequence'],2)

    def test_route_changes_do_not_replay_old_signals_or_drop_existing_queue(self):
        ingest(self.root,'replay',message())
        route(self.root,'replay',self.b.pk,False)
        ingest(self.root,'replay',message(2))
        c=account(self.buser,3);route(self.root,'replay',c.pk)
        ingest(self.root,'replay',message(3))
        self.assertEqual(list(SignalDelivery.objects.filter(account=self.b).values_list('envelope__sequence',flat=True)),[1])
        self.assertEqual(claim_replay(self.root,c.pk,'replay')['sequence'],3)
        self.assertEqual(SignalRouteChange.objects.count(),4)

    def test_no_subscription_filter_for_management_delivery(self):
        # No subscription exists: transport must retain closes, not authorize entries.
        ingest(self.root,'replay',message(text='Close all remaining trades'))
        self.assertEqual(SignalDelivery.objects.count(),2)
        self.assertFalse(claim_replay(self.root,self.a.pk,'replay')['orders_enabled'])

    def test_wrong_actor_target_and_invalid_envelopes(self):
        with self.assertRaises(PermissionDenied):route(self.auser,'replay',self.a.pk)
        with self.assertRaises(PermissionDenied):ingest(self.auser,'replay',message())
        ingest(self.root,'replay',message());job=claim_replay(self.root,self.a.pk,'replay')
        with self.assertRaises(ObjectDoesNotExist):acknowledge_replay(self.root,self.b.pk,job['delivery'],job['token'])
        for row in [message(text='x'*16001),message(text='\ud800'),{**message(),'kind':[]},{**message(),'message_id':True},{**message(),'published_at':'2026-01-01'},message(kind='delete',text='replacement')]:
            with self.assertRaises(ValidationError):ingest(self.root,'replay',row)

    def test_cli_ui_and_private_content_access(self):
        self.client.force_login(self.auser)
        self.assertEqual(self.client.get('/controllers/message-inbox/').status_code,403)
        self.client.force_login(self.root)
        file=SimpleUploadedFile('replay.json',json.dumps([message()]).encode(),content_type='application/json')
        self.assertEqual(self.client.post('/controllers/message-inbox/',{'action':'import','stream':'replay','file':file}).status_code,302)
        self.assertContains(self.client.get('/controllers/message-inbox/'),'replay_queued')
        output=StringIO();call_command('product_signal_inbox','replay',owner='owner',stream='replay',account=str(self.a.pk),stdout=output)
        self.assertIn('REPLAY_RECEIPT_RECORDED',output.getvalue())
        self.assertEqual(SignalDelivery.objects.filter(state='replay_done').count(),1)

    def test_three_hundred_accounts_receive_one_copy_each(self):
        for n in range(3,301):route(self.root,'replay',account(self.auser,n).pk)
        row=message();self.assertEqual(ingest(self.root,'replay',row)['deliveries'],300)
        self.assertEqual(ingest(self.root,'replay',row)['deliveries'],300)
        self.assertEqual(SignalDelivery.objects.count(),300)


class ConcurrentInboxTests(Fixtures,TransactionTestCase):
    def parallel(self,fn):
        def run():
            try:return fn()
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:return list(pool.map(lambda _:run(),range(2)))

    def test_duplicate_ingress_and_claim_are_serialized(self):
        row=message()
        results=self.parallel(lambda:ingest(self.root,'replay',row))
        self.assertEqual({r['status'] for r in results},{'REPLAY_MESSAGE_RECORDED','ALREADY_RECORDED'})
        self.assertEqual(SignalDelivery.objects.count(),2)
        jobs=self.parallel(lambda:claim_replay(self.root,self.a.pk,'replay'))
        self.assertEqual(sum(j is not None for j in jobs),1)
