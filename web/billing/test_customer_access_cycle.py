"""Real product authorization/settlement, synthetic accounts and no broker sends."""
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from django.core.exceptions import ValidationError
from django.test import TestCase
from operations.test_native_authorization import NativeAuthorizationFixtures
from operations.models import AccountRuntimeControl, AccountWorker, AccountLease, BrokerEnrollment, AccountExecutionApproval
from operations.provisioning import prepare
from operations.native_authorization import authorize
from operations.runtime_lease import renew
from .models import PackageVersion, Invoice
from .services import issue_invoice
from .commercial import record_payment
from .presentation import billing_summary


class CustomerAccessCycleTests(NativeAuthorizationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        prepare(self.root,self.b.pk,self.template.pk)
        slot=self.worker_reported_slot(self.b);slot.enabled=True;slot.save()
        AccountWorker.objects.filter(pk=self.b.pk).update(slot=slot,code='READ_ONLY_READY',last_success_at=self.now)
        enrollment=BrokerEnrollment.objects.create(account=self.b,host=self.h,protected_secret=b'test-only',
            verified_at=self.now,code='DEMO_LOGIN_VERIFIED')
        AccountLease.objects.create(account=self.b,worker=self.worker,epoch=3,expires_at=self.now+timedelta(seconds=30))
        AccountExecutionApproval.objects.create(account=self.b,actor=self.root,slot=slot,terminal_path=slot.terminal_path,
            enrollment_version=enrollment.version,identity_fingerprint=self.b.identity_fingerprint,account_key='a'*64,
            settings_digest='b'*64,enabled=True,expires_at=self.now+timedelta(minutes=5))
        AccountRuntimeControl.objects.create(account=self.b,desired='running')
        self.sub.paid_through=self.now+timedelta(days=30);self.sub.save()

    def send_check(self,account,operation='entry'):
        return authorize(account_id=account.pk,worker=self.worker,epoch=3,operation=operation,request_digest=uuid4().hex*2,
            account_key='a'*64,settings_digest='b'*64,identity=account.identity_fingerprint,
            terminal_path=account.terminalpreparation.slot.terminal_path,at=self.now)

    def both_blocked_but_managed(self):
        for account in (self.a,self.b):
            with self.assertRaisesMessage(ValidationError,'SUBSCRIPTION_EXPIRED'):self.send_check(account)
            for operation in ('management','cancel'):
                self.assertEqual(self.send_check(account,operation)['account_id'],str(account.pk))
            self.assertEqual(renew(account_id=account.pk,worker=self.worker,epoch=3,settings_digest='b'*64,
                account_key='a'*64,identity=account.identity_fingerprint,
                terminal_path=account.terminalpreparation.slot.terminal_path,at=self.now)['status'],'RUNTIME_LEASE_GRANTED')

    def pay(self,invoice,amount,reference):
        return record_payment(self.root,invoice.pk,amount=Decimal(amount),currency=invoice.currency,
                              paid_at=self.now,method='bank',reference=reference,at=self.now)

    def profit_bills(self):
        package=PackageVersion.objects.create(name='Lifetime test',mode='bundle',bundle_size=2,billing_type='profit_share',price=100,currency='USD')
        self.sub.package=package;self.sub.paid_through=None;self.sub.profit_started_at=self.now-timedelta(days=5);self.sub.save()
        bills=[]
        for days in (3,2):
            start=self.now-timedelta(days=days);end=start+timedelta(days=1)
            bills.append(Invoice.objects.create(subscription=self.sub,kind='profit',period_start=start,period_end=end,
                access_end=end,maximum_access_end=end,due_at=end+timedelta(hours=6),amount=10,currency='USD'))
        return bills

    def test_monthly_expiry_and_partial_then_full_payment_restore_both_accounts(self):
        for account in (self.a,self.b):self.send_check(account)
        self.sub.paid_through=self.now-timedelta(days=2);self.sub.save()
        invoice=issue_invoice(self.sub.pk,at=self.now)
        self.both_blocked_but_managed()
        half=invoice.amount/2
        self.pay(invoice,half,'first-half');self.both_blocked_but_managed()
        self.pay(invoice,half,'second-half')
        for account in (self.a,self.b):self.send_check(account)
        self.assertFalse(billing_summary(self.user,at=self.now)['blocked'])
        self.assertEqual(AccountRuntimeControl.objects.filter(desired='running').count(),2)

    def test_every_overdue_daily_bill_must_be_paid_and_duplicate_receipt_is_idempotent(self):
        first,second=self.profit_bills();self.both_blocked_but_managed()
        self.pay(first,10,'day-one');self.pay(first,10,'day-one')
        self.both_blocked_but_managed()
        self.assertEqual(billing_summary(self.user,at=self.now)['invoice_count'],1)
        self.pay(second,10,'day-two')
        for account in (self.a,self.b):self.send_check(account)
        self.assertFalse(billing_summary(self.user,at=self.now)['blocked'])

    def test_payment_preserves_deliberately_disabled_account_and_other_owner_is_exempt(self):
        first,second=self.profit_bills()
        self.b.owner=self.root;self.b.save()
        self.send_check(self.b)
        with self.assertRaisesMessage(ValidationError,'SUBSCRIPTION_EXPIRED'):self.send_check(self.a)
        AccountRuntimeControl.objects.filter(account=self.b).update(desired='stopped')
        self.pay(first,10,'one');self.pay(second,10,'two')
        self.send_check(self.a)
        with self.assertRaisesMessage(ValidationError,'RUNTIME_STOP_REQUESTED'):self.send_check(self.b)
        self.assertEqual(AccountRuntimeControl.objects.get(account=self.b).desired,'stopped')

    def test_future_daily_invoice_does_not_block_until_its_deadline(self):
        first,second=self.profit_bills()
        Invoice.objects.filter(pk__in=[first.pk,second.pk]).update(due_at=self.now+timedelta(seconds=1))
        for account in (self.a,self.b):self.send_check(account)
        self.now+=timedelta(seconds=1)
        self.both_blocked_but_managed()
