from django.test import override_settings
from django.contrib.auth import get_user_model
from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright, expect


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class FoundationBrowserTests(LiveServerTestCase):
    def test_root_login_navigation_and_customer_denial(self):
        User = get_user_model()
        User.objects.create_superuser("browser-root", "root@example.test", "fixture-browser-only-password")
        User.objects.create_user("browser-customer", "customer@example.test", "fixture-browser-only-password",is_staff=True)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            response=page.goto(self.live_server_url + "/admin/")
            self.assertEqual(response.headers.get("referrer-policy"),"same-origin")
            page.get_by_label("Email",exact=True).fill("root@example.test")
            page.get_by_label("Password", exact=True).fill("fixture-browser-only-password")
            page.get_by_role("button", name="Sign in",exact=True).click()
            expect(page.get_by_role("heading", name="Site administration")).to_be_visible()
            page.get_by_role("link", name="Users", exact=True).click()
            expect(page.get_by_role("link", name="browser-customer", exact=True)).to_be_visible()
            page.get_by_role("button", name="Sign out", exact=True).click()
            page.goto(self.live_server_url + "/admin/")
            page.get_by_label("Email",exact=True).fill("customer@example.test")
            page.get_by_label("Password", exact=True).fill("fixture-browser-only-password")
            page.get_by_role("button", name="Sign in",exact=True).click()
            expect(page.locator(".errornote")).to_be_visible()
            browser.close()
