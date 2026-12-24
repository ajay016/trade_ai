from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connections
from django.test import Client, override_settings
from django.utils import timezone
from playwright.sync_api import sync_playwright, expect
from .models import BillingPolicy, PackageVersion, Subscription, Invoice, DailyProfit
from .services import issue_invoice


@override_settings(DEBUG=True,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class BillingBrowserTests(StaticLiveServerTestCase):
    def test_customer_can_prepay_after_cancel_or_switch_at_same_price(self):
        from .services import settle_verified_invoice
        plan = PackageVersion.objects.create(name='Studio', mode='fixed', bundle_size=4, price=100)
        other = PackageVersion.objects.create(name='Portfolio', mode='fixed', bundle_size=4, price=100)
        cases = []
        for username, target in [('resume', plan), ('switch', other)]:
            customer = get_user_model().objects.create_user(username, f'{username}@example.test')
            sub = Subscription.objects.create(owner=customer, package=plan, slots=4)
            start = timezone.now() - timedelta(days=10)
            bill = issue_invoice(sub.pk, at=start)
            settle_verified_invoice(bill.pk, username, bill.amount, 'USD', start)
            sub.refresh_from_db()
            client = Client()
            client.force_login(customer)
            cases.append((client.cookies['sessionid'].value, target, sub))
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for cookie, target, sub in cases:
                page = browser.new_page()
                page.context.add_cookies([{'name':'sessionid', 'value':cookie, 'url':self.live_server_url}])
                if target == plan:
                    page.goto(self.live_server_url + '/billing/')
                    page.on('dialog', lambda dialog: dialog.accept())
                    page.get_by_role('button', name='Cancel subscription').click()
                    expect(page.get_by_text('Renewal cancelled.', exact=False)).to_be_visible()
                page.goto(self.live_server_url + '/billing/offers/')
                if target == plan:
                    expect(page.get_by_role('button', name='Current package')).to_be_disabled()
                    page.goto(self.live_server_url + '/billing/')
                    page.get_by_role('link', name='Change or resume package').click()
                    page.get_by_label('New package').select_option(str(plan.pk))
                    page.get_by_role('button', name='Request package change').click()
                else:
                    page.get_by_role('button', name='Switch to Portfolio').click()
                page.wait_for_url('**/crypto/')
                bill = self.db(lambda: sub.invoices.get(kind='package_change'))
                self.assertEqual((bill.billed_package_id, bill.period_start, bill.amount), (target.pk, sub.paid_through, 100))
                self.assertEqual(self.db(lambda: Subscription.objects.get(pk=sub.pk).package_id), plan.pk)
                page.context.close()
            browser.close()

    @override_settings(SESSION_COOKIE_AGE=31 * 86400)
    def test_prepaid_downgrade_in_browser_before_and_after_boundary(self):
        from .jobs import tick
        from .services import settle_verified_invoice
        from unittest.mock import patch
        user = get_user_model().objects.create_user('downgrade-customer', 'downgrade@example.test')
        higher = PackageVersion.objects.create(name='Studio', mode='fixed', bundle_size=4, price=100)
        lower = PackageVersion.objects.create(name='Duo', mode='fixed', bundle_size=2, price=50)
        sub = Subscription.objects.create(owner=user, package=higher, slots=4)
        start = timezone.now() - timedelta(days=21)
        current = issue_invoice(sub.pk, at=start)
        settle_verified_invoice(current.pk, 'fixture-studio', current.amount, 'USD', start)
        sub.refresh_from_db()
        boundary = sub.paid_through
        self.client.force_login(user)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width':390, 'height':844})
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                      'url':self.live_server_url}])
            page.goto(self.live_server_url + '/billing/offers/')
            page.get_by_role('button', name='Downgrade to Duo').click()
            page.wait_for_url('**/crypto/')
            next_bill = self.db(lambda: sub.invoices.get(kind='package_change'))
            self.assertEqual((next_bill.period_start, next_bill.amount), (boundary, 50))
            expect(page.locator('.statement-amount')).to_contain_text('50.00')
            self.db(lambda: settle_verified_invoice(next_bill.pk, 'fixture-duo', 50, 'USD', timezone.now()))
            page.goto(self.live_server_url + '/billing/')
            expect(page.locator('.package-overview')).to_contain_text('Studio')
            expect(page.locator('.billing-summary')).to_contain_text('Next package paid')
            with patch('django.utils.timezone.now', return_value=boundary):
                self.assertEqual(self.db(lambda: tick(at=boundary))['errors'], 0)
                page.reload()
                expect(page.locator('.package-overview')).to_contain_text('Duo')
                self.assertEqual(self.db(lambda: Subscription.objects.get(pk=sub.pk).package_id), lower.pk)
            browser.close()

    @override_settings(NOWPAYMENTS_ENABLED=True, NOWPAYMENTS_ENVIRONMENT='sandbox',
                       NOWPAYMENTS_API_KEY='fixture', NOWPAYMENTS_IPN_SECRET='fixture',
                       NOWPAYMENTS_PUBLIC_URL='https://sandbox.example.test')
    def test_upgrade_checkout_and_receipt_layout(self):
        from unittest.mock import patch
        from decimal import Decimal
        from .services import settle_verified_invoice
        self.enterContext(patch('billing.nowpayments.merchant_currencies',
                                return_value={'usdtbsc','usdttrc20','usdterc20','btc'}))
        user = get_user_model().objects.create_user('upgrade-viewer','upgrade@example.test')
        old = PackageVersion.objects.create(name='Solo', price=55, mode='fixed')
        PackageVersion.objects.create(name='Duo', price=150, mode='fixed', bundle_size=2,
            discount_percent=Decimal('50'), discount_reason='christmas', discount_end=timezone.now().date()+timedelta(days=5))
        sub = Subscription.objects.create(owner=user,package=old,slots=1)
        start = timezone.now() - timedelta(days=10)
        initial = issue_invoice(sub.pk, at=start)
        settle_verified_invoice(initial.pk,'fixture-cycle',initial.amount,'USD',start)
        self.client.force_login(user)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name':'sessionid','value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            page.goto(self.live_server_url+'/billing/offers/')
            page.get_by_role('button',name='Upgrade to Duo').click()
            page.wait_for_url('**/crypto/')
            bill = self.db(lambda: sub.invoices.get(kind='package_change'))
            folder = Path(__file__).resolve().parents[2]/'data/product_platform/browser/monthly-upgrade'
            folder.mkdir(parents=True,exist_ok=True)
            for width in (390, 1440):
                page.set_viewport_size({'width':width,'height':900})
                for suffix in ('crypto/',''):
                    page.goto(f'{self.live_server_url}/billing/invoices/{bill.pk}/{suffix}')
                    if suffix:
                        expect(page.locator('.continue')).to_be_disabled()
                        expect(page.locator('.continue')).to_be_in_viewport(ratio=1)
                        if width == 390:
                            page.set_viewport_size({'width':320,'height':568})
                            page.screenshot(path=str(folder / 'compact-320.png'), full_page=True)
                            expect(page.locator('.continue')).to_be_in_viewport(ratio=1)
                            page.set_viewport_size({'width':390,'height':844})
                            page.screenshot(path=str(folder / 'compact-390.png'), full_page=True)
                            page.get_by_role('button', name='View invoice').click()
                        expect(page.locator('.statement-amount')).to_contain_text(str(bill.amount))
                        expect(page.locator('.discount')).to_contain_text('50% off')
                        expect(page.get_by_text('Calculated at (UTC)')).to_have_count(0)
                    ledger = page.get_by_role('region',name='Upgrade calculation')
                    expect(ledger.get_by_text('Unused credit applied')).to_be_visible()
                    expect(ledger.get_by_text('New package for remaining time')).to_be_visible()
                    if not suffix:
                        expect(ledger.get_by_text('Upgrade invoice total')).to_be_visible()
                        expect(ledger.get_by_text('Calculated at (UTC)')).to_be_visible()
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    if suffix:
                        page.locator('#crypto-checkout').screenshot(
                            path=str(folder/f'checkout-{width}.png'), animations='disabled',
                            style='.topbar, .bottom-nav {visibility:hidden}')
            self.db(lambda: settle_verified_invoice(bill.pk,'fixture-upgrade',bill.amount,bill.currency,timezone.now()))
            page.reload()
            expect(page.get_by_text('Payment confirmed',exact=True)).to_be_visible()
            expect(page.get_by_text('Payments received',exact=True)).to_be_visible()
            expect(page.locator('.invoice-total')).to_contain_text('0.00')
            browser.close()

    def test_number_fields_keep_native_entry_without_visible_steppers(self):
        from trading.models import TradingAccount

        owner = get_user_model().objects.create_superuser('field-editor', 'editor@example.test')
        plan = PackageVersion.objects.create(name='Share', billing_type='profit_share', mode='fixed', price=20)
        account = TradingAccount.objects.create(owner=owner, label='Lot rules fixture', environment='demo')
        self.client.force_login(owner)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='reduce')
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            for width in (1440, 390):
                page.set_viewport_size({'width':width, 'height':900})
                page.goto(self.live_server_url + '/pricing/')
                net = page.locator('[data-net]')
                net.hover()
                expect(net).to_have_css('appearance', 'textfield')
                net.fill('-1.25')
                net.press('ArrowUp')
                expect(net).to_have_value('-1.24')

                page.goto(f'{self.live_server_url}/packages/{plan.pk}/edit/')
                price = page.locator('input[name=price]')
                price.focus()
                expect(price).to_have_css('appearance', 'textfield')
                price.fill('0')
                self.assertTrue(price.evaluate('field => field.validity.rangeUnderflow'))
                price.fill('2.005')
                self.assertTrue(price.evaluate('field => field.validity.stepMismatch'))
                price.fill('2.50')
                self.assertTrue(price.evaluate('field => field.validity.valid'))

                page.goto(f'{self.live_server_url}/accounts/{account.pk}/lots/')
                page.get_by_role('button', name='Add row').click()
                lot = page.get_by_role('spinbutton', name='Lots per target').last
                expect(lot).to_have_css('appearance', 'textfield')
                lot.fill('0.03')
                lot.press('ArrowDown')
                expect(lot).to_have_value('0.02')
            browser.close()

    def test_package_editor_pricing_model_opens_one_picker(self):
        owner = get_user_model().objects.create_superuser('editor', 'editor@example.test')
        plan = PackageVersion.objects.create(name='Desk', mode='bundle', price=12)
        self.client.force_login(owner)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            for width in (1440, 390):
                page.set_viewport_size({'width':width,'height':900})
                choices = ['Fixed account limit', 'Per account', 'Repeating bundle']
                page.goto(f'{self.live_server_url}/packages/?new=plan')
                create = page.locator('#editor-plan')
                expect(create).to_be_visible()
                expect(create.locator('select[name=currency] option')).to_have_text(['USD'])
                create_mode = create.locator('select[name=mode]')
                expect(create_mode.locator('option')).to_have_text(choices)
                expect(create_mode).to_have_value('fixed')
                expect(create.get_by_text('Pricing model', exact=True)).to_be_visible()
                page.goto(f'{self.live_server_url}/packages/{plan.pk}/edit/')
                expect(page.get_by_role('dialog',name='Edit monthly plan')).to_be_visible()
                expect(page.locator('select[name=currency] option')).to_have_text(['USD'])
                field = page.locator('select[name=mode]')
                expect(field.locator('option')).to_have_text(choices)
                expect(field).to_have_value('bundle')
                # Each setting gets one styled control. The occasion has its own picker.
                picker = page.locator('label').filter(has=field).get_by_role('combobox')
                expect(picker).to_have_count(1)
                occasion = page.locator('label').filter(has=page.locator('select[name=discount_reason]'))
                expect(occasion.get_by_role('combobox')).to_have_count(1)
                field.evaluate("""node => {
                    node.dataset.nativeClicks = '0';
                    node.addEventListener('click', () => node.dataset.nativeClicks++);
                }""")
                picker.click()
                expect(page.locator('.select2-dropdown:visible')).to_have_count(1)
                expect(field).to_have_attribute('data-native-clicks', '0', timeout=1000)
                page.get_by_role('option', name='Fixed account limit').click()
                expect(field).to_have_value('fixed')
                field.evaluate('node => node.labels[0].click()')
                expect(page.locator('.select2-dropdown:visible')).to_have_count(1)
                page.get_by_role('option', name='Per account', exact=True).click()
                expect(field).to_have_value('per_account')
                unit_size = page.get_by_label('Accounts per pricing unit')
                expect(unit_size).to_have_value('1')
                self.assertTrue(unit_size.evaluate('input => input.readOnly'))
                picker.focus()
                page.keyboard.press('Enter')
                expect(page.locator('.select2-dropdown:visible')).to_have_count(1)
                page.keyboard.press('Escape')
                expect(page.locator('.select2-dropdown:visible')).to_have_count(0)
            browser.close()

    def test_after_payment_card_explains_broker_restriction_until_permission_changes(self):
        from operations.models import BrokerEnrollment, WorkerHost
        from trading.models import TradingAccount
        from .commercial import choose_plan
        from .services import settle_verified_invoice

        customer = get_user_model().objects.create_user('restricted', 'restricted@example.test', 'fixture-password')
        account = TradingAccount.objects.create(owner=customer, label='Restricted account', broker='Exness',
                                                server='Exness-Real', environment='live', masked_login='***1', partner_status='verified')
        host = WorkerHost.objects.create(name='browser-host')
        BrokerEnrollment.objects.create(account=account, host=host, protected_secret=b'fixture',
                                        capabilities={'broker_trading_allowed': False,'trade_allowed':False,'trade_expert':True})
        package = PackageVersion.objects.create(name='Solo', mode='fixed', price=110, bundle_size=1)
        bill = choose_plan(customer, package.pk).invoices.get()
        settle_verified_invoice(bill.pk, 'browser-receipt', bill.amount, bill.currency, timezone.now())
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.goto(self.live_server_url+'/login/')
            page.get_by_label('Email', exact=True).fill(customer.email)
            page.get_by_label('Password', exact=True).fill('fixture-password')
            page.get_by_role('button', name='Sign in', exact=True).click()
            page.goto(self.live_server_url+'/accounts/')
            notice = page.locator('.broker-card [data-account-access]')
            for width in (390, 768, 1440):
                page.set_viewport_size({'width':width, 'height':900})
                expect(notice).to_contain_text('Account trading is disabled in MT5')
                expect(notice).to_contain_text('Expert Advisor permission is on')
                expect(notice.get_by_role('link', name='Review MT5 permissions')).to_be_visible()
                expect(page.locator('.broker-card [data-account-health]')).to_be_hidden()
                expect(page.get_by_role('button', name='Activate trading', exact=True)).to_have_count(0)
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width+1)
            self.db(lambda: BrokerEnrollment.objects.filter(account=account).update(capabilities={'broker_trading_allowed':True}))
            page.reload()
            expect(notice).to_contain_text('Automatic activation pending')
            browser.close()

    def test_profit_card_text_contrast_in_public_and_panel_themes(self):
        PackageVersion.objects.create(name='Align', mode='fixed', billing_type='profit_share',
                                      price=19, bundle_size=1, share_percent=50, minimum_profit=8)
        user = get_user_model().objects.create_user('reader', 'reader@example.test', 'fixture-password')
        self.client.force_login(user)

        def luminance(rgb):
            channels = [int(n) / 255 for n in rgb.removeprefix('rgb(').removesuffix(')').split(',')]
            linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
            return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='reduce')
            from django.conf import settings
            cookie = self.client.cookies[settings.SESSION_COOKIE_NAME]
            page.context.add_cookies([{'name':cookie.key, 'value':cookie.value, 'url':self.live_server_url}])
            for path in ('/', '/pricing/', '/billing/offers/'):
                panel = path == '/billing/offers/'
                key = 'signaldesk.panel.theme' if panel else 'sd-theme'
                attr = 'data-panel-theme' if panel else 'data-theme'
                page.goto(self.live_server_url + path)
                for theme in (('jade', 'reference') if panel else ('light', 'dark')):
                    page.evaluate('([key, value]) => localStorage.setItem(key, value)', [key, theme])
                    page.reload()
                    expect(page.locator('html')).to_have_attribute(attr, theme)
                    card = page.locator('#align-card')
                    card.locator('summary').click()
                    for width in (390, 1440):
                        page.set_viewport_size({'width':width, 'height':900})
                        # Measure each visible text node against the surface actually painted behind it.
                        samples = card.evaluate("""card => {
                            const walker = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
                            const samples = [];
                            while (walker.nextNode()) {
                                const node = walker.currentNode, el = node.parentElement;
                                if (!node.textContent.trim() || !el.getClientRects().length) continue;
                                let surface = el;
                                while (getComputedStyle(surface).backgroundColor === 'rgba(0, 0, 0, 0)')
                                    surface = surface.parentElement;
                                samples.push([node.textContent.trim(), getComputedStyle(el).color,
                                              getComputedStyle(surface).backgroundColor]);
                            }
                            return samples;
                        }""")
                        self.assertTrue(any('fully closed' in label for label, _, _ in samples))
                        for label, ink, surface in samples:
                            dark, light = sorted((luminance(ink), luminance(surface)))
                            self.assertGreaterEqual((light + 0.05) / (dark + 0.05), 4.5,
                                                    (path, theme, width, label, ink, surface))
            browser.close()

    def test_fee_example_animates_in_both_directions(self):
        from django.conf import settings
        PackageVersion.objects.create(name='Align', mode='fixed', billing_type='profit_share', price=19)
        customer = get_user_model().objects.create_user('fee-reader')
        self.client.force_login(customer)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='no-preference')
            cookie = self.client.cookies[settings.SESSION_COOKIE_NAME]
            page.context.add_cookies([{'name': cookie.key, 'value': cookie.value, 'url': self.live_server_url}])
            page.add_init_script("localStorage.setItem('tradehum.smoothTransitions', 'off')")
            cases = [
                ('/', '#align-card details', 'light', 390),
                ('/pricing/', '#align-card details', 'dark', 1440),
                ('/pricing/', 'details[name="bfaq"]:nth-child(2)', 'light', 390),
                ('/billing/offers/', '#align-card details', 'jade', 1440),
                ('/billing/offers/', '#align-card details', 'reference', 390),
                ('/billing/offers/', '.offers-tools details', 'jade', 390),
            ]
            for index, (path, selector, theme, width) in enumerate(cases):
                page.emulate_media(reduced_motion='reduce' if index % 2 else 'no-preference')
                page.goto(self.live_server_url + path)
                panel = path == '/billing/offers/'
                key = 'signaldesk.panel.theme' if panel else 'sd-theme'
                page.evaluate('([key, theme]) => localStorage.setItem(key, theme)', [key, theme])
                page.set_viewport_size({'width': width, 'height': 900})
                page.reload()
                expect(page.locator('html')).to_have_attribute('data-panel-theme' if panel else 'data-theme', theme)
                details = page.locator(selector)
                summary = details.locator('summary')
                summary.focus()
                expect(page.get_by_label('Always use smooth transitions')).to_have_count(0)
                for key, opened in [('Enter', True), ('Space', False)]:
                    # Sample the actual layout from the toggle until it reaches its resting height.
                    details.evaluate("""el => {
                        el.addEventListener('toggle', () => {
                            window.feeHeights = new Promise(resolve => {
                                const heights = [], start = performance.now();
                                function sample(now) {
                                    heights.push(el.getBoundingClientRect().height);
                                    if (now - start < 400) requestAnimationFrame(sample);
                                    else resolve(heights);
                                }
                                requestAnimationFrame(sample);
                            });
                        }, {once: true});
                        window.feeHeights = null;
                    }""")
                    summary.press(key)
                    page.wait_for_function('window.feeHeights !== null')
                    heights = page.evaluate('window.feeHeights')
                    self.assertEqual(details.evaluate('el => el.open'), opened)
                    self.assertEqual(heights[-1] > heights[0], opened)
                    self.assertGreater(len(set(heights)), 2, (path, key, heights))
                    expect(summary).to_be_focused()
            browser.close()

    def test_disclosure_fallback_can_reverse_mid_animation(self):
        PackageVersion.objects.create(name='Align', mode='fixed', billing_type='profit_share', price=19)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='no-preference')
            # Exercise the older-engine path with native intrinsic-size transitions unavailable.
            page.add_init_script("""const supports = CSS.supports.bind(CSS);
                CSS.supports = (...args) => args[0] !== 'interpolate-size: allow-keywords' && supports(...args);""")
            def legacy_styles(route):
                response = route.fetch()
                css = response.text().replace('(interpolate-size: allow-keywords)', '(unknown-property: unsupported)')
                route.fulfill(response=response, body=css)
            page.route('**/motion.css*', legacy_styles)
            page.goto(self.live_server_url + '/pricing/')
            details = page.locator('#align-card details')
            summary = details.locator('summary')
            closed = details.bounding_box()['height']
            summary.focus()
            summary.press('Enter')
            page.wait_for_function("document.querySelector('#align-card details').offsetHeight > " + str(closed + 2))
            summary.press('Space')
            expect(details).not_to_have_attribute('open', '')
            expect(summary).to_be_focused()
            self.assertAlmostEqual(details.bounding_box()['height'], closed, delta=1)
            summary.click()
            page.wait_for_function("!document.querySelector('#align-card details').getAnimations().length")
            self.assertGreater(details.bounding_box()['height'], closed)
            page.emulate_media(reduced_motion='reduce')
            summary.press('Space')
            expect(details).not_to_have_attribute('open', '')
            browser.close()

    def test_public_package_handoff_and_preview(self):
        user = get_user_model().objects.create_user('chooser', 'chooser@example.test', 'fixture-password')
        owner = get_user_model().objects.create_superuser('preview', 'preview@example.test', 'fixture-password')
        offer = PackageVersion.objects.create(name='Solo', mode='fixed', price=110, bundle_size=1)
        profit = PackageVersion.objects.create(name='Align', mode='fixed', billing_type='profit_share',
                                      price=18, bundle_size=4, share_percent=20, minimum_profit=10)
        PackageVersion.objects.create(name='Duo', mode='fixed', price=150, bundle_size=2)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            for path in ('/', '/pricing/'):
                page.goto(self.live_server_url + path)
                for width in (390, 768, 1440):
                    page.set_viewport_size({'width':width, 'height':900})
                    card = page.locator('.pkgs > #align-card')
                    expect(card.get_by_role('link', name='Choose package')).to_be_visible()
                    expect(card).to_contain_text('Profit-sharing package')
                    expect(page.get_by_role('link', name='Choose Solo')).to_be_visible()
                    expect(page.get_by_role('link', name='Enterprise enquiry')).to_be_visible()
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width+1)
                    if path == '/pricing/' and width == 1440:
                        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/packages-preview'
                        folder.mkdir(parents=True, exist_ok=True)
                        page.locator('.pkgs').screenshot(path=str(folder / 'public-profit-sharing.png'), animations='disabled')
            page.locator('#align-card').get_by_role('link', name='Choose package').click()
            page.get_by_role('link', name='Create an account').click()
            expect(page.locator('[name=billing_selection]')).to_have_count(0)
            page.get_by_role('main').get_by_role('link', name='Sign in', exact=True).click()
            def login(email):
                page.get_by_label('Email', exact=True).fill(email)
                page.get_by_label('Password', exact=True).fill('fixture-password')
                page.get_by_role('button', name='Sign in', exact=True).click()
            login(user.email)
            expect(page.locator('.package-card.highlighted')).to_contain_text('Align')
            folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/packages-preview'
            folder.mkdir(parents=True, exist_ok=True)
            for width, height in ((1440, 960), (390, 844)):
                page.set_viewport_size({'width': width, 'height': height})
                expect(page.locator('.package-cards > #align-card').get_by_role('button', name='Choose package')).to_be_enabled()
                expect(page.locator('.offers-hero')).to_be_visible()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                page.screenshot(path=str(folder / f'customer-packages-{width}.png'), animations='disabled')
            self.assertFalse(self.db(lambda: Subscription.objects.filter(owner=user).exists()))
            page.goto(self.live_server_url + '/accounts/new/')
            expect(page.get_by_role('alert')).to_contain_text('Choose a package')
            page.locator('#align-card').get_by_role('button', name='Choose package').click()
            self.assertEqual(self.db(lambda: Subscription.objects.get(owner=user).package_id), profit.pk)
            self.assertIsNone(self.db(lambda: Invoice.objects.get(subscription__owner=user).paid_at))
            expect(page.get_by_label('Invoice summary')).to_contain_text('Align')
            page.get_by_role('link', name='Back to packages').click()
            page.get_by_role('button', name='Sign out').click()
            page.goto(self.live_server_url + '/login/')
            login(owner.email)
            page.goto(self.live_server_url + '/packages/')
            page.get_by_role('link', name='Customer preview').click()
            expect(page.get_by_role('button', name='Choose Solo')).to_be_disabled()
            expect(page.get_by_role('button', name='Choose package')).to_be_disabled()
            self.assertFalse(self.db(lambda: Subscription.objects.filter(owner=owner).exists()))
            browser.close()

    def test_smaller_paid_package_choose_release_and_replace(self):
        from unittest.mock import patch
        from trading.models import TradingAccount
        from operations.models import AccountRuntimeControl
        from .commercial import choose_plan
        from .services import settle_verified_invoice
        user = get_user_model().objects.create_user('selector', 'selector@example.test', 'fixture-password')
        tier = PackageVersion.objects.create(name='Two live', mode='fixed', bundle_size=2, price=150)
        accounts = [TradingAccount.objects.create(owner=user, label=f'Live {i}', environment='live',
                    broker='Exness', server='Exness-Real', masked_login='***0') for i in range(4)]
        invoice = choose_plan(user, tier.pk).invoices.get()
        settle_verified_invoice(invoice.pk, 'browser-receipt', invoice.amount, invoice.currency, timezone.now())
        def simulated_worker(actor, account_id, enabled):
            AccountRuntimeControl.objects.update_or_create(account_id=account_id,
                defaults={'desired':'running' if enabled else 'stopped'})
        with patch('operations.automation._set_automation', side_effect=simulated_worker), sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width':390, 'height':844})
            page.goto(self.live_server_url+'/login/')
            page.get_by_label('Email', exact=True).fill(user.email)
            page.get_by_label('Password', exact=True).fill('fixture-password')
            page.get_by_role('button', name='Sign in', exact=True).click()
            page.goto(self.live_server_url+'/billing/')
            page.get_by_role('link', name='Choose trading accounts').click()
            cards = [page.locator('.broker-card').filter(has=page.get_by_role('heading', name=a.label)) for a in accounts]
            for card in cards[:2]:
                card.get_by_role('button', name='Activate trading', exact=True).click()
                expect(card.get_by_role('button', name='Disable automation')).to_be_visible()
            expect(cards[2].get_by_role('button', name='Activate trading')).to_be_disabled()
            self.assertTrue(cards[2].locator('[data-slot-actions]').first.evaluate('(element) => element.inert'))
            cards[0].get_by_role('button', name='Disable automation').click()
            expect(cards[2].get_by_role('button', name='Activate trading')).to_be_enabled()
            cards[2].get_by_role('button', name='Activate trading').click()
            expect(cards[2].get_by_role('button', name='Disable automation')).to_be_visible()
            browser.close()

    def test_renew_or_choose_another_package_from_accounts(self):
        customer = get_user_model().objects.create_user('monthly-member', 'expiry@example.test', 'fixture-password')
        package = PackageVersion.objects.create(name='Solo', mode='fixed', price=110, bundle_size=1)
        PackageVersion.objects.create(name='Duo', mode='fixed', price=150, bundle_size=2)
        sub = Subscription.objects.create(owner=customer, package=package, paid_through=timezone.now()+timedelta(hours=12))
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={'width':390, 'height':900})
            page.goto(self.live_server_url+'/login/')
            page.get_by_label('Email', exact=True).fill(customer.email)
            page.get_by_label('Password', exact=True).fill('fixture-password')
            page.get_by_role('button', name='Sign in', exact=True).click()
            expect(page.get_by_role('heading', name='Overview', exact=True)).to_be_visible()
            page.goto(self.live_server_url+'/accounts/')
            notice = page.get_by_label('Subscription notice')
            expect(notice).to_contain_text('Monthly subscription ending soon')
            notice.get_by_role('link', name='Choose another package').click()
            expect(page.get_by_role('button', name='Upgrade to Duo')).to_be_visible()
            page.go_back()
            notice.get_by_role('link', name='Renew package').click()
            expect(page.locator('.billing-summary')).to_contain_text('expires in 1 day')
            page.locator('.billing-summary').get_by_role('button', name='Renew package').click()
            expect(page.get_by_role('heading', name='Payment checkout')).to_be_visible()
            self.assertEqual(self.db(lambda: sub.invoices.count()), 1)
            browser.close()

    def test_trial_offer_selection_and_sales_inbox(self):
        from .models import SalesEnquiry
        users = get_user_model().objects
        owner = users.create_superuser('sales-owner', 'sales@example.test', 'fixture-password')
        customer = users.create_user('trial-member', 'trial@example.test', 'fixture-password')
        small = PackageVersion.objects.create(name='Four accounts', mode='fixed', price=200, bundle_size=4)
        large = PackageVersion.objects.create(name='Six accounts', mode='fixed', price=250, bundle_size=6)
        PackageVersion.objects.create(name='Lifetime', mode='bundle', price=18, billing_type='profit_share')
        now = timezone.now()
        sub = Subscription.objects.create(owner=customer, package=small, trial_start=now, trial_end=now+timedelta(days=1))
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={'width':390,'height':900})
            def login(email):
                page.goto(self.live_server_url+'/login/')
                page.get_by_label('Email', exact=True).fill(email)
                page.get_by_label('Password', exact=True).fill('fixture-password')
                page.get_by_role('button', name='Sign in', exact=True).click()
                expect(page.get_by_role('heading', name='Overview' if email == owner.email else 'Choose a package', exact=True)).to_be_visible()
            login(customer.email)
            for width, expired in [(390,False),(768,True),(1440,True)]:
                if expired:
                    self.db(lambda: Subscription.objects.filter(pk=sub.pk).update(
                        trial_start=now-timedelta(days=8), trial_end=now-timedelta(days=1)))
                page.set_viewport_size({'width':width,'height':900})
                page.goto(self.live_server_url+'/overview/')
                page.get_by_role('link', name='Choose a package', exact=True).first.click()
                expect(page.get_by_role('button', name='Choose package')).to_be_visible()
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            page.goto(self.live_server_url + '/billing/')
            page.get_by_role('link', name='Contact sales').click()
            page.get_by_label('Accounts needed').fill('21')
            page.get_by_label('What do you need?').fill('Request 21 accounts')
            page.get_by_role('button', name='Send enquiry').click()
            expect(page.get_by_role('status')).to_contain_text('awaiting review')
            page.goto(self.live_server_url+'/billing/offers/')
            page.get_by_text('Filter by account count', exact=True).click()
            page.get_by_label('Accounts needed').fill('5')
            page.get_by_role('button', name='Show eligible packages').click()
            expect(page.get_by_role('button', name='Choose Four accounts')).to_have_count(0)
            page.get_by_role('button', name='Choose Six accounts').click()
            expect(page.get_by_role('link', name='Back to invoice')).to_be_visible()
            self.assertEqual(self.db(lambda: sub.package_changes.get().invoice.amount), 250)
            page.get_by_role('link', name='Back to packages').click()
            page.get_by_role('button', name='Sign out').click()
            login(owner.email)
            page.goto(self.live_server_url+'/packages/')
            page.get_by_role('link', name='Sales enquiries').click()
            expect(page.locator('main')).to_contain_text(customer.email)
            page.get_by_role('button', name='Mark reviewed').click()
            self.assertEqual(self.db(lambda: SalesEnquiry.objects.filter(reviewed_at__isnull=False).count()), 1)
            browser.close()

    def test_customer_renews_directly_at_checkout(self):
        customer=get_user_model().objects.create_user('renew-member','renew@example.test','fixture-password')
        package=PackageVersion.objects.create(name='Monthly',mode='bundle',bundle_size=1,price=100,currency='USD')
        sub=Subscription.objects.create(owner=customer,package=package,slots=1,paid_through=timezone.now()-timedelta(days=2))
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(viewport={'width':390,'height':900})
            page.goto(self.live_server_url+'/login/')
            page.get_by_label('Email',exact=True).fill(customer.email)
            page.get_by_label('Password',exact=True).fill('fixture-password')
            page.get_by_role('button',name='Sign in',exact=True).click()
            expect(page.get_by_role('heading',name='Choose a package',exact=True)).to_be_visible()
            page.goto(self.live_server_url+'/billing/')
            page.locator('.billing-summary').get_by_role('button',name='Renew package',exact=True).click()
            expect(page.get_by_role('heading',name='Payment checkout',exact=True)).to_be_visible()
            self.assertEqual(self.db(lambda:Invoice.objects.filter(subscription=sub).count()),1)
            browser.close()

    @override_settings(NOWPAYMENTS_ENABLED=False)
    def test_gateway_independent_daily_bills_and_payment_restoration(self):
        from trading.models import TradingAccount
        from operations.models import AccountRuntimeControl
        from .presentation import billing_summary
        U=get_user_model()
        root=U.objects.create_superuser('bill-admin','admin@example.test','fixture-password')
        customer=U.objects.create_user('bill-member','member@example.test','fixture-password')
        package=PackageVersion.objects.create(name='Profit membership',mode='bundle',bundle_size=3,
            billing_type='profit_share',price=100,currency='USD')
        now=timezone.now()
        sub=Subscription.objects.create(owner=customer,package=package,slots=3,profit_started_at=now-timedelta(days=6))
        for i in range(3):
            account=TradingAccount.objects.create(owner=customer,label=f'Test account {i+1}',broker='Fixture',masked_login=f'***{i}')
            AccountRuntimeControl.objects.create(account=account,desired='running' if i<2 else 'stopped')
        bills=[]
        for days in (3,2):
            start=(now-timedelta(days=days)).replace(hour=0,minute=0,second=0,microsecond=0)
            end=start+timedelta(days=1)
            bill=Invoice.objects.create(subscription=sub,kind='profit',period_start=start,period_end=end,
                access_end=end,maximum_access_end=end,due_at=end+timedelta(hours=6),amount=10,currency='USD')
            bills.append(bill)
        day=DailyProfit.objects.create(subscription=sub,day=bills[0].period_start.date(),status='ready',net=50,
            rate=20,threshold=10,currency='USD',invoice=bills[0],explanation='Isolated browser fixture.',
            evidence=[dict(account=str(account.pk), position=f'TEST-{i:02}', net='2.50',
                           closed_at=bills[0].period_start.isoformat()) for i in range(20)])
        folder=Path(__file__).resolve().parents[2]/'data/product_platform/browser/billing-access-20261116'
        folder.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page();page.emulate_media(reduced_motion='reduce')
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            def go(path):page.goto(self.live_server_url+path)
            def login(user):
                go('/login/');page.get_by_label('Email',exact=True).fill(user.email)
                page.get_by_label('Password',exact=True).fill('fixture-password')
                page.get_by_role('button',name='Sign in',exact=True).click()
                page.wait_for_url(lambda url: url.endswith(('/overview/', '/billing/offers/')))
            login(customer)
            for path,label in [('/overview/','overview'),('/billing/','bills'),
                               (f'/billing/invoices/{bills[0].pk}/','invoice'),(f'/billing/days/{day.pk}/','day')]:
                go(path)
                for width in (1440,820,390):
                    page.set_viewport_size({'width':width,'height':1000})
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width+1)
                    if label == 'invoice':
                        ink = page.locator('.invoice-total strong').first.evaluate('el => getComputedStyle(el).color')
                        self.assertEqual(ink, 'rgb(241, 238, 219)')
                    if label=='overview':
                        notice=page.locator('.overview-access').first
                        self.assertEqual(notice.evaluate('el => getComputedStyle(el).display'),'grid')
                        title=notice.locator('strong').bounding_box();message=notice.locator('small').first.bounding_box()
                        self.assertGreaterEqual(message['y'],title['y']+title['height'])
                    page.screenshot(path=str(folder/f'{label}-{width}.png'),full_page=True,animations='disabled')
            page.set_viewport_size({'width':1440,'height':1000});go('/overview/')
            expect(page.get_by_role('status').filter(has_text='Daily profit payment overdue')).to_be_visible()
            page.locator('.header-pay').click()
            page.wait_for_url(f'**/billing/invoices/{bills[0].pk}/crypto/')
            page.get_by_role('link',name='Back to invoice').click()
            page.get_by_role('link',name='View included trades (20)').click()
            trades = page.locator('#invoice-trades')
            expect(trades).to_contain_text('TEST-09')
            expect(trades).not_to_contain_text('TEST-10')
            trades.get_by_role('link',name='Next',exact=True).click()
            expect(trades).to_contain_text('TEST-19')
            expect(trades).not_to_contain_text('TEST-09')
            page.get_by_role('button',name='Continue to secure payment').click()
            page.get_by_role('dialog', name='Verify your Exness partner link').get_by_role(
                'button', name='Skip for now and continue to payment').click()
            expect(page.get_by_role('heading', name='Online checkout is unavailable')).to_be_visible()
            expect(page.locator('#crypto-checkout')).to_contain_text(str(bills[0].pk))
            expect(page.locator('#crypto-checkout form')).to_have_count(0)
            page.evaluate('window.print = () => {window.invoicePrintRequested = true}')
            page.get_by_role('button', name='Print invoice').click()
            self.assertTrue(page.evaluate('window.invoicePrintRequested'))
            page.emulate_media(media='print')
            expect(page.locator('.checkout-method')).to_be_hidden()
            expect(page.locator('.invoice-ledger')).to_be_visible()
            page.emulate_media(media='screen')
            for width in (1440, 768, 390):
                page.set_viewport_size({'width':width,'height':900})
                expect(page.get_by_label('Invoice summary')).to_contain_text('USD 10.00')
                expect(page.locator('.checkout-identifiers')).to_contain_text(customer.email)
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                page.screenshot(path=str(folder/f'payment-invoice-{width}.png'), full_page=True, animations='disabled')
            page.get_by_role('button', name='View invoice').click()
            page.get_by_role('link',name='Back to invoice').click()
            expect(page.get_by_role('link',name='Record verified payment')).to_have_count(0)
            page.get_by_role('button',name='Sign out',exact=True).click();login(root)
            for idx,bill in enumerate(bills):
                go(f'/billing/invoices/{bill.pk}/')
                page.get_by_role('link',name='Record verified payment',exact=True).click()
                page.evaluate('window.paymentPageMarker=77')
                page.get_by_label('Actual payment time (UTC)').fill((timezone.now()-timedelta(minutes=1)).strftime('%Y-%m-%dT%H:%M'))
                page.get_by_label('Method',exact=False).select_option('bank')
                page.get_by_label('Unique payment reference').fill(f'fixture-daily-{idx}')
                page.get_by_label('I verified that this payment was received.').check()
                page.get_by_role('button',name='Record verified payment').click()
                expect(page.locator('[data-billing-feedback]')).to_contain_text('Invoice paid')
                self.assertEqual(page.evaluate('window.paymentPageMarker'),77)
                self.assertEqual(self.db(lambda:billing_summary(customer)['blocked']),idx==0)
            page.get_by_role('button',name='Sign out',exact=True).click();login(customer)
            expect(page.locator('.billing-access-banner')).to_have_count(0)
            expect(page.locator('.header-pay')).to_have_count(0)
            go('/billing/')
            expect(page.get_by_role('heading',name='Subscription active',exact=True)).to_be_visible()
            self.assertEqual(self.db(lambda:AccountRuntimeControl.objects.filter(account__owner=customer,desired='stopped').count()),1)
            self.assertEqual(errors,[])
            browser.close()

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
                expect(page.get_by_role('heading',name='Overview' if email==root.email else 'Choose a package',exact=True)).to_be_visible()
            login(root.email);go('/packages/settings/')
            page.evaluate('window.billingMarker=83')
            page.get_by_label('Default trial days').fill('12')
            page.get_by_label('Maximum trading accounts per trial').fill('2')
            page.get_by_role('button',name='Save trial settings').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Trial settings saved')
            self.assertEqual(page.evaluate('window.billingMarker'),83)
            self.assertEqual(self.db(lambda:BillingPolicy.objects.get(pk=1).trial_days),12)
            expect(page.get_by_label('Current settings')).to_contain_text('2 trading accounts per trial')
            go('/packages/profit-sharing/')
            page.get_by_label('Package name').fill('Lifetime profit')
            page.get_by_label('One-time joining fee').fill('50')
            page.get_by_label('Currency',exact=False).select_option('USD')
            page.get_by_label('Account limit').fill('4')
            page.get_by_role('button',name='Save profit-sharing package').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Package saved')
            for width in (1440,768,390):
                page.set_viewport_size({'width':width,'height':960})
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(self.folder/f'settings-{width}.png'),full_page=True,animations='disabled')
            page.set_viewport_size({'width':1440,'height':960})
            page.get_by_role('button',name='Sign out',exact=True).click();login(customer.email)
            page.get_by_role('button',name='Request free trial').click()
            page.wait_for_url('**/billing/')
            expect(page.get_by_role('heading', name='Free trial · Pending approval')).to_be_visible()
            from tests.trial_fixtures import trial_host
            self.db(lambda:trial_host(root))
            page.get_by_role('button',name='Sign out',exact=True).click();login(root.email)
            go('/users/free-trials/')
            page.evaluate('window.trialMarker=91')
            page.set_viewport_size({'width':390,'height':850})
            page.get_by_role('button',name='Review',exact=True).click()
            expect(page.get_by_label('Assign server')).to_be_visible()
            # Simulate the server going offline after the availability preview loaded.
            expect(page.get_by_role('button',name='Approve & auto-assign')).to_be_enabled()
            from operations.models import WorkerHost
            self.db(lambda:WorkerHost.objects.filter(name=settings.LOCAL_MT5_NODE).update(draining=True))
            page.get_by_role('button',name='Approve & auto-assign').click()
            expect(page.locator('dialog [data-result]')).to_contain_text('still pending')
            self.assertEqual(page.evaluate('window.trialMarker'),91)
            self.db(lambda:WorkerHost.objects.filter(name=settings.LOCAL_MT5_NODE).update(draining=False))
            page.set_viewport_size({'width':1440,'height':960})
            page.get_by_role('button',name='Approve & auto-assign').click()
            expect(page.locator('dialog [data-result]')).to_contain_text('2 slots reserved on')
            self.assertEqual(page.evaluate('window.trialMarker'),91)
            page.get_by_role('button',name='Close',exact=True).click()
            page.get_by_role('button',name='Sign out',exact=True).click();login(customer.email)
            go('/billing/')
            expect(page.get_by_role('heading',name='My billing',exact=True)).to_be_visible()
            expect(page.locator('main')).to_contain_text('Your trial covers 2 trading accounts')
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
