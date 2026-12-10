from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
import json
from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.db import close_old_connections
from django.test import TransactionTestCase
from .maintenance import renewals
from .models import Subscription, PackageVersion, Invoice, BillingPolicy
from .services import issue_invoice, entitlement, settle_verified_invoice

NOW=datetime(2026,11,12,8,tzinfo=timezone.utc)


class RenewalMaintenanceTests(TransactionTestCase):
    def setUp(self):
        self.package=PackageVersion.objects.create(name="Renewal fixture",mode="per_account",price=Decimal("25"))
        BillingPolicy.objects.create()
        self.sub=self.create_sub("one",NOW)

    def create_sub(self,name,expiry):
        owner=get_user_model().objects.create_user(name,name+"@example.test")
        return Subscription.objects.create(owner=owner,package=self.package,slots=1,
            paid_through=expiry,anchor_day=12)

    def test_ahead_of_expiry_exact_boundary_and_duplicate_tick(self):
        self.assertEqual(renewals(at=NOW-timedelta(days=10,microseconds=1))["issued"],0)
        self.assertEqual(renewals(at=NOW-timedelta(days=10))["issued"],1)
        self.assertEqual(renewals(at=NOW)["issued"],0)
        self.assertEqual(Invoice.objects.count(),1)
        self.assertEqual(entitlement(self.sub,NOW-timedelta(seconds=1))["state"],"paid")
        self.assertEqual(entitlement(self.sub,NOW)["state"],"grace")
        self.assertEqual(entitlement(self.sub,NOW+timedelta(days=1))["state"],"expired")

    def test_only_monthly_renewal_intervals_grant_grace(self):
        end = NOW + timedelta(days=1)
        other = Invoice.objects.create(subscription=self.sub, kind='package_change', period_start=NOW,
            period_end=end, access_end=end, maximum_access_end=end, amount=25, currency='USD')
        other.access_intervals.create(start=NOW, end=end)
        self.assertEqual(entitlement(self.sub, NOW)['state'], 'expired')
        issue_invoice(self.sub.pk, at=NOW)
        self.assertEqual(entitlement(self.sub, NOW)['state'], 'grace')

    def test_late_within_grace_deducts_only_actual_available_time(self):
        invoice=issue_invoice(self.sub.pk,at=NOW+timedelta(hours=12))
        self.assertEqual(invoice.access_intervals.get().start,NOW+timedelta(hours=12))
        self.assertEqual(entitlement(self.sub,NOW)["state"],"expired")
        self.assertEqual(entitlement(self.sub,NOW+timedelta(hours=12))["state"],"grace")
        paid_at=NOW+timedelta(days=4)
        settle_verified_invoice(invoice.pk,"late-half-day",invoice.amount,invoice.currency,paid_at)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.paid_through,paid_at+timedelta(days=29,hours=12))

    def test_job_after_grace_does_not_backfill_consumed_days(self):
        self.assertEqual(renewals(at=NOW+timedelta(days=3))["issued"],1)
        invoice=Invoice.objects.get()
        self.assertFalse(invoice.access_intervals.exists())
        paid_at=NOW+timedelta(days=4)
        settle_verified_invoice(invoice.pk,"no-grace-consumed",invoice.amount,invoice.currency,paid_at)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.paid_through,paid_at+timedelta(days=30))

    def test_trial_and_inactive_owner_are_not_invoiced(self):
        trial=self.create_sub("trial",None)
        trial.trial_start=NOW-timedelta(days=8);trial.trial_end=NOW-timedelta(days=1);trial.save()
        self.sub.owner.is_active=False;self.sub.owner.save()
        self.assertEqual(renewals(at=NOW)["issued"],0)
        self.assertFalse(Invoice.objects.exists())

    def test_job_skips_held_subscriptions_and_existing_review_invoices(self):
        invoice = issue_invoice(self.sub.pk, at=NOW)
        Invoice.objects.filter(pk=invoice.pk).update(review_required=True, review_reason='Receipt disputed')
        held = self.create_sub('held', NOW)
        Subscription.objects.filter(pk=held.pk).update(payment_hold=True)
        self.assertEqual(renewals(at=NOW)['selected'], 0)
        self.assertEqual(Invoice.objects.count(), 1)

    def test_pending_invoices_do_not_starve_bounded_batch(self):
        issue_invoice(self.sub.pk,at=NOW)
        self.create_sub("two",NOW);self.create_sub("three",NOW)
        first=renewals(at=NOW,limit=1)
        second=renewals(at=NOW,limit=1)
        self.assertEqual((first["selected"],first["issued"],second["issued"]),(1,1,1))
        self.assertEqual(Invoice.objects.count(),3)

    def test_concurrent_workers_issue_once(self):
        def worker(_):
            close_old_connections()
            try:return renewals(at=NOW)
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(worker,range(2)))
        self.assertEqual(sum(row["issued"] for row in results),1)
        self.assertEqual(Invoice.objects.count(),1)

    def test_paid_period_is_rechecked_after_selection(self):
        from unittest.mock import patch
        # Another worker may settle between selection and locking. Simulate that
        # advance at the lock boundary; never invoice the newly renewed period.
        original=Subscription.objects.select_for_update
        def advance(*args,**kwargs):
            Subscription.objects.filter(pk=self.sub.pk).update(paid_through=NOW+timedelta(days=30))
            return original(*args,**kwargs)
        with patch.object(Subscription.objects,"select_for_update",side_effect=advance):
            result=renewals(at=NOW)
        self.assertEqual((result["issued"],result["skipped"]),(0,1))
        self.assertFalse(Invoice.objects.exists())

    def test_command_reports_no_payments_or_orders_and_rejects_unbounded_inputs(self):
        out=StringIO();call_command("billing_tick",stdout=out)
        result=json.loads(out.getvalue())
        self.assertEqual((result["status"],result["payments_sent"],result["orders_sent"]),("BILLING_MAINTENANCE_COMPLETE",0,0))
        for kwargs in ({"limit":0},{"limit":1001},{"ahead_hours":241}):
            with self.assertRaises(CommandError):call_command("billing_tick",**kwargs,stdout=StringIO())
        with self.assertRaises(ValueError):renewals(at=NOW.replace(tzinfo=None))
