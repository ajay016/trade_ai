"""Team membership supplements personal account access without granting owner rights."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from billing.customer_access import trading_access
from billing.models import Invoice, PackageVersion, Subscription
from operations.capacity import reconcile
from operations.entry_access import subscription_access
from operations.fleet import register_host
from operations.models import WindowsSeat, BrokerTerminalTemplate
from trading.models import Broker, TradingAccount, PartnerAdmission
from trading.services import create_draft_account
from trading.tests import KEY, payload, paid_payload
from . import services
from .allowance import usage
from .models import Membership
from .test_access import TEST_SETTINGS, enter, url


@override_settings(**TEST_SETTINGS, ACCOUNT_FINGERPRINT_KEY=KEY)
class PersonalAccounts(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("primary", "primary@example.test")
        self.client.force_login(self.owner)
        self.person = User.objects.create_user("member", "customer@example.test", first_name="Customer",
                                               email_verified_at=timezone.now())
        self.other = User.objects.create_user("other", "other@example.test")
        self.staff = Client()
        Broker.objects.get_or_create(name="Exness")
        self.uid = uuid4()

    def join(self):
        self.member = services.promote(self.owner, self.person.public_id)
        enter(self.staff, self.member)

    def change(self, action):
        self.member, _ = services.change(self.owner, self.member.pk, self.member.revision, action)

    def package(self, size=2):
        package = PackageVersion.objects.create(name="Plan", mode="fixed", price=25, bundle_size=size)
        return Subscription.objects.create(owner=self.person, package=package, slots=size,
                                           paid_through=timezone.now()+timedelta(days=25))

    def add(self, number):
        with patch("trading.exness_report.lookup_fingerprint", return_value=self.uid):
            return create_draft_account(self.person, paid_payload(str(number)))[0]

    def test_owner_picker_existing_customer_only_reuses_login(self):
        self.staff.force_login(self.person)
        pick = url("customers")
        form = url("add-customer")
        self.assertEqual(self.staff.get(pick).status_code, 403)
        self.assertContains(self.client.get(form), 'data-options-url="' + pick + '"')
        data = self.client.get(pick, {"q":"customer example"}).json()
        self.assertEqual(data["results"], [{"id":str(self.person.public_id),
                                            "text":"Customer · customer@example.test"}])
        self.assertEqual(self.client.get(pick, {"page":0}).status_code, 400)
        self.assertFalse(self.client.get(pick, {"q":"other"}).json()["results"])
        for user in (self.owner, self.other):
            self.client.post(form, {"customer_id":user.public_id,"confirm":"yes"})
        self.client.post(form, {"customer_id":self.person.public_id})
        self.assertFalse(Membership.objects.exists())
        with self.assertRaises(PermissionDenied):
            services.promote(self.other, self.person.public_id)
        before = self.person.password
        response = self.client.post(form, {"customer_id":self.person.public_id, "confirm":"yes"})
        m = Membership.objects.get()
        self.assertRedirects(response, url("permissions", m.pk))
        self.assertEqual(m.user_id, self.person.pk)
        self.assertEqual(m.user.password, before)
        self.assertFalse(m.grants or m.user.is_superuser or m.user.is_staff)
        self.assertFalse(mail.outbox)
        self.assertFalse(self.client.get(pick).json()["results"])
        self.assertRedirects(self.staff.get("/accounts/"), "/login/", fetch_redirect_response=False)
        with self.assertRaises(ValidationError):
            services.promote(self.owner, self.person.public_id)
        self.assertEqual(Membership.objects.count(), 1)

    def test_member_can_use_personal_pages_only(self):
        self.join()
        for path in ("/accounts/", "/accounts/new/", "/billing/offers/", "/trades/"):
            with self.subTest(path=path):
                self.assertEqual(self.staff.get(path, follow=True).status_code, 200)
        self.assertContains(self.staff.get("/accounts/"), "1 included team account")
        self.assertContains(self.staff.get("/accounts/new/"), "Exness")
        for path in (url("directory"), url("customers"), url("add-customer"),
                     f"/users/{self.other.public_id}/accounts/", "/api/v1/accounts/"):
            self.assertEqual(self.staff.get(path).status_code, 403, path)
        hidden = TradingAccount.objects.create(owner=self.other, label="Private record", environment="live")
        self.assertNotContains(self.staff.get("/accounts/"), "Private record")
        self.assertIn(self.staff.get(f"/accounts/{hidden.pk}/connection/").status_code, (403, 404))

    def test_requires_real_affiliated_account_and_enforces_limit_at_admission(self):
        self.join()
        with self.assertRaisesMessage(ValidationError, "real Exness"):
            create_draft_account(self.person, payload())
        data = paid_payload()
        with patch("trading.exness_report.lookup_fingerprint", return_value=None):
            with self.assertRaises(ValidationError):
                create_draft_account(self.person, data)
        self.assertFalse(TradingAccount.objects.exists())
        with patch("trading.exness_report.lookup_fingerprint", return_value=self.uid) as lookup:
            a, created = create_draft_account(self.person, data)
            self.assertTrue(created and a.team_included)
            self.assertEqual(create_draft_account(self.person, data), (a, False))
            lookup.assert_called_once()
        self.assertTrue(PartnerAdmission.objects.filter(account=a, client_uid=self.uid).exists())
        self.assertTrue(subscription_access(a)["eligible"])
        with self.assertRaisesMessage(ValidationError, "paid package"):
            self.add(222222)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TradingAccount.objects.create(owner=self.person, environment="live", broker="Exness", team_included=True)
        self.assertFalse(Subscription.objects.exists() or Invoice.objects.exists())

    def test_member_submits_own_account_and_sees_package_prompt_for_next(self):
        self.join()
        form = dict(paid_payload(), broker_id=Broker.objects.get(name="Exness").pk,
                    password="synthetic-test", owner=self.other.public_id)
        with patch("trading.exness_report.lookup_fingerprint", return_value=self.uid), patch(
                "operations.account_onboarding.connect_registered", return_value={"status":"REMOTE_VERIFICATION_PENDING"}):
            result = self.staff.post("/accounts/new/", form, secure=True,
                                     HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(result.status_code, 200, result.content[:200])
        a = TradingAccount.objects.get()
        self.assertEqual(a.owner, self.person)
        self.assertTrue(a.team_included)
        self.assertContains(self.staff.get("/accounts/new/"), "Your included account is in use")
        self.assertContains(self.staff.get("/accounts/"), a.label)
        self.assertContains(self.staff.get("/billing/"), "Team account included")
        self.assertEqual(self.staff.get(result.json()["url"]).status_code, 200)

    def test_existing_free_grant_does_not_double_or_replace_paid_slots(self):
        from billing.customer_access import set_membership
        from billing.account_choices import allocate, select_for_activation
        from billing.models import PackageAccountChoice
        from billing.downgrade import candidates
        set_membership(self.owner, "free", self.person.email, add=True)
        old = self.add(111111)
        self.join()
        with self.assertRaisesMessage(ValidationError, "paid package"):
            self.add(222222)
        sub = self.package(1)
        included = self.add(222222)
        allocate(sub, timezone.now())
        self.assertEqual(list(candidates(sub)), [old])
        self.assertIsNone(select_for_activation(included))
        self.assertEqual(list(PackageAccountChoice.objects.values_list("account_id", flat=True)), [old.pk])
        sub.paid_through = timezone.now()-timedelta(days=90)
        sub.save(update_fields=["paid_through"])
        self.assertFalse(subscription_access(old)["eligible"])
        self.assertTrue(subscription_access(included)["eligible"])
        sub.payment_hold = True
        sub.save(update_fields=["payment_hold"])
        self.assertFalse(subscription_access(included)["eligible"])

    def test_buy_extra_capacity_through_customer_checkout_and_replace_included_login(self):
        from django.urls import reverse
        from billing.services import settle_verified_invoice
        from trading.account_removal import remove
        self.join()
        included = self.add(111111)
        plan = PackageVersion.objects.create(name="Solo", mode="fixed", price=25, bundle_size=1, active=True)
        response = self.staff.post("/billing/offers/", {"package":plan.pk, "accounts":1})
        invoice = Invoice.objects.get()
        self.assertRedirects(response, reverse("invoice-checkout", args=[invoice.pk]), fetch_redirect_response=False)
        self.assertEqual(invoice.amount, 25)
        self.assertEqual(invoice.subscription.owner_id, self.person.pk)
        with self.assertRaisesMessage(ValidationError, "paid package"):
            self.add(222222)
        settle_verified_invoice(invoice.pk, "test-team-payment", invoice.amount, invoice.currency, timezone.now())
        paid = self.add(222222)
        self.assertFalse(paid.team_included)
        self.assertTrue(subscription_access(paid)["eligible"])
        self.assertTrue(subscription_access(included)["eligible"])
        remove(self.person, included.pk, included.label)
        replacement = self.add(333333)
        self.assertTrue(replacement.team_included)
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertTrue(subscription_access(paid)["eligible"])

    def test_team_cannot_grant_own_trial_or_refund_and_owner_can_test_payments(self):
        from billing.customer_access import set_membership, registered_customers
        from billing.commercial import trial_available
        from billing.models import BillingPolicy
        from operations.models import TrialRequest
        from .data import records
        self.join()
        self.assertFalse(trial_available(self.person, None, BillingPolicy(trial_enabled=True, trial_days=7)))
        self.assertFalse(registered_customers("free").filter(pk=self.person.pk).exists())
        self.assertTrue(registered_customers("sandbox").filter(pk=self.person.pk).exists())
        set_membership(self.owner, "sandbox", self.person.email, add=True, customer_id=self.person.pk)
        sub = self.package(1)
        trial = TrialRequest.objects.create(owner=self.person,package=sub.package,slots=1)
        self.assertFalse(records("trials").filter(pk=trial.pk).exists())
        self.assertFalse(records("access").filter(pk=self.person.pk).exists())
        from billing.services import issue_invoice
        invoice = issue_invoice(sub.pk)
        Invoice.objects.filter(pk=invoice.pk).update(paid_at=timezone.now())
        self.assertFalse(records("refunds").filter(pk=invoice.pk).exists())

    def test_existing_paid_package_plus_one_and_revoke_only_the_included_access(self):
        sub = self.package()
        a, b = self.add(111111), self.add(222222)
        self.join()
        c = self.add(333333)
        self.assertEqual(list(TradingAccount.objects.filter(team_included=True)), [c])
        self.assertEqual(usage(self.person, trading_access(self.person, sub))["remaining"], 0)
        with self.assertRaises(ValidationError):
            self.add(444444)
        self.assertTrue(all(subscription_access(x)["eligible"] for x in (a,b,c)))
        self.change("suspend")
        self.person.refresh_from_db()
        self.assertTrue(self.person.is_active)
        self.assertTrue(all(subscription_access(x)["eligible"] for x in (a,b)))
        self.assertFalse(subscription_access(c)["eligible"])
        self.assertRedirects(self.staff.get("/accounts/"), "/login/", fetch_redirect_response=False)
        enter(self.staff, self.member)
        self.assertContains(self.staff.get("/accounts/"), a.label)
        self.assertEqual(self.staff.get(url("home")).status_code, 403)
        self.change("resume")
        self.assertRedirects(self.staff.get("/accounts/"), "/login/", fetch_redirect_response=False)
        self.assertTrue(subscription_access(c)["eligible"])
        sub.refresh_from_db()
        self.assertEqual(sub.slots, 2)
        self.assertEqual(TradingAccount.objects.count(), 3)
        self.assertFalse(Invoice.objects.exists())

    @override_settings(LOCAL_MT5_NODE="alpha", CAPACITY_HOSTLESS_FIXTURE=False)
    def test_full_host_queues_one_included_login_and_recovers_without_an_invoice(self):
        from cryptography.fernet import Fernet
        from operations.models import PendingAccountSetup, CapacityNotice
        host = register_host("alpha", "mt5_readonly", 1, 1)
        BrokerTerminalTemplate.objects.create(host=host, broker="*", actor=self.owner, size=100)
        host.heartbeat_at = timezone.now()
        host.draining = True
        host.save(update_fields=["heartbeat_at", "draining"])
        self.join()
        with self.settings(WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode()), patch(
                "trading.exness_report.lookup_fingerprint", return_value=self.uid):
            a, _ = create_draft_account(self.person, paid_payload(), setup_password="synthetic-test")
        self.assertTrue(PendingAccountSetup.objects.filter(account=a,state="waiting").exists())
        self.assertFalse(WindowsSeat.objects.exists())
        self.change("suspend")
        host.draining = False
        host.save(update_fields=["draining"])
        reconcile()
        self.assertFalse(WindowsSeat.objects.exists())
        self.change("resume")
        reconcile()
        reconcile()
        self.assertEqual(WindowsSeat.objects.get(account=a).host_id, host.pk)
        self.assertFalse(CapacityNotice.objects.filter(stage="payment").exists())
        self.assertFalse(CapacityNotice.objects.filter(stage="account", resolved_at=None).exists())
        self.assertFalse(Invoice.objects.exists())

    @override_settings(LOCAL_MT5_NODE="alpha", CAPACITY_HOSTLESS_FIXTURE=False)
    def test_subscribe_after_free_and_reconcile_without_spending_paid_slot(self):
        host = register_host("alpha", "mt5_readonly", 2, 1)
        BrokerTerminalTemplate.objects.create(host=host, broker="*", actor=self.owner, size=100)
        host.heartbeat_at = timezone.now()
        host.save(update_fields=["heartbeat_at"])
        self.join()
        reconcile()
        self.assertFalse(WindowsSeat.objects.exists())
        a = self.add(111111)
        self.package(1)
        reconcile()
        self.assertEqual(WindowsSeat.objects.filter(owner=self.person).count(), 2)
        b = self.add(222222)
        self.assertTrue(a.team_included)
        self.assertFalse(b.team_included)
        self.assertTrue(subscription_access(b)["eligible"])
        self.assertEqual(WindowsSeat.objects.filter(account__in=[a,b]).count(), 2)
        with self.assertRaises(ValidationError):
            self.add(333333)
