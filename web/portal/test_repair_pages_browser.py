from pathlib import Path
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.contrib.auth import get_user_model
from playwright.sync_api import sync_playwright, expect
from trading.models import TradingAccount


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RepairPagesBrowserTests(StaticLiveServerTestCase):
    def test_owner_can_find_terminal_on_last_page_of_500(self):
        from operations.models import TerminalSlot, WorkerHost
        from django.conf import settings
        owner = get_user_model().objects.create_superuser('inventory-owner','inventory@example.test')
        hosts = [WorkerHost.objects.create(name=f'remote-{i}',capacity=250) for i in (1,2)]
        TerminalSlot.objects.bulk_create([TerminalSlot(host=hosts[i//250],name=f'mt5-{i:03}',
            terminal_path=f'C:/test/{i}/terminal64.exe') for i in range(500)])
        self.client.force_login(owner)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={'width':390,'height':844})
            context.add_cookies([{'name':settings.SESSION_COOKIE_NAME,'value':self.client.session.session_key,
                                  'url':self.live_server_url}])
            page = context.new_page()
            page.goto(self.live_server_url+'/controllers/hosts/#terminal-slots')
            expect(page).to_have_url(self.live_server_url+'/controllers/hosts/terminals/#terminal-slots')
            expect(page.locator('#section-machines')).to_have_count(0)
            section = page.locator('#terminal-slots')
            expect(section.locator('tbody tr')).to_have_count(10)
            section.get_by_role('link',name='Last page').click()
            for width in (390,768,1100,1101,1440):
                page.set_viewport_size({'width':width,'height':844})
                serials=section.locator('tbody td.serial-cell')
                expect(serials.first).to_be_visible()
                expect(serials.first).to_have_text('491')
                expect(serials.last).to_be_visible()
                expect(serials.last).to_have_text('500')
            expect(section.locator('tbody tr').last).to_contain_text('mt5-499')
            section.get_by_label('Find a terminal').fill('mt5-222')
            section.get_by_role('button',name='Search').click()
            expect(section.locator('tbody tr')).to_have_count(1)
            expect(section.locator('tbody tr')).to_contain_text('mt5-222')
            page.goto(self.live_server_url+'/controllers/hosts/')
            expect(page.locator('#terminal-slots')).to_have_count(0)
            for width in (390,768,1100,1101,1440):
                page.set_viewport_size({'width':width,'height':844})
                expect(page.locator('tr[data-machine] .serial-cell').first).to_be_visible()
            page.goto(self.live_server_url+'/controllers/hosts/?machine=pc2#remote-workers')
            expect(page).to_have_url(self.live_server_url+'/controllers/hosts/pairing/?machine=pc2#remote-workers')
            browser.close()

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
