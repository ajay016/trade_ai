from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import resolve, reverse
from playwright.sync_api import expect, sync_playwright

from billing.models import BillingAudit, HelpPublication, WebsiteOperator
from .guides import GUIDES
from .help_center import youtube_id


@override_settings(REQUIRE_VERIFIED_EMAIL=False, REQUIRE_ROOT_MFA=False)
class HelpCenterTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_superuser('owner', 'owner@example.test')
        self.member = users.create_user('reader', 'reader@example.test', is_staff=True)
        self.editor = reverse('help-editor')
        self.data = {g.slug: '' for g in GUIDES}
        self.data.update(revision=0, telegram='@example_channel',
                         overview='https://youtu.be/Abc_123-xyz?si=discard')

    def test_public_text_guides_and_navigation_without_any_link_setup(self):
        home = self.client.get('/')
        self.assertContains(home, reverse('help-library'))
        hub = self.client.get(reverse('help-library'))
        self.assertNotContains(hub, self.editor)
        for guide in GUIDES:
            url = reverse('help-guide', args=[guide.slug])
            self.assertContains(hub, url)
            self.assertContains(hub, guide.question)
            page = self.client.get(url)
            self.assertContains(page, guide.title)
            self.assertContains(page, guide.answer)
            self.assertNotContains(page, 'youtube.com')
            self.assertNotContains(page, '<iframe')
            self.assertNotContains(page, self.owner.email)
            self.assertEqual(len(guide.steps), 5)
            resolve(guide.path)
        self.assertEqual(self.client.get('/help/guides/unknown/').status_code, 404)
        self.assertFalse(HelpPublication.objects.exists())

    def test_only_owner_can_publish_and_csrf_is_enforced(self):
        self.assertEqual(self.client.get(self.editor).status_code, 302)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(self.editor).status_code, 403)
        self.assertEqual(self.client.post(self.editor, self.data).status_code, 403)
        self.assertContains(self.client.get('/help/'), '/help/guides/')
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.owner)
        self.assertEqual(secure.post(self.editor, self.data).status_code, 403)
        self.assertFalse(HelpPublication.objects.exists())

    def test_publish_update_and_clear_without_stale_or_partial_overwrites(self):
        WebsiteOperator.objects.update_or_create(pk=1, defaults={'name':'Example', 'country':'UK', 'email':'help@example.test'})
        self.client.force_login(self.owner)
        self.assertContains(self.client.get('/workspace/policies/'), self.editor)
        self.assertContains(self.client.get(self.editor), 'Publish links')
        self.assertRedirects(self.client.post(self.editor, self.data), self.editor)
        updated = HelpPublication.objects.get()
        self.assertEqual(updated.video_ids, {'overview':'Abc_123-xyz'})
        self.assertEqual(updated.telegram, 'example_channel')
        self.assertEqual(BillingAudit.objects.get(action='publish_help_links').actor, self.owner)
        page = Client().get('/help/guides/overview/')
        self.assertContains(page, 'https://t.me/example_channel')
        self.assertContains(page, 'mailto:help@example.test')
        self.assertContains(page, 'data-video="Abc_123-xyz"')
        self.assertNotContains(page, 'discard')
        self.assertNotContains(page, '<iframe')
        self.assertNotContains(Client().get('/help/guides/lots/'), 'data-video=')
        self.assertEqual(self.client.post(self.editor, self.data).status_code, 400)
        self.data.update(revision=1, overview='', telegram='')
        self.assertEqual(self.client.post(self.editor, {'revision':1}).status_code, 400)
        self.assertEqual(HelpPublication.objects.get().video_ids, updated.video_ids)
        self.assertEqual(self.client.post(self.editor, self.data).status_code, 302)
        self.assertNotContains(Client().get('/help/guides/overview/'), 'data-video=')
        self.assertNotContains(Client().get('/help/guides/overview/'), 't.me/example_channel')

    def test_allow_only_canonical_youtube_ids_and_public_telegram_handles(self):
        for url in ('https://www.youtube.com/watch?v=Abc_123-xyz&t=8', 'https://youtube.com/shorts/Abc_123-xyz',
                    'https://m.youtube.com/embed/Abc_123-xyz', 'Abc_123-xyz'):
            self.assertEqual(youtube_id(url), 'Abc_123-xyz')
        for url in ('https://youtu.be.bad.test/Abc_123-xyz', '<script>', 'http://youtu.be/Abc_123-xyz',
                    'https://youtube.com/watch?v=Abc_123-xyz&v=Abc_123-xyz'):
            with self.assertRaises(ValidationError):
                youtube_id(url)
        self.client.force_login(self.owner)
        self.data.update(telegram='https://t.me/bogus/user', payments='https://example.test/Abc_123-xyz')
        self.assertEqual(self.client.post(self.editor, self.data).status_code, 400)
        self.assertFalse(HelpPublication.objects.exists())


@override_settings(DEBUG=True, REQUIRE_VERIFIED_EMAIL=False, REQUIRE_ROOT_MFA=False)
class HelpBrowserTests(StaticLiveServerTestCase):
    def test_owner_publishes_from_mobile_and_keeps_link_after_reload(self):
        owner = get_user_model().objects.create_superuser('publisher', 'publisher@example.test')
        self.client.force_login(owner)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={'width':360, 'height':740})
            context.add_cookies([{'name':c.key, 'value':c.value, 'url':self.live_server_url}
                                 for c in self.client.cookies.values()])
            page = context.new_page()
            page.route('**/*', lambda route: route.continue_()
                       if route.request.url.startswith(self.live_server_url + '/') else route.abort())
            page.goto(self.live_server_url + reverse('help-editor'))
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            page.locator('#id_telegram').fill('https://t.me/example_help')
            page.locator('#id_payments').fill('https://youtu.be/Abc_123-xyz')
            page.get_by_role('button', name='Publish links').click(timeout=6000)
            expect(page.locator('#id_revision')).to_have_value('1')
            page.reload()
            expect(page.locator('#id_payments')).to_have_value('https://youtu.be/Abc_123-xyz')
            expect(page.locator('#id_telegram')).to_have_value('example_help')
            browser.close()

    def test_filter_reset_and_click_to_load_with_no_external_network(self):
        HelpPublication.objects.create(pk=1, video_ids={'overview':'Abc_123-xyz'})
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for width in (375, 1280):
                page = browser.new_page(viewport={'width':width, 'height':850})
                embeds = []

                def local_only(route):
                    if route.request.url.startswith(self.live_server_url + '/'):
                        route.continue_()
                    elif route.request.url.startswith('https://www.youtube-nocookie.com/'):
                        embeds.append(route.request.url)
                        route.fulfill(body='Offline player fixture', content_type='text/html')
                    else:
                        route.abort()
                page.route('**/*', local_only)
                page.goto(self.live_server_url + '/help/guides/')
                expect(page.locator('[data-guide]:visible')).to_have_count(len(GUIDES))
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                page.locator('[data-topic="Billing"]').click()
                expect(page.locator('[data-guide]:visible')).to_have_count(2)
                page.locator('#guide-query').fill('wallet recovery')
                expect(page.locator('[data-guide]:visible')).to_have_count(1)
                page.locator('#faq-payments summary').click()
                expect(page.locator('#faq-payments p')).to_be_visible()
                page.locator('#guide-query').fill('no-match')
                page.locator('#guide-reset').click()
                page.locator('[data-guide="overview"]').click()
                expect(page.locator('.hc-play')).to_be_visible()
                self.assertEqual(embeds, [])
                page.locator('.hc-play').click()
                expect(page.frame_locator('.hc-film iframe').locator('body')).to_contain_text('Offline player fixture')
                self.assertEqual(embeds, ['https://www.youtube-nocookie.com/embed/Abc_123-xyz?autoplay=1'])
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                page.close()
            browser.close()
