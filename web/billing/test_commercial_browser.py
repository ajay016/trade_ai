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
                                        capabilities={'broker_trading_allowed': False})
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
                expect(notice).to_contain_text('Broker trading permission required')
                expect(notice.get_by_role('link', name='View connection')).to_be_visible()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width+1)
            self.db(lambda: BrokerEnrollment.objects.filter(account=account).update(capabilities={'broker_trading_allowed':True}))
            page.reload()
            expect(notice).to_contain_text('Automatic activation pending')
            browser.close()

    def test_public_package_handoff_and_preview(self):
        user = get_user_model().objects.create_user('chooser', 'chooser@example.test', 'fixture-password')
        owner = get_user_model().objects.create_superuser('preview', 'preview@example.test', 'fixture-password')
        offer = PackageVersion.objects.create(name='Solo', mode='fixed', price=110, bundle_size=1)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            for path in ('/', '/pricing/'):
                page.goto(self.live_server_url + path)
                for width in (390, 768, 1440):
                    page.set_viewport_size({'width':width, 'height':900})
                    expect(page.get_by_role('link', name='Choose Solo')).to_be_visible()
                    expect(page.get_by_role('link', name='Contact sales')).to_be_visible()
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width+1)
            page.get_by_role('link', name='Choose Solo').click()
            page.get_by_role('link', name='Create an account').click()
            expect(page.locator('[name=billing_selection]')).to_have_count(0)
            page.get_by_role('link', name='Sign in', exact=True).click()
            def login(email):
                page.get_by_label('Email', exact=True).fill(email)
                page.get_by_label('Password', exact=True).fill('fixture-password')
                page.get_by_role('button', name='Sign in', exact=True).click()
            login(user.email)
            expect(page.locator('.package-card.highlighted')).to_contain_text('Solo')
            self.assertFalse(self.db(lambda: Subscription.objects.filter(owner=user).exists()))
            page.goto(self.live_server_url + '/accounts/new/')
            expect(page.get_by_role('alert')).to_contain_text('Choose a package')
            page.get_by_role('button', name='Confirm Solo').click()
            self.assertIsNone(self.db(lambda: Invoice.objects.get(subscription__owner=user).paid_at))
            page.get_by_role('button', name='Sign out').click()
            page.goto(self.live_server_url + '/login/')
            login(owner.email)
            page.goto(self.live_server_url + '/packages/')
            page.get_by_role('link', name='Customer preview').click()
            expect(page.get_by_role('button', name='Confirm Solo')).to_be_disabled()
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
            expect(page.get_by_role('button', name='Confirm Duo')).to_be_visible()
            page.go_back()
            notice.get_by_role('button', name='Renew package').click()
            expect(page.get_by_role('heading', name='Monthly subscription bill')).to_be_visible()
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
                expect(page.get_by_role('button', name='Confirm Lifetime')).to_be_visible()
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            page.get_by_role('link', name='Contact sales').click()
            page.get_by_label('Accounts needed').fill('21')
            page.get_by_label('What do you need?').fill('Request 21 accounts')
            page.get_by_role('button', name='Send enquiry').click()
            expect(page.get_by_role('status')).to_contain_text('awaiting review')
            page.goto(self.live_server_url+'/billing/offers/')
            page.get_by_label('Accounts needed').fill('5')
            page.get_by_role('button', name='Show eligible packages').click()
            expect(page.get_by_role('button', name='Confirm Four accounts')).to_have_count(0)
            page.get_by_role('button', name='Confirm Six accounts').click()
            expect(page.get_by_role('link', name='Pay package change')).to_be_visible()
            self.assertEqual(self.db(lambda: sub.package_changes.get().invoice.amount), 250)
            page.get_by_role('button', name='Sign out').click()
            login(owner.email)
            page.goto(self.live_server_url+'/packages/')
            page.get_by_role('link', name='Sales enquiries').click()
            expect(page.locator('main')).to_contain_text(customer.email)
            page.get_by_role('button', name='Mark reviewed').click()
            self.assertEqual(self.db(lambda: SalesEnquiry.objects.filter(reviewed_at__isnull=False).count()), 1)
            browser.close()

    def test_customer_prepares_missing_renewal_without_page_reload(self):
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
            page.goto(self.live_server_url+'/billing/');page.evaluate('window.renewalMarker=99')
            page.get_by_role('button',name='Prepare renewal bill',exact=True).click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Renewal bill prepared')
            self.assertEqual(page.evaluate('window.renewalMarker'),99)
            expect(page.get_by_role('button',name='Prepare renewal bill',exact=True)).to_have_count(0)
            self.assertEqual(self.db(lambda:Invoice.objects.filter(subscription=sub).count()),1)
            page.locator('.billing-summary').get_by_role('link',name='Pay now',exact=True).click()
            expect(page.get_by_role('heading',name='Monthly subscription bill',exact=True)).to_be_visible()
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
                    if label=='overview':
                        notice=page.locator('.overview-access').first
                        self.assertEqual(notice.evaluate('el => getComputedStyle(el).display'),'grid')
                        title=notice.locator('strong').bounding_box();message=notice.locator('small').first.bounding_box()
                        self.assertGreaterEqual(message['y'],title['y']+title['height'])
                    page.screenshot(path=str(folder/f'{label}-{width}.png'),full_page=True,animations='disabled')
            page.set_viewport_size({'width':1440,'height':1000});go('/overview/')
            expect(page.get_by_role('status').filter(has_text='Daily profit payment overdue')).to_be_visible()
            page.locator('.header-pay').click();page.wait_for_url(f'**/billing/invoices/{bills[0].pk}/')
            page.locator('.header-pay').click()
            page.wait_for_url('**/#pay-this-bill')
            expect(page.locator('#pay-this-bill')).to_be_in_viewport()
            page.get_by_role('link',name='View included trades (20)').click()
            trades = page.locator('#invoice-trades')
            expect(trades).to_contain_text('TEST-09')
            expect(trades).not_to_contain_text('TEST-10')
            trades.get_by_role('link',name='Next',exact=True).click()
            expect(trades).to_contain_text('TEST-19')
            expect(trades).not_to_contain_text('TEST-09')
            expect(page.get_by_text('Online payment is not enabled yet',exact=True)).to_be_visible()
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
            page.get_by_role('button',name='Save trial settings').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Trial settings saved')
            self.assertEqual(page.evaluate('window.billingMarker'),83)
            self.assertEqual(self.db(lambda:BillingPolicy.objects.get(pk=1).trial_days),12)
            go('/packages/profit-sharing/')
            page.get_by_label('Package name').fill('Lifetime profit')
            page.get_by_label('Version',exact=False).fill('1')
            page.get_by_label('One-time joining fee').fill('50')
            page.get_by_label('Currency',exact=False).fill('USD')
            page.get_by_label('Account limit').fill('4')
            page.get_by_role('button',name='Publish profit-sharing package').click()
            expect(page.locator('[data-billing-feedback]')).to_contain_text('Package version published')
            for width in (1440,768,390):
                page.set_viewport_size({'width':width,'height':960})
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(self.folder/f'settings-{width}.png'),full_page=True,animations='disabled')
            page.set_viewport_size({'width':1440,'height':960})
            page.get_by_role('button',name='Sign out',exact=True).click();login(customer.email)
            page.get_by_role('button',name='Start free trial').click()
            page.wait_for_url('**/accounts/')
            go('/billing/')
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
