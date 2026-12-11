from django.test import override_settings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from .dates import next_month, resumed_expiry
from .models import PackageVersion, BillingPolicy, Subscription, Invoice, BillingAudit, ExtensionRequest
from billing.services import extend_trial, issue_invoice, extend_paid_access, settle_verified_invoice, entitlement, decide_extension, subscription_revision
from tests.trial_fixtures import legacy_trial as grant_trial


def dt(month,day,hour=8,year=2026):
    return datetime(year,month,day,hour,tzinfo=timezone.utc)


class CalendarTests(SimpleTestCase):
    def test_calendar_month_example(self):
        self.assertEqual(next_month(dt(10,12),12),dt(11,12))

    def test_short_month_and_original_anchor_restoration(self):
        feb = next_month(dt(1,31),31)
        self.assertEqual(feb,dt(2,28))
        self.assertEqual(next_month(feb,31),dt(3,31))

    def test_leap_year_and_year_boundary(self):
        self.assertEqual(next_month(dt(1,31,year=2028),31),dt(2,29,year=2028))
        self.assertEqual(next_month(dt(12,12),12),dt(1,12,year=2027))

    def test_dst_gap_moves_forward(self):
        zone = ZoneInfo("America/New_York")
        start = datetime(2026,2,8,2,30,tzinfo=zone)
        end = next_month(start,8,"America/New_York").astimezone(zone)
        self.assertEqual((end.month,end.day,end.hour,end.minute),(3,8,3,30))

    def test_dst_ambiguous_first_occurrence(self):
        zone=ZoneInfo("America/New_York")
        start=datetime(2026,10,1,1,30,tzinfo=zone)
        end=next_month(start,1,"America/New_York")
        self.assertEqual(end,datetime(2026,11,1,5,30,tzinfo=timezone.utc))

    def test_dst_gap_does_not_shift_later_month_time(self):
        zone=ZoneInfo("America/New_York")
        start=datetime(2026,2,8,2,30,tzinfo=zone)
        march=next_month(start,8,"America/New_York",start.time())
        april=next_month(march,8,"America/New_York",start.time()).astimezone(zone)
        self.assertEqual((april.month,april.day,april.hour,april.minute),(4,8,2,30))

    def test_naive_timestamp_rejected(self):
        with self.assertRaises(ValueError):
            next_month(datetime(2026,1,1),1)

    def test_all_anchor_days_increase_without_drift(self):
        for month in range(1,13):
            for anchor in range(1,32):
                start=dt(month,1)
                self.assertGreater(next_month(start,anchor),start)

    def test_late_payment_resumes_remaining_15_days(self):
        self.assertEqual(resumed_expiry(dt(11,12),dt(12,12),dt(11,27),dt(12,1)),dt(12,16))

    def test_active_grace_preserves_anchor(self):
        self.assertEqual(resumed_expiry(dt(11,12),dt(12,12),dt(11,27),dt(11,20)),dt(12,12))


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class BillingTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.root=User.objects.create_superuser("billing-root","root@example.test","test-only-password")
        self.owner=User.objects.create_user("billing-user","user@example.test","test-only-password")
        self.other=User.objects.create_user("other","other@example.test","test-only-password")
        self.package=PackageVersion.objects.create(name="Four",mode="bundle",price=Decimal("100.00"),bundle_size=4)
        BillingPolicy.objects.create()

    def paid_subscription(self,start=None):
        start=start or dt(10,12)
        sub=Subscription.objects.create(owner=self.owner,package=self.package,slots=4)
        inv=issue_invoice(sub.id,at=start)
        settle_verified_invoice(inv.id,"first-payment",inv.amount,inv.currency,start)
        sub.refresh_from_db()
        return sub

    def test_price_examples(self):
        for slots,amount in [(1,100),(4,100),(5,200),(8,200),(9,300)]:
            self.assertEqual(self.package.cost(slots),Decimal(amount))
        self.package.mode="per_account";self.package.bundle_size=1;self.package.price=Decimal("25")
        self.assertEqual(self.package.cost(5),Decimal("125"))
        for slots in [0,-1,1.5,True]:
            with self.assertRaises(ValueError):self.package.cost(slots)

    def test_published_terms_immutable(self):
        self.package.price=Decimal("5")
        with self.assertRaises(ValidationError):self.package.save()

    def test_default_individual_trial_and_exact_expiry(self):
        sub=grant_trial(self.root,self.owner,self.package,1,at=dt(10,12))
        self.assertEqual(sub.trial_end,dt(10,19))
        self.assertEqual(entitlement(sub,dt(10,18))["state"],"trial")
        self.assertEqual(entitlement(sub,dt(10,19))["state"],"expired")
        self.assertEqual(entitlement(sub,dt(10,11))["state"],"expired")
        other=grant_trial(self.root,self.other,self.package,1,days=3,at=dt(10,12))
        self.assertEqual(other.trial_end,dt(10,15))

    def test_incomplete_trial_dates_cannot_grant_access(self):
        sub = Subscription.objects.create(owner=self.owner, package=self.package, slots=1, trial_end=dt(10,19))
        self.assertEqual(entitlement(sub, dt(10,18))['state'], 'expired')
        with self.assertRaises(ValidationError):
            extend_trial(self.root, sub.pk, 2, 'Customer extension request')

    def test_profit_correction_blocks_paid_monthly_customer_at_deadline(self):
        from .presentation import billing_summary
        sub = self.paid_subscription()
        deadline = dt(10,15)
        correction = Invoice.objects.create(subscription=sub, kind='profit_adjustment', period_start=dt(10,13),
            period_end=dt(10,14), access_end=deadline, maximum_access_end=deadline, due_at=deadline,
            amount=5, currency='USD')
        self.assertEqual(entitlement(sub, deadline-timedelta(seconds=1))['state'], 'paid')
        self.assertEqual(entitlement(sub, deadline)['reason'], 'overdue_profit')
        summary = billing_summary(self.owner, at=deadline)
        self.assertTrue(summary['blocked'])
        self.assertIn(str(correction.pk), summary['pay_url'])
        self.assertEqual(summary['title'], 'Daily profit payment overdue')
        settle_verified_invoice(correction.pk, 'correction-receipt', correction.amount, correction.currency, deadline)
        self.assertEqual(entitlement(sub, deadline)['state'], 'paid')

    def test_trial_extension_adds_to_original_end(self):
        sub=grant_trial(self.root,self.owner,self.package,1,at=dt(10,12))
        sub=extend_trial(self.root,sub.id,2,"Requested extra evaluation")
        self.assertEqual(sub.trial_end,dt(10,21))
        self.assertEqual(BillingAudit.objects.filter(action="trial_extended").count(),1)

    def test_customer_cannot_grant_trial(self):
        with self.assertRaises(PermissionDenied):grant_trial(self.owner,self.owner,self.package,1)

    def test_ever_paid_blocks_new_trial_and_extension(self):
        sub=self.paid_subscription()
        with self.assertRaises(ValidationError):grant_trial(self.root,self.owner,self.package,1)
        with self.assertRaises(ValidationError):extend_trial(self.root,sub.id,2,"Again")

    def test_trial_payment_starts_month_without_stacking(self):
        sub=grant_trial(self.root,self.owner,self.package,1,at=dt(10,12))
        inv=issue_invoice(sub.id,at=dt(10,14))
        settle_verified_invoice(inv.id,"trial-conversion",inv.amount,inv.currency,dt(10,14))
        sub.refresh_from_db()
        self.assertEqual(sub.paid_through,dt(11,14))
        self.assertIsNone(sub.trial_end)

    def test_automatic_grace_exact_boundary_and_policy_snapshot(self):
        sub=self.paid_subscription()
        inv=issue_invoice(sub.id,at=dt(11,12))
        self.assertEqual(inv.access_end,dt(11,13))
        self.assertEqual(entitlement(sub,dt(11,12))["state"],"grace")
        self.assertEqual(entitlement(sub,dt(11,13))["state"],"expired")
        BillingPolicy.objects.filter(pk=1).update(automatic_grace_days=2,max_extension_days=20)
        inv.refresh_from_db();self.assertEqual(inv.access_end,dt(11,13))

    def test_active_grace_renewal_and_maximum_extension(self):
        sub=self.paid_subscription();inv=issue_invoice(sub.id,at=dt(11,12))
        inv=extend_paid_access(self.root,inv.id,15,"Owner approved",at=dt(11,12))
        self.assertEqual(inv.access_end,dt(11,27))
        with self.assertRaises(ValidationError):extend_paid_access(self.root,inv.id,16,"Too many",at=dt(11,12))
        settle_verified_invoice(inv.id,"renewal",inv.amount,inv.currency,dt(11,20))
        sub.refresh_from_db();self.assertEqual(sub.paid_through,dt(12,12))

    def test_late_payment_remaining_time_and_duplicate(self):
        sub=self.paid_subscription();inv=issue_invoice(sub.id,at=dt(11,12))
        extend_paid_access(self.root,inv.id,15,"Owner approved",at=dt(11,12))
        for _ in range(2):settle_verified_invoice(inv.id,"late",inv.amount,inv.currency,dt(12,1))
        sub.refresh_from_db();self.assertEqual(sub.paid_through,dt(12,16))
        self.assertEqual(sub.anchor_day,16)
        next_inv=issue_invoice(sub.id,at=dt(11,12))
        self.assertEqual(next_inv.period_end,dt(1,16,year=2027))

    def test_bad_payment_evidence_does_not_activate(self):
        sub=Subscription.objects.create(owner=self.owner,package=self.package,slots=1)
        inv=issue_invoice(sub.id,at=dt(10,12))
        for amount,currency in [(Decimal("1"),"USD"),(inv.amount,"EUR")]:
            with self.assertRaises(ValidationError):settle_verified_invoice(inv.id,"bad",amount,currency,dt(10,12))
        sub.refresh_from_db();self.assertIsNone(sub.paid_through)

    def test_invoice_idempotent_and_month31_anchor(self):
        sub=self.paid_subscription(dt(1,31))
        self.assertEqual(sub.anchor_day,31)
        a=issue_invoice(sub.id);b=issue_invoice(sub.id)
        self.assertEqual(a.pk,b.pk);self.assertEqual(a.period_end,dt(3,31))

    def test_post_suspension_extension_cannot_charge_offline_days(self):
        sub=self.paid_subscription();inv=issue_invoice(sub.id,at=dt(11,12))
        extend_paid_access(self.root,inv.id,15,"Late request",at=dt(11,14))
        self.assertEqual(entitlement(sub,dt(11,13))["state"],"expired")
        self.assertEqual(entitlement(sub,dt(11,14))["state"],"grace")
        settle_verified_invoice(inv.id,"after-gap",inv.amount,inv.currency,dt(12,1))
        sub.refresh_from_db()
        self.assertEqual(sub.paid_through,dt(12,17))

    def test_customer_request_never_grants_access(self):
        sub=self.paid_subscription();inv=issue_invoice(sub.id,at=dt(11,12))
        self.client.force_login(self.owner)
        result=self.client.post("/api/v1/extension-requests/",{"days":15,"reason":"Please extend"},content_type="application/json")
        self.assertEqual(result.status_code,201);self.assertFalse(result.json()["access_changed"])
        inv.refresh_from_db();self.assertEqual(inv.access_end,dt(11,13))

    def test_customer_cannot_create_packages_or_see_other_invoice(self):
        self.paid_subscription();self.client.force_login(self.other)
        self.assertIsNone(self.client.get("/api/v1/subscription/").json()["subscription"])
        self.assertEqual(self.client.post("/api/v1/packages/",{},content_type="application/json").status_code,403)

    def test_root_can_create_versioned_package(self):
        self.client.force_login(self.root)
        body={"name":"Single","version":1,"mode":"per_account","price":"25.00","currency":"USD","bundle_size":1}
        self.assertEqual(self.client.post("/api/v1/packages/",body,content_type="application/json").status_code,201)
        self.assertEqual(self.client.post("/api/v1/packages/",body,content_type="application/json").status_code,400)

    def test_extension_decision_retry_does_not_double_grant(self):
        sub=grant_trial(self.root,self.owner,self.package,1,at=dt(10,12))
        request=ExtensionRequest.objects.create(subscription=sub,days=3,reason="More time")
        for _ in range(2):decide_extension(self.root,request.id,True,"Granted")
        sub.refresh_from_db();self.assertEqual(sub.trial_end,dt(10,22))

    def test_duplicate_request_rejected_without_access_change(self):
        sub=grant_trial(self.root,self.owner,self.package,1,at=dt(10,12))
        self.client.force_login(self.owner)
        body={"days":3,"reason":"More time"}
        self.assertEqual(self.client.post("/api/v1/extension-requests/",body,content_type="application/json").status_code,201)
        self.assertEqual(self.client.post("/api/v1/extension-requests/",body,content_type="application/json").status_code,409)
        sub.refresh_from_db();self.assertEqual(sub.trial_end,dt(10,19))

    def test_customer_denied_root_billing_actions(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get("/api/v1/root/customers/").status_code,403)
        self.assertEqual(self.client.post("/api/v1/root/trials/",{},content_type="application/json").status_code,403)

    def test_decline_preserves_trial_deadline(self):
        sub=grant_trial(self.root,self.owner,self.package,1,at=dt(10,12))
        request=ExtensionRequest.objects.create(subscription=sub,days=3,reason="More time")
        decide_extension(self.root,request.id,False,"Not approved")
        sub.refresh_from_db();self.assertEqual(sub.trial_end,dt(10,19))

    def test_direct_expired_trial_extension_retry_is_rejected(self):
        sub=grant_trial(self.root,self.owner,self.package,1,at=dt(1,12))
        body={"days":2,"reason":"Root grant","expected_revision":subscription_revision(sub)}
        self.client.force_login(self.root)
        url=f"/api/v1/root/subscriptions/{sub.id}/extend/"
        self.assertEqual(self.client.post(url,body,content_type="application/json").status_code,200)
        self.assertEqual(self.client.post(url,body,content_type="application/json").status_code,409)
        sub.refresh_from_db();self.assertEqual(sub.trial_end,dt(1,21))


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class PaymentConcurrencyTests(TransactionTestCase):
    def test_duplicate_parallel_payment_allocates_once(self):
        user=get_user_model().objects.create_user("concurrent","c@example.test")
        package=PackageVersion.objects.create(name="Single",mode="per_account",price=Decimal("25.00"),bundle_size=1)
        sub=Subscription.objects.create(owner=user,package=package)
        inv=issue_invoice(sub.pk,at=dt(10,12))
        def settle(_):
            close_old_connections()
            try:return settle_verified_invoice(inv.pk,"same-receipt",inv.amount,inv.currency,dt(10,12)).service_end
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(settle,range(2)))
        self.assertEqual(results,[dt(11,12),dt(11,12)])
        self.assertEqual(Invoice.objects.filter(payment_reference="same-receipt").count(),1)
