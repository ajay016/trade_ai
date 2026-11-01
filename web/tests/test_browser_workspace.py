from django.test import override_settings
import os
from pathlib import Path
import shutil
import subprocess
import time
from decimal import Decimal
from urllib.request import urlopen
from django.contrib.auth import get_user_model
from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright, expect
from trading.models import TradingAccount
from billing.models import PackageVersion
from billing.services import grant_trial
from reporting.services import record_deal, record_observation
from operations.services import request_simulation
import uuid
import pyotp
import re
from django.core import mail
from accounts.mfa import enroll_root
from django.utils import timezone
from datetime import timedelta

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class WorkspaceBrowserTests(LiveServerTestCase):
    # The Vite proxy points only at this isolated test server, never the trading app.
    port = 8018

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.frontend = subprocess.Popen(
            [shutil.which("node"), str(FRONTEND / "node_modules/vite/bin/vite.js"),
             "--host", "127.0.0.1", "--port", "5178", "--strictPort"], cwd=FRONTEND,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for _ in range(100):
            if cls.frontend.poll() is not None:
                raise RuntimeError("Test frontend could not start; port5178 must be free")
            try:
                if urlopen("http://127.0.0.1:5178", timeout=1).status == 200:
                    break
            except OSError:
                time.sleep(.1)
        else:
            cls.frontend.terminate()
            raise RuntimeError("Frontend readiness timed out")

    @classmethod
    def tearDownClass(cls):
        cls.frontend.terminate()
        cls.frontend.wait(timeout=10)
        super().tearDownClass()

    def setUp(self):
        User = get_user_model()
        a = User.objects.create_user("web-alice", "a@example.test", "browser-fixture-password")
        b = User.objects.create_user("web-bob", "b@example.test", "browser-fixture-password")
        TradingAccount.objects.create(owner=a, label="Alice only", broker="Fixture", server="fixture", masked_login="***01")
        TradingAccount.objects.create(owner=b, label="Bob private", broker="Fixture", server="fixture", masked_login="***02")
        root=User.objects.create_superuser("web-root","root@example.test","browser-fixture-password")
        package=PackageVersion.objects.create(name="Starter",mode="per_account",price=Decimal("25.00"),bundle_size=1)
        grant_trial(root,a,package,2)
        account=TradingAccount.objects.get(owner=a)
        record_deal(account,{"source_id":"browser-deal","occurred_at":timezone.now(),"kind":"trade","origin":"bot","currency":"USD","symbol":"XAUUSD","side":"SELL","entry":"out","volume":"0.02","profit":"10","commission":"-1"})
        record_observation(account,{"source_id":"browser-event","occurred_at":timezone.now()-timedelta(minutes=5),"status":"halted","code":"BROKER_UNCONFIRMED","operation":"modify","attempt":2,"retryable":True})
        request_simulation(root,uuid.uuid4(),"close_all","Synthetic browser fixture")
        if self._testMethodName=="test_root_mfa_login_and_admin_navigation":
            self.root_secret=enroll_root(root)
        if self._testMethodName=="test_renewal_invoice_and_grace_visible_in_customer_workspace":
            from billing.models import Subscription
            from billing.maintenance import renewals
            now=timezone.now()
            Subscription.objects.filter(owner=a).update(paid_through=now-timedelta(minutes=1),trial_end=None,anchor_day=now.day)
            self.renewal_result=renewals(at=now)
            self.duplicate_renewal_result=renewals(at=now)
        self.p = sync_playwright().start()
        self.browser = self.p.chromium.launch()
        self.context = self.browser.new_context()
        self.context.tracing.start(screenshots=True, snapshots=True)
        self.page = self.context.new_page()
        self.page_errors = []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))

    def tearDown(self):
        target = FRONTEND / "test-results"
        target.mkdir(exist_ok=True)
        self.page.screenshot(path=str(target / (self._testMethodName + ".png")), full_page=True)
        self.context.tracing.stop(path=str(target / (self._testMethodName + ".zip")))
        self.browser.close()
        self.p.stop()
        self.assertEqual(self.page_errors, [])

    def test_customer_navigation_responsive_and_filters(self):
        page = self.page
        for width in [360, 390, 768, 1024, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            page.goto("http://127.0.0.1:5178/preview/customer/overview")
            expect(page.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {width}")
            if width in (390,1440):
                (FRONTEND / "test-results").mkdir(exist_ok=True)
                page.screenshot(path=str(FRONTEND / "test-results" / f"workspace-overview-{width}.png"),full_page=True)
            nav = page.get_by_role("navigation", name="Mobile navigation" if width < 768 else "Main navigation")
            nav.get_by_role("link", name="Accounts", exact=True).click()
            page.get_by_role("link", name="Gold strategy", exact=False).click()
            expect(page.get_by_role("heading", name="Gold strategy", level=1)).to_be_visible()
            if width >= 768:
                expect(page.get_by_role("navigation", name="Account list")).to_be_visible()
            page.get_by_role("link", name="All accounts", exact=True).click()
            nav.get_by_role("link", name="Trades & reports", exact=True).click()
            if width < 768:
                page.get_by_role("button", name="Filter trades", exact=True).click()
                page.get_by_label("Filter direction", exact=True).select_option("SELL")
                page.get_by_role("button", name="Show results", exact=True).click()
                expect(page.get_by_role("dialog", name="Trade filters")).to_have_count(0)
                page.get_by_role("button",name="Filter trades",exact=True).click()
                page.keyboard.press("Escape")
                expect(page.get_by_role("button",name="Filter trades",exact=True)).to_be_focused()
            else:
                page.get_by_label("Direction", exact=True).select_option("SELL")
            expect(page.locator(".trade-row")).to_have_count(1)
            page.get_by_text("Allocation details", exact=True).click()
            expect(page.get_by_text("Stop loss filled", exact=True)).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertEqual(page.get_by_role("link", name="Controllers", exact=True).count(), 0)

    def test_mobile_more_subscription_and_root_directory(self):
        page = self.page
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto("http://127.0.0.1:5178/preview/customer/overview")
        page.get_by_role("navigation", name="Mobile navigation").get_by_role("link", name="More", exact=True).click()
        page.get_by_role("link", name="Subscription", exact=True).click()
        page.get_by_label("Number of accounts").fill("5")
        expect(page.locator(".price")).to_contain_text("$200.00")
        page.reload()
        expect(page.get_by_role("heading", name="Subscription", exact=True)).to_be_visible()
        page.goto("http://127.0.0.1:5178/preview/root/users")
        page.get_by_label("Search customers").fill("Jordan")
        expect(page.locator(".directory-row")).to_have_count(1)
        page.get_by_role("navigation", name="Mobile navigation").get_by_role("link", name="Incidents", exact=True).click()
        page.get_by_text("Sample incident · Quote unavailable", exact=True).click()
        expect(page.get_by_role("button", name="Operations unavailable")).to_be_disabled()

    def test_real_session_only_own_metadata_and_logout(self):
        page = self.page
        page.goto("http://127.0.0.1:5178/")
        page.get_by_label("Username", exact=True).fill("web-alice")
        page.get_by_label("Password", exact=True).fill("browser-fixture-password")
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(page.get_by_role("heading", name="Overview", exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name="Alice only", exact=True)).to_be_visible()
        expect(page.get_by_text("Bob private", exact=True)).to_have_count(0)
        expect(page.get_by_text("$1,248.40", exact=True)).to_have_count(0)
        page.get_by_role("button", name="Sign out", exact=True).click()
        expect(page.get_by_role("heading", name="Sign in to your workspace")).to_be_visible()

    def test_loading_error_retry_and_unavailable_page(self):
        page = self.page
        page.route("**/api/v1/session/", lambda route: route.abort())
        page.goto("http://127.0.0.1:5178/")
        expect(page.get_by_role("button", name="Retry connection")).to_be_visible()
        page.unroute("**/api/v1/session/")
        page.get_by_role("button", name="Retry connection").click()
        expect(page.get_by_role("button", name="Retry connection")).to_have_count(0)
        page.goto("http://127.0.0.1:5178/preview/customer/controllers")
        expect(page.get_by_role("heading", name="Page not available")).to_be_visible()

    def login(self, username):
        self.page.goto("http://127.0.0.1:5178/")
        self.page.get_by_label("Username",exact=True).fill(username)
        self.page.get_by_label("Password",exact=True).fill("browser-fixture-password")
        self.page.get_by_role("button",name="Sign in",exact=True).click()
        expect(self.page.get_by_role("heading",name="Overview",exact=True)).to_be_visible()

    def test_root_creates_package_through_browser(self):
        self.login("web-root")
        page=self.page
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Packages",exact=True).click()
        page.get_by_label("Package name",exact=True).fill("Four accounts")
        page.get_by_label("Price",exact=True).fill("100.00")
        page.get_by_role("button",name="Create package",exact=True).click()
        expect(page.get_by_text("Package version created. Existing subscribers keep their previous terms.",exact=True)).to_be_visible()
        expect(page.get_by_role("heading",name="Four accounts v1",exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_role("heading",name="Four accounts v1",exact=True)).to_be_visible()

    def test_trial_summary_and_extension_request(self):
        self.login("web-alice")
        page=self.page
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Subscription",exact=True).click()
        expect(page.get_by_text("trial",exact=True)).to_be_visible()
        page.get_by_label("Total extra days requested").fill("3")
        page.get_by_label("Reason",exact=True).fill("Please extend the evaluation")
        page.get_by_role("button",name="Request extension",exact=True).click()
        expect(page.get_by_text("Extension requested. Your access deadline has not changed; owner approval is required.",exact=True)).to_be_visible()

    def test_root_trial_grant_and_extension_approval(self):
        self.login("web-bob")
        self.page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Subscription",exact=True).click()
        expect(self.page.get_by_role("heading",name="No subscription yet")).to_be_visible()
        self.page.get_by_role("button",name="Sign out",exact=True).click()
        self.login("web-root")
        page=self.page
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Users",exact=True).click()
        page.get_by_label("Customer",exact=True).select_option(label="web-bob")
        page.get_by_label("Trial days (blank uses owner default)").fill("3")
        page.get_by_role("button",name="Grant trial",exact=True).click()
        expect(page.get_by_text("Trial granted. No broker connection or trade was started.",exact=True)).to_be_visible()
        page.get_by_role("button",name="Sign out",exact=True).click()
        self.login("web-bob")
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Subscription",exact=True).click()
        expect(page.get_by_text("trial",exact=True)).to_be_visible()
        page.get_by_label("Total extra days requested").fill("2")
        page.get_by_label("Reason",exact=True).fill("Two more days")
        page.get_by_role("button",name="Request extension",exact=True).click()
        expect(page.get_by_text("Extension requested. Your access deadline has not changed; owner approval is required.",exact=True)).to_be_visible()
        page.get_by_role("button",name="Sign out",exact=True).click()
        self.login("web-root")
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Users",exact=True).click()
        page.get_by_label("Decision",exact=True).select_option("approve")
        page.get_by_label("Decision reason",exact=True).fill("Extra evaluation approved")
        page.get_by_role("button",name="Save decision",exact=True).click()
        expect(page.get_by_text("Extension approved.",exact=True)).to_be_visible()
        customer=page.locator(".package-row").filter(has=page.get_by_role("heading",name="web-bob",exact=False))
        customer.get_by_text("Grant an extension",exact=True).click()
        customer.get_by_label("Extension days",exact=True).fill("1")
        customer.get_by_label("Extension reason",exact=True).fill("Direct owner grant")
        customer.get_by_role("button",name="Grant extension",exact=True).click()
        expect(page.get_by_text("Access extended and recorded in the audit trail.",exact=True)).to_be_visible()

    def test_account_metadata_registration_respects_subscription_slots(self):
        self.login("web-alice")
        page=self.page
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Accounts",exact=True).click()
        page.get_by_text("Register account details",exact=True).click()
        for name,value in [("Account label","Second account"),("Broker name","Fixture Broker"),("Broker server","Fixture-Demo"),("Account number","87654321")]:
            page.get_by_label(name,exact=True).fill(value)
        page.get_by_role("button",name="Register details",exact=True).click()
        expect(page.get_by_text("Account details registered. Broker connection and trading remain disabled.",exact=True)).to_be_visible()
        expect(page.get_by_role("heading",name="Second account",exact=True)).to_be_visible()
        for name,value in [("Account label","Third account"),("Broker name","Fixture Broker"),("Broker server","Fixture-Demo"),("Account number","87654322")]:
            page.get_by_label(name,exact=True).fill(value)
        page.get_by_role("button",name="Register details",exact=True).click()
        expect(page.get_by_text("All subscribed account slots are already in use",exact=True)).to_be_visible()
        expect(page.get_by_role("heading",name="Third account",exact=True)).to_have_count(0)

    def test_reports_and_diagnostics_navigation_and_isolation(self):
        self.page.set_viewport_size({"width":390,"height":844})
        self.login("web-alice")
        page=self.page
        page.get_by_role("navigation",name="Mobile navigation").get_by_role("link",name="Trades & reports",exact=True).click()
        expect(page.get_by_role("heading",name="Trading report",exact=True)).to_be_visible()
        expect(page.get_by_text("9.00 USD",exact=True)).to_have_count(2)
        with page.expect_download() as download:
            page.get_by_role("link",name="Download CSV",exact=True).click()
        self.assertEqual(download.value.suggested_filename,"account-report.csv")
        page.get_by_label("Trade origin",exact=True).select_option("manual")
        expect(page.get_by_role("heading",name="No imported records in this period")).to_be_visible()
        page.get_by_role("link",name="Notifications",exact=True).click()
        expect(page.get_by_text("unknown",exact=True)).to_be_visible()
        page.get_by_text("Alice only · BROKER_UNCONFIRMED",exact=True).click()
        expect(page.get_by_text("modify",exact=True)).to_be_visible()
        expect(page.get_by_role("button",name="Operations unavailable")).to_be_disabled()
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        page.get_by_role("button",name="Sign out",exact=True).click()
        self.login("web-bob")
        page.get_by_role("navigation",name="Mobile navigation").get_by_role("link",name="Trades & reports",exact=True).click()
        expect(page.get_by_role("heading",name="No imported records in this period")).to_be_visible()
        expect(page.get_by_text("9.00 USD",exact=True)).to_have_count(0)

        page.get_by_role("button",name="Sign out",exact=True).click()
        self.login("web-root")
        page.get_by_role("navigation",name="Mobile navigation").get_by_role("link",name="More",exact=True).click()
        page.get_by_role("link",name="Trades & reports",exact=True).click()
        expect(page.get_by_text("9.00 USD",exact=True)).to_have_count(2)

    def test_root_operation_history_has_no_execution_controls(self):
        self.login("web-root")
        page=self.page
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Controllers",exact=True).click()
        expect(page.get_by_role("heading",name="Operation history",exact=True)).to_be_visible()
        page.get_by_text("Alice only · close_all · queued",exact=True).click()
        expect(page.locator("details[open]").get_by_text("SIMULATION · Awaiting result",exact=True)).to_be_visible()
        expect(page.get_by_role("button",name="Operations unavailable")).to_be_disabled()
        page.reload()
        expect(page.get_by_role("heading",name="Operation history",exact=True)).to_be_visible()

    def test_root_release_readiness_browser(self):
        self.login("web-root")
        page=self.page
        page.get_by_role("navigation",name="Main navigation").get_by_role("link",name="Help & status",exact=True).click()
        expect(page.get_by_role("heading",name="Release readiness",exact=True)).to_be_visible()
        expect(page.get_by_text("Not ready for customer launch",exact=True)).to_be_visible()
        expect(page.get_by_role("heading",name="PostgreSQL and schema",exact=True)).to_be_visible()
        expect(page.get_by_role("heading",name="Payment provider",exact=True)).to_be_visible()
        page.get_by_role("button",name="Check readiness",exact=True).click()
        expect(page.get_by_text("Not ready for customer launch",exact=True)).to_be_visible()

    def test_landscape_navigation_and_expired_session(self):
        page=self.page
        for width,height in [(844,390),(720,420),(1366,600)]:
            page.set_viewport_size({"width":width,"height":height})
            page.goto("http://127.0.0.1:5178/preview/root/overview")
            nav=page.get_by_role("navigation",name="Mobile navigation" if width<768 else "Main navigation")
            if width<768:
                nav.get_by_role("link",name="More",exact=True).click()
                page.get_by_role("link",name="Help & status",exact=True).click()
            else:
                nav.get_by_role("link",name="Help & status",exact=True).click()
            expect(page.get_by_role("heading",name="Help & status",exact=True)).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.login("web-alice")
        page.goto("http://127.0.0.1:5178/controllers")
        expect(page.get_by_role("heading",name="Page not available",exact=True)).to_be_visible()
        session=page.request.get("http://127.0.0.1:5178/api/v1/session/").json()
        response=page.request.post("http://127.0.0.1:5178/api/v1/logout/",data={},headers={"X-CSRFToken":session["csrf_token"]})
        self.assertEqual(response.status,200)
        page.reload()
        expect(page.get_by_role("heading",name="Sign in to your workspace")).to_be_visible()

    @override_settings(REQUIRE_ROOT_MFA=True)
    def test_root_mfa_login_and_admin_navigation(self):
        page=self.page
        page.goto("http://127.0.0.1:5178/")
        page.get_by_label("Username",exact=True).fill("web-root")
        page.get_by_label("Password",exact=True).fill("browser-fixture-password")
        page.get_by_role("button",name="Sign in",exact=True).click()
        expect(page.get_by_text("Enter a valid owner authenticator code. Initial setup uses the local root_mfa command.",exact=True)).to_be_visible()
        page.get_by_label("Authenticator code (owner)",exact=True).fill(pyotp.TOTP(self.root_secret).now())
        page.get_by_role("button",name="Sign in",exact=True).click()
        expect(page.get_by_role("heading",name="Overview",exact=True)).to_be_visible()
        page.goto("http://127.0.0.1:8018/admin/")
        expect(page.get_by_role("heading",name="Site administration",exact=True)).to_be_visible()

    @override_settings(DEBUG=True,REQUIRE_VERIFIED_EMAIL=True,IDENTITY_EMAIL_ENABLED=True,EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",PUBLIC_WEB_URL="http://127.0.0.1:5178")
    def test_customer_registration_verification_and_password_recovery(self):
        page=self.page
        password="fixture-NewCustomer-strong-password-8391"
        replacement="fixture-ChangedCustomer-password-5192"
        page.set_viewport_size({"width":390,"height":844})
        page.goto("http://127.0.0.1:5178/")
        page.get_by_role("link",name="Create an account",exact=True).click()
        page.get_by_label("Username",exact=True).fill("new-customer")
        page.get_by_label("Email",exact=True).fill("new-customer@example.test")
        page.get_by_label("New password",exact=True).fill(password)
        page.get_by_role("button",name="Create account",exact=True).click()
        expect(page.get_by_text("If the account is eligible, an email will arrive with the next step.",exact=True)).to_be_visible()
        verify_link=re.search(r"https?://\S+",mail.outbox[-1].body).group()
        page.goto(verify_link)
        expect(page.locator('meta[name="referrer"]')).to_have_attribute("content","no-referrer")
        page.get_by_label("Registration password",exact=True).fill(password)
        page.get_by_role("button",name="Confirm",exact=True).click()
        expect(page.get_by_text("Email verified. Sign in with your password.",exact=True)).to_be_visible()
        page.get_by_role("link",name="Back to sign in",exact=True).click()
        page.get_by_label("Username",exact=True).fill("new-customer")
        page.get_by_label("Password",exact=True).fill(password)
        page.get_by_role("button",name="Sign in",exact=True).click()
        expect(page.get_by_role("heading",name="Overview",exact=True)).to_be_visible()
        page.get_by_role("button",name="Sign out",exact=True).click()
        page.get_by_role("link",name="Forgot password?",exact=True).click()
        page.get_by_label("Email",exact=True).fill("new-customer@example.test")
        page.get_by_role("button",name="Send link",exact=True).click()
        expect(page.get_by_text("If the account is eligible, an email will arrive with the next step.",exact=True)).to_be_visible()
        reset_link=re.search(r"https?://\S+",mail.outbox[-1].body).group()
        page.goto(reset_link)
        page.get_by_label("New password",exact=True).fill(replacement)
        page.get_by_role("button",name="Confirm",exact=True).click()
        expect(page.get_by_text("Password updated. Sign in again; owners still need their authenticator.",exact=True)).to_be_visible()
        page.get_by_role("link",name="Back to sign in",exact=True).click()
        page.get_by_label("Username",exact=True).fill("new-customer")
        page.get_by_label("Password",exact=True).fill(replacement)
        page.get_by_role("button",name="Sign in",exact=True).click()
        expect(page.get_by_role("heading",name="Overview",exact=True)).to_be_visible()
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_renewal_invoice_and_grace_visible_in_customer_workspace(self):
        self.assertEqual(self.renewal_result["issued"],1)
        self.assertEqual(self.duplicate_renewal_result["issued"],0)
        self.login("web-alice")
        self.page.goto("http://127.0.0.1:5178/subscription")
        expect(self.page.get_by_text("grace",exact=True)).to_be_visible()
        expect(self.page.get_by_text("Unpaid",exact=True)).to_have_count(1)

        expect(self.page.get_by_role("heading",name="USD 50.00 Unpaid",exact=True)).to_be_visible()
        self.page.reload()
        expect(self.page.get_by_text("Unpaid",exact=True)).to_have_count(1)

    def test_manual_usdt_invoice_quote_reference_and_owner_receipt_review(self):
        page=self.page
        self.login('web-root')
        page.goto('http://127.0.0.1:5178/packages')
        page.get_by_label('Route name',exact=True).fill('Browser BEP20')
        page.get_by_label('Receiving network',exact=True).select_option('BEP20')
        page.get_by_label('Receiving wallet address',exact=True).fill('0x'+'1'*40)
        page.get_by_label('I verified these receiving details in my Binance account.',exact=True).check()
        page.get_by_role('button',name='Save receiving instructions',exact=True).click()
        expect(page.get_by_text('Receiving instructions saved. Publish a USDT quote for an invoice to show them to its customer.',exact=True)).to_be_visible()
        page.get_by_label('Payment method',exact=True).select_option('binance_pay')
        page.get_by_label('Route name',exact=True).fill('Browser Binance Pay')
        page.get_by_label('Binance receiving UID / Pay ID',exact=True).fill('12345678')
        page.get_by_label('Original Binance Pay receive/share link (optional QR)',exact=True).fill('https://pay.binance.com/fixture-only')
        expect(page.get_by_label('I verified these receiving details in my Binance account.',exact=True)).not_to_be_checked()
        page.get_by_label('I verified these receiving details in my Binance account.',exact=True).check()
        page.get_by_role('button',name='Save receiving instructions',exact=True).click()
        expect(page.get_by_role('button',name='Retire Browser Binance Pay',exact=True)).to_be_visible()
        page.get_by_label('Invoice customer',exact=True).select_option(label='web-alice')
        page.get_by_label('Invoice package',exact=True).select_option(label='Starter')
        page.get_by_label('Invoice account slots',exact=True).fill('2')
        page.get_by_role('button',name='Create invoice',exact=True).click()
        expect(page.get_by_text('Invoice created. Access is unchanged until payment is verified.',exact=True)).to_be_visible()
        page.get_by_label('Quote receiving route',exact=True).select_option(label='Browser BEP20 · BNB Smart Chain (BEP20)')
        page.get_by_label('Quoted USDT amount',exact=True).fill('50')
        expiry=page.evaluate('new Date(Date.now()+3600000-new Date().getTimezoneOffset()*60000).toISOString().slice(0,19)')
        page.get_by_label('Quote expires (your device timezone)',exact=True).fill(expiry)
        page.get_by_role('button',name='Publish USDT quote',exact=True).click()
        expect(page.get_by_text('USDT quote published. It does not change the invoice currency or activate access.',exact=True)).to_be_visible()
        page.get_by_role('button',name='Sign out',exact=True).click()
        self.login('web-alice')
        page.set_viewport_size({'width':390,'height':844})
        page.goto('http://127.0.0.1:5178/subscription')
        expect(page.get_by_role('img',name='Payment QR for Browser BEP20',exact=True)).to_be_visible()
        self.assertTrue(page.get_by_role('img',name='Payment QR for Browser BEP20',exact=True).evaluate('img=>img.complete && img.naturalWidth>0'))
        page.get_by_role('img',name='Payment QR for Browser BEP20',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(FRONTEND/'test-results/payment-customer-390.png'))
        page.get_by_label('Transaction reference / Binance payment ID',exact=True).fill('browser-synthetic-tx')
        page.get_by_role('button',name='Submit payment reference',exact=True).click()
        expect(page.get_by_text('Reference submitted for owner verification. Subscription access has not changed.',exact=True)).to_be_visible()
        expect(page.get_by_text('Unpaid',exact=True)).to_have_count(1)
        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        page.get_by_role('button',name='Sign out',exact=True).click()
        self.login('web-root');page.goto('http://127.0.0.1:5178/packages')
        page.get_by_label('Receipt decision',exact=True).select_option('approve')
        page.get_by_label('Verified Binance transaction reference',exact=True).fill('browser-synthetic-tx')
        page.get_by_label('Actually credited USDT',exact=True).fill('50')
        received=page.evaluate('new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,19)')
        page.get_by_label('Receipt time (your device timezone)',exact=True).fill(received)
        page.get_by_label(re.compile('I checked the credited receipt in Binance')).check()
        page.get_by_label('Review reason',exact=True).fill('Verified synthetic browser evidence only')
        page.get_by_role('button',name='Save receipt decision',exact=True).click()
        expect(page.get_by_text('Verified receipt applied once to the subscription.',exact=True)).to_be_visible()
        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        page.screenshot(path=str(FRONTEND/'test-results/payment-owner-390.png'))
        page.get_by_role('button',name='Sign out',exact=True).click()
        self.login('web-alice');page.goto('http://127.0.0.1:5178/subscription')
        expect(page.get_by_text('paid',exact=True)).to_be_visible()
        expect(page.get_by_text('Paid',exact=True)).to_have_count(1)
        expect(page.get_by_text('Invoice settled. No further payment is required.',exact=True)).to_be_visible()
        expect(page.get_by_role('button',name='Submit payment reference',exact=True)).to_have_count(0)
