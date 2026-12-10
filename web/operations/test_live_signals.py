from datetime import timedelta
from io import StringIO
import json
import uuid
from django.test import TestCase,TransactionTestCase,override_settings
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from .test_signal_inbox import Fixtures,message as replay_message
from .signal_inbox import ingest as replay_ingest
from .interpretation import bind
from .live_signals import ingest,configure_route,claim,acknowledge
from .services import acquire_lease
from .models import LiveSignalReceipt,LiveSignalDelivery,SignalStream


def payload(mid=1,**changes):
    value=dict(event_key=str(uuid.uuid4()),message_id=mid,kind='new',reply_to=None,
        reply_to_chat_id=None,text='OPEN GOLD BUYS',published_at=timezone.now().isoformat(),
        observed_at=timezone.now().isoformat(),edited_at=None,capture_mode='LIVE_CAPTURE')
    value.update(changes);return value


class LiveFixtures(Fixtures):
    def setUp(self):
        super().setUp()
        from .models import AccountRuntimeControl
        AccountRuntimeControl.objects.create(account=self.a,desired='running')
        self.stream=SignalStream.objects.get(name='replay')
        bind(self.root,'replay','fxtradingvision_vip',-100123)
        self.worker=uuid.uuid4();self.publisher=uuid.uuid4()
        self.lease=acquire_lease(self.a,self.worker,seconds=120)
        configure_route(self.root,self.stream.pk,self.a.pk,True)


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class LiveSignalTests(LiveFixtures,TestCase):
    def test_same_signal_fans_out_to_activated_demo_and_real_accounts_only(self):
        from .models import AccountRuntimeControl
        self.b.environment='live';self.b.save()
        AccountRuntimeControl.objects.create(account=self.b,desired='running')
        configure_route(self.root,self.stream.pk,self.b.pk,True)
        result=ingest(self.stream.pk,self.publisher,payload())
        self.assertEqual(result['deliveries'],2)
        self.assertEqual(set(LiveSignalDelivery.objects.values_list('account_id',flat=True)),{self.a.pk,self.b.pk})
        AccountRuntimeControl.objects.filter(account=self.b).update(desired='stopped')
        self.assertEqual(ingest(self.stream.pk,self.publisher,payload(2))['deliveries'],1)

    def get(self,**kw):return claim(self.a.pk,self.worker,self.lease.epoch,**kw)
    def ack(self,job,**kw):return acknowledge(self.a.pk,self.worker,self.lease.epoch,job['delivery'],job['token'],'RECORDED',**kw)

    def test_history_shows_expired_permission_without_a_worker_decision(self):
        ingest(self.stream.pk,self.publisher,payload(19))
        LiveSignalDelivery.objects.filter(account=self.a).update(state='done', outcome='TRADING_PERMISSION_EXPIRED')
        self.client.force_login(self.a.owner)
        page = self.client.get(f'/accounts/{self.a.pk}/signals/?message=19')
        self.assertContains(page, 'Skipped because trading permission had expired')

    def test_signal_history_saved_decision_is_private_and_idempotent(self):
        result=dict(revision='a'*64,outcome='PROVISIONAL_OPEN_PAIR',reason='',
                    legs=[dict(allocation=1,state='FILLED',order=717)],management=[])
        event=payload(19)
        ingest(self.stream.pk,self.publisher,event)
        job=self.get()
        acknowledge(self.a.pk,self.worker,self.lease.epoch,job['delivery'],job['token'],'RECORDED',decision=result)
        acknowledge(self.a.pk,self.worker,self.lease.epoch,job['delivery'],job['token'],'RECORDED')
        self.client.force_login(self.a.owner)
        page=self.client.get(f'/accounts/{self.a.pk}/signals/?message=19')
        self.assertContains(page,'Trade group recorded with temporary SL and targets')
        self.assertContains(page,'order 717')
        self.assertNotContains(self.client.get(f'/accounts/{self.a.pk}/signals/?message=9'),'order 717')
        from django.contrib.auth import get_user_model
        other=get_user_model().objects.create_user(username='history-stranger')
        self.client.force_login(other)
        self.assertEqual(self.client.get(f'/accounts/{self.a.pk}/signals/').status_code,404)

    def test_replay_and_live_routes_are_separate_and_keep_original_receipt(self):
        replay_ingest(self.root,'replay',replay_message())
        self.assertEqual(self.get()['status'],'EMPTY')
        event=payload();result=ingest(self.stream.pk,self.publisher,event)
        self.assertEqual(result['deliveries'],1)
        job=self.get();self.assertEqual(job['payload'],event)
        self.assertEqual(job['chat_id'],-100123)
        self.assertEqual(LiveSignalDelivery.objects.filter(account=self.b).count(),0)
        configure_route(self.root,self.stream.pk,self.b.pk,True)
        self.assertEqual(LiveSignalDelivery.objects.filter(account=self.b).count(),0)

    def test_sequence_cannot_overtake_busy_predecessor_or_ack_other_account(self):
        for i,text in enumerate(['OPEN GOLD BUYS','OPEN EXTRA GOLD BUYS','Move SL to entry','Close TP1','Close TP2'],1):
            ingest(self.stream.pk,self.publisher,payload(i,text=text,reply_to=1 if i>1 else None))
        for i in range(1,6):
            job=self.get();self.assertEqual(job['sequence'],i)
            self.assertEqual(self.get()['status'],'BUSY')
            self.assertEqual(self.ack(job)['status'],'PROCESSING_ACKNOWLEDGED')
            self.assertEqual(self.ack(job)['status'],'ALREADY_ACKNOWLEDGED')
        self.assertEqual(self.get()['status'],'EMPTY')

    def test_duplicate_changed_event_and_chronology_checks(self):
        event=payload();ingest(self.stream.pk,self.publisher,event)
        self.assertEqual(ingest(self.stream.pk,self.publisher,event)['status'],'ALREADY_RECORDED')
        for change in ({'text':'different'},{'observed_at':timezone.now().isoformat()}):
            with self.assertRaisesMessage(ValidationError,'LIVE_EVENT_CHANGED'):ingest(self.stream.pk,self.publisher,{**event,**change})
        for change in ({'observed_at':timezone.now().replace(tzinfo=None).isoformat()},
                       {'observed_at':(timezone.now()+timedelta(days=1)).isoformat()},
                       {'message_id':True},{'kind':'edit'},{'extra':'untrusted'},{'text':[]},{'capture_mode':'IMPORT_AS_LIVE'}):
            with self.assertRaises(ValidationError):ingest(self.stream.pk,self.publisher,{**payload(2),**change})
        self.assertEqual(LiveSignalReceipt.objects.count(),1)

    def test_reclaim_after_timeout_rejects_old_token_and_preserves_arrival(self):
        event=payload();ingest(self.stream.pk,self.publisher,event)
        now=timezone.now();old=self.get(at=now);new=self.get(at=now+timedelta(seconds=31))
        self.assertEqual(old['payload'],new['payload']);self.assertNotEqual(old['token'],new['token'])
        with self.assertRaises(ValidationError):self.ack(old,at=now+timedelta(seconds=32))
        self.ack(new,at=now+timedelta(seconds=32))

    def test_wrong_worker_epoch_expired_lease_and_changed_ack_rejected(self):
        ingest(self.stream.pk,self.publisher,payload());job=self.get()
        for worker,epoch in [(uuid.uuid4(),self.lease.epoch),(self.worker,99)]:
            with self.assertRaises(ValidationError):claim(self.a.pk,worker,epoch)
        with self.assertRaises(ValidationError):self.get(at=self.lease.expires_at)
        self.ack(job)
        with self.assertRaises(ValidationError):
            acknowledge(self.a.pk,self.worker,self.lease.epoch,job['delivery'],job['token'],'FILLED')

    def test_backfill_edit_and_delete_evidence_is_not_relabelled(self):
        for row in [payload(capture_mode='HISTORICAL_BACKFILL'),payload(2,kind='edit',published_at=(timezone.now()-timedelta(seconds=1)).isoformat(),edited_at=timezone.now().isoformat(),observed_at=timezone.now().isoformat()),
                    payload(2,kind='delete',text='',published_at=None)]:
            ingest(self.stream.pk,self.publisher,row)
            job=self.get();self.assertEqual(job['payload'],row);self.ack(job)

    def test_owner_route_control_and_no_retroactive_delivery(self):
        with self.assertRaises(PermissionDenied):configure_route(self.auser,self.stream.pk,self.a.pk,True)
        configure_route(self.root,self.stream.pk,self.a.pk,False)
        ingest(self.stream.pk,self.publisher,payload())
        configure_route(self.root,self.stream.pk,self.a.pk,True)
        self.assertEqual(self.get()['status'],'EMPTY')

    def test_receipt_cannot_be_rewritten_or_deleted(self):
        ingest(self.stream.pk,self.publisher,payload());row=LiveSignalReceipt.objects.get()
        with self.assertRaises(ValidationError):row.save()
        with self.assertRaises(ValidationError):row.delete()

    def test_status_command_is_owner_only_and_does_not_claim_messages(self):
        ingest(self.stream.pk,self.publisher,payload())
        output=StringIO();call_command('product_live_signals','status',owner='owner',account=str(self.a.pk),stdout=output)
        result=json.loads(output.getvalue());self.assertEqual(result['queued'],1);self.assertFalse(result['orders_enabled'])
        with self.assertRaises(CommandError):call_command('product_live_signals','status',owner='alice',account=str(self.a.pk))
        self.assertEqual(LiveSignalDelivery.objects.get().state,'queued')

    def test_dispatch_latency_uses_first_recorded_attempt_and_handles_old_receipts(self):
        from .terminal_resources import dispatch_summary
        for n,ms in enumerate((None,100,900,-50)):
            ingest(self.stream.pk,self.publisher,payload(n+1))
            job=self.get()
            received=LiveSignalReceipt.objects.get(sequence=job['sequence'],stream=self.stream).received_at
            legs=[dict(allocation=1,state='FILLED',order=18)]
            if ms is not None:legs[0]['attempted_at']=(received+timedelta(milliseconds=ms)).isoformat()
            result=dict(revision='b'*64,outcome='PROVISIONAL_OPEN_PAIR',reason='',legs=legs,management=[])
            self.ack(job,decision=result,at=received+timedelta(seconds=2))
        ingest(self.stream.pk,self.publisher,payload(5))
        report=dispatch_summary(self.root,now=timezone.now()+timedelta(seconds=3))
        self.assertEqual((report['samples'],report['p50_ms'],report['p95_ms']),(2,100,900))
        self.assertEqual((report['deliveries'],report['unfinished'],report['clock_exclusions']),(5,1,1))
        self.assertEqual((report['scanned_deliveries'],report['missing_timing'],report['scan_capped']),(5,1,False))
        with self.assertRaises(PermissionDenied):dispatch_summary(self.auser)

    def test_capped_dispatch_sample_discloses_coverage_without_counting_whole_queue(self):
        from .terminal_resources import dispatch_summary
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        now=timezone.now()
        receipts=[LiveSignalReceipt(stream=self.stream,sequence=i,event_key=uuid.uuid4(),publisher=self.publisher,
            payload={},digest=str(i).zfill(64),provider='fxtradingvision_vip',chat_id=-100123)
            for i in range(1,1002)]
        LiveSignalReceipt.objects.bulk_create(receipts)
        LiveSignalDelivery.objects.bulk_create([LiveSignalDelivery(receipt=r,account=self.a,state='done',
            completed_at=now+timedelta(seconds=2)) for r in receipts])
        with CaptureQueriesContext(connection) as queries:
            report=dispatch_summary(self.root,now=now+timedelta(seconds=3))
        self.assertTrue(report['scan_capped'])
        self.assertEqual((report['scanned_deliveries'],report['deliveries'],report['missing_timing']),(1000,1000,1000))
        self.assertEqual(report['samples'],0);self.assertIsNone(report['p95_ms'])
        self.assertFalse(any('COUNT(' in q['sql'].upper() for q in queries))
        self.client.force_login(self.root)
        page=self.client.get('/controllers/resources/')
        self.assertContains(page,'Sample limit reached')
        self.assertContains(page,'not the whole day')

    def test_three_hundred_account_fanout_is_exactly_once(self):
        from .test_fleet import account
        from .models import LiveSignalRoute
        accounts=[account(self.auser,1000+i) for i in range(299)]
        from .models import AccountRuntimeControl
        AccountRuntimeControl.objects.bulk_create([AccountRuntimeControl(account=a,desired='running') for a in accounts])
        LiveSignalRoute.objects.bulk_create([LiveSignalRoute(stream=self.stream,account=a,actor=self.root,enabled=True) for a in accounts])
        for mid,text in enumerate(('OPEN GOLD BUYS','OPEN EXTRA GOLD BUYS','CLOSE ALL GOLD BUYS'),start=1):
            event=payload(mid,text=text,reply_to=1 if mid>1 else None)
            result=ingest(self.stream.pk,self.publisher,event)
            self.assertEqual(result['deliveries'],300)
            ingest(self.stream.pk,self.publisher,event)
        self.assertEqual(LiveSignalDelivery.objects.count(),900)
        self.assertEqual(list(LiveSignalDelivery.objects.filter(account=self.a).order_by('receipt__sequence')
            .values_list('receipt__payload__message_id',flat=True)),[1,2,3])

    def test_300_account_sequence_stalled_worker_recovery_and_isolation(self):
        from django.contrib.auth import get_user_model
        from .test_fleet import account
        from .models import AccountRuntimeControl,LiveSignalRoute
        # 150 customers, two accounts each. Queue processing only: no broker,
        # gateway launcher, subscriber credentials or operational DB is used.
        accounts=[self.a,account(self.auser,1000)]
        for i in range(149):
            user=get_user_model().objects.create_user(username=f'fleet-{i}',email=f'fleet-{i}@example.test')
            accounts.extend([account(user,1001+i*2),account(user,1002+i*2)])
        AccountRuntimeControl.objects.bulk_create([AccountRuntimeControl(account=a,desired='running') for a in accounts[1:]])
        LiveSignalRoute.objects.bulk_create([LiveSignalRoute(stream=self.stream,account=a,actor=self.root,enabled=True) for a in accounts[1:]])
        rows=[payload(i,text=text,reply_to=1 if i>1 else None) for i,text in enumerate((
            'OPEN GOLD SELLS','OPEN EXTRA GOLD SELLS','SELL GOLD @ 4100 TP1 4095 TP2 4090 SL 4120',
            'Close TP1 and move SL to entry','Move TP2 to 4080','Close TP2'),1)]
        for row in rows:
            self.assertEqual(ingest(self.stream.pk,self.publisher,row)['deliveries'],300)
            self.assertEqual(ingest(self.stream.pk,self.publisher,row)['status'],'ALREADY_RECORDED')
        now=timezone.now();old=self.get(at=now)
        workers={}
        for a in accounts[1:]:
            worker=uuid.uuid4();lease=acquire_lease(a,worker,at=now,seconds=120)
            workers[a.pk]=(worker,lease.epoch)
        for index in range(6):
            for a in accounts[1:]:
                worker,epoch=workers[a.pk]
                job=claim(a.pk,worker,epoch,at=now)
                self.assertEqual((job['sequence'],job['payload']['event_key']),(index+1,rows[index]['event_key']))
                self.assertEqual(job['account_id'],str(a.pk))
                acknowledge(a.pk,worker,epoch,job['delivery'],job['token'],'RECORDED',at=now)
                self.assertEqual(acknowledge(a.pk,worker,epoch,job['delivery'],job['token'],'RECORDED',at=now)['status'],'ALREADY_ACKNOWLEDGED')
        self.assertEqual(self.get(at=now)['status'],'BUSY')
        recovery_at=now+timedelta(seconds=31)
        recovered=self.get(at=recovery_at)
        self.assertEqual(recovered['sequence'],1);self.assertNotEqual(old['token'],recovered['token'])
        with self.assertRaises(ValidationError):self.ack(old,at=recovery_at)
        self.ack(recovered,at=recovery_at)
        for expected in range(2,7):
            job=self.get(at=recovery_at);self.assertEqual(job['sequence'],expected);self.ack(job,at=recovery_at)
        self.assertEqual(LiveSignalDelivery.objects.count(),1800)
        self.assertEqual(LiveSignalDelivery.objects.filter(state='done').count(),1800)
        self.assertEqual(self.get(at=recovery_at)['status'],'EMPTY')
        # A second customer cannot acknowledge the first customer's delivery.
        other=accounts[2];worker,epoch=workers[other.pk]
        with self.assertRaises(ValidationError):
            acknowledge(other.pk,worker,epoch,recovered['delivery'],recovered['token'],'RECORDED',at=recovery_at)

    def test_monitoring_survives_malformed_historical_timestamps(self):
        from .terminal_resources import dispatch_summary
        for mid,bad in enumerate(('not-a-date','2026-11-07T10:00:00',42),1):
            ingest(self.stream.pk,self.publisher,payload(mid))
            LiveSignalDelivery.objects.filter(receipt__payload__message_id=mid).update(state='done',
                completed_at=timezone.now(),decision={'legs':[{'attempted_at':bad}]})
        report=dispatch_summary(self.root)
        self.assertEqual(report['clock_exclusions'],3)
        self.assertEqual(report['samples'],0)
        self.assertIsNone(report['p95_ms'])


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class LiveSignalConcurrencyTests(LiveFixtures,TransactionTestCase):
    def test_simultaneous_claims_cannot_duplicate_or_skip_first_receipt(self):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import connections
        for mid in (1,2):ingest(self.stream.pk,self.publisher,payload(mid))
        def run():
            try:return claim(self.a.pk,self.worker,self.lease.epoch)
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:run(),range(2)))
        self.assertEqual(sorted(r['status'] for r in results),['BUSY','CLAIMED'])
        self.assertEqual(next(r for r in results if r['status']=='CLAIMED')['sequence'],1)
