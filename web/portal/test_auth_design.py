"""Browser acceptance for both real sign-in forms; no production credentials."""
from pathlib import Path
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import sync_playwright, expect
from django.test import override_settings
from django.contrib.auth import get_user_model
from cryptography.fernet import Fernet
import pyotp
import re


class AuthDesignTests(StaticLiveServerTestCase):
    @override_settings(REQUIRE_ROOT_MFA=True,REQUIRE_VERIFIED_EMAIL=False,
        MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),
        PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
    def test_customer_enrollment_then_verification_in_browser(self):
        get_user_model().objects.create_user('enrolling','enrolling@example.test','fixture-password')
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(viewport={'width':390,'height':844})
            page.goto(self.live_server_url+'/login/')
            expect(page.locator('input[name="otp"]')).to_have_count(0)
            page.get_by_label('Email',exact=True).fill('enrolling@example.test')
            page.get_by_label('Password',exact=True).fill('fixture-password')
            page.get_by_role('button',name='Sign in',exact=True).click()
            expect(page.get_by_role('heading',name='Secure your account.')).to_be_visible()
            expect(page.locator('.auth-setup img')).to_be_visible()
            page.wait_for_function("document.querySelector('.auth-setup img').complete && document.querySelector('.auth-setup img').naturalWidth > 0")
            page.get_by_text('Can’t scan? Enter a setup key').click()
            expect(page.locator('.auth-setup code')).to_have_text(re.compile(r'^[A-Z2-7]{32}$'), use_inner_text=True)
            secret=page.locator('.auth-setup code').inner_text()
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            page.get_by_label('Authenticator code',exact=True).fill(pyotp.TOTP(secret).now())
            page.get_by_role('button',name='Verify and sign in',exact=True).click()
            expect(page.get_by_role('heading',name='Compare packages',exact=True)).to_be_visible()
            browser.close()

    @override_settings(DEBUG=True, IDENTITY_EMAIL_ENABLED=True, REQUIRE_ROOT_MFA=True,
                       REQUIRE_VERIFIED_EMAIL=True, IDENTITY_PUBLIC_URL="https://example.test",
                       PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
    def test_submit_immediately_shows_progress_and_blocks_duplicate_posts(self):
        from django.utils import timezone
        from accounts.models import AuthenticationAudit
        user = get_user_model().objects.create_user("codes", "codes@example.test", "fixture-password",
                                                    email_verified_at=timezone.now())
        AuthenticationAudit.objects.create(user=user, action="email_login_verified")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 800})
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(self.live_server_url + "/login/")
            page.locator(".auth-submit").click()
            expect(page.locator("[aria-busy=true]")).to_have_count(0)
            page.locator("#auth-email").fill(user.email)
            page.locator("#auth-password").fill("fixture-password")

            def check_button(button, text):
                # Cancel after the app listener to inspect the pending state,
                # then simulate a cached Back navigation and submit for real.
                result = button.evaluate("""button => {
                    const form = button.form;
                    let state;
                    window.addEventListener('submit', event => {
                        event.preventDefault();
                        const retry = new SubmitEvent('submit', {cancelable:true, bubbles:true, submitter:button});
                        state = [button.textContent, button.getAttribute('aria-busy'),
                                 button.getAttribute('aria-disabled'), !form.dispatchEvent(retry)];
                    }, {once:true});
                    button.click();
                    window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}));
                    return [...state, button.hasAttribute('aria-busy')];
                }""")
                self.assertEqual(result, [text, "true", "true", True, False])
                button.click()

            check_button(page.locator(".auth-submit"), "Signing in…")
            check_button(page.get_by_role("button", name="Email me a sign-in code"), "Sending code…")
            expect(page.get_by_label("Email code", exact=True)).to_be_visible()
            check_button(page.get_by_role("button", name="Use authenticator app"), "Opening authenticator…")
            expect(page.get_by_role("button", name="Email me a sign-in code")).to_be_visible()
            self.assertFalse(errors)
            browser.close()

    @override_settings(DEBUG=True, IDENTITY_EMAIL_ENABLED=True, REQUIRE_ROOT_MFA=True, REQUIRE_VERIFIED_EMAIL=True,
                       PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
    def test_signup_and_sign_in_without_javascript(self):
        from django.core import mail
        from accounts.models import Country
        Country.objects.get_or_create(code="BD", defaults={"name": "Bangladesh"})
        password = "New-customer-44786!"
        with override_settings(IDENTITY_PUBLIC_URL=self.live_server_url), sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(java_script_enabled=False)
            page.goto(self.live_server_url + "/register/")
            page.locator("#auth-first_name").fill("Someone")
            page.locator("select[name=country]").select_option("BD")
            page.locator("#auth-email").fill("first@example.test")
            page.locator("#auth-password").fill(password)
            page.locator("#auth-confirm_password").fill(password)
            page.locator(".auth-submit").click()
            expect(page.get_by_role("heading", name="Check your inbox.")).to_be_visible()
            page.goto(re.search(r"http://[^\s]+", mail.outbox[-1].body).group())
            page.locator(".auth-submit").click()
            expect(page.get_by_role("heading", name="Compare packages", exact=True)).to_be_visible()
            page = browser.new_page(java_script_enabled=False)
            page.goto(self.live_server_url + "/login/")
            page.locator("#auth-email").fill("first@example.test")
            page.locator("#auth-password").fill(password)
            page.locator(".auth-submit").click()
            expect(page.get_by_role("heading", name="Compare packages", exact=True)).to_be_visible()
            browser.close()

    def test_responsive_forms_navigation_and_password_visibility(self):
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
        folder.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page()
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            for path,slug in [('/login/','signin'),('/admin/login/','owner-signin'),('/register/','signup')]:
                for width in (360,390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    self.assertEqual(page.goto(self.live_server_url+path).status,200)
                    heading = 'Create an account' if slug == 'signup' else 'Welcome back.'
                    expect(page.get_by_role('heading',name=heading,exact=True)).to_be_visible()
                    expect(page.locator('input[name="otp"]')).to_have_count(0)
                    # Verifies the stylesheet was loaded, not just the template.
                    self.assertEqual(page.locator('.site-footer').evaluate('(e)=>getComputedStyle(e).backgroundColor'),'rgb(18, 20, 23)')
                    self.assertEqual(page.locator('.auth-submit').evaluate('(e)=>getComputedStyle(e).backgroundColor'),'rgb(255, 90, 31)')
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    page.screenshot(path=str(folder/f'{slug}-{width}.png'),full_page=True)
                password=page.locator('input[name="password"]')
                password.fill('browser-fixture-only')
                page.get_by_role('button',name='Show password',exact=True).click()
                expect(password).to_have_attribute('type','text')
                page.get_by_role('button',name='Hide password',exact=True).click()
                expect(password).to_have_attribute('type','password')
                expect(password).to_have_value('browser-fixture-only')
            page.goto(self.live_server_url+'/login/')
            page.get_by_role('link',name='Forgot password?',exact=True).click()
            expect(page.get_by_role('heading',name='Reset your password')).to_be_visible()
            page.get_by_role('main').get_by_role('link',name='Sign in',exact=True).click()
            page.get_by_role('link',name='Create an account',exact=True).click()
            expect(page.get_by_role('heading',name='Create an account')).to_be_visible()
            expect(page.locator('input[name="password"]')).to_have_attribute('autocomplete','new-password')
            self.assertEqual(errors,[])
            browser.close()
