from io import StringIO
from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import connection
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from playwright.sync_api import expect, sync_playwright

from .models import PackageVersion, WebsitePolicy


def seed():
    call_command('seed_website_policies', stdout=StringIO())


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class WebsitePolicyTests(TestCase):
    def setUp(self):
        seed()
        self.owner = get_user_model().objects.create_superuser('owner', 'owner@example.test')
        self.manage = '/workspace/policies/'
        self.edit = self.manage + 'refunds/'

    def test_public_navigation_and_refund_conditions(self):
        for path in ('/', '/pricing/', '/about/', '/terms/', '/privacy/', '/refunds/'):
            page = self.client.get(path)
            self.assertNotContains(page, 'SignalDesk')
            for slug in ('about', 'terms', 'privacy', 'refunds'):
                self.assertContains(page, f'href="/{slug}/"')
        page = self.client.get('/refunds/')
        for term in ('168 hours', '80% to 95%', 'never successfully added', '$92', 'demo and real'):
            self.assertContains(page, term)

    def test_partner_guide_notice_follows_owner_edits_across_onboarding(self):
        url = reverse('website-exness-partner')
        self.assertContains(self.client.get(url), 'https://one.toexness.com/a/x6avh5bimz')
        self.client.force_login(self.owner)
        guide_editor = self.manage + 'exness-partner/'
        self.assertContains(self.client.get(guide_editor), 'first paragraph')
        body = '<p>Check <strong>your partner</strong> before paying.</p><h2>Steps from the owner</h2>'
        self.assertRedirects(self.client.post(guide_editor, {'revision': 1, 'body': body}), self.manage)
        seed()
        self.assertContains(self.client.get(url), 'Steps from the owner')
        customer = get_user_model().objects.create_user('reader', 'reader@example.test')
        self.client.force_login(customer)
        panel = self.client.get('/billing/offers/')
        self.assertContains(panel, 'Check your partner before paying.')
        self.assertContains(panel, f'href="{url}"')
        self.assertEqual(self.client.post(guide_editor, {'revision': 2, 'body': 'Unauthorized'}).status_code, 403)
        self.client.logout()
        login = self.client.get(reverse('select-offer', args=['trial']), follow=True)
        for page in (login, *(self.client.get(path) for path in ('/', '/pricing/', '/register/'))):
            self.assertContains(page, 'Check your partner before paying.')
            self.assertContains(page, f'href="{url}"')

    def test_existing_client_partner_change_instructions(self):
        page = self.client.get(reverse('website-exness-partner'))
        self.assertEqual(page.status_code, 200)
        section = page.content.decode().split('Already have an Exness account?</h2>', 1)[1].split('<h2>', 1)[0]
        for item in ('<code>https://one.toexness.com/a/x6avh5bimz</code>', '19-digit wallet account number',
                     'existing MT5 account stays with its current partner', 'new real MT5 trading account',
                     'for reference only', '<code>x6avh5bimz</code>', 'form does not accept this code'):
            self.assertIn(item, section)
        self.assertLess(section.index('Wait for Exness to approve'), section.index('new real MT5 trading account'))

    def test_existing_brand_updates_preserve_package_and_custom_policy(self):
        package = PackageVersion.objects.create(name='SignalDesk Align', mode='fixed', price=19)
        original = '<p>My terms for <a href="/archive/SignalDesk">SignalDesk</a>.</p>'
        WebsitePolicy.objects.filter(pk='terms').update(body=original, revision=7)
        update = import_module('billing.migrations.0022_tradehum_public_brand').update_public_brand
        for _ in range(2):
            update(apps, SimpleNamespace(connection=connection))
        package.refresh_from_db()
        self.assertEqual((package.name, package.price, package.version), ('TradeHum Align', 19, 1))
        policy = WebsitePolicy.objects.get(pk='terms')
        self.assertEqual(policy.revision, 8)
        self.assertEqual(policy.body, original.replace('>SignalDesk<', '>TradeHum<'))

    def test_role_checks(self):
        for path in (self.manage, self.edit):
            self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(get_user_model().objects.create_user('subscriber', 'subscriber@example.test'))
        for path in (self.manage, self.edit):
            self.assertEqual(self.client.get(path).status_code, 403)
            self.assertEqual(self.client.post(path, {}).status_code, 403)
        self.assertEqual(WebsitePolicy.objects.get(pk='refunds').revision, 1)

    def test_publish_clean_preserve_and_detect_stale_save(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.edit, {'body': '<p><br></p>', 'revision': 1}).status_code, 400)
        html = '<h2>Monthly fees</h2><p><strong>Formatted text</strong></p><script>discard()</script>'
        self.assertRedirects(self.client.post(self.edit, {'body': html, 'revision': 1}), self.manage)
        self.assertEqual(self.client.post(self.edit, {'body': '<p>Old</p>', 'revision': 1}).status_code, 409)
        seed()
        self.assertEqual(WebsitePolicy.objects.count(), 5)
        policy = WebsitePolicy.objects.get(pk='refunds')
        self.assertEqual(policy.revision, 2)
        self.assertNotIn('discard', policy.body)
        self.assertContains(self.client.get('/refunds/'), '<strong>Formatted text</strong>')

    def test_contact_shared_and_validated(self):
        self.client.force_login(self.owner)
        fields = {'name': 'Example Operator', 'country': 'Example Country', 'email': 'invalid'}
        self.assertContains(self.client.post(self.manage, fields), 'Enter a valid email')
        fields['email'] = 'help@example.test'
        self.assertRedirects(self.client.post(self.manage, fields), self.manage)
        for slug in ('about', 'terms', 'privacy', 'refunds'):
            self.assertContains(self.client.get(f'/{slug}/'), 'mailto:help@example.test')


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class WebsitePolicyBrowserTests(StaticLiveServerTestCase):
    def test_owner_editor_roundtrip_and_responsive_public_page(self):
        seed()
        self.client.force_login(get_user_model().objects.create_superuser('owner', 'owner@example.test'))
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name': settings.SESSION_COOKIE_NAME,
                                       'value': self.client.cookies[settings.SESSION_COOKIE_NAME].value,
                                       'url': self.live_server_url}])
            for width in (1440, 390):
                page.set_viewport_size({'width': width, 'height': 850})
                page.goto(self.live_server_url + '/packages/')
                expect(page.locator('.billing-tabs').get_by_text('Website pages')).to_have_count(0)
                if width == 390:
                    page.get_by_role('button', name='Menu', exact=True).click()
                page.locator('.side-nav summary').filter(has_text='Workspace settings').click()
                page.locator('.side-nav').get_by_role('link', name='Website pages').click()
                expect(page.get_by_role('heading', name='Website pages')).to_be_visible()
                expect(page.locator('.side-nav [aria-current="page"]')).to_have_text('Website pages')
            page.set_viewport_size({'width': 1440, 'height': 850})
            page.get_by_role('link', name='Edit page').first.click()
            editor = page.locator('.ql-editor')
            expect(editor.get_by_role('heading', name='A clear record for every account')).to_be_visible()
            for width in (390, 768, 1440):
                page.set_viewport_size({'width': width, 'height': 850})
                canvas = page.locator('.ql-container').bounding_box()
                save = page.get_by_role('button', name='Save and publish').bounding_box()
                self.assertGreaterEqual(save['y'], canvas['y'] + canvas['height'])
            editor.press('Control+End')
            editor.press('Enter')
            editor.press('Control+b')
            page.keyboard.insert_text('Browser publication check')
            page.get_by_role('button', name='Save and publish').click()
            expect(page.get_by_role('status').filter(has_text='published')).to_be_visible()
            page.get_by_role('link', name='View page').first.click()
            expect(page.locator('article strong').filter(has_text='Browser publication check')).to_be_visible()
            for width in (390, 1440):
                page.set_viewport_size({'width': width, 'height': 850})
                for slug in ('about', 'terms', 'privacy', 'refunds'):
                    page.goto(self.live_server_url + f'/{slug}/')
                    expect(page.locator('article h2').first).to_be_visible()
                    nav = page.get_by_role('navigation', name='Company pages')
                    expect(nav.locator('[aria-current="page"]')).to_have_attribute('href', f'/{slug}/')
                    expect(page.get_by_role('link', name='TradeHum home').first).to_be_visible()
                    self.assertTrue(page.locator('.brand img').first.evaluate('img => img.complete && img.naturalWidth > 0'))
                    for theme in ('dark', 'light'):
                        page.locator('html').evaluate('(el, value) => el.dataset.theme = value', theme)
                        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                        self.assertEqual(len(set(nav.locator('a').evaluate_all(
                            'links => links.map(link => link.offsetTop)'))), 1)
            browser.close()
