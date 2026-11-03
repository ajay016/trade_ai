from datetime import timedelta
import uuid
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.utils import timezone
from billing.models import PackageVersion, Subscription
from billing.services import issue_invoice, extend_paid_access
from .test_provisioning import PreparationFixtures
from .provisioning import prepare
from .models import BrokerEnrollment, AccountWorker, AccountLease, PlatformControl, WorkerHost
from .entry_access import entry_checks, require_entry_checks, subscription_access


class EntryAccessTests(PreparationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        self.now=timezone.now()
        self.package=PackageVersion.objects.create(name='Access fixture',mode='per_account',price='25',currency='USDT')
        self.sub=Subscription.objects.create(owner=self.user,package=self.package,slots=2,
            trial_start=self.now-timedelta(hours=1),trial_end=self.now+timedelta(hours=1))
        prep=prepare(self.root,self.a.pk,self.template.pk)
        slot=self.a.terminalpreparation.slot
        slot.enabled=True;slot.save()
        AccountWorker.objects.filter(pk=self.a.pk).update(slot=slot,code='READ_ONLY_READY',last_success_at=self.now)
        WorkerHost.objects.filter(pk=self.h.pk).update(heartbeat_at=self.now)
        BrokerEnrollment.objects.create(account=self.a,host=self.h,protected_secret=b'fixture-no-credentials',
            verified_at=self.now,code='DEMO_LOGIN_VERIFIED')
        self.worker=uuid.uuid4()
        AccountLease.objects.create(account=self.a,worker=self.worker,epoch=3,expires_at=self.now+timedelta(seconds=30))
        PlatformControl.objects.create(pk=1,entries_blocked=False)

    def check(self,**kwargs):
        return entry_checks(self.a.pk,worker_id=self.worker,epoch=3,at=kwargs.get('at',self.now))

    def test_active_checks_never_claim_trading_is_enabled(self):
        value=self.check()
        self.assertTrue(value['prerequisites_passed']);self.assertFalse(value['orders_enabled'])
        self.assertEqual(value['risk_checks'],'REQUIRED_SEPARATELY')
        self.assertEqual(value['execution_adapter'],'NOT_CONNECTED')

    def test_expiry_rechecked_at_each_entry_not_only_queue_time(self):
        self.sub.trial_end=self.now+timedelta(seconds=1);self.sub.save()
        self.assertTrue(self.check()['prerequisites_passed'])
        with self.assertRaisesMessage(ValidationError,'SUBSCRIPTION_EXPIRED'):
            require_entry_checks(self.a.pk,self.worker,3,at=self.sub.trial_end)
        self.sub.trial_end=self.now+timedelta(hours=1);self.sub.save()
        self.assertTrue(self.check()['prerequisites_passed'])

    def test_paid_grace_and_extension_use_exact_access_intervals(self):
        self.sub.trial_start=self.sub.trial_end=None
        self.sub.paid_through=self.now
        self.sub.anchor_day=self.now.day
        self.sub.anchor_time=self.now.time().replace(tzinfo=None)
        self.sub.save()
        invoice=issue_invoice(self.sub.pk,at=self.now)
        self.assertEqual(subscription_access(self.a,at=self.now)['state'],'grace')
        self.assertFalse(subscription_access(self.a,at=invoice.access_end)['eligible'])
        extend_paid_access(self.root,invoice.pk,3,'Fixture extension',at=self.now)
        self.assertTrue(subscription_access(self.a,at=self.now+timedelta(days=2))['eligible'])
        self.assertFalse(subscription_access(self.a,at=self.now+timedelta(days=3))['eligible'])

    def test_capacity_mismatch_and_inactive_owner_no_liquidation(self):
        self.sub.slots=1;self.sub.save()
        self.assertIn('ACCOUNT_CAPACITY_REQUIRES_REVIEW',self.check()['issues'])
        self.user.is_active=False;self.user.save()
        self.assertIn('CUSTOMER_DISABLED',self.check()['issues'])
        self.assertEqual(AccountWorker.objects.count(),2)

    def test_owner_stop_and_wrong_or_expired_lease(self):
        PlatformControl.objects.update(entries_blocked=True)
        self.assertIn('OWNER_ENTRIES_STOPPED',self.check()['issues'])
        PlatformControl.objects.update(entries_blocked=False)
        self.assertIn('EXECUTION_LEASE_REQUIRED',entry_checks(self.a.pk,worker_id=uuid.uuid4(),epoch=3,at=self.now)['issues'])
        self.assertIn('EXECUTION_LEASE_REQUIRED',self.check(at=self.now+timedelta(seconds=30))['issues'])

    def test_stale_future_health_and_wrong_identity(self):
        WorkerHost.objects.update(heartbeat_at=self.now+timedelta(seconds=1))
        self.assertIn('HOST_HEARTBEAT_STALE',self.check()['issues'])
        WorkerHost.objects.update(heartbeat_at=self.now)
        AccountWorker.objects.filter(pk=self.a.pk).update(last_success_at=self.now-timedelta(seconds=91))
        self.assertIn('BROKER_OBSERVATION_STALE',self.check()['issues'])
        slot=self.a.terminalpreparation.slot;slot.fingerprint='f'*64;slot.save()
        self.assertIn('ACCOUNT_WORKER_UNAVAILABLE',self.check()['issues'])

    def test_unverified_live_and_missing_subscription(self):
        BrokerEnrollment.objects.update(verified_at=None)
        self.assertIn('MANAGED_DEMO_LOGIN_UNVERIFIED',self.check()['issues'])
        self.a.environment='live';self.a.save()
        self.assertIn('DEMO_ONLY',self.check()['issues'])
        self.sub.delete()
        self.assertIn('SUBSCRIPTION_REQUIRED',self.check()['issues'])
