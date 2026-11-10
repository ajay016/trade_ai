from pathlib import Path
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import sync_playwright, expect
from trading.models import TradingAccount
from reporting.models import AllocationOutcome, SignalOutcome
from reporting.test_outcomes import outcome_fixture
from reporting.attribution import attribute_product_capture
from reporting.broker_import import import_capture


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class OutcomeBrowserTests(StaticLiveServerTestCase):
    def test_populated_owner_customer_outcomes_filters_pages_and_responsive_layout(self):
        users=get_user_model();owner=users.objects.create_superuser('owner','owner@example.test','fixture-password')
        customer=users.objects.create_user('customer','customer@example.test','fixture-password')
        account,capture,ledger,binding=outcome_fixture(customer)
        import_capture(account,capture);attribute_product_capture(account,owner,capture,ledger,binding,b'f'*40)
        template=SignalOutcome.objects.get()
        for index in range(1,12):
            template.pk=None;template.signal_key=f'channel-{index:03d}-fixture';template.save()
        other=TradingAccount.objects.create(owner=owner,label='Owner private',broker='Fixture',server='Other',masked_login='***')
        template.pk=None;template.account=other;template.signal_key='owner-private-signal';template.save()
        output=Path(__file__).resolve().parents[2]/'data/product_platform/browser/outcomes'
        output.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(accept_downloads=True);errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            for user in (customer,owner):
                page.goto(self.live_server_url+'/login/')
                page.get_by_label('Email',exact=True).fill(user.email)
                page.get_by_label('Password',exact=True).fill('fixture-password')
                page.get_by_role('button',name='Sign in',exact=True).click()
                page.goto(self.live_server_url+'/trades/?view=signals')
                if user==customer:
                    expect(page.locator('tbody tr')).to_have_count(10)
                    self.assertNotIn('owner-private-signal',page.locator('tbody').inner_text())
                    page.get_by_role('navigation',name='Table pagination').get_by_role('link',name='Last page').click()
                    expect(page.locator('tbody tr')).to_have_count(2)
                    self.assertEqual(page.locator('tbody .serial-cell').first.inner_text(),'11')
                    page.get_by_label('Find outcome').fill('channel-011')
                    page.get_by_role('button',name='Apply filters',exact=True).click()
                    expect(page.locator('tbody tr')).to_have_count(1)
                    expect(page.locator('tbody')).to_contain_text('channel-011')
                    page.goto(self.live_server_url+'/trades/?view=allocations&state=CLOSED')
                    expect(page.locator('tbody tr')).to_have_count(2)
                    page.locator('tbody summary').first.click()
                    expect(page.locator('tbody')).to_contain_text('Entry, full exit and all recorded costs agree.')
                    with page.expect_download() as downloaded:
                        page.get_by_role('link',name='Export CSV',exact=True).click()
                    self.assertIn('8.50000000',Path(downloaded.value.path()).read_text())
                else:
                    expect(page.locator('tbody tr')).to_have_count(1)
                    expect(page.locator('tbody')).to_contain_text('owner-private-signal')
                    page.get_by_role('link',name='All-account outcomes',exact=True).click()
                    expect(page.locator('tbody tr')).to_have_count(10)
                for mode in ('allocations','signals'):
                    page.goto(self.live_server_url+f'/trades/?view={mode}'+('&scope=fleet' if user==owner else ''))
                    for width in (390,768,1440):
                        page.set_viewport_size({'width':width,'height':900})
                        page.wait_for_function("matchMedia('(max-width:767px)').matches ? document.querySelector('.sidebar').getBoundingClientRect().right <= 0 : document.querySelector('.sidebar').getBoundingClientRect().left >= 0")
                        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                        page.screenshot(path=str(output/f'{user.username}-{mode}-{width}.png'),full_page=True)
                page.get_by_role('button',name='Sign out',exact=True).click()
            self.assertEqual(errors,[]);browser.close()

    def test_verified_demo_test_filter_and_export_on_phone_tablet_desktop(self):
        import hashlib,hmac,json,uuid
        from reporting.attribution import engine_binding
        user=get_user_model().objects.create_user('customer','customer@example.test','fixture-password')
        account,capture,ledger,binding=outcome_fixture(user)
        ledger.update(epoch='test-epoch',attempts={})
        value=dict(binding=engine_binding(ledger),deals={str(d['ticket']):dict(source_account=str(uuid.uuid4()),
            position=d['position_id'],symbol=d['symbol']) for d in capture['deals']})
        secret=hmac.new(b'f'*40,str(account.pk).encode(),hashlib.sha256).digest()
        proof=dict(value=value,signature=hmac.new(secret,json.dumps(value,sort_keys=True,separators=(',',':')).encode(),hashlib.sha256).hexdigest())
        owner=get_user_model().objects.create_superuser('owner','owner@example.test','fixture-password')
        import_capture(account,capture)
        attribute_product_capture(account,owner,capture,ledger,binding,b'f'*40,test_proof=proof)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(accept_downloads=True);errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(self.live_server_url+'/login/')
            page.get_by_label('Email',exact=True).fill(user.email)
            page.get_by_label('Password',exact=True).fill('fixture-password')
            page.get_by_role('button',name='Sign in',exact=True).click()
            for width in (390,768,1440):
                page.set_viewport_size({'width':width,'height':900})
                page.goto(self.live_server_url+'/trades/?origin=test')
                expect(page.locator('tbody tr')).to_have_count(4)
                expect(page.locator('tbody')).to_contain_text('test')
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                with page.expect_download() as downloaded:
                    page.get_by_role('link',name='Export CSV',exact=True).click()
                self.assertIn(',test,',Path(downloaded.value.path()).read_text())
            page.goto(self.live_server_url+'/trades/?origin=unknown')
            self.assertNotIn('XAUUSD',page.locator('tbody').inner_text())
            self.assertEqual(errors,[]);browser.close()
