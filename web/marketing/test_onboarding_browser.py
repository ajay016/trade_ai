import re
from pathlib import Path
from urllib.parse import urlsplit

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core import mail
from django.test import override_settings
from playwright.sync_api import expect, sync_playwright

from accounts.models import Country
from billing.models import BillingPolicy, PackageVersion, Subscription
from operations.models import TrialRequest, WindowsSeat
from team.test_access import TEST_SETTINGS
from .models import Signup


@override_settings(**{**TEST_SETTINGS, "REQUIRE_VERIFIED_EMAIL": True})
class WelcomeBrowser(StaticLiveServerTestCase):
    def test_verified_welcome_and_trial_submission(self):
        folder = Path(__file__).resolve().parents[2] / "data/product_platform/browser/marketing"
        folder.mkdir(parents=True, exist_ok=True)
        PackageVersion.objects.create(name="Solo", price=99, mode="per_account")
        BillingPolicy.objects.update_or_create(pk=1, defaults={"trial_days": 2, "trial_account_limit": 1})
        Country.objects.get_or_create(code="BD", defaults={"name": "Bangladesh"})
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844}, user_agent="TradeHum QA")
            page.set_default_timeout(7500)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(self.live_server_url + "/register/?utm_source=ig&utm_campaign=winter&utm_content=feed")
            page.fill("#auth-first_name", "Fixture")
            page.select_option("#auth-country", "BD", force=True)
            page.fill("#auth-email", "new@example.test")
            for field in ("password", "confirm_password"):
                page.fill("#auth-" + field, "Winter-fixture-9713!")
            page.locator(".auth-submit").click()
            page.wait_for_url("**/check-your-email/")
            link = urlsplit(re.search(r"https?://\S+", mail.outbox[-1].body).group())
            page.goto(self.live_server_url + link.path + "?" + link.query)
            with page.expect_response(lambda resp: resp.url.endswith("/trial-button/")) as hit:
                page.locator(".auth-submit").click()
                page.wait_for_url("**/billing/offers/")
            self.assertEqual(hit.value.status, 204)
            button = page.get_by_role("button", name="Request my free trial")
            expect(button).to_have_count(1)
            for width in (1440, 1024, 768, 390, 320):
                with self.subTest(width=width):
                    page.set_viewport_size({"width": width, "height": 844})
                    expect(button).to_be_in_viewport(ratio=1)
                    if width <= 390:
                        secondary = page.get_by_role("link", name="Explore paid packages")
                        self.assertAlmostEqual(button.bounding_box()["width"], secondary.bounding_box()["width"], delta=1)
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
                    if width in (1440, 390):
                        page.screenshot(path=str(folder / f"welcome-{width}.png"), animations="disabled")
            page.get_by_text("What’s included").click()
            expect(page.locator(".trial-steps .card-copy")).to_be_visible()
            page.get_by_role("link", name="Explore paid packages").click()
            expect(page.locator("#packages")).to_be_in_viewport()
            button.click()
            expect(page).to_have_url(self.live_server_url + "/billing/")
            expect(page.get_by_role("heading", name="Free trial · Pending approval")).to_be_visible()
            page.goto(self.live_server_url + "/billing/offers/")
            expect(button).to_have_count(0)
            expect(page.get_by_role("button", name="Pending approval")).to_be_disabled()
            browser.close()
        self.assertEqual(errors, [])
        signup = Signup.objects.get()
        self.assertEqual(signup.placement.campaign.source, "instagram")
        self.assertEqual(signup.placement.content, "feed")
        self.assertTrue(signup.journey_started_at and signup.packages_at)
        self.assertTrue(signup.trial_visible_at and signup.trial_clicked_at)
        self.assertFalse(signup.trial_error_at)
        self.assertEqual(TrialRequest.objects.get().state, "pending")
        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(WindowsSeat.objects.exists())
