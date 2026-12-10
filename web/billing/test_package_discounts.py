from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from playwright.sync_api import expect, sync_playwright

from .commercial import choose_plan, revise_package
from .models import PackageVersion
from .services import issue_invoice, settle_verified_invoice
from .transitions import request_change


class DiscountTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 1, tzinfo=timezone.utc)
        self.customer = get_user_model().objects.create_user('buyer', 'buyer@example.test')
        self.owner = get_user_model().objects.create_superuser('owner', 'owner@example.test')
        self.package = PackageVersion.objects.create(name='Solo', mode='fixed', price=100,
            discount_reason='black_friday', discount_percent=25, discount_end=date(2026,11,30))

    def test_expiry_extension_and_prepaid_invoice_keep_their_quoted_prices(self):
        plan = self.package
        december = self.now + timedelta(days=30)
        self.assertEqual(plan.cost(1, december-timedelta(microseconds=1)), 75)
        self.assertEqual(plan.cost(1, december), 100)
        sub = choose_plan(self.customer, plan.pk, at=self.now)
        first = sub.invoices.get()
        self.assertEqual(first.amount, 75)
        settle_verified_invoice(first.pk, 'fixture', first.amount, first.currency, self.now)
        upcoming = issue_invoice(sub.pk, at=self.now+timedelta(days=22))
        self.assertEqual(upcoming.amount, 100)
        self.assertIsNone(upcoming.discount_terms)
        revise_package(self.owner, plan.pk, {'discount_end':date(2026,12,31),'discount_percent':Decimal('40')})
        plan.refresh_from_db()
        self.assertEqual(plan.cost(1, december), 60)
        self.assertEqual(issue_invoice(sub.pk, at=december).pk, upcoming.pk)
        first.refresh_from_db()
        self.assertEqual(first.discount_terms['saving'], '25.00')
        self.assertEqual(first.discount_terms['ends'], '2026-11-30')

    def test_upgrade_prorates_discounted_target_and_actual_payment(self):
        sub = choose_plan(self.customer, self.package.pk, at=self.now)
        invoice = sub.invoices.get()
        settle_verified_invoice(invoice.pk, 'fixture', invoice.amount, invoice.currency, self.now)
        target = PackageVersion.objects.create(name='Duo', mode='fixed', bundle_size=2, price=200,
            discount_reason='new_year', discount_percent=20, discount_end=date(2026,11,30))
        change = request_change(self.customer, sub.pk, target.pk, at=self.now+timedelta(days=15))
        bill = change.invoice
        self.assertEqual(bill.amount, Decimal('42.50'))
        self.assertEqual(Decimal(bill.upgrade_terms['credit']), Decimal('37.50'))
        self.assertEqual(Decimal(bill.upgrade_terms['charge']), 80)
        self.assertEqual(bill.discount_terms['total'], '160.00')

    def test_bundle_rounding_and_validation(self):
        plan = PackageVersion.objects.create(name='Bundle', mode='bundle', bundle_size=2, price='9.99',
            discount_reason='christmas', discount_percent=50, discount_end=date(2026,11,30))
        self.assertEqual(plan.cost(3,self.now), Decimal('10.00'))
        self.assertEqual(plan.discount(3,self.now)['saving'], '9.98')
        for values in ({'discount_percent':101}, {'discount_reason':'unknown'}, {'discount_end':None}):
            with self.assertRaises(ValidationError):
                revise_package(self.owner, plan.pk, values)

    def test_higher_tier_discount_can_cover_the_whole_prorated_balance(self):
        sub = choose_plan(self.customer, self.package.pk, at=self.now)
        first = sub.invoices.get()
        settle_verified_invoice(first.pk, 'fixture', first.amount, first.currency, self.now)
        target = PackageVersion.objects.create(name='Duo', mode='fixed', bundle_size=2, price=200,
            discount_reason='anniversary', discount_percent=75, discount_end=date(2026,11,30))
        change = request_change(self.customer, sub.pk, target.pk, at=self.now+timedelta(days=15))
        self.assertEqual(change.state, 'completed')
        self.assertEqual(change.invoice.amount, 0)
        self.assertEqual(Decimal(change.invoice.upgrade_terms['credit']), 25)
        self.assertEqual(Decimal(change.invoice.upgrade_terms['unused_credit']), Decimal('37.50'))

    def test_discounted_downgrade_and_expired_offer(self):
        sub = choose_plan(self.customer, self.package.pk, at=self.now)
        first = sub.invoices.get()
        settle_verified_invoice(first.pk, 'fixture', first.amount, first.currency, self.now)
        target = PackageVersion.objects.create(name='Starter', mode='fixed', price=50,
            discount_reason='christmas', discount_percent=10, discount_end=date(2026,12,1))
        change = request_change(self.customer, sub.pk, target.pk, at=self.now+timedelta(days=10))
        invoice = change.invoice
        self.assertEqual(invoice.period_start.date(), date(2026,12,1))
        self.assertEqual(invoice.amount, 45)
        revise_package(self.owner, target.pk, {'discount_end':date(2026,11,30)})
        settle_verified_invoice(invoice.pk, 'fixture-downgrade', invoice.amount, invoice.currency,
                                self.now+timedelta(days=11))
        change.refresh_from_db()
        sub.refresh_from_db()
        self.assertEqual(change.state, 'scheduled')
        self.assertEqual(sub.package_id, self.package.pk)
        self.assertEqual(target.cost(1, self.now+timedelta(days=31)), 50)

    @override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
    def test_receipt_and_checkout_keep_festival_and_saving_after_removal(self):
        sub = choose_plan(self.customer, self.package.pk, at=self.now)
        invoice = sub.invoices.get()
        revise_package(self.owner, self.package.pk,
                       {'discount_percent':None, 'discount_reason':'', 'discount_end':None})
        self.client.force_login(self.customer)
        for suffix in ('', 'crypto/'):
            response = self.client.get(f'/billing/invoices/{invoice.pk}/{suffix}')
            self.assertContains(response, 'Black Friday')
            self.assertContains(response, '25% off')
            self.assertContains(response, '75.00')
            self.assertContains(response, '100.00')

    def test_waived_joining_fee_retains_daily_terms(self):
        plan = PackageVersion.objects.create(name='Align', billing_type='profit_share', mode='bundle',
            price=19, share_percent=30, minimum_profit=10, discount_reason='other',
            discount_percent=100, discount_end=date(2026,11,30))
        sub = choose_plan(self.customer, plan.pk, at=self.now)
        bill = sub.invoices.get()
        self.assertEqual((bill.amount, bill.paid_at), (0, self.now))
        self.assertEqual(issue_invoice(sub.pk, at=self.now).pk, bill.pk)
        self.assertEqual(plan.share_percent, 30)


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class DiscountCardTests(StaticLiveServerTestCase):
    def test_owner_edits_offer_and_all_catalogues_render_the_same_price(self):
        owner = get_user_model().objects.create_superuser('owner', 'owner@example.test')
        self.client.force_login(owner)
        today = datetime.now(timezone.utc).date()
        end = date(today.year, 11, 30)
        if end < today:
            end = end.replace(year=end.year + 1)
        response = self.client.post('/actions/package/', {
            'name':'Solo','price':'99.00','currency':'USD','version':1,'bundle_size':1,'mode':'fixed',
            'discount_percent':'10','discount_reason':'halloween','discount_end':end.isoformat(),
        })
        self.assertEqual(response.status_code, 302)
        plan = PackageVersion.objects.get(name='Solo')
        self.assertEqual(plan.effective_price, Decimal('89.10'))
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='reduce')
            page.context.add_cookies([{'name':'sessionid','value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            page.goto(f'{self.live_server_url}/packages/{plan.pk}/edit/')
            page.get_by_label('Discount (%)',exact=True).fill('25')
            expect(page.locator('[data-discount-preview] strong')).to_have_text('USD 74.25')
            occasion = page.locator('label').filter(has=page.locator('select[name=discount_reason]'))
            occasion.get_by_role('combobox').click()
            page.get_by_role('option',name='Black Friday').click()
            page.get_by_label('Last discount day (UTC)').fill(end.isoformat())
            page.get_by_role('button',name='Save revised package').click()
            page.wait_for_url(self.live_server_url+'/packages/')
            for path in ('/', '/pricing/', '/billing/offers/'):
                page.goto(self.live_server_url+path)
                price = page.locator('[data-occasion="black_friday"]')
                for width in (390,1440):
                    page.set_viewport_size({'width':width,'height':900})
                    expect(price.locator('.th-was')).to_contain_text('99.00')
                    expect(price.locator('.th-amt')).to_contain_text('74.25')
                    expect(price.locator('.th-cents')).to_have_text('.25')
                    expect(price.locator('.th-off')).to_have_text('−25%')
                    self.assertTrue(price.evaluate('el => el.scrollWidth <= el.clientWidth+1'))
                    if path == '/pricing/':
                        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/package-discounts'
                        folder.mkdir(parents=True, exist_ok=True)
                        price.locator('xpath=ancestor::article[1]').screenshot(path=folder / f'black-friday-{width}.png')
            browser.close()

    def test_all_six_seasonal_cards_on_public_and_customer_pages(self):
        today = datetime.now(timezone.utc).date()
        plans = []
        for version, (event, _) in enumerate(PackageVersion.EVENTS, start=1):
            end = today + timedelta(days=30)
            if event in ('christmas', 'new_year'):
                end = date(today.year, 12, 25) if event == 'christmas' else date(today.year, 1, 3)
                if end < today:
                    end = end.replace(year=end.year + 1)
            plans.append(PackageVersion.objects.create(
                name='Align' if event == 'anniversary' else 'Solo', version=version, currency='USDT', price=99, mode='fixed',
                billing_type='profit_share' if event == 'anniversary' else 'monthly',
                discount_reason=event, discount_percent=Decimal('25.25') if event == 'other' else 25, discount_end=end))
        customer = get_user_model().objects.create_user('card-viewer', 'viewer@example.test')
        self.client.force_login(customer)
        folder = Path(__file__).resolve().parents[2] / 'data/product_platform/browser/package-discounts'
        folder.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion='reduce')
            page.context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                       'url':self.live_server_url}])
            for path in ('/', '/pricing/', '/billing/offers/'):
                page.goto(self.live_server_url + path)
                cards = page.locator('article[data-season]')
                expect(cards).to_have_count(len(plans))
                for width in (320, 390, 1440):
                    page.set_viewport_size({'width': width, 'height': 900})
                    grid = page.locator('.package-cards' if path == '/billing/offers/' else '.pkgs')
                    columns = grid.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length")
                    self.assertEqual(columns, 4 if width == 1440 else 1, (path, width))
                    expect(cards.get_by_text('Daily profit threshold', exact=True)).to_have_count(0)
                    for plan in plans:
                        card = page.locator(f'article[data-season="{plan.discount_reason}"]')
                        badge = card.locator('.th-off')
                        expect(badge).to_have_text(f'−{plan.discount_percent}%')
                        expect(card.locator('.th-amt')).to_have_text(f'USDT{plan.discounted_unit():.2f}')
                        self.assertTrue(badge.evaluate('el => el.getBoundingClientRect().right <= el.closest("article").getBoundingClientRect().right'))
                        decoration = {'christmas': '.th-sleigh', 'new_year': '.th-foil', 'black_friday': '.th-tape--a',
                                      'halloween': '.th-bat--1', 'anniversary': '.th-hero--rosette', 'other': '.th-sparkle'}
                        expect(card.locator(decoration[plan.discount_reason]).first).to_be_visible()
                        expect(card.locator('.th-name')).to_have_css('font-family', 'Fraunces, Georgia, serif')
                        expect(card.locator('.th-foot .th-btn')).to_have_css('min-height', '48px')
                        expect(card.locator('.th-hero')).to_contain_text(f'{plan.discount_percent}%')
                        expect(card.locator('.th-deal__save')).to_contain_text(
                            f'USDT {plan.price - plan.discounted_unit():.2f}')
                        self.assertTrue(card.evaluate('el => el.scrollWidth <= el.clientWidth + 1'))
                        if path == '/pricing/' and width == 1440:
                            card.screenshot(path=folder / f'implemented-{plan.discount_reason}.png')
                if path == '/billing/offers/':
                    expect(cards.first.locator('button').last).to_be_enabled()

            browser.close()

    def test_undiscounted_and_expired_card_pixels_match_the_regular_styles(self):
        PackageVersion.objects.create(name='Regular', mode='fixed', price=99)
        PackageVersion.objects.create(name='Align', billing_type='profit_share', mode='fixed', price=19,
            discount_reason='other', discount_percent=25, discount_end=date(2020, 1, 1))
        owner = get_user_model().objects.create_superuser('preview-owner', 'owner@example.test')
        self.client.force_login(owner)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(reduced_motion='reduce', java_script_enabled=False)
            context.add_cookies([{'name':'sessionid', 'value':self.client.cookies['sessionid'].value,
                                  'url':self.live_server_url}])
            # Compare two first paints. Toggling a live font stylesheet in Chromium
            # can re-rasterize text on a different layer even with identical rules.
            regular, themed = context.new_page(), context.new_page()
            regular.route('**/seasonal_cards.css*', lambda route: route.abort())
            for page in (regular, themed):
                page.route('https://fonts.googleapis.com/**', lambda route: route.abort())
            for path, grid in (('/', '.pkgs'), ('/pricing/', '.pkgs'), ('/billing/offers/', '.package-cards')):
                for page in (regular, themed):
                    page.goto(self.live_server_url + path)
                    expect(page.locator('[data-season], .th-card')).to_have_count(0)
                for theme in ('light', 'dark'):
                    screenshots = []
                    for page in (regular, themed):
                        page.evaluate("""theme => {
                            document.documentElement.dataset.theme = theme;
                            document.documentElement.dataset.panelTheme = theme === 'dark' ? 'reference' : 'jade';
                        }""", theme)
                        page.evaluate('document.fonts.ready')
                        target = page.locator(grid)
                        target.scroll_into_view_if_needed()
                        screenshots.append(target.screenshot(animations='disabled'))
                    self.assertTrue(screenshots[0] == screenshots[1], f'{path} {theme}')
            browser.close()
