from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from billing.models import BillingPolicy, CustomerAccessGrant, PackageVersion, Subscription
from billing.trials import decide
from operations.models import TrialNotification, TrialRequest, WindowsSeat
from team.test_access import TEST_SETTINGS
from tests.trial_fixtures import trial_host
from trading.models import Broker
from trading.tests import KEY, payload
from .models import Signup
from .tracking import placement


OFFERS = "/billing/offers/"
BUTTON = reverse("trial-button-event")
HOME = reverse("marketing:overview")
TRIAL = {"accounts": 1, "package": "trial"}


@override_settings(**{**TEST_SETTINGS, "REQUIRE_VERIFIED_EMAIL": True, "ACCOUNT_FINGERPRINT_KEY": KEY})
class SignupJourneyTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.owner = User.objects.create_superuser("owner", "owner@example.test")
        self.admin = Client()
        self.admin.force_login(self.owner)
        self.link = placement(("instagram", "paid", "winter", "feed"))
        self.customer = self.signup("new").user
        self.client.force_login(self.customer)
        self.plan = PackageVersion.objects.create(name="Solo", mode="per_account", price=99)
        BillingPolicy.objects.update_or_create(pk=1, defaults={"trial_days": 2, "trial_account_limit": 1})

    def signup(self, name, link=None, **fields):
        user = User.objects.create_user(name, name+"@example.test", email_verified_at=self.now)
        return Signup.objects.create(user=user, placement=link or self.link, journey_started_at=self.now,
                                     day=timezone.localdate(), **fields)

    def counts(self):
        return self.admin.get(HOME).context["journey"]

    def test_request_approval_and_first_account(self):
        _, host = trial_host(self.owner)
        self.assertEqual(self.counts()["no_packages"], 1)
        response = self.client.get(OFFERS)
        self.assertContains(response, "free for 2 days")
        self.assertContains(response, "No credit card or payment required")
        self.assertContains(response, "Request my free trial", count=1)
        self.assertContains(response, "Exness partner link")
        self.assertContains(response, "Solo")
        token = response.context["trial_button_token"]
        self.assertEqual(self.counts()["unseen"], 1)
        for event in ("visible", "clicked"):
            for attempt in range(2):
                self.assertEqual(self.client.post(BUTTON, {"token": token, "event": event}).status_code, 204)
                if attempt == 0:
                    first = Signup.objects.get().trial_visible_at
                self.assertEqual(Signup.objects.get().trial_visible_at, first)
            self.assertEqual(self.counts()["no_click" if event == "visible" else "incomplete"], 1)
        self.assertFalse(TrialRequest.objects.exists())
        self.assertRedirects(self.client.post(OFFERS, TRIAL), "/billing/")
        self.assertEqual(TrialNotification.objects.filter(kind="requested").count(), 1)
        self.assertFalse(WindowsSeat.objects.exists())
        self.assertFalse(Subscription.objects.exists())
        self.assertEqual(self.counts()["incomplete"], 0)
        self.assertNotContains(self.client.get(OFFERS), "Request my free trial")
        decide(self.owner, TrialRequest.objects.get().pk, "approve", host.pk)
        self.assertEqual(self.counts()["approved"], 1)
        self.assertEqual(WindowsSeat.objects.filter(owner=self.customer).count(), 1)
        self.assertNotContains(self.client.get(OFFERS), "Request my free trial")
        Broker.objects.get_or_create(name="Exness")
        body = payload()
        for status in (201, 200):
            added = self.client.post("/api/v1/accounts/", body, content_type="application/json")
            self.assertEqual(added.status_code, status, added.content)
        counts = self.counts()
        for field in ("packages", "offered", "visible", "clicked", "requested", "approved", "accounts"):
            self.assertEqual(counts[field], 1, field)
        self.assertEqual(counts["paid"], 0)

    def test_no_script_validation_retry_and_pending(self):
        self.client.get(OFFERS)
        with patch("billing.catalogue.choose_plan", side_effect=ValidationError("Please try again")):
            self.assertContains(self.client.post(OFFERS, TRIAL), "Please try again")
        counts = self.counts()
        self.assertEqual((counts["errors"], counts["unresolved"], counts["visible"]), (1, 1, 0))
        self.assertRedirects(self.client.post(OFFERS, TRIAL), "/billing/")
        self.client.post(OFFERS, TRIAL)
        counts = self.counts()
        self.assertEqual((counts["errors"], counts["unresolved"], counts["requested"]), (1, 0, 1))
        self.assertEqual(TrialNotification.objects.filter(kind="requested").count(), 1)

    def test_click_without_page_log_is_not_counted_twice(self):
        self.assertEqual(self.client.post(OFFERS, {"package": "trial", "accounts": 0}).status_code, 200)
        counts = self.counts()
        self.assertEqual((counts["no_packages"], counts["incomplete"], counts["unresolved"]), (0, 1, 1))

    def test_failed_request_rolls_back_without_losing_error(self):
        with patch("billing.trials.queue_alerts", side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                self.client.post(OFFERS, TRIAL)
        self.assertFalse(TrialRequest.objects.exists())
        self.assertEqual(self.counts()["unresolved"], 1)

    def test_measurement_failure_does_not_prevent_request(self):
        with patch("marketing.journey.Signup.objects.filter", side_effect=OperationalError):
            self.assertContains(self.client.get(OFFERS), "Request my free trial")
            self.assertEqual(self.client.post(OFFERS, TRIAL).status_code, 302)
        self.assertEqual(TrialRequest.objects.get().state, "pending")

    def test_opt_out_prefetch_csrf_and_forged_milestones(self):
        for flag in ({"HTTP_SEC_GPC": "1"}, {"HTTP_DNT": "1"}):
            self.assertNotContains(self.client.get(OFFERS, **flag), "data-journey")
        self.client.get(OFFERS, HTTP_SEC_PURPOSE="prefetch")
        self.assertFalse(Signup.objects.get().packages_at)
        token = self.client.get(OFFERS).context["trial_button_token"]
        data = {"event": "visible", "token": token}
        self.assertEqual(self.client.get(BUTTON).status_code, 405)
        self.assertEqual(self.client.post(BUTTON, data, HTTP_DNT="1").status_code, 403)
        self.assertEqual(Client().post(BUTTON, data).status_code, 403)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.customer)
        self.assertEqual(strict.post(BUTTON, data).status_code, 403)
        for bad in ({"event": "approved"}, {"token": "bad"}, {"event": "account_added_at"}):
            self.assertEqual(self.client.post(BUTTON, {**data, **bad}).status_code, 400)
        with patch("django.core.signing.time.time", return_value=self.now.timestamp()+3700):
            self.assertEqual(self.client.post(BUTTON, data).status_code, 400)
        self.client.force_login(self.signup("second").user)
        self.assertEqual(self.client.post(BUTTON, data).status_code, 400)
        self.assertFalse(Signup.objects.filter(trial_visible_at__isnull=False).exists())
        self.assertFalse(TrialRequest.objects.exists())

    def test_alternative_paths(self):
        self.assertNotContains(self.admin.get(OFFERS), "Request my free trial")
        session = self.client.session
        session["preferred_offer"] = str(self.plan.pk)
        session.save()
        self.assertNotContains(self.client.get(OFFERS), "Request my free trial")
        session.pop("preferred_offer")
        session.save()
        grant = CustomerAccessGrant.objects.create(email=self.customer.email, kind="free", created_by=self.owner)
        self.assertNotContains(self.client.get(OFFERS), "Request my free trial")
        grant.delete()
        BillingPolicy.objects.update(trial_enabled=False)
        self.assertNotContains(self.client.get(OFFERS), "Request my free trial")
        BillingPolicy.objects.update(trial_enabled=True, trial_days=4, trial_account_limit=3)
        page = self.client.get(OFFERS)
        self.assertContains(page, "free for 4 days")
        self.assertContains(page, "Up to 3 trading accounts")
        TrialRequest.objects.create(owner=self.customer, package=self.plan, slots=1, state="declined")
        self.assertNotContains(self.client.get(OFFERS), "Request my free trial")
        User.objects.filter(pk=self.customer.pk).update(email_verified_at=None)
        self.assertEqual(self.client.get(OFFERS).status_code, 302)

    def test_campaign_source_link_and_signup_date(self):
        link = placement(("instagram", "paid", "winter", "reel"))
        self.signup("two", link, packages_at=self.now, trial_visible_at=self.now)
        self.signup("other", placement(("facebook", "paid", "autumn", "feed")))
        page = self.admin.get(HOME, {"source": "instagram", "campaign": "win"})
        self.assertEqual(page.context["journey"]["registered"], 2)
        url = reverse("marketing:detail", args=[link.campaign_id])
        page = self.admin.get(url, {"link": "reel"})
        self.assertEqual(page.context["journey"]["registered"], 1)
        self.assertEqual(page.context["journey"]["no_click"], 1)
        self.assertNotContains(page, self.customer.email)
        self.assertEqual(self.admin.get(url, {"link": "other"}).status_code, 404)
        page = self.admin.get(url, {"start": timezone.localdate()+timedelta(days=1),
                                    "end": timezone.localdate()+timedelta(days=3)})
        self.assertEqual(page.context["journey"]["registered"], 0)

    def test_historical_cohort_keeps_unknown_steps_distinct_from_zero(self):
        Signup.objects.update(journey_started_at=None)
        response = self.admin.get(HOME)
        self.assertContains(response, "No historical data", count=6)
        self.assertNotContains(response, "Still without a trial request or purchase")
        self.client.get(OFFERS)
        response = self.admin.get(HOME)
        self.assertEqual(response.context["journey"]["packages"], 1)
        self.assertContains(response, "No historical data", count=4)
