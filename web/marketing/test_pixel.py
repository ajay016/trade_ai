"""Integration tests use a disposable DB, in-memory mail and a local SDK stub."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
import re
from urllib.parse import urlsplit
from unittest.mock import patch

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core import mail
from django.db import OperationalError, connections
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import sync_playwright

from accounts.models import Country, User
from billing.models import CryptoCheckout, CryptoPayment, Invoice, PackageVersion, Subscription
from team.test_access import TEST_SETTINGS
from .models import Signup
from .pixel import COOKIE
from .tracking import placement

CONFIG = {**TEST_SETTINGS, "META_PIXEL_ID": "123456789", "SESSION_COOKIE_SECURE": False, "CSRF_COOKIE_SECURE": False}
FRAME = "/ad-measurement/"
CHOICE = "/ad-privacy/"


def customer():
    user = User.objects.create_user("example", "a@example.test", email_verified_at=timezone.now())
    Signup.objects.create(user=user, day=timezone.localdate(),
                          placement=placement(("facebook", "paid_social", "offer", "feed")))
    return user


def receipt(user, paid=True):
    now = timezone.now()
    plan = PackageVersion.objects.create(name="Solo", price=99, mode="per_account")
    sub = Subscription.objects.create(owner=user, package=plan)
    invoice = Invoice.objects.create(subscription=sub, amount=Decimal("39.60"), currency="USD", period_start=now,
                                     period_end=now+timedelta(days=30), access_end=now, maximum_access_end=now)
    item = CryptoCheckout.objects.create(invoice=invoice, environment="production", amount=invoice.amount,
                                          currency="USD", state="pending", pay_currency="usdtbsc")
    if paid:
        settle(item)
    return item


def settle(item):
    now = timezone.now()
    CryptoPayment.objects.create(checkout=item, environment="production", payment_id="100",
                                 provider_status="finished", credited=True, amount=item.amount, verified_at=now)
    item.state = "paid"
    item.save()
    Invoice.objects.filter(pk=item.invoice_id).update(payment_reference="crypto:"+str(item.pk), paid_at=now)


@override_settings(**CONFIG)
class PixelTest(TestCase):
    def allow(self):
        self.assertRedirects(self.client.post(CHOICE, {"choice": "allow"}), CHOICE)

    def test_consent_cookie_and_opt_out(self):
        for path in ["/register/", "/?fbclid=abcdefgh", "/pricing/?fbclid=abcdefgh"]:
            self.assertContains(self.client.get(path), "data-ad-choice")
        self.assertNotContains(self.client.get("/login/"), "data-ad-choice")
        self.assertEqual(self.client.get(FRAME).status_code, 204)
        self.assertEqual(Client(enforce_csrf_checks=True).post(CHOICE, {"choice": "allow"}).status_code, 403)
        self.allow()
        page = self.client.get(FRAME+"?fbclid=abcdef_123")
        self.assertEqual(page.context["events"], [{"name": "PageView"}])
        self.assertEqual(page["X-Frame-Options"], "SAMEORIGIN")
        self.assertEqual(page["Referrer-Policy"], "no-referrer")
        self.assertIn("no-store", page["Cache-Control"])
        for headers in [{"HTTP_DNT": "1"}, {"HTTP_SEC_GPC": "1"}, {"HTTP_SEC_FETCH_SITE": "cross-site"},
                        {"HTTP_SEC_FETCH_DEST": "document"}]:
            self.assertEqual(self.client.get(FRAME, **headers).status_code, 204)
        self.assertEqual(self.client.get(FRAME+"?fbclid=abcdefgh&token=ignored").status_code, 204)
        self.assertEqual(self.client.post(CHOICE, {"choice": "decline"}).status_code, 302)
        self.assertEqual(self.client.get(FRAME).status_code, 204)
        self.client.cookies[COOKIE] = "made-up"
        self.assertEqual(self.client.get(FRAME).status_code, 204)

    @override_settings(META_PIXEL_ID="")
    def test_off_by_default(self):
        self.assertNotContains(self.client.get("/register/"), "data-ad-choice")
        self.assertEqual(self.client.get(FRAME).status_code, 204)
        self.assertEqual(self.client.post(CHOICE, {"choice": "allow"}).status_code, 400)

    def test_registration_after_real_verification_flow(self):
        self.allow()
        Country.objects.get_or_create(code="BD", defaults={"name": "Bangladesh"})
        pwd = "test-Fixture-example-842!"
        result = self.client.post("/register/", dict(first_name="Fixture", country="BD",
                                  email="one@example.test", password=pwd, confirm_password=pwd))
        self.assertEqual(result.url, "/check-your-email/")
        self.assertNotContains(self.client.get("/check-your-email/"), "data-frame")
        link = urlsplit(re.search(r"https?://\S+", mail.outbox[-1].body).group())
        self.client.get(link.path+"?"+link.query)
        self.assertNotContains(self.client.get(link.path), "data-frame")
        target = self.client.post(link.path).url
        self.assertContains(self.client.get(target), "data-frame")
        page = self.client.get(FRAME)
        self.assertEqual([e["name"] for e in page.context["events"]], ["CompleteRegistration"])
        self.assertNotContains(page, "one@example.test")
        self.assertNotContains(page, str(User.objects.get().public_id))
        self.assertNotContains(self.client.get("/accounts/"), "data-frame")

    def test_server_verified_discounted_purchase_only(self):
        self.allow()
        user = customer()
        self.client.force_login(user)
        item = receipt(user, paid=False)
        self.assertNotContains(self.client.get(FRAME), "Purchase")
        settle(item)
        result = self.client.get(FRAME)
        event = result.context["events"][-1]
        self.assertEqual(event["name"], "Purchase")
        self.assertEqual(event["data"], {"value": "39.60", "currency": "USD"})
        self.assertEqual(self.client.get(FRAME).context["events"][-1]["id"], event["id"])
        self.assertNotContains(result, str(item.invoice_id))
        self.assertNotContains(result, "usdtbsc")
        for row, field, value in [
            (item, "environment", "sandbox"), (item, "state", "review"),
            (item.payments.get(), "credited", False), (item.payments.get(), "provider_status", "refunded"),
            (item.invoice, "kind", "profit"), (item.invoice, "review_required", True),
            (item.invoice, "payment_reference", "manual:example"), (item.invoice, "paid_at", None),
        ]:
            with self.subTest(field=field):
                row.refresh_from_db()
                original = getattr(row, field)
                type(row).objects.filter(pk=row.pk).update(**{field: value})
                self.assertNotContains(self.client.get(FRAME), "Purchase")
                type(row).objects.filter(pk=row.pk).update(**{field: original})
        with patch("marketing.pixel.conversions", side_effect=OperationalError):
            self.assertEqual(self.client.get(FRAME).status_code, 204)
        user.is_staff = True
        user.save()
        self.assertEqual(self.client.get(FRAME).status_code, 204)

    def test_no_backfill_or_unverified_signup(self):
        user = customer()
        receipt(user)
        self.client.force_login(user)
        self.allow()
        self.assertEqual(self.client.get(FRAME).status_code, 204)
        user.email_verified_at = None
        user.save()
        self.assertEqual(self.client.get(FRAME).status_code, 204)


@override_settings(**CONFIG)
class PixelBrowser(StaticLiveServerTestCase):
    def test_mobile_consent_payment_refresh_and_withdrawal(self):
        errors, calls, sdk_requests = [], [], []
        def start_checkout():
            user = customer()
            self.client.force_login(user)
            return receipt(user, paid=False)

        with ThreadPoolExecutor(max_workers=1) as db, sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 800})
            page.set_default_timeout(7500)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.expose_function("recordCall", lambda args: calls.append(args))

            def isolate(route):
                url = route.request.url
                if url.startswith(self.live_server_url + "/"):
                    return route.continue_()
                if url == "https://connect.facebook.net/en_US/fbevents.js":
                    sdk_requests.append(url)
                    return route.fulfill(content_type="application/javascript", body="""
                        window.fbq.callMethod = (...args) => window.recordCall([location.href, document.referrer, ...args]);
                        window.fbq.queue.forEach(args => window.fbq.callMethod(...args));
                    """)
                route.abort()

            page.route("**/*", isolate)
            page.goto(self.live_server_url+"/register/?fbclid=click_1234&email=secret")
            self.assertEqual(sdk_requests, [])
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            page.locator("[data-ad-choice] button[value=allow]").click()
            page.wait_for_function("document.querySelector('iframe[title=\"Ad measurement\"]')?.contentWindow?.fbq?.callMethod !== undefined")
            self.assertEqual(calls[-1], [self.live_server_url+FRAME+"?fbclid=click_1234", "", "track", "PageView"])
            item = db.submit(start_checkout).result()
            page.context.add_cookies([dict(name="sessionid", value=self.client.cookies["sessionid"].value,
                                           url=self.live_server_url)])
            result = self.live_server_url+reverse("invoice-result", args=[item.invoice_id])
            page.goto(result)
            page.wait_for_function("document.querySelector('iframe')?.contentWindow?.fbq?.callMethod !== undefined")
            self.assertEqual(calls[-1][3], "CompleteRegistration")
            db.submit(settle, item).result()
            db.submit(connections.close_all).result()
            page.wait_for_selector('[data-tone="success"]', timeout=18000)
            page.wait_for_function("localStorage.length && Object.keys(localStorage).filter(k=>k.startsWith('th-ad-')).length === 2")
            self.assertEqual(calls[-1][0:5], [self.live_server_url+FRAME, "", "track", "Purchase",
                                               {"currency": "USD", "value": 39.6}])
            page.reload()
            page.wait_for_function("document.querySelector('iframe')?.contentDocument?.readyState === 'complete'")
            self.assertEqual(sum(call[2:4] == ["track", "Purchase"] for call in calls), 1)
            page.goto(self.live_server_url+CHOICE)
            page.locator(".th-choice button[value=decline]").click()
            page.wait_for_selector(".th-choice strong:has-text('Off')")
            page.goto(result)
            self.assertEqual(page.locator('script[data-frame]').count(), 0)
            self.assertEqual(errors, [])
            browser.close()
