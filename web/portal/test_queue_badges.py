from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import sync_playwright, expect

from billing.models import PackageVersion
from operations.models import CapacityNotice, TrialRequest


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class OwnerQueueBadges(StaticLiveServerTestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_superuser('owner', 'owner@example.test')
        self.member = users.create_user('member', 'member@example.test', email_verified_at=timezone.now())
        other = users.create_user('other', 'other@example.test')
        plan = PackageVersion.objects.create(name='Solo', mode='fixed', bundle_size=1, price=55)
        TrialRequest.objects.create(owner=self.member, package=plan, slots=1)
        TrialRequest.objects.create(owner=other, package=plan, slots=1, state='declined')
        CapacityNotice.objects.create(owner=self.member, stage='account', required=3)
        CapacityNotice.objects.create(owner=self.member, stage='payment')
        CapacityNotice.objects.create(owner=self.owner, stage='account')
        CapacityNotice.objects.create(owner=other, stage='account', resolved_at=timezone.now())
        CapacityNotice.objects.create(owner=other, stage='signup')
        self.url = reverse('owner-queue-counts')

    def test_counts_scoped_to_pending_customers_and_owner_access(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertNotContains(self.client.get('/billing/'), 'data-queue-count')
        self.client.force_login(self.owner)
        count = self.client.get(self.url)
        self.assertIn('no-store', count.headers['Cache-Control'])
        self.assertEqual(count.json(), {'trials': 1, 'hosting': 1})
        self.assertEqual(self.client.post(self.url).status_code, 405)
        CapacityNotice.objects.filter(owner=self.member, stage='account').update(resolved_at=timezone.now())
        TrialRequest.objects.filter(owner=self.member).update(state='declined')
        self.assertEqual(self.client.get(self.url).json(), {'trials': 0, 'hosting': 0})

    def test_owner_sees_badges_in_collapsed_and_open_navigation(self):
        self.client.force_login(self.owner)
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/owner-queues'
        folder.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            for width in (1440, 390):
                page.set_viewport_size({'width':width, 'height':900})
                page.goto(self.live_server_url + '/billing/customer-access/')
                if width == 390:
                    page.locator('.bottom-nav button.nav-toggle').click()
                nav = page.locator('.side-nav')
                trials = nav.locator('a [data-queue-count=trials]')
                hosting = nav.locator('a [data-queue-count=hosting]')
                expect(trials).to_be_visible()
                expect(trials).to_have_text('1')
                expect(trials).to_have_css('background-color', 'rgb(212, 245, 43)')
                expect(nav.locator('summary [data-queue-count=hosting]')).to_be_visible()
                nav.locator('summary').filter(has_text='Windows hosting').click()
                expect(nav.locator('summary [data-queue-count=trials]')).to_be_visible()
                expect(hosting).to_be_visible()
                expect(hosting).to_have_text('1')
                expect(hosting).to_have_css('background-color', 'rgb(212, 245, 43)')
                self.assertTrue(nav.evaluate('el => el.scrollWidth <= el.clientWidth + 1'))
                page.locator('.sidebar').screenshot(path=str(folder / f'badge-{width}.png'), animations='disabled')
            page.route('**/workspace/queue-counts/', lambda route: route.fulfill(json={'hosting': 0, 'trials': 123}))
            page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            expect(hosting).to_be_hidden()
            expect(nav.locator('summary [data-queue-count=trials]')).to_have_text('123')
            page.set_viewport_size({'width':1440, 'height':900})
            page.goto(self.live_server_url + reverse('trial-queue'))
            expect(trials).to_be_visible()
            page.locator('[data-review]').click()
            page.get_by_role('button', name='Decline trial').click()
            expect(trials).to_be_hidden()
            browser.close()
