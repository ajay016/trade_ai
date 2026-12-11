"""Public homepage and /pricing/ show only published catalogue terms."""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import TestCase, override_settings
from playwright.sync_api import expect, sync_playwright

from .models import BillingPolicy, PackageVersion
from .public_offers import money, number


class FormattingTests(TestCase):
    def test_money_and_percent_formatting(self):
        self.assertEqual(money(Decimal('110.00')), '110')
        self.assertEqual(money(Decimal('250') / 6), '41.67')
        self.assertEqual(money(Decimal('1250')), '1,250')
        self.assertEqual(number(Decimal('20.00')), '20')
        self.assertEqual(number(Decimal('12.50')), '12.5')


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class PublicPageTests(TestCase):
    def setUp(self):
        self.solo = PackageVersion.objects.create(name='Solo', mode='fixed', price=110, bundle_size=1)
        self.desk = PackageVersion.objects.create(name='Desk', mode='fixed', price=200, bundle_size=4)
        self.align = PackageVersion.objects.create(name='TradeHum Align', mode='fixed', billing_type='profit_share',
                                                   price=18, bundle_size=10, share_percent=Decimal('12.50'),
                                                   minimum_profit=Decimal('15'))
        BillingPolicy.objects.update_or_create(pk=1, defaults={'trial_enabled': True, 'trial_days': 9, 'trial_account_limit': 2})

    def test_cards_use_catalogue_terms_and_offer_links(self):
        for path in ('/', '/pricing/'):
            page = self.client.get(path)
            self.assertContains(page, 'Choose Desk')
            self.assertContains(page, f'/pricing/select/{self.desk.pk}/')
            self.assertContains(page, '$50 per account')
            # Profit-share terms come from the published offer, not the design's example numbers.
            self.assertContains(page, '<dt>Platform share</dt><dd>12.5%</dd>')
            self.assertContains(page, 'net profit exceeds $15')
            self.assertContains(page, 'Request a 9-day free trial')
            self.assertContains(page, '2 accounts running')
            self.assertContains(page, '/pricing/select/trial/')
            self.assertContains(page, '/pricing/select/sales/')
            self.assertNotContains(page, '7-day')

    def test_pricing_page_shows_direct_choices_and_fee_calculator(self):
        page = self.client.get('/pricing/')
        self.assertNotContains(page, 'id="sd-plans"')
        self.assertNotContains(page, 'How many accounts will you run?')
        self.assertNotContains(page, 'data-picker')
        self.assertContains(page, 'Choose Solo')
        self.assertContains(page, 'data-share="12.50"')
        self.assertContains(page, 'data-minimum="15.00"')
        # Worked example: minimum + 32 = 47, fee 12.5% = 5.88.
        self.assertContains(page, '$5.88')

    def test_featured_profit_terms_follow_publication_across_all_catalogues(self):
        self.client.force_login(get_user_model().objects.create_user('member'))
        for active in (True, False):
            PackageVersion.objects.filter(pk=self.align.pk).update(active=active)
            for path in ('/', '/pricing/', '/billing/offers/'):
                page = self.client.get(path)
                if active:
                    self.assertContains(page, 'id="profit-offer-title"', count=1)
                    self.assertContains(page, '$5.88 fee')
                    self.assertLess(page.content.index(b'id="profit-offer-title"'), page.content.index(b'>Solo</'))
                else:
                    self.assertNotContains(page, 'id="profit-offer-title"')

    def test_hidden_offers_and_disabled_trial(self):
        PackageVersion.objects.create(name='Private tier', mode='fixed', price=999, bundle_size=3, active=False)
        BillingPolicy.objects.filter(pk=1).update(trial_enabled=False)
        page = self.client.get('/')
        self.assertNotContains(page, 'Private tier')
        self.assertNotContains(page, 'free trial')
        self.assertContains(page, 'Create your account')

    def test_trial_ctas_follow_edited_admin_duration(self):
        for days in (3, 14):
            BillingPolicy.objects.filter(pk=1).update(trial_days=days)
            for path in ('/', '/pricing/'):
                page = self.client.get(path)
                self.assertContains(page, f'Request a {days}-day free trial')
                self.assertContains(page, f'Start {days}-day trial')
                self.assertNotContains(page, 'Request a 7-day free trial')

    def test_empty_catalogue_still_offers_signup_and_enterprise(self):
        PackageVersion.objects.all().delete()
        page = self.client.get('/pricing/')
        self.assertContains(page, 'Packages are being prepared.')
        self.assertContains(page, 'Enterprise enquiry')
        self.assertNotContains(page, 'data-ent>')
        self.assertNotContains(page, 'id="sd-plans"')

    def test_signed_in_visitor_sees_workspace_and_post_sign_out(self):
        user = get_user_model().objects.create_user('visitor', email='visitor@example.test', password='fixture-strong-password')
        self.client.force_login(user)
        page = self.client.get('/')
        self.assertContains(page, 'Open workspace')
        self.assertNotContains(page, user.email)
        self.assertContains(page, 'action="/logout/"')
        self.assertContains(page, 'csrfmiddlewaretoken')
        self.assertNotContains(page, '>Create account<')

    def test_paid_member_sees_disabled_trial_everywhere(self):
        from django.utils import timezone
        from .models import Subscription

        user = get_user_model().objects.create_user('subscriber', email='member@example.test',
                                                    first_name='Rina', last_name='Das', ever_paid_at=timezone.now())
        self.client.force_login(user)
        for path in ('/', '/pricing/', '/billing/offers/'):
            response = self.client.get(path)
            self.assertContains(response, 'disabled>Unavailable after paid membership</button>')
            self.assertNotContains(response, '/pricing/select/trial/')
            if path == '/billing/offers/':
                self.assertContains(response, 'Rina Das')
        result = self.client.post('/billing/offers/', {'package':'trial', 'accounts':1})
        self.assertContains(result, 'A new trial is unavailable')
        self.assertFalse(Subscription.objects.filter(owner=user).exists())

    @patch('billing.public_offers.HERO_IMAGE', 'portal/public/favicon.svg')
    def test_homepage_uses_configured_image_when_available(self):
        page = self.client.get('/')
        self.assertContains(page, 'class="hero__media"')
        self.assertContains(page, 'src="/static/portal/public/favicon.svg" width="2400"')
        self.assertContains(page, 'data-hero-img')

    @patch('billing.public_offers.HERO_IMAGE', 'portal/public/missing-hero.jpg')
    def test_hero_image_slot_falls_back_when_image_is_missing(self):
        page = self.client.get('/')
        self.assertNotContains(page, 'data-hero-img')


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class PublicPageBrowserTests(StaticLiveServerTestCase):
    def test_direct_choice_calculator_theme_and_reduced_motion(self):
        PackageVersion.objects.create(name='Solo', mode='fixed', price=110, bundle_size=1)
        PackageVersion.objects.create(name='Duo', mode='fixed', price=150, bundle_size=2)
        PackageVersion.objects.create(name='Desk', mode='fixed', price=200, bundle_size=4)
        PackageVersion.objects.create(name='TradeHum Align', mode='fixed', billing_type='profit_share', price=18,
                                      bundle_size=10, share_percent=20, minimum_profit=10)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            page.goto(self.live_server_url + '/pricing/')
            expect(page.locator('[data-picker], [data-n-plus], [data-n-minus]')).to_have_count(0)
            page.get_by_role('link', name='Choose Duo', exact=True).click()
            expect(page.get_by_role('heading', name='Welcome back.')).to_be_visible()
            page.go_back()
            page.locator('#net').fill('10')
            expect(page.locator('[data-fee]')).to_have_text('$0.00')
            page.locator('#net').fill('42')
            expect(page.locator('[data-fee]')).to_have_text('$8.40')
            page.get_by_role('button', name='Switch to dark mode').click()
            expect(page.locator('html')).to_have_attribute('data-theme', 'dark')
            page.reload()
            expect(page.locator('html')).to_have_attribute('data-theme', 'dark')
            # Keyboard users reach the skip link first.
            page.keyboard.press('Tab')
            expect(page.get_by_role('link', name='Skip to content')).to_be_focused()
            reduced = browser.new_page(reduced_motion='reduce', viewport={'width': 390, 'height': 844})
            reduced.goto(self.live_server_url + '/')
            expect(reduced.get_by_role('heading', name='Gold trading across your MT5 accounts.')).to_be_visible()
            expect(reduced.locator('[data-acct="0"]')).to_contain_text('Filled')
            self.assertLessEqual(reduced.evaluate('document.documentElement.scrollWidth'), 391)
            browser.close()
