import re
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch
from urllib.parse import urlsplit

from django.core import mail
from django.core.management import call_command, CommandError
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Country, User
from billing.models import CustomerAccessGrant, Invoice, PackageVersion, PaymentAdjustment, Subscription, WebsitePolicy
from operations.models import TrialRequest
from team.models import Membership
from team.test_access import TEST_SETTINGS, enter
from . import report
from .models import Campaign, Placement, Signup, Spend, Visit
from .tracking import FIRST, LAST, TELEGRAM_LINKS, placement

PIN = "?utm_source=telegram&utm_medium=channel&utm_campaign=welcome&utm_content=pin_trial"
TODAY = timezone.localdate
HOME = reverse("marketing:overview")


@override_settings(**TEST_SETTINGS)
class Journey(TestCase):
    def setUp(self):
        Country.objects.get_or_create(code="BD", defaults={"name": "Bangladesh"})
        self.password = "demo-Fixture-secret-842!"
        self.data = dict(first_name="Fixture", email="one@example.test", country="BD",
                         password=self.password, confirm_password=self.password)

    def test_channel_destinations_including_guides(self):
        WebsitePolicy.objects.get_or_create(slug="exness-partner", defaults={"body": "Partner setup"})
        for content, path in TELEGRAM_LINKS.items():
            with self.subTest(content=content):
                client = Client()
                response = client.get(path, {"tg": content})
                self.assertIn(response.status_code, (200, 302))
                visit = Visit.objects.get(placement__content=content)
                self.assertEqual(visit.placement.campaign.source, "telegram")
                self.assertEqual(visit.placement.campaign.name, "welcome")
        client = Client()
        client.get("/?tg=wrong")
        self.assertFalse(client.cookies.get(FIRST))

    def test_signed_out_pin_through_verification_and_selection(self):
        PackageVersion.objects.create(name="Solo", mode="per_account", price=10)
        self.assertRedirects(self.client.get("/pricing/select/trial/?tg=pin_trial"), "/login/")
        self.assertEqual(self.client.session["preferred_offer"], "trial")
        self.client.get("/pricing/")
        self.client.get("/register/?utm_source=ig&utm_campaign=later")
        self.assertEqual(Visit.objects.count(), 2)
        response = self.client.post("/register/", self.data)
        self.assertRedirects(response, "/check-your-email/")
        self.assertFalse(self.client.cookies[FIRST].value)
        self.assertFalse(self.client.cookies[LAST].value)
        signup = Signup.objects.get()
        self.assertEqual(signup.placement.campaign.source, "telegram")
        self.assertEqual(signup.placement.content, "pin_trial")
        self.assertFalse(signup.user.email_verified_at)
        link = urlsplit(re.search(r"https?://\S+", mail.outbox[-1].body).group())
        self.client.get(link.path + "?" + link.query)
        response = self.client.post(link.path)
        self.assertEqual(response.url, "/billing/offers/")
        page = self.client.get(response.url)
        self.assertEqual(page.context["preferred_offer"], "trial")
        self.assertContains(page, "Request my free trial")
        signup.refresh_from_db()
        self.assertTrue(signup.journey_started_at and signup.packages_at and signup.trial_offered_at)
        self.assertEqual(report.comparison((TODAY(), TODAY())).get(source="telegram").verified, 1)
        self.client.get("/?utm_source=facebook")
        self.assertEqual(Visit.objects.count(), 2)

    def test_cookie_integrity_expiry_repeat_direct_and_opt_out(self):
        for headers in ({"HTTP_USER_AGENT": "TelegramBot (like TwitterBot)"}, {"HTTP_DNT": "1"},
                        {"HTTP_SEC_GPC": "1"}, {"HTTP_SEC_PURPOSE": "prefetch"}):
            self.client.get("/pricing/" + PIN, **headers)
        self.assertFalse(Visit.objects.exists())
        self.client.get("/")
        for _ in range(2):
            self.client.get("/pricing/" + PIN)
            self.client.get("/register/")
        self.assertEqual(Visit.objects.get(placement__content="pin_trial").count, 1)
        self.assertTrue(self.client.cookies[FIRST]["httponly"])
        self.client.cookies[FIRST] = "tampered"
        self.client.post("/api/v1/register/", self.data, content_type="application/json")
        self.assertEqual(Signup.objects.get().placement.campaign.source, "direct")
        self.client.get("/register/" + PIN)
        with patch("django.core.signing.time.time", return_value=timezone.now().timestamp() + 31 * 86400):
            self.client.get("/register/?utm_source=fb&utm_campaign=autumn")
            self.client.post("/register/", dict(self.data, email="two@example.test"))
        self.assertEqual(Signup.objects.get(user__email="two@example.test").placement.campaign.source, "facebook")

    def test_sanitized_and_forged_referrers(self):
        self.client.get("/?utm_source=instagram&utm_medium=email@a.org&utm_content=token123456789&utm_campaign=%3Cscript%3E")
        row = Placement.objects.get()
        self.assertEqual((row.content, row.campaign.name, row.campaign.medium), ("untagged", "untagged", "social"))
        Client().get("/pricing/", HTTP_REFERER="https://maliciousfacebook.com/?email=test")
        self.assertTrue(Campaign.objects.filter(source="direct").exists())
        Client().get("/pricing/", HTTP_REFERER="https://l.facebook.com/some/private/path")
        self.assertTrue(Campaign.objects.filter(source="facebook", medium="referral").exists())

    def test_db_failure_does_not_block_signup(self):
        with patch("marketing.tracking.placement", side_effect=OperationalError):
            self.assertEqual(self.client.get("/register/" + PIN).status_code, 200)
            self.assertEqual(self.client.post("/register/", self.data).status_code, 302)
        self.assertTrue(User.objects.get().signup_pending)
        self.assertFalse(Signup.objects.exists())


@override_settings(**TEST_SETTINGS)
class Dashboard(TestCase):
    def setUp(self):
        self.day = TODAY() - timedelta(days=8)
        self.owner = User.objects.create_superuser("owner", "owner@example.test")
        self.client.force_login(self.owner)
        self.link = placement(("facebook", "paid_social", "launch", "feed"))
        self.group = self.link.campaign
        self.detail = reverse("marketing:detail", args=[self.group.pk])
        self.buyer = User.objects.create_user("buyer", "buyer@example.test", email_verified_at=timezone.now())
        Signup.objects.create(user=self.buyer, placement=self.link, day=self.day)
        Visit.objects.create(placement=self.link, day=self.day, count=12)
        self.plan = PackageVersion.objects.create(name="Solo", mode="per_account", price=10)
        self.sub = Subscription.objects.create(owner=self.buyer, package=self.plan)
        self.cost = dict(day=self.day, amount="6.61", currency="GRAM")

    def bill(self, reference, amount=10, kind="monthly", **changes):
        at = timezone.now() - timedelta(days=5 - Invoice.objects.count())
        params = dict(subscription=self.sub, amount=amount, kind=kind, currency="USD",
                      period_start=at, period_end=at + timedelta(days=30), access_end=at,
                      maximum_access_end=at, paid_at=at, payment_reference=reference)
        return Invoice.objects.create(**{**params, **changes})

    def test_direct_purchase_and_retry_excluded_from_unfinished_requests(self):
        Signup.objects.filter(user=self.buyer).update(journey_started_at=timezone.now(),
                                                     trial_clicked_at=timezone.now(), trial_error_at=timezone.now())
        self.bill("sandbox:demo")
        self.assertEqual(self.client.get(HOME).context["journey"]["unresolved"], 1)
        invoice = self.bill("crypto:direct")
        counts = self.client.get(self.detail).context["journey"]
        self.assertEqual((counts["paid"], counts["requested"], counts["incomplete"], counts["unresolved"]),
                         (1, 0, 0, 0))
        PaymentAdjustment.objects.create(invoice=invoice, actor=self.owner, reference="refunded",
                                         amount=invoice.amount, refunded_at=timezone.now())
        self.assertEqual(self.client.get(HOME).context["journey"]["paid"], 0)

    def test_delayed_payments_refunds_and_distinct_payers(self):
        self.bill("sandbox:demo")
        self.bill("promotion:free", 0)
        self.bill("manual:test", paid_at=None)
        self.bill("crypto:profit", kind="profit")
        self.bill("internal:simulation")
        self.assertEqual(self.client.get(HOME).context["total"]["payers"], 0)
        first = self.bill("crypto:1")
        self.bill("manual:2", 8)
        self.bill("manual-usdt:3", 1, kind="package_change")
        TrialRequest.objects.create(owner=self.buyer, package=self.plan, slots=1, state="approved")
        for i in (1, 2):
            PaymentAdjustment.objects.create(invoice=first, actor=self.owner, reference=str(i), amount=2,
                                              refunded_at=timezone.now())
        data = dict(start=self.day, end=self.day)
        for path in (HOME, self.detail):
            result = self.client.get(path, data)
            self.assertEqual(result.context["total"], dict(visits=12, registrations=1, verified=1, trials=1,
                                                            requests=1, payers=1, revenue=15))
            self.assertNotContains(result, self.buyer.email)
            self.assertEqual(result.context["journey"]["paid"], 1)
            self.assertEqual(result.context["journey"]["legacy"], 1)
            self.assertEqual(result.context["journey"]["no_packages"], 0)
        self.assertEqual([x[2] for x in result.context["breakdown"]], [6, 8, 1])
        PaymentAdjustment.objects.create(invoice=first, actor=self.owner, reference="3", amount=6,
                                          refunded_at=timezone.now())
        self.assertEqual(self.client.get(HOME).context["total"]["revenue"], 9)
        self.assertEqual(self.client.get(HOME, dict(start=TODAY())).context["total"]["payers"], 0)
        CustomerAccessGrant.objects.create(email=self.buyer.email, tester=self.buyer, kind="sandbox", created_by=self.owner)
        excluded = self.client.get(HOME)
        self.assertEqual(excluded.context["total"]["registrations"], 0)
        self.assertEqual(excluded.context["journey"]["registered"], 0)

    def test_non_owner_limits_and_immediate_revocation(self):
        other = Client()
        self.assertEqual(other.get(HOME).status_code, 302)
        other.force_login(self.buyer)
        self.assertEqual(other.get(HOME).status_code, 403)
        self.assertEqual(other.post(self.detail, self.cost).status_code, 403)
        member = Membership.objects.create(owner=self.owner, user=self.buyer, accepted_at=timezone.now())
        enter(other, member)
        self.assertEqual(other.get(HOME).status_code, 403)
        member.grants = {"marketing": "read"}
        member.save()
        self.assertContains(other.get(HOME), "Read only")
        self.assertNotContains(other.get(self.detail), "Save spend")
        self.assertEqual(other.post(self.detail, self.cost).status_code, 403)
        member.grants = {"marketing": "write"}
        member.save()
        self.assertEqual(other.post(self.detail, self.cost).status_code, 302)
        self.assertTrue(member.events.filter(action="Recorded campaign spend").exists())
        member.grants = {}
        member.save()
        self.assertEqual(other.get(self.detail).status_code, 403)
        self.assertEqual(other.post(self.detail, self.cost).status_code, 403)

    def test_spend_cli_revisions_currency_and_zero(self):
        self.assertEqual(self.client.post(self.detail, self.cost).status_code, 302)
        row = self.client.get(HOME).context["rows"][0]
        self.assertEqual(row.per_signup, Decimal("6.61"))
        self.assertIsNone(row.per_payer)
        self.assertContains(self.client.post(self.detail, self.cost), "Confirm replacement")
        self.assertContains(self.client.post(self.detail, dict(self.cost, day=TODAY(), currency="USD")), "one currency")
        args = ["--campaign-id", str(self.group.pk), "--day", str(self.day), "--currency", "GRAM",
                "--amount", "0", "--replace", "--owner-id"]
        with self.assertRaises(CommandError):
            call_command("marketing_spend", *args, str(self.buyer.pk))
        call_command("marketing_spend", *args, str(self.owner.pk), stdout=StringIO())
        self.assertEqual(Spend.objects.count(), 2)
        row = self.client.get(HOME).context["rows"][0]
        self.assertEqual((row.spend, row.entries, row.per_signup), (0, 1, 0))

    def test_independent_paging_sort_and_filters(self):
        for i in range(12):
            for name in ("launch", f"offer-{i:02}"):
                link = placement(("facebook", "paid_social", name, f"placement-{i}"))
                Visit.objects.create(placement=link, day=self.day, count=20)
            Spend.objects.create(day=TODAY()-timedelta(days=i), campaign=self.group, amount=0, currency="USD")
        page = self.client.get(HOME, dict(campaign="offer", source="facebook", page=2, sort="name"))
        self.assertEqual(page.context["paging"]["start"], 11)
        self.assertEqual(page.context["total"]["visits"], 240)
        self.assertEqual([r.name for r in page.context["rows"]], ["offer-10", "offer-11"])
        detail = self.client.get(self.detail, dict(links_page=2, spend_page=2))
        self.assertEqual((detail.context["paging"]["start"], detail.context["history"]["start"]), (11, 11))
        self.assertEqual(self.client.get(HOME, dict(sort="bad")).status_code, 400)
        self.assertEqual(self.client.get(HOME, dict(start=TODAY(), end=self.day)).status_code, 400)
        self.assertContains(self.client.get(HOME, dict(source="telegram")), "No activity")
