from pathlib import Path
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import Client, override_settings
from django.urls import reverse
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

    def setUp(self):
        super().setUp()
        self.enterContext(patch('billing.nowpayments.merchant_currencies', return_value={'usdttrc20'}))

    def test_changed_first_package_updates_open_tabs_after_confirmation(self):
        from datetime import timedelta
        from decimal import Decimal
        from django.utils import timezone
        from .crypto import verify_payment
        from .models import CryptoCheckout
        from .transitions import request_change

        user = get_user_model().objects.create_user('payer', 'customer@example.test')
        offer = dict(mode='fixed', price=12, discount_percent=Decimal('50'), discount_reason='christmas',
                     discount_end=(timezone.now()+timedelta(days=1)).date())
        duo = PackageVersion.objects.create(name='Duo', bundle_size=2, **offer)
        solo = PackageVersion.objects.create(name='Solo', bundle_size=1, **offer)
        sub = choose_plan(user, duo.pk)
        bill = request_change(user, sub.pk, solo.pk).invoice
        item = CryptoCheckout.objects.create(invoice=bill, amount=bill.amount, currency='USD',
            environment='production', state='ready', pay_currency='usdtbsc', provider_invoice_id='201')
        receipt = dict(invoice_id='201', payment_id='301', order_id=str(item.pk), price_amount=str(bill.amount),
            price_currency='usd', pay_amount='6.17436987', actually_paid='0', pay_currency='usdtbsc',
            payment_status='expired')
        with patch('billing.nowpayments.api', return_value=receipt):
            verify_payment(item.pk, '301', event_digest='1'*64)
        self.client.force_login(user)
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/package-status'
        folder.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            offers, subscription, checkout, invoice, change, result = pages = [browser.new_page() for _ in range(6)]
            errors = []
            for page in pages:
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                           'url':self.live_server_url}])
            checkout.goto(self.live_server_url + f'/billing/invoices/{bill.pk}/crypto/')
            expect(checkout.get_by_text('Payment attempt expired', exact=True).first).to_be_visible()
            result.goto(self.live_server_url + f'/billing/invoices/{bill.pk}/result/')
            expect(result.get_by_role('heading', name='Payment attempt expired')).to_be_visible()
            receipt.update(payment_id='302', payment_status='waiting')
            with patch('billing.nowpayments.api', return_value=receipt):
                self.db(lambda: verify_payment(item.pk, '302', event_digest='2'*64))
            offers.goto(self.live_server_url + '/billing/offers/')
            subscription.goto(self.live_server_url + '/billing/')
            invoice.goto(self.live_server_url + f'/billing/invoices/{bill.pk}/')
            change.goto(self.live_server_url + f'/billing/subscriptions/{sub.pk}/change/')
            expect(change.locator('#package-change')).to_contain_text('Awaiting transfer')
            expect(change.locator('#package-change')).not_to_contain_text('Pay package change')
            expect(offers.locator('.offers-hero h1')).to_have_text('Solo')
            expect(offers.locator('.offers-hero')).to_contain_text('Awaiting transfer')
            expect(offers.get_by_role('button', name='Selected package')).to_be_disabled()
            expect(subscription.locator('#billing-plan-name')).to_have_text('Solo')
            expect(subscription.locator('.package-overview')).to_contain_text('Selected package')
            offers.screenshot(path=str(folder / 'selected.png'))

            receipt.update(payment_status='finished', actually_paid='6.17436987')
            with patch('billing.nowpayments.api', return_value=receipt):
                self.db(lambda: verify_payment(item.pk, '302'))
            result.evaluate('document.dispatchEvent(new Event("visibilitychange"))')
            expect(result.get_by_role('heading', name='Payment successful')).to_be_visible()
            expect(offers.get_by_role('button', name='Current package')).to_be_disabled(timeout=20000)
            expect(offers.locator('.offers-hero h1')).to_have_text('Solo')
            expect(offers.locator('.offers-hero')).to_contain_text('Active')
            expect(offers.locator('.offers-hero')).to_contain_text('Paid USD 6.00')
            expect(offers.get_by_text('View payment status')).to_have_count(0)
            expect(subscription.locator('.package-overview')).to_contain_text('Paid USD 6.00', timeout=20000)
            expect(subscription.locator('.package-overview')).to_contain_text('Renewal price · USD 12.00')
            expect(checkout.get_by_role('heading', name='Payment successful')).to_be_visible(timeout=20000)
            expect(invoice.locator('.invoice-mast .bill-status')).to_have_text('Paid', timeout=20000)
            expect(change.locator('#package-change h2')).to_have_text('Current package · Solo', timeout=20000)
            for page, name in ((offers, 'packages'), (subscription, 'subscription')):
                for width in (1440, 390):
                    page.set_viewport_size({'width':width, 'height':850})
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    page.screenshot(path=str(folder / f'{name}-{width}.png'), animations='disabled')
            offers.set_viewport_size({'width':1440, 'height':940})
            offers.locator('.package-cards').screenshot(path=str(folder / 'cards.png'), animations='disabled')
            self.assertEqual(errors, [])
            browser.close()

    def test_standalone_discounted_checkout_and_return_states(self):
        from datetime import timedelta
        from decimal import Decimal
        from django.utils import timezone
        from .crypto import verify_payment
        from .models import CryptoCheckout
        user = get_user_model().objects.create_user('payer', 'customer@example.test')
        plan = PackageVersion.objects.create(name='Solo', mode='fixed', price=12, discount_percent=Decimal('50'),
            discount_reason='christmas', discount_end=(timezone.now()+timedelta(days=1)).date())
        invoice = choose_plan(user, plan.pk).invoices.get()
        self.client.force_login(user)
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/payment-document'
        folder.mkdir(parents=True, exist_ok=True)
        path = self.live_server_url + f'/billing/invoices/{invoice.pk}/'
        with sync_playwright() as pw, patch('billing.nowpayments.merchant_currencies',
                return_value={'usdtbsc','usdttrc20','usdterc20','btc'}):
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))

            def verify_document(stage):
                expect(page.locator('nav,.sidebar,.bottom-nav,.topbar,#panel-navigation')).to_have_count(0)
                expect(page.get_by_role('link', name='Back to packages')).to_have_attribute('href', reverse('customer-offers'))
                summary = page.get_by_label('Invoice summary')
                for text in ('Solo', 'USD 12.00', '50% off', '−USD 6.00', str(invoice.pk), user.email):
                    expect(summary).to_contain_text(text)
                expect(summary.locator('.statement-amount')).to_contain_text('USD 6.00')
                for width in (1440, 768, 390, 320):
                    page.set_viewport_size({'width':width,'height':900})
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    if width in (390,1440):
                        page.screenshot(path=str(folder / f'{stage}-{width}.png'), full_page=True, animations='disabled')

            page.goto(path+'crypto/')
            button = page.get_by_role('button', name='Continue to crypto payment')
            expect(button).to_be_disabled()
            marks = page.locator('.method .coin img:first-child')
            expect(marks).to_have_count(4)
            self.assertEqual(len(set(marks.evaluate_all('imgs => imgs.map(img => img.src)'))), 4)
            self.assertTrue(marks.evaluate_all('imgs => imgs.every(img => img.naturalWidth > 0)'))
            for width, height in ((320,568),(390,844),(768,900)):
                page.set_viewport_size({'width':width,'height':height})
                expect(page.locator('#invoice-breakdown')).to_be_hidden()
                expect(page.locator('.invoice-toggle')).to_contain_text('Solo')
                expect(page.locator('.invoice-toggle')).to_contain_text('USD 6.00')
                expect(button).to_be_in_viewport(ratio=1)
                page.get_by_role('button', name='View invoice').click()
                expect(page.locator('#invoice-breakdown')).to_be_visible()
                page.get_by_role('button', name='Hide invoice').click()
            page.emulate_media(media='print')
            expect(page.locator('#invoice-breakdown')).to_be_visible()
            page.emulate_media(media='screen')
            page.get_by_role('radio', name='USDT on BNB Smart Chain (BEP20)').check()
            expect(button).to_be_enabled()
            button.evaluate('button => button.form.reset()')
            expect(button).to_be_disabled()
            page.get_by_role('radio', name='USDT on BNB Smart Chain (BEP20)').check()
            verify_document('checkout')
            page.get_by_role('link', name='Back to packages').click()
            expect(page).to_have_url(self.live_server_url + reverse('customer-offers'))
            item = self.db(lambda: CryptoCheckout.objects.create(invoice=invoice, environment='production',
                state='ready', amount=6, currency='USD', pay_currency='usdtbsc', provider_invoice_id='820'))

            def receipt(status, pid):
                data = dict(payment_id=pid, invoice_id='820', order_id=str(item.pk), payment_status=status,
                            price_amount='6', price_currency='usd', pay_amount='6', pay_currency='usdtbsc',
                            actually_paid='6' if status == 'finished' else '0')
                with patch('billing.nowpayments.api', return_value=data):
                    self.db(lambda: verify_payment(item.pk, pid))

            receipt('failed', '1')
            page.goto(path+'result/')
            expect(page.get_by_role('heading', name='Payment failed')).to_be_visible()
            verify_document('failure')
            receipt('confirming', '2')
            page.goto(path+'result/')
            expect(page.get_by_role('heading', name='Confirming payment')).to_be_visible()
            verify_document('pending')
            page.evaluate('window.initialDocument = true')
            receipt('finished', '2')
            expect(page.get_by_role('heading', name='Payment successful')).to_be_visible(timeout=16000)
            self.assertTrue(page.evaluate('window.initialDocument'))
            expect(page.locator('.statement-amount')).to_contain_text('Amount paid')
            expect(page.locator('[data-payment-result]')).to_have_attribute('data-watch','no')
            verify_document('success')
            page.emulate_media(media='print')
            expect(page.locator('.invoice-ledger')).to_be_visible()
            expect(page.locator('.document-tools')).to_be_hidden()
            expect(page.locator('.result-actions')).to_be_hidden()
            self.assertEqual(errors, [])
            browser.close()

    @override_settings(NOWPAYMENTS_PUBLIC_URL='https://billing.example.test')
    def test_owner_settings_checks_again_without_reloading_the_page(self):
        owner = get_user_model().objects.create_superuser('merchant', 'merchant@example.test')
        self.client.force_login(owner)
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/nowpayments'
        folder.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw, patch('billing.nowpayments.merchant_currencies',
                return_value={'usdtbsc','usdttrc20','usdterc20','btc'}) as merchant, \
                patch('billing.nowpayments.api', return_value={'fiat_equivalent':'5.017'}):
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            page.goto(self.live_server_url + reverse('nowpayments-settings'))
            expect(page.get_by_role('heading', name='API key verified')).to_be_visible()
            expect(page.locator('main dd').filter(has_text='$5.02')).to_have_count(4)
            expect(page.locator('main code')).to_contain_text('https://billing.example.test/payments/nowpayments/ipn/')
            for width in (1440, 390):
                page.set_viewport_size({'width':width,'height':900})
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                page.screenshot(path=str(folder / f'owner-{width}.png'), full_page=True, animations='disabled')
            merchant.return_value = {'btc'}
            page.get_by_role('button', name='Check connection').click()
            expect(page.locator('main dd').filter(has_text='$5.02')).to_have_count(1)
            expect(page.locator('main dt').filter(has_text='USDT')).to_have_count(0)
            self.assertEqual(merchant.call_count, 2)
            browser.close()

    def test_verified_transfer_states_across_billing_invoice_and_checkout(self):
        from billing.crypto import verify_payment
        from billing.models import CryptoCheckout
        user = get_user_model().objects.create_user('payer', 'payer@example.test')
        plan = PackageVersion.objects.create(name='Portfolio', mode='fixed', bundle_size=8, price=150)
        invoice = choose_plan(user, plan.pk).invoices.get()
        item = CryptoCheckout.objects.create(invoice=invoice, amount=invoice.amount, currency='USD',
            environment='production', state='ready', pay_currency='usdttrc20', provider_invoice_id='201')
        self.client.force_login(user)
        invoice_path = f'/billing/invoices/{invoice.pk}/'
        stages = [
            ('301', 'waiting', '0', 'Awaiting transfer'),
            ('301', 'failed', '0', 'Payment attempt failed'),
            ('302', 'expired', '0', 'Payment attempt expired'),
            ('303', 'confirming', '150', 'Confirming payment'),
            ('301', 'failed', '0', 'Confirming payment'),
            ('303', 'confirmed', '150', 'Payment confirmed by network'),
            ('303', 'sending', '150', 'Processing payment'),
            ('303', 'partially_paid', '50', 'Partial transfer received'),
            ('303', 'finished', '50', 'Payment under review'),
            ('303', 'finished', '150', 'Paid'),
            ('303', 'finished', '150', 'Paid'),
            ('303', 'refunded', '150', 'Refund under review'),
            ('302', 'expired', '0', 'Refund under review'),
        ]
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            for reference, status, received, label in stages:
                with self.subTest(status=status, received=received):
                    receipt = {'payment_id':reference, 'invoice_id':'201', 'order_id':str(item.pk),
                        'payment_status':status, 'price_amount':'150', 'price_currency':'usd',
                        'pay_amount':'150', 'actually_paid':received, 'pay_currency':'usdttrc20'}
                    with patch('billing.nowpayments.api', return_value=receipt):
                        self.db(lambda: verify_payment(item.pk, reference))
                    for path, selector in [('/billing/', '#invoices tbody'), (invoice_path, '.invoice-mast'),
                                           (invoice_path + 'crypto/', '.checkout-heading')]:
                        page.goto(self.live_server_url + path)
                        expect(page.locator(selector).get_by_text(label, exact=True)).to_be_visible(timeout=2500)
                    settled = label in ('Paid', 'Refund under review')
                    result_label = {'Paid':'Payment successful', 'Payment attempt failed':'Payment failed'}.get(label, label)
                    page.goto(self.live_server_url + invoice_path + 'result/')
                    expect(page.get_by_role('heading', name=result_label, exact=True)).to_be_visible()
                    if label == 'Paid':
                        expect(page.get_by_role('link', name='Set up your Exness partner link')).to_be_visible()
                    self.assertEqual(self.db(lambda: item.payments.filter(credited=True).count()), int(settled))
                    self.assertEqual(self.db(lambda: type(invoice).objects.get(pk=invoice.pk).paid_at is not None), settled)
            browser.close()

    @override_settings(NOWPAYMENTS_ENVIRONMENT='sandbox', NOWPAYMENTS_PUBLIC_URL='https://sandbox.example.test')
    def test_unfunded_sandbox_checkout_owner_simulation_expiry_and_renewal(self):
        from billing.crypto import checkout, verify_payment
        from billing.services import entitlement
        from django.utils import timezone
        users = get_user_model().objects
        owner = users.create_superuser('sandbox-owner', 'owner@example.test')
        customer = users.create_user('sandbox-member', 'member@example.test', email_verified_at=timezone.now())
        plan = PackageVersion.objects.create(name='Portfolio', mode='fixed', bundle_size=8, price=150)
        sub = choose_plan(customer, plan.pk)
        invoice = sub.invoices.get()
        with patch('billing.nowpayments.minimum_payment', return_value=1), patch('billing.nowpayments.api',
                return_value={'id':'401', 'invoice_url':'https://sandbox.nowpayments.io/payment/?iid=401'}):
            item = checkout(customer, invoice.pk, network='usdttrc20')
        with patch('billing.nowpayments.api', return_value={'invoice_id':'401', 'payment_id':'501',
                'order_id':str(item.pk), 'price_amount':'150', 'price_currency':'usd', 'pay_amount':'150',
                'actually_paid':'0', 'pay_currency':'usdttrc20', 'payment_status':'finished'}):
            verify_payment(item.pk, '501')
        cookies = []
        for user in (customer, owner):
            client = Client()
            client.force_login(user)
            cookies.append(client.cookies['sessionid'].value)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            customer_page, owner_page = [browser.new_page() for _ in cookies]
            for page, cookie in zip((customer_page, owner_page), cookies):
                page.context.add_cookies([{'name':'sessionid', 'value':cookie, 'url':self.live_server_url}])
            customer_page.goto(self.live_server_url + '/billing/')
            expect(customer_page.locator('.billing-summary')).to_contain_text('Sandbox payment unfunded')
            folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/customer-billing'
            folder.mkdir(parents=True, exist_ok=True)
            for width in (1440, 390):
                customer_page.set_viewport_size({'width':width, 'height':900})
                self.assertTrue(customer_page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                customer_page.locator('.billing-overview').screenshot(path=str(folder / f'unfunded-{width}.png'),
                                                                     animations='disabled')
            customer_page.locator('.billing-summary').get_by_role('link', name='View payment status').click()
            expect(customer_page.locator('.checkout-method')).to_contain_text('Reported amount received: 0')
            customer_page.goto(self.live_server_url + f'/billing/invoices/{invoice.pk}/result/')
            expect(customer_page.get_by_role('heading', name='Sandbox payment unfunded')).to_be_visible()
            owner_page.goto(self.live_server_url + '/billing/customer-access/')
            # Reproduce a finished zero-fund receipt followed by late enrollment.
            controls = owner_page.locator('#access-controls')
            expect(controls).to_contain_text('Add this customer to Sandbox subscription testers')
            owner_page.locator('#access-sandbox .select2-container').get_by_role('combobox').click()
            owner_page.get_by_role('searchbox').fill(customer.email)
            owner_page.get_by_role('option', name=customer.email).click()
            owner_page.get_by_role('button', name='Add tester', exact=True).click()
            expect(controls).to_contain_text('Tester added after checkout')
            expect(controls).not_to_contain_text('blocked by tester enrollment')
            owner_page.on('dialog', lambda dialog: dialog.accept())
            owner_page.get_by_role('button', name='Simulate full payment').click()
            expire = owner_page.get_by_role('button', name='End test period now')
            expect(expire).to_be_visible()
            expect(customer_page.get_by_role('heading', name='Sandbox payment successful')).to_be_visible(timeout=18000)
            customer_page.goto(self.live_server_url + '/accounts/')
            expect(customer_page.locator('[data-account-usage] dd')).to_have_text(['0', '8'])
            for width in (390, 1440):
                customer_page.set_viewport_size({'width':width, 'height':900})
                expect(customer_page.get_by_text('Slots left', exact=True)).to_be_visible()
                self.assertTrue(customer_page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'))
                customer_page.locator('.account-banner').screenshot(path=str(folder / f'account-usage-{width}.png'))
            from billing.services import next_month
            def paid_term():
                invoice.refresh_from_db()
                sub.refresh_from_db()
                return invoice.paid_at, sub.paid_through, invoice.service_end
            start, end, receipt_end = self.db(paid_term)
            self.assertEqual((end, receipt_end), (next_month(start, start.day, 'UTC'),) * 2)
            for path in ('/pricing/', '/billing/offers/'):
                customer_page.goto(self.live_server_url + path)
                expect(customer_page.get_by_role('button', name='Current package')).to_be_disabled()
            with owner_page.expect_response(
                lambda response: response.request.method == 'POST' and '/billing/customer-access/' in response.url
            ) as expired:
                expire.click()
            result = expired.value
            self.assertEqual(result.status, 200, result.text()[:200])
            self.assertIn('Test period ended', result.json()['message'])
            expect(expire).to_have_count(0)
            self.assertEqual(self.db(lambda: entitlement(type(sub).objects.get(pk=sub.pk))['state']), 'expired')
            customer_page.goto(self.live_server_url + '/billing/offers/')
            expect(customer_page.get_by_role('button', name='Choose Portfolio')).to_be_enabled()
            customer_page.goto(self.live_server_url + '/billing/')
            expect(customer_page.locator('.billing-summary')).to_contain_text('expired')
            customer_page.get_by_role('button', name='Renew package', exact=True).first.click()
            customer_page.wait_for_url('**/crypto/')
            self.assertNotIn(str(invoice.pk), customer_page.url)
            browser.close()

    def test_checkout_feedback_only_after_consent_and_one_post_while_waiting(self):
        from threading import Event
        customer = get_user_model().objects.create_user('progress', 'progress@example.test')
        plan = PackageVersion.objects.create(name='Solo', mode='fixed', bundle_size=1, price=55)
        invoice = choose_plan(customer, plan.pk).invoices.get()
        self.client.force_login(customer)
        started, release = Event(), Event()

        def slow_minimum(*args, **kwargs):
            started.set()
            release.wait(20)
            return 100

        with sync_playwright() as pw, patch('billing.nowpayments.minimum_payment', side_effect=slow_minimum) as minimum:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width':390, 'height':860})
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            page.goto(self.live_server_url + f'/billing/invoices/{invoice.pk}/crypto/')
            button = page.locator('form[data-partner-payment] button')
            expect(button).to_be_disabled()
            page.get_by_role('radio', name='USDT on Tron (TRC20)').check()
            expect(button).to_be_enabled()
            button.click()
            page.keyboard.press('Escape')
            expect(button).to_be_enabled()
            expect(button).to_have_text('Continue to crypto payment')
            button.click()
            posts = []
            page.on('request', lambda r: posts.append(r) if r.method == 'POST' else None)
            # Capture the submitting document on its next animation frame. Locator
            # assertions wait for navigation, which would inspect the error page instead.
            try:
                frame = page.evaluate("""() => new Promise(resolve => {
                    const btn = document.querySelector('form[data-partner-payment] button');
                    document.querySelector('[data-continue-payment]').click();
                    requestAnimationFrame(() => {
                        btn.form.requestSubmit(btn);
                        resolve([btn.innerText.trim(), btn.getAttribute('aria-disabled'),
                                 btn.getAttribute('aria-busy'), getComputedStyle(btn, '::before').animationName,
                                 document.documentElement.scrollWidth <= innerWidth]);
                    });
                })""")
                self.assertEqual(frame, ['Initiating payment…', 'true', 'true', 'checkout-spin', True])
                self.assertTrue(started.wait(15))
            finally:
                release.set()
            expect(page.get_by_role('alert').filter(has_text='at least USD 100')).to_be_visible(timeout=15000)
            self.assertEqual(len(posts), 1)
            self.assertIn('action=create', posts[0].post_data)
            expect(page.get_by_role('radio', name='USDT on Tron (TRC20)')).to_be_checked()
            expect(button).to_be_enabled()
            self.assertEqual(minimum.call_count, 1)
            browser.close()

    def test_billing_layout_with_first_payment_under_review(self):
        from billing.models import CryptoCheckout
        user = get_user_model().objects.create_user('layout', 'preview@example.test')
        plan = PackageVersion.objects.create(name='Duo', mode='fixed', bundle_size=2, price=75)
        invoice = choose_plan(user, plan.pk).invoices.get()
        CryptoCheckout.objects.create(invoice=invoice, environment='sandbox', state='review',
                                      amount=invoice.amount, currency=invoice.currency)
        self.client.force_login(user)
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/customer-billing'
        folder.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='reduce')
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            for width in (1440, 390):
                page.set_viewport_size({'width':width, 'height':900})
                page.goto(self.live_server_url + '/billing/')
                overview = page.locator('.billing-overview')
                expect(overview.get_by_role('heading', name='Duo')).to_be_visible()
                expect(overview.get_by_role('heading', name='Payment under review')).to_be_visible()
                expect(overview.get_by_text('After payment confirmation', exact=True)).to_be_visible()
                expect(overview.get_by_role('link', name='View payment status')).to_have_attribute(
                    'href', f'/billing/invoices/{invoice.pk}/crypto/')
                expect(page.get_by_role('heading', name='Continue with paid access')).to_have_count(0)
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                identity = overview.locator('.package-overview').bounding_box()
                status = overview.locator('.billing-summary').bounding_box()
                if width > 930:
                    self.assertAlmostEqual(identity['y'], status['y'], delta=2)
                else:
                    self.assertGreaterEqual(status['y'], identity['y'] + identity['height'])
                page.screenshot(path=str(folder / f'billing-{width}.png'), full_page=width > 930, animations='disabled')
            browser.close()

    def test_invoice_visibility_in_independent_customer_and_owner_sessions(self):
        users = get_user_model().objects
        first = users.create_user('first', 'first@example.test')
        second = users.create_user('second', 'second@example.test')
        owner = users.create_superuser('owner', 'owner@example.test')
        plan = PackageVersion.objects.create(name='Monthly', mode='fixed', price=25)
        invoices = [choose_plan(user, plan.pk).invoices.get() for user in (first, second)]
        sessions = []
        for user in (first, second, owner):
            client = Client()
            client.force_login(user)
            sessions.append(client.cookies['sessionid'].value)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for index, cookie in enumerate(sessions):
                context = browser.new_context()
                context.add_cookies([{'name':'sessionid', 'value':cookie, 'url':self.live_server_url}])
                page = context.new_page()
                for width in (1440, 390):
                    page.set_viewport_size({'width':width, 'height':900})
                    for account, invoice in enumerate(invoices):
                        for suffix in ('', 'crypto/', 'result/'):
                            result = page.goto(f'{self.live_server_url}/billing/invoices/{invoice.pk}/{suffix}')
                            if index == 2 or index == account:
                                self.assertEqual(result.status, 200)
                                if width == 390 and suffix == 'crypto/':
                                    page.get_by_role('button', name='View invoice').click()
                                expect(page.get_by_text(str(invoice.pk), exact=True).first).to_be_visible()
                                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'))
                            else:
                                self.assertEqual(result.status, 404)
                                self.assertNotIn((first, second)[account].email, page.locator('body').inner_text())
                context.close()
            browser.close()

    def test_customer_checkout_and_owner_processing_at_three_widths(self):
        from .test_website_policies import seed
        seed()
        U=get_user_model()
        root=U.objects.create_superuser('checkout-owner','checkout-owner@example.test','fixture-password')
        user=U.objects.create_user('checkout-customer','checkout-customer@example.test','fixture-password')
        package=PackageVersion.objects.create(name='Starter',mode='bundle',bundle_size=4,price=100)
        sub=choose_plan(user,package.pk,slots=4);invoice=sub.invoices.get()
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/nowpayments-20261114'
        folder.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_context().new_page();errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            def go(path):page.goto(self.live_server_url+path)
            def login(email):
                go('/login/');page.get_by_label('Email',exact=True).fill(email)
                page.get_by_label('Password',exact=True).fill('fixture-password')
                page.get_by_role('button',name='Sign in',exact=True).click()
                expect(page.get_by_role('heading',name='Overview' if email == root.email else 'My billing',exact=True)).to_be_visible()
            def widths(name):
                for width in (1440,768,390):
                    page.set_viewport_size({'width':width,'height':960})
                    measured = page.evaluate('document.documentElement.scrollWidth')
                    self.assertLessEqual(measured, width + 1, f'{name} overflows the {width}px viewport')
                    page.screenshot(path=str(folder/f'{name}-{width}.png'),full_page=True,animations='disabled')
            login(user.email)
            expect(page).to_have_url(self.live_server_url + '/billing/')
            provider_url = 'https://nowpayments.io/payment/?iid=201'
            with patch('billing.nowpayments.merchant_currencies', return_value={'usdtbsc','usdttrc20','btc'}), patch('billing.nowpayments.minimum_payment',return_value=101):
                page.locator('.billing-summary').get_by_role('button',name='Pay now',exact=True).click()
                dialog = page.get_by_role('dialog', name='Verify your Exness partner link')
                expect(dialog).to_be_visible()
                with page.expect_popup() as popup:
                    dialog.get_by_role('link', name='How to link your Exness account').click()
                expect(popup.value).to_have_url(self.live_server_url + reverse('website-exness-partner'))
                expect(popup.value.get_by_role('heading', name='Link your Exness account to TradeHum', exact=True)).to_be_visible()
                popup.value.close()
                page.keyboard.press('Escape')
                expect(dialog).to_be_hidden()
                self.assertFalse(self.db(lambda: type(invoice).objects.filter(pk=invoice.pk, crypto_checkout__isnull=False).exists()))
                page.locator('.billing-summary').get_by_role('button',name='Pay now',exact=True).click()
                dialog.get_by_role('button', name='Skip for now and continue to payment').click()
                selector = page.get_by_role('group', name='Payment currency and network')
                bitcoin = selector.get_by_role('radio', name='Bitcoin (BTC) · Native network')
                bitcoin.check()
                expect(bitcoin).to_be_checked()
                selector.get_by_role('radio', name='USDT on BNB Smart Chain (BEP20)').check()
                expect(bitcoin).not_to_be_checked()
                page.get_by_role('button',name='Continue to crypto payment').click()
                expect(page.get_by_role('alert').filter(has_text='at least USD 101')).to_be_visible()
                expect(page.get_by_text('For manual payment',exact=False)).to_be_visible()
                widths('network-minimum')
            go('/billing/')
            # Chromium follows redirects within a single request chain. Block the provider
            # at the network layer and verify the local POST hands off the expected URL.
            network = page.context.new_cdp_session(page)
            network.send('Network.enable')
            network.send('Network.setBlockedURLs', {'urls': ['*://*.nowpayments.io/*', '*://nowpayments.io/*']})
            with patch('billing.nowpayments.minimum_payment',return_value=1), patch('billing.nowpayments.api',return_value={'id':'201','invoice_url':provider_url}):
                with page.expect_response(lambda res: res.request.method == 'POST' and res.url.endswith('/crypto/')) as handoff:
                    page.locator('.billing-summary').get_by_role('button',name='Pay now',exact=True).click()
                self.assertEqual(handoff.value.status, 302)
                self.assertEqual(handoff.value.headers['location'], provider_url)
            go(f'/billing/invoices/{invoice.pk}/crypto/')
            expect(page.get_by_role('heading', name='Awaiting payment confirmation')).to_be_visible()
            page.get_by_role('link', name='View checkout').click()
            expect(page.get_by_role('link', name='Open secure crypto checkout')).to_be_visible()
            # A customer can also arrive directly at an existing checkout in a fresh tab.
            fresh = page.context.new_page()
            fresh.set_viewport_size({'width':390, 'height':844})
            fresh.goto(page.url)
            fresh.get_by_role('link', name='Open secure crypto checkout').click()
            fresh_dialog = fresh.get_by_role('dialog', name='Verify your Exness partner link')
            expect(fresh_dialog).to_be_visible()
            self.assertLessEqual(fresh_dialog.bounding_box()['width'], 390)
            fresh_dialog.get_by_role('button', name='Close', exact=True).click()
            expect(fresh_dialog).to_be_hidden()
            fresh.close()
            page.evaluate('window.paymentMarker=17')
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
