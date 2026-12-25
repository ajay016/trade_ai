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
from billing.models import CustomerAccessGrant, CryptoCheckout, CryptoPayment, Invoice, PackageVersion, Subscription
from team.models import Membership
from team.test_access import TEST_SETTINGS
from .models import Signup
from .pixel import COOKIE
from .tracking import placement

CONFIG = {**TEST_SETTINGS, "META_PIXEL_ID": "123456789", "SESSION_COOKIE_SECURE": False, "CSRF_COOKIE_SECURE": False}
FRAME = "/ad-measurement/"
WAIT_FRAME = FRAME + "registration/"
CHOICE = "/ad-privacy/"
PASSWORD = "Purple-season-4827!"


def signup_link(client):
    Country.objects.get_or_create(code="BD", defaults={"name": "Bangladesh"})
    response = client.post("/register/", dict(first_name="Fixture", country="BD",
                           email="one@example.test", password=PASSWORD, confirm_password=PASSWORD))
    assert response.url == "/check-your-email/"
    return urlsplit(re.search(r"https?://\S+", mail.outbox[-1].body).group())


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
        link = signup_link(self.client)
        self.assertNotContains(self.client.get("/check-your-email/"), "data-frame")
        self.client.get(link.path+"?"+link.query)
        self.assertNotContains(self.client.get(link.path), "data-frame")
        target = self.client.post(link.path).url
        self.assertContains(self.client.get(target), "data-frame")
        page = self.client.get(FRAME)
        self.assertEqual([e["name"] for e in page.context["events"]], ["CompleteRegistration"])
        self.assertNotContains(page, "one@example.test")
        self.assertNotContains(page, str(User.objects.get().public_id))
        self.assertNotContains(self.client.get("/accounts/"), "data-frame")
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)

    def test_cross_browser_registration_is_only_for_the_original_consented_session(self):
        self.allow()
        link = signup_link(self.client)
        self.assertContains(self.client.get("/check-your-email/"), WAIT_FRAME)
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        other = Client()
        other.get(link.path+"?"+link.query)
        other.post(link.path, {"password": "wrong"})
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        self.assertRedirects(other.post(link.path, {"password": PASSWORD}), "/billing/offers/")
        self.assertEqual(other.get(FRAME).status_code, 204)
        self.assertNotIn(COOKIE, other.cookies)
        user = User.objects.get()
        receipt(user)
        response = self.client.get(WAIT_FRAME)
        self.assertEqual([e["name"] for e in response.context["events"]], ["CompleteRegistration"])
        self.assertNotContains(response, user.email)
        self.assertNotContains(response, str(user.public_id))
        self.assertNotContains(response, user.get_session_auth_hash())
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertIn("no-store", response["Cache-Control"])
        for headers in [{"HTTP_DNT": "1"}, {"HTTP_SEC_GPC": "1"}, {"HTTP_SEC_FETCH_SITE": "cross-site"},
                        {"HTTP_SEC_FETCH_DEST": "document"}]:
            self.assertEqual(self.client.get(WAIT_FRAME, **headers).status_code, 204)
        self.assertEqual(self.client.get(WAIT_FRAME+"?fbclid=abcdefgh").status_code, 204)
        unrelated = Client()
        unrelated.cookies[COOKIE] = self.client.cookies[COOKIE]
        self.assertEqual(unrelated.get(WAIT_FRAME).status_code, 204)
        with patch("marketing.pixel.eligible_signups", side_effect=OperationalError):
            self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        user.set_password("changed-password")
        user.save()
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)

    def test_waiting_tab_rechecks_identity_eligibility_and_withdrawal(self):
        self.allow()
        link = signup_link(self.client)
        verifier = Client()
        verifier.get(link.path+"?"+link.query)
        self.assertRedirects(verifier.post(link.path, {"password": PASSWORD}), "/billing/offers/")
        user = User.objects.get()
        inbox = self.client.session["identity_inbox"]
        for changes in [{"reset": True}, {"email": "unrelated@example.test"}]:
            session = self.client.session
            session["identity_inbox"] = {**inbox, **changes}
            session.save()
            self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        session = self.client.session
        session["identity_inbox"] = inbox
        session.save()
        for changes in [{"is_staff": True}, {"is_superuser": True}, {"is_active": False},
                        {"signup_pending": True}, {"email_verified_at": timezone.now()-timedelta(days=8)}]:
            User.objects.filter(pk=user.pk).update(**changes)
            self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
            user.save(update_fields=list(changes))
        owner = User.objects.create_superuser("admin", "owner@example.test")
        team = Membership.objects.create(owner=owner, user=user)
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        team.delete()
        tester = CustomerAccessGrant.objects.create(created_by=owner, tester=user, email=user.email, kind="sandbox")
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        tester.delete()
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 200)
        self.client.post(CHOICE, {"choice": "decline"})
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        self.allow()
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)

    def test_opt_out_or_late_opt_in_does_not_recover_earlier_registrations(self):
        link = signup_link(self.client)
        self.assertNotContains(self.client.get("/check-your-email/"), WAIT_FRAME)
        self.allow()
        other = Client()
        other.get(link.path+"?"+link.query)
        self.assertRedirects(other.post(link.path, {"password": PASSWORD}), "/billing/offers/")
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        self.client.post(CHOICE, {"choice": "decline"})
        self.assertEqual(self.client.get(WAIT_FRAME).status_code, 204)
        self.assertNotContains(self.client.get("/check-your-email/"), WAIT_FRAME)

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
    def test_verified_signup_in_embedded_and_separate_email_browsers(self):
        Country.objects.get_or_create(code="BD", defaults={"name": "Bangladesh"})
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for separate in (False, True):
                with self.subTest(separate=separate):
                    email = f"fixture-{int(separate)}@example.test"
                    original = browser.new_page(viewport={"width": 390, "height": 842})
                    verifier = browser.new_page() if separate else original
                    calls, sdk_requests, errors = [], [], []
                    for tab in ([original, verifier] if separate else [original]):
                        tab.set_default_timeout(7000)
                        tab.on("pageerror", lambda error: errors.append(str(error)))
                        tab.expose_function("recordCall", lambda args: calls.append(args))
                        tab.route("**/*", lambda route: self.isolate(route, sdk_requests))
                    original.goto(self.live_server_url + "/register/?utm_source=ig&fbclid=example_click")
                    original.locator("[data-ad-choice] button[value=allow]").click()
                    original.wait_for_function("document.querySelector('iframe')?.contentWindow?.fbq?.callMethod")
                    original.fill("#auth-first_name", "Fixture")
                    original.select_option("#auth-country", "BD", force=True)
                    original.fill("#auth-email", email)
                    original.fill("#auth-password", PASSWORD)
                    original.fill("#auth-confirm_password", PASSWORD)
                    original.locator(".auth-submit").click()
                    self.assertEqual(urlsplit(original.url).path, "/check-your-email/",
                                     original.locator(".auth-form-panel").inner_text()[:420])
                    self.assertEqual([call[3] for call in calls if call[2] == "track"], ["PageView"])
                    link = urlsplit(re.search(r"https?://\S+", mail.outbox[-1].body).group())
                    verifier.goto(self.live_server_url + link.path + "?" + link.query)
                    self.assertEqual(verifier.locator("iframe").count(), 0)
                    if separate:
                        verifier.fill("#auth-password", PASSWORD)
                    verifier.locator(".auth-submit").click()
                    verifier.wait_for_url("**/billing/offers/")
                    if separate:
                        self.assertEqual(verifier.locator("script[data-frame]").count(), 0)
                        original.bring_to_front()
                        original.evaluate("window.dispatchEvent(new Event('focus'))")
                    original.wait_for_function("Object.keys(localStorage).some(k=>k.startsWith('th-ad-'))",
                                               timeout=7500)
                    self.assertEqual([call[3] for call in calls if call[2] == "track"],
                                     ["PageView", "CompleteRegistration"])
                    self.assertEqual(calls[-1][:3], [self.live_server_url + (WAIT_FRAME if separate else FRAME),
                                                     "", "track"])
                    self.assertNotIn(email, str(calls))
                    self.assertNotIn(link.query, str(calls))
                    if separate:
                        original.goto(self.live_server_url + "/login/")
                        original.fill("#auth-email", email)
                        original.fill("#auth-password", PASSWORD)
                        original.locator(".auth-submit").click()
                        original.wait_for_url("**/billing/offers/")
                    original.reload()
                    original.wait_for_function("document.querySelector('iframe')?.contentDocument?.getElementById('events')")
                    self.assertEqual(len(sdk_requests), 2)
                    self.assertEqual(errors, [])
                    original.context.close()
                    if separate:
                        verifier.context.close()
            browser.close()

    def isolate(self, route, sdk_requests):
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

            page.route("**/*", lambda route: self.isolate(route, sdk_requests))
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
