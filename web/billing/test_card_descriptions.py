from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import TestCase, override_settings
from playwright.sync_api import expect, sync_playwright

from .models import BillingPolicy, PackageVersion


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class CardCopyTests(TestCase):
    def test_changing_terms_carries_card_copy_and_cli_edits_only_copy(self):
        from io import StringIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from django.core.management import call_command
        from .commercial import revise_package

        owner = get_user_model().objects.create_superuser('copy-owner', 'owner@example.test')
        plan = PackageVersion.objects.create(name='Desk', price=200, mode='fixed', bundle_size=4,
                                             description='<p>Original copy</p>')
        revised = revise_package(owner, plan.pk, {
            'name':plan.name, 'price':210, 'currency':'USD', 'mode':'fixed', 'bundle_size':4,
        })
        self.assertEqual(revised.pk, plan.pk)
        self.assertEqual(revised.description, plan.description)
        with TemporaryDirectory() as folder:
            source = Path(folder) / 'copy.html'
            source.write_text('<p>New copy</p>', encoding='utf-8')
            call_command('product_billing', '--owner', owner.username, 'card-copy',
                         '--target', str(revised.pk), '--html-file', str(source), stdout=StringIO())
        revised.refresh_from_db()
        self.assertEqual((revised.description, revised.price, revised.version), ('<p>New copy</p>', 210, 1))

    def test_trial_profit_and_enterprise_copy_across_catalogues(self):
        owner = get_user_model().objects.create_superuser('editor', 'owner@example.test')
        self.client.force_login(owner)
        cases = [
            ('/packages/free-trial/', {'trial_days':7, 'trial_enabled':'on', 'trial_account_limit':2,
                                      'trial_description':'<ul><li>Trial feature</li></ul>'}),
            ('/packages/enterprise/', {'enterprise_description':'<ol><li>Enterprise feature</li></ol>'}),
            ('/packages/profit-sharing/', {'name':'Align', 'version':1, 'price':18, 'currency':'USD',
                'bundle_size':2, 'share_percent':20, 'minimum_profit':10,
                'description':'<p>Profit introduction</p><ul><li>Profit feature</li></ul><script>discardThis()</script>'}),
        ]
        for path, data in cases:
            self.assertIn(self.client.post(path, data).status_code, (200, 302))
        self.assertNotIn('discardThis', PackageVersion.objects.get().description)
        self.assertIn('<ol>', BillingPolicy.objects.get().enterprise_description)
        for path in ('/', '/pricing/', '/billing/offers/'):
            response = self.client.get(path)
            self.assertNotContains(response, 'Enterprise feature')
            for content in ('<li>Trial feature</li>', '<li>Profit feature</li>'):
                self.assertContains(response, content)


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class CardEditorBrowserTests(StaticLiveServerTestCase):
    def test_paste_package_guide_then_save_and_reopen(self):
        from pathlib import Path

        docs = Path(__file__).resolve().parents[2] / 'docs'
        guide = (docs / 'packages.md').read_text(encoding='utf-8')
        solo = guide.split('### Solo ', 1)[1].split('```text\n', 1)[1].split('\n```', 1)[0]
        intro, features = solo.split('\n\n')
        items = [line.removeprefix('- ') for line in features.splitlines()]
        owner = get_user_model().objects.create_superuser('copy-editor', 'editor@example.test')
        self.client.force_login(owner)
        plan = PackageVersion.objects.create(name='Account bundle', mode='fixed', bundle_size=1,
            price=99, description='<p>Intro</p><p>- First line</p><ul><li>- Last line</li></ul>')
        edit = self.live_server_url + f'/packages/{plan.pk}/edit/'
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(permissions=['clipboard-read', 'clipboard-write'], reduced_motion='reduce')
            context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                  'url':self.live_server_url}])
            page = context.new_page()
            page.goto(edit)
            field = page.locator('.ql-editor')
            expect(field.locator('li')).to_have_text(['First line', 'Last line'])
            for source in ('markdown', 'copy button'):
                if source == 'markdown':
                    page.evaluate('text => navigator.clipboard.writeText(text)', solo)
                else:
                    copy_page = context.new_page()
                    copy_page.goto((docs / 'packages-copy.html').as_uri())
                    copy_page.get_by_role('button', name='Copy Solo description').click()
                    expect(copy_page.get_by_role('status')).to_have_text('Solo copied.')
                    copy_page.close()
                    page.bring_to_front()
                field.click()
                field.press('Control+a')
                field.press('Control+v')
                expect(field.locator('li')).to_have_text(items)
                page.get_by_role('button', name='Save revised package').click()
                page.wait_for_url(self.live_server_url + '/packages/')
                page.goto(edit)
                expect(field.locator('li')).to_have_text(items)
            for path in ('/', '/pricing/', '/billing/offers/'):
                page.goto(self.live_server_url + path)
                card = page.locator('article').filter(has=page.get_by_role('heading', name=plan.name, exact=True))
                expect(card.locator('.card-copy p').first).to_have_text(intro)
                expect(card.locator('.card-copy ul')).to_have_count(1)
                expect(card.locator('.card-copy li')).to_have_text(items)
            browser.close()

    def test_monthly_creation_edit_and_card_render(self):
        owner = get_user_model().objects.create_superuser('editor', 'owner@example.test')
        self.client.force_login(owner)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='reduce')
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            page.goto(self.live_server_url + '/packages/?new=plan')
            dialog = page.locator('#editor-plan')
            dialog.get_by_label('Plan name').fill('Portfolio')
            dialog.get_by_label('Monthly price').fill('300')
            field = dialog.locator('.ql-editor')
            field.fill('Portfolio overview')
            field.press('End')
            field.press('Enter')
            dialog.locator('button.ql-list[value="bullet"]').click()
            page.keyboard.type('Per-account lot rules')
            dialog.get_by_role('button', name='Publish plan').click()
            page.wait_for_url(self.live_server_url + '/packages/')
            page.get_by_role('link', name='Edit package').click()
            url = page.url
            expect(page.locator('.ql-editor li')).to_have_text('Per-account lot rules')
            page.locator('.ql-editor li').click()
            page.keyboard.press('End')
            page.keyboard.press('Enter')
            page.keyboard.type('Signal history')
            page.get_by_role('button', name='Save revised package').click()
            expect(page.get_by_role('link', name='Edit package')).to_have_attribute('href', url.removeprefix(self.live_server_url))
            for path in ('/', '/pricing/', '/billing/offers/'):
                page.goto(self.live_server_url + path)
                card = page.locator('article').filter(has=page.get_by_role('heading', name='Portfolio', exact=True))
                for width in (390,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    card.scroll_into_view_if_needed()
                    expect(card.locator('.card-copy p')).to_have_text('Portfolio overview')
                    expect(card.locator('.card-copy ul li')).to_have_text(['Per-account lot rules','Signal history'])
                    self.assertLessEqual(card.evaluate('el => el.scrollWidth'), card.evaluate('el => el.clientWidth')+1)
            browser.close()
