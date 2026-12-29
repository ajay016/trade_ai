from datetime import timedelta
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.utils import timezone
from playwright.sync_api import sync_playwright, expect

from accounts.models import User
from billing.models import Invoice, PackageVersion, Subscription
from operations.models import TrialRequest
from team.test_access import TEST_SETTINGS
from .models import Signup, Spend, Visit
from .tracking import placement


@override_settings(**TEST_SETTINGS)
class AnalyticsBrowser(StaticLiveServerTestCase):
    def test_desktop_and_mobile_with_isolated_data(self):
        folder = Path(__file__).resolve().parents[2] / "data/product_platform/browser/marketing"
        folder.mkdir(parents=True, exist_ok=True)
        owner = User.objects.create_superuser("owner", "owner@example.test", first_name="Alex")
        self.client.force_login(owner)
        plan = PackageVersion.objects.create(name="Solo", price=12, mode="per_account")
        today, now = timezone.localdate(), timezone.now()
        for source, medium, name, content, visits, signups, paid in [
            ("telegram", "channel", "welcome", "pin_signup", 162, 14, 3),
            ("instagram", "paid_social", "launch", "reel", 88, 8, 2),
            ("facebook", "paid_social", "launch", "feed", 67, 6, 1),
        ]:
            link = placement((source, medium, name, content))
            Visit.objects.create(placement=link, day=today, count=visits)
            if source != "telegram":
                Spend.objects.create(campaign=link.campaign, currency="USD", amount=10, day=today)
            for i in range(signups):
                uid = f"{source}-{i}"
                user = User.objects.create_user(uid, uid+"@example.test", email_verified_at=now if i % 5 != 4 else None)
                viewed = now if user.email_verified_at and i < 12 else None
                Signup.objects.create(user=user, day=today, placement=link, journey_started_at=now,
                                      packages_at=viewed, trial_offered_at=viewed,
                                      trial_visible_at=viewed if i < 11 else None,
                                      trial_clicked_at=viewed if i % 2 == 0 or i == 3 else None,
                                      trial_error_at=now if i == 3 else None, account_added_at=now if i < 2 else None)
                if i % 2 == 0 and user.email_verified_at:
                    TrialRequest.objects.create(owner=user, package=plan, slots=1, state="approved" if i < 6 else "pending")
                if i < paid:
                    sub = Subscription.objects.create(owner=user, package=plan)
                    Invoice.objects.create(subscription=sub, payment_reference="crypto:"+uid, paid_at=now, amount=12,
                                           currency="USD", period_start=now, period_end=now+timedelta(days=30),
                                           access_end=now, maximum_access_end=now)
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.set_default_timeout(7000)
            page.context.add_cookies([dict(name="sessionid", value=self.client.cookies["sessionid"].value,
                                           url=self.live_server_url)])
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(self.live_server_url + "/workspace/marketing/")
            for view in ("overview", "detail"):
                expect(page.locator(".ma-summary")).to_contain_text("72.00" if view == "overview" else "36.00")
                for width in (1900, 1440, 1024, 768, 390, 320):
                    page.set_viewport_size({"width": width, "height": 960})
                    with self.subTest(view=view, width=width):
                        body = page.locator(".workspace").bounding_box()
                        panel = page.locator(".ma").bounding_box()
                        self.assertAlmostEqual(panel["x"] - body["x"], (body["width"] - panel["width"])/2, delta=2)
                        filters = page.locator("form.ma-filters").bounding_box()
                        self.assertAlmostEqual(panel["width"], filters["width"], delta=1)
                        self.assertNotIn("None", page.locator(".ma-table").inner_text())
                        if width in (1440, 390):
                            page.screenshot(path=str(folder / f"{view}-{width}.png"), animations="disabled", full_page=True)
                            if view == "overview":
                                # Leave room above and below the card for both fixed navigation bars.
                                page.set_viewport_size({"width": width, "height": 1200})
                                page.locator("#journey").evaluate("el => el.scrollIntoView({block: 'center', behavior: 'instant'})")
                                page.locator("#journey").screenshot(path=str(folder / f"journey-{width}.png"),
                                                                    animations="disabled")
                                page.set_viewport_size({"width": width, "height": 960})
                                page.evaluate("window.scrollTo(0, 0)")
                        overflow = page.locator(".ma").evaluate("""root => Array.from(root.querySelectorAll('*'))
                            .filter(el => el.getBoundingClientRect().right > root.getBoundingClientRect().right+1)
                            .slice(0, 5).map(el => [el.tagName,el.className,el.offsetWidth])""")
                        self.assertTrue(page.locator(".ma").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), overflow)
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), overflow)
                if view == "overview":
                    page.locator(".ma-campaign").first.click()
                else:
                    page.locator(".ma-campaign").first.click()
                    expect(page.locator("#journey")).to_contain_text("pin_signup")
                    expect(page.locator('[data-step="errors"] b')).to_have_text("1")
                    page.locator("#journey .tm-btn").click()
                    expect(page.locator("#journey")).to_contain_text("14 signups")
            page.get_by_label("Daily amount").fill("3.60")
            page.locator("#id_currency").select_option("GRAM")
            page.get_by_text("Save spend", exact=True).click()
            expect(page.locator(".tm-feedback")).to_contain_text("Recorded")
            expect(page.locator("#spend")).to_contain_text("3.6000 GRAM")
            browser.close()
        self.assertEqual(errors, [])
