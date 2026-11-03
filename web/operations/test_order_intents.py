from datetime import timedelta
from io import StringIO
import uuid
from concurrent.futures import ThreadPoolExecutor
from django.core.exceptions import ValidationError,ObjectDoesNotExist
from django.core.management import call_command
from django.test import TestCase,TransactionTestCase,override_settings
from django.db import connections
from django.utils import timezone
from .test_interpretation import BoundFixtures,contract
from .services import acquire_lease
from .models import InterpretationResult,AccountOrderIntent,OrderIntentEvent
from .order_intents import (record_rehearsal,begin_rehearsal,finish_rehearsal,
                           recover_rehearsal,reconcile_rehearsal)


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class IntentTests(BoundFixtures,TestCase):
    def setUp(self):
        super().setUp();self.add(1,contract());self.step();self.step(self.b)
        self.now=timezone.now();self.worker=uuid.uuid4()
        self.lease=acquire_lease(self.a,self.worker,at=self.now,seconds=30)

    def record(self,allocation=1,operation='entry',account=None):
        account=account or self.a
        source=InterpretationResult.objects.filter(interpretation__account=account).order_by('-pk').first()
        return record_rehearsal(self.root,account.pk,source.pk,uuid.uuid4(),allocation,operation,
            {'symbol':'XAUUSD','side':'BUY','volume':'0.02','sl':'2990','tp':'3010','ticket':None if operation=='entry' else 123},
            self.now+timedelta(minutes=5))

    def begin(self,row,epoch=1,worker=None,at=None):
        return begin_rehearsal(row.pk,row.account_id,worker or self.worker,epoch,at=at or self.now)

    def finish(self,row,job,outcome,epoch=1,worker=None,at=None):
        return finish_rehearsal(row.pk,row.account_id,worker or self.worker,epoch,job['attempt'],outcome,at=at or self.now)

    def test_two_allocations_no_send_retry_consecutive_and_close_modify(self):
        first=self.record();second=self.record(2)
        job=self.begin(first);self.assertFalse(job['orders_enabled'])
        self.finish(first,job,'no_send');retry=self.begin(first)
        self.assertNotEqual(job['attempt'],retry['attempt'])
        with self.assertRaises(ValidationError):self.finish(first,job,'confirmed')
        self.finish(first,retry,'confirmed');self.finish(first,retry,'confirmed')
        self.assertIsNone(self.begin(first))
        self.add(2,contract());self.step()
        for row in [second,self.record(),self.record(operation='modify'),self.record(2,'close'),self.record(operation='cancel')]:
            job=self.begin(row);self.finish(row,job,'confirmed')
        self.assertEqual(AccountOrderIntent.objects.filter(state='confirmed').count(),6)

    def test_partial_pair_recovery_does_not_repeat_confirmed_allocation(self):
        first=self.record();second=self.record(2)
        self.finish(first,self.begin(first),'confirmed')
        second_job=self.begin(second)
        next_worker=uuid.uuid4();later=self.now+timedelta(seconds=31)
        acquire_lease(self.a,next_worker,at=later)
        recover_rehearsal(self.a.pk,next_worker,2,at=later)
        first.refresh_from_db();second.refresh_from_db()
        self.assertEqual((first.state,second.state),('confirmed','unknown'))
        self.assertIsNone(self.begin(first,2,next_worker,later))
        self.assertIsNone(self.begin(second,2,next_worker,later))
        self.assertEqual(first.attempts,1);self.assertEqual(second.attempts,1)

    def test_unknown_blocks_account_not_others_and_exact_reconciliation(self):
        row=self.record();job=self.begin(row);self.finish(row,job,'unknown')
        self.assertIsNone(self.begin(row));self.assertIsNone(self.begin(self.record(2)))
        other=self.record(account=self.b);acquire_lease(self.b,self.worker,at=self.now)
        self.assertIsNotNone(self.begin(other))
        evidence={'account':str(self.a.pk),'digest':row.digest,'attempt':job['attempt'],'result':'confirmed'}
        with self.assertRaises(ValidationError):reconcile_rehearsal(row.pk,self.a.pk,self.worker,1,{**evidence,'account':str(self.b.pk)},at=self.now)
        reconcile_rehearsal(row.pk,self.a.pk,self.worker,1,evidence,at=self.now)
        self.assertIsNone(self.begin(row))

    def test_worker_crash_after_dispatch_never_resends_and_rejects_stale_ack(self):
        row=self.record();job=self.begin(row);next_worker=uuid.uuid4();later=self.now+timedelta(seconds=31)
        acquire_lease(self.a,next_worker,at=later)
        result=recover_rehearsal(self.a.pk,next_worker,2,at=later)
        self.assertEqual(result['unknown'],1)
        with self.assertRaises(ValidationError):self.finish(row,job,'no_send',at=later)
        self.assertIsNone(self.begin(row,epoch=2,worker=next_worker,at=later))

    def test_expired_unsent_update_does_not_block_next_allocation(self):
        old=self.record(operation='modify');old.valid_until=self.now;old.save()
        self.assertIsNone(self.begin(old));old.refresh_from_db();self.assertEqual(old.state,'expired')
        self.assertIsNotNone(self.begin(self.record(2)))

    def test_wrong_target_changed_request_and_retry_limit(self):
        row=self.record();source=row.source
        with self.assertRaises(ValidationError):record_rehearsal(self.root,self.a.pk,source.pk,row.request_key,2,'entry',row.request,row.valid_until)
        with self.assertRaises(ObjectDoesNotExist):record_rehearsal(self.root,self.b.pk,source.pk,uuid.uuid4(),1,'entry',row.request,row.valid_until)
        self.assertEqual(record_rehearsal(self.root,self.a.pk,source.pk,row.request_key,1,'entry',row.request,row.valid_until).pk,row.pk)
        self.assertEqual(record_rehearsal(self.root,self.a.pk,source.pk,uuid.uuid4(),1,'entry',row.request,row.valid_until).pk,row.pk)
        with self.assertRaises(ValidationError):record_rehearsal(self.root,self.a.pk,source.pk,uuid.uuid4(),1,'entry',
            {**row.request,'volume':'0.03'},row.valid_until)
        for _ in range(3):self.finish(row,self.begin(row),'no_send')
        self.assertIsNone(self.begin(row));row.refresh_from_db();self.assertEqual(row.code,'NO_SEND_RETRY_LIMIT')

    def test_real_path_disabled_and_owner_status_only(self):
        row=self.record();row.rehearsal=False;row.save()
        with self.assertRaises(ValidationError):self.begin(row)
        self.client.force_login(self.auser)
        url=f'/controllers/accounts/{self.a.pk}/order-intents/'
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.root);self.assertContains(self.client.get(url),'Submission recovery records')
        out=StringIO();call_command('product_order_intents','status',owner='owner',account=str(self.a.pk),stdout=out)
        self.assertIn('"orders_enabled": false',out.getvalue())


class IntentConcurrencyTests(BoundFixtures,TransactionTestCase):
    def test_duplicate_registration_and_concurrent_dispatch(self):
        self.add(1,contract());self.step();now=timezone.now();worker=uuid.uuid4()
        acquire_lease(self.a,worker,at=now)
        source=InterpretationResult.objects.get(interpretation__account=self.a)
        request={'symbol':'XAUUSD','side':'BUY','volume':'0.02','sl':'2990','tp':'3010','ticket':None}
        key=uuid.uuid4();deadline=now+timedelta(minutes=5)
        def register(_):
            try:return record_rehearsal(self.root,self.a.pk,source.pk,key,1,'entry',request,deadline).pk
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:ids=list(pool.map(register,range(2)))
        self.assertEqual(ids[0],ids[1]);self.assertEqual(AccountOrderIntent.objects.count(),1)
        def begin(_):
            try:return begin_rehearsal(ids[0],self.a.pk,worker,1,at=now)
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(begin,range(2)))
        self.assertEqual(sum(r is not None for r in results),1)
        self.assertEqual(OrderIntentEvent.objects.filter(state='submitting').count(),1)
