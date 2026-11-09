from pathlib import Path
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.contrib.auth import get_user_model
from playwright.sync_api import sync_playwright, expect
from trading.models import TradingAccount


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RepairPagesBrowserTests(StaticLiveServerTestCase):
    def test_state_last_page_filters_and_reporting_layout(self):
        user=get_user_model().objects.create_user('largefleet','largefleet@example.test','fixture-password')
        TradingAccount.objects.bulk_create([TradingAccount(owner=user,label=f'Account {i:03}',broker='Fixture',server='Demo',masked_login='***') for i in range(301)])
        from reporting.services import record_deal
        from reporting.tests import deal
        account=TradingAccount.objects.get(owner=user,label='Account 000')
        for i in range(12):record_deal(account,deal(source_id=f'fixture-trade-{i}'))
        record_deal(account,deal(source_id='fixture-deposit',kind='cashflow',origin='unknown',symbol='',side='',entry='',volume='0',profit='0',cashflow='200'))
        output=Path(__file__).resolve().parents[2]/'data/product_platform/browser/repair_pages'
        output.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(self.live_server_url+'/login/')
            page.get_by_label('Email',exact=True).fill(user.email);page.get_by_label('Password',exact=True).fill('fixture-password')
            page.get_by_role('button',name='Sign in',exact=True).click()
            page.goto(self.live_server_url+'/notifications/')
            page.get_by_role('navigation',name='States pagination').get_by_role('link',name='Last page').click()
            expect(page.get_by_role('heading',name='Account 300',exact=True)).to_be_visible()
            page.get_by_label('Find account status').fill('Account 299')
            page.get_by_role('button',name='Find accounts').click()
            expect(page.get_by_role('heading',name='Account 299',exact=True)).to_be_visible()
            for path in ('/notifications/','/trades/'):
                page.goto(self.live_server_url+path)
                for width in (390,768,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    page.wait_for_function("matchMedia('(max-width:767px)').matches ? document.querySelector('.sidebar').getBoundingClientRect().right <= 0 : document.querySelector('.sidebar').getBoundingClientRect().left >= 0")
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    page.screenshot(path=str(output/f'{path.strip("/")}-{width}.png'),full_page=True)
            expect(page.locator('tbody tr')).to_have_count(10)
            page.locator('select[name="kind"]').select_option('cashflow')
            page.get_by_role('button',name='Apply filters',exact=True).click()
            expect(page.locator('tbody tr')).to_have_count(1)
            expect(page.locator('tbody')).to_contain_text('Cashflow')
            self.assertNotIn('XAUUSD',page.locator('tbody').inner_text())
            self.assertEqual(errors,[]);browser.close()
