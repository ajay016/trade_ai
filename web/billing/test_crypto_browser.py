from pathlib import Path
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from playwright.sync_api import sync_playwright,expect
from . import test_commercial_browser as browser_helpers
from .models import PackageVersion
from .commercial import choose_plan


@override_settings(DEBUG=True,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
    NOWPAYMENTS_ENABLED=True,NOWPAYMENTS_ENVIRONMENT='production',NOWPAYMENTS_API_KEY='fixture',
    NOWPAYMENTS_IPN_SECRET='fixture',PUBLIC_WEB_URL='https://billing.example.test',
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CryptoBrowserTests(StaticLiveServerTestCase):
    db=browser_helpers.BillingBrowserTests.db

    def test_customer_checkout_and_owner_processing_at_three_widths(self):
        U=get_user_model()
        root=U.objects.create_superuser('checkout-owner','checkout-owner@example.test','fixture-password')
        user=U.objects.create_user('checkout-customer','checkout-customer@example.test','fixture-password')
        package=PackageVersion.objects.create(name='Starter',mode='bundle',bundle_size=4,price=100)
        sub=choose_plan(user,package.pk,slots=4);invoice=sub.invoices.get()
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/nowpayments-20261114'
        folder.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page();errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            def go(path):page.goto(self.live_server_url+path)
            def login(email):
                go('/login/');page.get_by_label('Email',exact=True).fill(email)
                page.get_by_label('Password',exact=True).fill('fixture-password')
                page.get_by_role('button',name='Sign in',exact=True).click()
                expect(page.get_by_role('heading',name='Overview' if email == root.email else 'Compare packages',exact=True)).to_be_visible()
            def widths(name):
                for width in (1440,768,390):
                    page.set_viewport_size({'width':width,'height':960})
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                    page.screenshot(path=str(folder/f'{name}-{width}.png'),full_page=True,animations='disabled')
            login(user.email);go('/billing/')
            page.locator('.billing-summary').get_by_role('link',name='Pay now',exact=True).click()
            expect(page.get_by_role('heading',name='Monthly subscription bill',exact=True)).to_be_visible()
            page.get_by_role('link',name='Continue to secure payment',exact=True).click()
            page.evaluate('window.paymentMarker=17')
            with patch('billing.nowpayments.api',return_value={'id':'201','invoice_url':'https://nowpayments.io/payment/?iid=201'}):
                page.get_by_role('button',name='Continue to crypto payment').click()
                expect(page.get_by_role('link',name='Open secure crypto checkout')).to_be_visible()
            self.assertEqual(page.evaluate('window.paymentMarker'),17)
            self.assertEqual(page.get_by_label('Provider payment reference (optional)').count(),0)
            widths('checkout')
            page.get_by_role('button',name='Check payment status').click()
            expect(page.locator('[role=alert]').filter(has_text='No payment notification')).to_be_visible()
            self.assertEqual(page.evaluate('window.paymentMarker'),17)
            go(f'/billing/subscriptions/{sub.pk}/change/');widths('change')
            page.get_by_role('button',name='Sign out',exact=True).click();login(root.email)
            go('/billing/processing/');page.evaluate('window.processingMarker=19')
            page.get_by_role('button',name='Process billing now').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('No orders or payments were sent')
            self.assertEqual(page.evaluate('window.processingMarker'),19);widths('processing')
            go(f'/billing/invoices/{invoice.pk}/crypto/')
            page.get_by_label('Provider payment reference (optional)').fill('301')
            item=self.db(lambda:invoice.crypto_checkout)
            receipt={'payment_id':'301','invoice_id':'201','order_id':str(item.pk),'payment_status':'finished',
                'price_amount':'100','price_currency':'usd','pay_amount':'100','actually_paid':'100','pay_currency':'usdttrc20'}
            with patch('billing.nowpayments.api',return_value=receipt):
                page.get_by_role('button',name='Check payment status').click()
                expect(page.get_by_text('Payment confirmed. Your billing access has been updated.')).to_be_visible()
            self.assertIsNotNone(self.db(lambda:type(invoice).objects.get(pk=invoice.pk).paid_at))
            go(f'/billing/invoices/{invoice.pk}/refund/');widths('refund')
            self.assertEqual(errors,[]);browser.close()
