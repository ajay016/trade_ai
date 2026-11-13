from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import json
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connections
from django.test import override_settings
from django.utils import timezone
from playwright.sync_api import sync_playwright, expect
from .models import BillingPolicy, PackageVersion, Subscription, Invoice, DailyProfit
from .services import issue_invoice


@override_settings(DEBUG=True,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class BillingBrowserTests(StaticLiveServerTestCase):
    def db(self,fn):
        def run():
            try:return fn()
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:return pool.submit(run).result()

    def test_owner_and_customer_billing_journeys(self):
        U=get_user_model()
        root=U.objects.create_superuser('billing-owner','billing-owner@example.test','fixture-password')
        customer=U.objects.create_user('billing-customer','billing-customer@example.test','fixture-password')
        package=PackageVersion.objects.create(name='Starter',mode='bundle',bundle_size=4,price=100,currency='USD')
        self.folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/billing-20261114'
        self.folder.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page();errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            def go(path):page.goto(self.live_server_url+path)
            def login(email):
                go('/login/');page.get_by_label('Email',exact=True).fill(email);page.get_by_label('Password',exact=True).fill('fixture-password')
                page.get_by_role('button',name='Sign in',exact=True).click()
                expect(page.get_by_role('heading',name='Overview',exact=True)).to_be_visible()
            login(root.email);go('/packages/settings/')
            page.evaluate('window.billingMarker=83')
            page.get_by_label('Default trial days').fill('12')
            page.get_by_role('button',name='Save trial settings').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Settings saved')
            self.assertEqual(page.evaluate('window.billingMarker'),83)
            self.assertEqual(self.db(lambda:BillingPolicy.objects.get(pk=1).trial_days),12)
            page.get_by_label('Name',exact=False).fill('Lifetime profit')
            page.get_by_label('Version',exact=False).fill('1')
            page.get_by_label('Package type').select_option('profit_share')
            expect(page.locator('[data-package-form] [name=mode]')).to_have_value('bundle')
            page.get_by_label('Monthly price / one-time joining fee').fill('50')
            page.get_by_label('Currency',exact=False).fill('USD')
            page.get_by_label('Monthly bundle size / profit-sharing account limit').fill('4')
            page.get_by_role('button',name='Publish package').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Package version published')
            for width in (1440,768,390):
                page.set_viewport_size({'width':width,'height':960})
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(self.folder/f'settings-{width}.png'),full_page=True,animations='disabled')
            page.set_viewport_size({'width':1440,'height':960})
            page.get_by_role('button',name='Sign out',exact=True).click();login(customer.email)
            go('/subscribe/');page.get_by_label('Package',exact=False).select_option(str(package.pk))
            page.get_by_label('Start with the free trial (one activated account)').check()
            page.get_by_role('button',name='Continue with this package').click()
            expect(page.get_by_role('heading',name='My billing',exact=True)).to_be_visible()
            expect(page.locator('main')).to_contain_text('1 account allowance')
            sub_id=self.db(lambda:Subscription.objects.get(owner=customer).pk)
            invoice_id=self.db(lambda:issue_invoice(sub_id,at=timezone.now()-timedelta(hours=1)).pk)
            self.assertEqual(page.request.get(self.live_server_url+'/packages/settings/').status,403)
            page.get_by_role('button',name='Sign out',exact=True).click();login(root.email)
            go('/users/'+str(customer.public_id)+'/billing/')
            page.get_by_role('link',name='Record payment',exact=True).click()
            page.evaluate('window.paymentMarker=44')
            page.get_by_label('Amount',exact=False).fill('40')
            page.get_by_label('Actual payment time (UTC)').fill((timezone.now()-timedelta(minutes=1)).strftime('%Y-%m-%dT%H:%M'))
            page.get_by_label('Method',exact=False).select_option('bank')
            page.get_by_label('Unique payment reference').fill('browser-partial-payment')
            page.get_by_label('I verified that this payment was received.').check()
            page.get_by_role('button',name='Record verified payment').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Partial payment recorded')
            page.get_by_text('Correct this receipt',exact=True).click()
            page.get_by_label('Reason',exact=True).fill('Synthetic correction test')
            page.once('dialog',lambda dialog:dialog.accept())
            page.get_by_role('button',name='Void partial receipt',exact=True).click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Partial receipt voided')
            page.get_by_label('Amount',exact=False).fill('100')
            page.get_by_label('Actual payment time (UTC)').fill((timezone.now()-timedelta(minutes=1)).strftime('%Y-%m-%dT%H:%M'))
            page.get_by_label('Method',exact=False).select_option('bank')
            page.get_by_label('Unique payment reference').fill('browser-only-payment')
            page.get_by_label('I verified that this payment was received.').check()
            page.get_by_role('button',name='Record verified payment').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Invoice paid')
            self.assertEqual(page.evaluate('window.paymentMarker'),44)
            self.assertIsNotNone(self.db(lambda:Invoice.objects.get(pk=invoice_id).paid_at))
            def fixture_day():
                # Static evidence fixture exercises populated report rendering;
                # accounting correctness is covered by the reconciliation tests.
                user=U.objects.create_user('profit-fixture','profit@example.test','fixture-password')
                profit=PackageVersion.objects.get(billing_type='profit_share',active=True)
                sub=Subscription.objects.create(owner=user,package=profit,slots=4,profit_started_at=timezone.now()-timedelta(days=2))
                start=(timezone.now()-timedelta(days=1)).replace(hour=0,minute=0,second=0,microsecond=0)
                end=start+timedelta(days=1)
                bill=Invoice.objects.create(subscription=sub,kind='profit',period_start=start,period_end=end,access_end=end,maximum_access_end=end,amount=6,currency='USD',due_at=end+timedelta(hours=6))
                return DailyProfit.objects.create(subscription=sub,day=start.date(),status='ready',net=30,rate=20,threshold=10,currency='USD',invoice=bill,
                    explanation='Synthetic verified position evidence for browser testing.',
                    evidence=[{'account':'archived-fixture','position':str(i),'net':'2.50','closed_at':(start+timedelta(hours=12,minutes=30)).isoformat()} for i in range(1,13)]).pk
            day_id=self.db(fixture_day)
            for path,label in [('/users/'+str(customer.public_id)+'/billing/','customer'),('/billing/invoices/'+str(invoice_id)+'/payment/','payment'),('/billing/days/'+str(day_id)+'/','profit-detail')]:
                go(path)
                for width in (1440,768,390):
                    page.set_viewport_size({'width':width,'height':960})
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                    page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(self.folder/f'{label}-{width}.png'),full_page=True,animations='disabled')
            page.get_by_role('link',name='Next',exact=True).click()
            expect(page.locator('main')).to_contain_text('Page 2 of 2')
            self.assertEqual(errors,[]);browser.close()
