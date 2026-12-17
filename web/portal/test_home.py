from pathlib import Path

from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from billing.models import PackageVersion, WebsitePolicy


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class HomeTests(TestCase):
    @override_settings(ALLOWED_HOSTS=['tradehum.com'])
    def test_share_preview_is_public_and_query_free(self):
        WebsitePolicy.objects.get_or_create(slug='about', defaults={'body': '<p>About TradeHum</p>'})
        image = 'portal/public/tradehum-share.jpg'
        self.assertEqual(Path(finders.find(image)).read_bytes()[:2], b'\xff\xd8')
        origin = 'https://tradehum.com'
        for path, title in (('/', 'TradeHum · Gold trading across your MT5 accounts.'),
                            ('/pricing/', 'Packages · TradeHum'), ('/about/', 'About TradeHum')):
            with self.subTest(path=path):
                page = self.client.get(path + '?utm_source=private', secure=True, HTTP_HOST='tradehum.com')
                self.assertContains(page, f'property="og:title" content="{title}"', count=1)
                self.assertContains(page, f'property="og:url" content="{origin}{path}"', count=1)
                self.assertContains(page, f'property="og:image" content="{origin}{static(image)}"', count=1)
                self.assertContains(page, f'name="twitter:image" content="{origin}{static(image)}"', count=1)
                self.assertContains(page, 'name="twitter:card" content="summary_large_image"')
                self.assertEqual(self.client.head(path, secure=True, HTTP_HOST='tradehum.com').status_code, 200)
        self.assertNotContains(self.client.get('/login/', secure=True, HTTP_HOST='tradehum.com'), 'property="og:image"')

    def test_public_home_only_published_packages(self):
        PackageVersion.objects.create(name="Published", price="25", mode="per_account", currency="USDT")
        PackageVersion.objects.create(name="Private", price="99", mode="per_account", active=False)
        result = self.client.get("/")
        self.assertContains(result, "Published")
        self.assertNotContains(result, "Private")
        self.assertContains(result, '/register/')
        self.assertNotContains(result, 'vite')

    def test_auth_pages_render_without_react(self):
        for url in ["login", "register", "forgot-password", "reset-password", "resend-verification", "verify-email"]:
            self.assertEqual(self.client.get('/'+url+'/').status_code, 200)

    def test_login_reuses_throttled_session_boundary_and_logout_requires_post(self):
        get_user_model().objects.create_user("alice", email="alice@example.test", password="fixture-strong-password")
        self.assertRedirects(self.client.post('/login/', {'email':'alice@example.test','password':'fixture-strong-password'}), '/billing/offers/', fetch_redirect_response=False)
        self.assertIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.get('/logout/').status_code,405)
        self.client.post('/logout/')
        self.assertNotIn('_auth_user_id',self.client.session)

    def test_form_csrf_and_html_escape(self):
        from django.test import Client
        self.assertEqual(Client(enforce_csrf_checks=True).post('/login/',{'username':'x'}).status_code,403)
        response=self.client.get('/verify-email/',{'token':'"><script>alert(1)</script>'},follow=True)
        self.assertNotContains(response,'<script>alert(1)</script>')

    def test_identity_link_stays_in_session_and_is_cleared_after_success(self):
        from accounts.identity import verification_token
        from django.utils.http import urlsafe_base64_encode
        from django.utils.encoding import force_bytes
        user=get_user_model().objects.create_user('pending',email='pending@example.invalid',password='fixture-strong-password',is_active=False,signup_pending=True)
        token=verification_token.make_token(user)
        uid=urlsafe_base64_encode(force_bytes(user.public_id))
        response=self.client.get('/verify-email/',{'uid':uid,'token':token})
        self.assertRedirects(response,'/verify-email/')
        self.assertEqual(response['Referrer-Policy'],'no-referrer')
        self.assertNotContains(self.client.get('/verify-email/'),token)
        # A verification token cannot be consumed through the reset form.
        self.client.post('/reset-password/',{'password':'another-strong-password','uid':uid,'token':token})
        user.refresh_from_db();self.assertTrue(user.signup_pending)
        self.client.post('/verify-email/',{'password':'wrong'})
        self.assertIn('identity_link_verify-email',self.client.session)
        response=self.client.post('/verify-email/',{'password':'fixture-strong-password'})
        self.assertRedirects(response,'/billing/offers/')
        self.assertNotIn('identity_link_verify-email',self.client.session)
        user.refresh_from_db();self.assertFalse(user.signup_pending)


from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import sync_playwright, expect
from pathlib import Path

class HomeBrowserTests(StaticLiveServerTestCase):
    def test_home_links_and_responsive_layout(self):
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page()
            for width in [390,768,1440]:
                page.set_viewport_size({"width":width,"height":900})
                page.goto(self.live_server_url+'/')
                expect(page.get_by_role('heading',name='Gold trading across your MT5 accounts.')).to_be_visible()
                expect(page.locator('.hero [data-flow] [data-acct]')).to_have_count(3)
                expect(page.locator('.hero [data-hero-img]')).to_have_class('is-loaded')
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser'
                folder.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(folder/f'home-{width}.png'),full_page=True)
            page.get_by_role('link',name='Sign in',exact=True).first.click()
            expect(page.get_by_role('heading',name='Welcome back.',exact=True)).to_be_visible()
            page.get_by_role('link',name='Create an account',exact=True).click()
            expect(page.get_by_role('heading',name='Create an account',exact=True)).to_be_visible()
            browser.close()
