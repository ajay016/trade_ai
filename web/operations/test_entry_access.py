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
from .entry_access import dispatch_checks, require_dispatch_checks
from django.core.management import call_command
from django.core.management.base import CommandError
from io import StringIO
import json


class EntryAccessFixtures(PreparationFixtures):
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


class EntryAccessTests(EntryAccessFixtures,TestCase):
    def check(self,**kwargs):
        return entry_checks(self.a.pk,worker_id=self.worker,epoch=3,at=kwargs.get('at',self.now))

    def test_owner_access_skips_only_billing_and_is_rechecked_after_demotion(self):
        self.a.owner=self.root;self.a.save()
        self.assertEqual(self.check()['subscription']['code'],'OWNER_ACCESS_INCLUDED')
        self.assertTrue(self.check()['prerequisites_passed'])
        PlatformControl.objects.update(entries_blocked=True)
        self.assertIn('OWNER_ENTRIES_STOPPED',self.check()['issues'])
        type(self.root).objects.filter(pk=self.root.pk).update(is_superuser=False)
        self.assertIn('SUBSCRIPTION_REQUIRED',self.check()['issues'])
        type(self.root).objects.filter(pk=self.root.pk).update(is_superuser=True,is_active=False)
        self.assertIn('CUSTOMER_DISABLED',self.check()['issues'])

    def test_active_checks_never_claim_trading_is_enabled(self):
        value=self.check()
        self.assertTrue(value['prerequisites_passed']);self.assertFalse(value['orders_enabled'])
        self.assertEqual(value['risk_checks'],'REQUIRED_SEPARATELY')
        self.assertEqual(value['execution_adapter'],'CHECK_ACCOUNT_RUNTIME')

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
        from .models import AccountRuntimeControl
        self.sub.slots=1;self.sub.save()
        # Inactive registered accounts do not consume the trial's activation slot.
        self.assertNotIn('ACCOUNT_CAPACITY_REQUIRES_REVIEW',self.check()['issues'])
        AccountRuntimeControl.objects.create(account=self.b,desired='running')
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

    def test_refresh_uses_only_an_unexpired_success_and_current_lease(self):
        reader=AccountWorker.objects.filter(pk=self.a.pk)
        reader.update(state='checking',code='READ_ONLY_REFRESH',token=uuid.uuid4(),lease_until=self.now+timedelta(seconds=10))
        self.assertTrue(self.check()['prerequisites_passed'])
        reader.update(lease_until=self.now)
        self.assertIn('BROKER_OBSERVATION_STALE',self.check()['issues'])
        reader.update(code='READ_ONLY_CHECK',lease_until=self.now+timedelta(seconds=10))
        self.assertIn('BROKER_OBSERVATION_STALE',self.check()['issues'])

    def test_unverified_live_and_missing_subscription(self):
        BrokerEnrollment.objects.update(verified_at=None)
        self.assertIn('MANAGED_LOGIN_UNVERIFIED',self.check()['issues'])
        self.a.environment='live';self.a.save()
        self.assertIn('MANAGED_LOGIN_UNVERIFIED',self.check()['issues'])
        self.sub.delete()
        self.assertIn('SUBSCRIPTION_REQUIRED',self.check()['issues'])

    def test_expired_subscription_stopped_entries_still_allow_management_prerequisites(self):
        self.sub.trial_end=self.now;self.sub.save()
        PlatformControl.objects.update(entries_blocked=True)
        self.user.is_active=False;self.user.save()
        self.assertFalse(self.check()['prerequisites_passed'])
        for operation in ('management','cancel','replacement_close'):
            result=require_dispatch_checks(self.a.pk,self.worker,3,operation,at=self.now)
            self.assertTrue(result['prerequisites_passed'])
            self.assertFalse(result['orders_enabled'])
            self.assertEqual(result['ticket_ownership'],'REQUIRED_AT_NATIVE_SEND')
            self.assertEqual(result['approval'],'REQUIRED_SEPARATELY')

    def test_management_cannot_bypass_stale_worker_or_changed_broker(self):
        slot=self.a.terminalpreparation.slot
        slot.server='another-server';slot.save()
        for operation in ('entry','management'):
            with self.assertRaisesMessage(ValidationError,'ACCOUNT_BROKER_BINDING_CHANGED'):
                require_dispatch_checks(self.a.pk,self.worker,3,operation,at=self.now)
        slot.server=self.a.server;slot.save()
        with self.assertRaisesMessage(ValidationError,'EXECUTION_LEASE_REQUIRED'):
            require_dispatch_checks(self.a.pk,uuid.uuid4(),3,'management',at=self.now)
        AccountWorker.objects.filter(pk=self.a.pk).update(enabled=False)
        with self.assertRaisesMessage(ValidationError,'ACCOUNT_WORKER_UNAVAILABLE'):
            require_dispatch_checks(self.a.pk,self.worker,3,'management',at=self.now)

    def test_dispatch_cli_and_screen_remain_private_read_only(self):
        output=StringIO()
        call_command('product_dispatch_access',user=self.root.username,account=str(self.a.pk),operation='management',stdout=output)
        value=json.loads(output.getvalue())
        self.assertFalse(value['orders_enabled']);self.assertIn('EXECUTION_LEASE_REQUIRED',value['issues'])
        from django.contrib.auth import get_user_model
        stranger=get_user_model().objects.create_user('stranger',email='stranger@example.test')
        with self.assertRaises(CommandError):
            call_command('product_dispatch_access',user=stranger.username,account=str(self.a.pk),stdout=StringIO())
        self.client.force_login(self.user)
        response=self.client.get(f'/accounts/{self.a.pk}/connection/')
        self.assertContains(response,'Existing-trade management prerequisites')
        self.assertNotContains(response,'product_dispatch_access')
        self.client.force_login(self.root)
        self.assertContains(self.client.get(f'/accounts/{self.a.pk}/connection/'),'product_dispatch_access')
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(f'/accounts/{self.a.pk}/connection/').status_code,403)

    def test_invalid_operation_and_naive_time_rejected(self):
        with self.assertRaises(ValidationError):dispatch_checks(self.a.pk,operation='anything')
        with self.assertRaises(ValidationError):dispatch_checks(self.a.pk,at=self.now.replace(tzinfo=None))
