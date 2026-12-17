from tests.partner_fixtures import eligible_partner_report
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from billing.adjustments import record_refund
from billing.commercial import choose_plan, payment_balance
from billing.crypto import checkout, verify_payment
from billing.customer_access import choose_free_account, end_test_period, set_membership, settle_test_checkout, trading_access
from billing.models import CustomerAccessGrant, PackageVersion, CryptoPayment
from billing.services import entitlement, issue_invoice
from operations.entry_access import subscription_access
from trading.models import TradingAccount


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
    NOWPAYMENTS_ENABLED=True,NOWPAYMENTS_ENVIRONMENT='sandbox',NOWPAYMENTS_API_KEY='fixture',
    NOWPAYMENTS_IPN_SECRET='fixture',NOWPAYMENTS_PUBLIC_URL='https://sandbox.example.test')
@eligible_partner_report
class CustomerAccessPilotTests(TestCase):
    def setUp(self):
        self.enterContext(patch('billing.nowpayments.merchant_currencies', return_value={'usdtbsc'}))
        users = get_user_model().objects
        self.admin = users.create_superuser('owner','owner@example.test')
        self.user = users.create_user('member','tester@example.test', email_verified_at=timezone.now())
        self.plan = PackageVersion.objects.create(name='Monthly',mode='fixed',bundle_size=2,price=25)
        self.url='/billing/customer-access/'

    def join(self, kind='sandbox'):
        set_membership(self.admin, kind, self.user.email.upper(), add=True)

    def open_checkout(self, invoice):
        reference = str(invoice.pk.int)[:15]
        with patch('billing.nowpayments.minimum_payment',return_value=Decimal('1')), patch('billing.nowpayments.api',
                return_value={'id':reference,'invoice_url':'https://sandbox.nowpayments.io/payment/?iid='+reference}):
            return checkout(self.user, invoice.pk,network='usdtbsc')

    def receipt(self,item,actual):
        with patch('billing.nowpayments.api',return_value={'invoice_id':item.provider_invoice_id,
            'payment_id':'201','order_id':str(item.pk),'price_amount':'25','price_currency':'usd',
            'pay_amount':'25','actually_paid':actual,'pay_currency':'usdtbsc','payment_status':'finished'}):
            return verify_payment(item.pk,'201',event_digest='2'*64)

    def test_owner_page_permissions_and_membership(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url,{'action':'add','kind':'sandbox','email':self.user.email}).status_code,403)
        options = self.url + 'sandbox/customers/'
        self.assertEqual(self.client.get(options).status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.url),'One free account')
        self.assertContains(self.client.get(self.url),'No sandbox invoices are eligible for simulated payment.')
        self.assertEqual(self.client.get(options).json()['results'], [{'id':str(self.user.public_id),'text':self.user.email}])
        for invalid in ({'email':self.user.email}, {'customer_id':self.admin.public_id}):
            self.assertEqual(self.client.post(self.url,{'action':'add','kind':'sandbox',**invalid}).status_code,400)
        for _ in range(2):
            self.assertContains(self.client.post(self.url,{'action':'add','kind':'sandbox','customer_id':self.user.public_id}),self.user.email+' added.')
        self.assertEqual(CustomerAccessGrant.objects.count(),1)
        self.assertFalse(self.client.get(options).json()['results'])
        self.assertEqual(len(self.client.get(self.url+'free/customers/').json()['results']),1)
        self.assertContains(self.client.post(self.url,{'action':'remove','kind':'sandbox','email':self.user.email}),self.user.email+' removed.')
        self.assertEqual(len(self.client.get(options).json()['results']),1)
        self.assertEqual(self.client.post(self.url,{'action':'invite','kind':'sandbox','email':self.user.email}).status_code,400)
        self.assertEqual(self.client.post(self.url,{'action':'invite','kind':'sandbox','email':'future@example.test'}).status_code,400)
        self.assertNotContains(self.client.get(self.url), 'id="invite-sandbox"')
        self.assertContains(self.client.post(self.url,{'action':'invite','kind':'free','email':'future@example.test'}),'future@example.test added.')
        with self.assertRaises(ValidationError):
            set_membership(self.admin, 'sandbox', 'future@example.test', add=True)

    def test_customer_deletion_drops_tester_and_does_not_transfer_to_new_signup(self):
        email = self.user.email
        self.join()
        set_membership(self.admin, 'sandbox', email, add=False)
        self.join()
        self.assertEqual(self.user.sandbox_memberships.count(), 2)
        self.user.delete()
        self.assertFalse(CustomerAccessGrant.objects.filter(email=email).exists())
        self.user = get_user_model().objects.create_user('replacement', email, email_verified_at=timezone.now())
        item = self.open_checkout(choose_plan(self.user, self.plan.pk).invoices.get())
        self.assertIsNone(item.tester_grant_id)
        with self.assertRaises(ValidationError):
            settle_test_checkout(item.pk, actor=self.admin)
        self.join()
        self.assertEqual(settle_test_checkout(item.pk, actor=self.admin).state, 'test_settled')

    def test_sandbox_reset_requires_local_compose_simulation_and_explicit_delete(self):
        from django.core.management import call_command, CommandError
        from io import StringIO
        from trading.models import ExnessClientClaim
        from uuid import uuid4
        item = self.open_checkout(choose_plan(self.user, self.plan.pk).invoices.get())
        self.join()
        email = self.user.email
        def reset(**kwargs):
            call_command('reset_sandbox_customer', email, stdout=StringIO(), **kwargs)
        with self.assertRaises(CommandError):
            reset(delete=True)
        with patch('billing.management.commands.reset_sandbox_customer.require_local'):
            with self.assertRaises(CommandError):
                reset(delete=True)
            settle_test_checkout(item.pk, actor=self.admin)
            claim = ExnessClientClaim.objects.create(owner=self.user, client_uid=uuid4())
            reset()
            self.assertTrue(get_user_model().objects.filter(email=email).exists())
            claim.conflicting_profiles.add(self.admin)
            with self.assertRaises(CommandError):
                reset(delete=True)
            claim.conflicting_profiles.clear()
            reset(delete=True)
        self.assertFalse(get_user_model().objects.filter(email=email).exists())
        self.assertFalse(CustomerAccessGrant.objects.filter(email=email).exists())
        self.assertFalse(ExnessClientClaim.objects.filter(pk=claim.pk).exists())
        self.assertTrue(get_user_model().objects.filter(pk=self.admin.pk).exists())

    def test_sandbox_reset_timeout_preserves_customer_and_slot_for_retry(self):
        from django.core.management import call_command, CommandError
        from io import StringIO
        from operations.models import TerminalCleanup, TerminalSlot, WorkerHost
        from uuid import uuid4
        self.join()
        item = self.open_checkout(choose_plan(self.user, self.plan.pk).invoices.get())
        settle_test_checkout(item.pk, actor=self.admin)
        host = WorkerHost.objects.create(name='test-pc', capacity=1, concurrency=1)
        slot = TerminalSlot.objects.create(host=host, terminal_path='private', enabled=False)
        TerminalCleanup.objects.create(owner=self.user, slot=slot, account_id=uuid4(),
                                       issue='files', retry_at=timezone.now())
        out = StringIO()
        module = 'billing.management.commands.reset_sandbox_customer.'
        with patch(module+'require_local'), patch(module+'sleep'), patch(module+'monotonic', side_effect=[0,11,601]):
            with self.assertRaisesMessage(CommandError, 'slot is protected'):
                call_command('reset_sandbox_customer', self.user.email, delete=True, stdout=out)
        self.assertIn('Retrying terminal or file removal on test-pc', out.getvalue())
        self.assertTrue(get_user_model().objects.filter(pk=self.user.pk).exists())
        self.assertTrue(TerminalCleanup.objects.filter(slot=slot).exists())

    def test_tester_selection_between_invoice_and_checkout(self):
        invoice = choose_plan(self.user, self.plan.pk).invoices.get()
        self.join()
        item = self.open_checkout(invoice)
        self.assertEqual(item.tester_grant.tester_id, self.user.pk)
        self.assertEqual(self.receipt(item, '25').state, 'test_settled')

    def test_owner_simulation_expiry_and_new_subscription(self):
        self.join()
        sub=choose_plan(self.user,self.plan.pk)
        inv=sub.invoices.get()
        item=self.open_checkout(inv)
        self.assertEqual(self.receipt(item,'0').state,'review')
        self.client.force_login(self.user)
        page = self.client.get(f'/billing/invoices/{inv.pk}/crypto/')
        self.assertContains(page, 'Reported amount received: 0 USDTBSC')
        self.assertContains(page, 'Sandbox payment unfunded')
        with self.assertRaises(ValidationError):
            settle_test_checkout(item.pk)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.url),'Simulate full payment')
        for _ in range(2):
            self.assertEqual(self.client.post(self.url,{'action':'simulate','checkout':item.pk}).status_code,200)
        sub.refresh_from_db()
        inv.refresh_from_db()
        self.assertTrue(inv.test_settlement)
        self.assertEqual((entitlement(sub)['state'], payment_balance(inv)),('paid',0))
        for suffix in ('', 'crypto/'):
            page = self.client.get(f'/billing/invoices/{inv.pk}/{suffix}')
            self.assertContains(page, 'Sandbox credit applied')
            self.assertNotContains(page, 'Payments received')
            self.assertNotContains(page, 'Latest confirmed receipts')
        self.assertFalse(CryptoPayment.objects.filter(credited=True).exists())
        self.assertEqual(self.receipt(item,'25').state,'test_settled')
        with self.assertRaises(ValidationError):
            record_refund(self.admin,inv.pk,amount=Decimal(1),reference='ref',reason='Test',refunded_at=timezone.now())
        self.assertEqual(self.client.post(self.url,{'action':'expire','subscription':sub.pk}).status_code,200)
        sub.refresh_from_db()
        self.assertEqual(entitlement(sub)['state'],'expired')
        self.assertIsNone(sub.cancelled_at)
        next_invoice=issue_invoice(sub.pk)
        self.assertNotEqual(next_invoice.pk, inv.pk)
        settle_test_checkout(self.open_checkout(next_invoice).pk,actor=self.admin)
        sub.refresh_from_db()
        self.assertEqual(entitlement(sub)['state'],'paid')

    def test_removed_tester_invoice_explains_missing_action(self):
        self.join()
        item = self.open_checkout(choose_plan(self.user,self.plan.pk).invoices.get())
        set_membership(self.admin, 'sandbox', self.user.email, add=False)
        self.client.force_login(self.admin)
        page = self.client.get(self.url)
        self.assertContains(page, str(item.invoice_id))
        self.assertContains(page, 'Tester enrollment for this checkout ended.')
        self.assertNotContains(page, 'Simulate full payment')
        with self.settings(NOWPAYMENTS_ENVIRONMENT='production'):
            self.assertNotContains(self.client.get(self.url), 'Sandbox subscription controls')

    def test_verified_full_receipt_and_replay(self):
        self.join()
        sub=choose_plan(self.user,self.plan.pk)
        item=self.open_checkout(sub.invoices.get())
        self.assertEqual(self.receipt(item,'25').state,'test_settled')
        sub.refresh_from_db()
        end=sub.paid_through
        self.assertEqual(entitlement(sub)['state'],'paid')
        self.assertEqual(self.receipt(item,'25').state,'test_settled')
        sub.refresh_from_db()
        self.assertEqual(sub.paid_through,end)
        self.assertFalse(CryptoPayment.objects.filter(credited=True).exists())

    def test_active_period_renewal_and_prepaid_downgrade(self):
        from .transitions import request_change, prepare_change
        self.join()
        sub=choose_plan(self.user,self.plan.pk)
        settle_test_checkout(self.open_checkout(sub.invoices.get()).pk,actor=self.admin)
        sub.refresh_from_db()
        initial_end=sub.paid_through
        renewal=issue_invoice(sub.pk)
        self.assertEqual(renewal.period_start,initial_end)
        settle_test_checkout(self.open_checkout(renewal).pk,actor=self.admin)
        sub.refresh_from_db()
        self.assertGreater(sub.paid_through,initial_end)
        boundary=sub.paid_through
        small=PackageVersion.objects.create(name='Solo',price=10,mode='fixed',bundle_size=1)
        change=request_change(self.user,sub.pk,small.pk)
        settle_test_checkout(self.open_checkout(change.invoice).pk,actor=self.admin)
        sub.refresh_from_db()
        self.assertEqual((sub.package_id,sub.slots,sub.paid_through),(self.plan.pk,2,boundary))
        prepare_change(change.pk,at=boundary)
        sub.refresh_from_db()
        self.assertEqual((sub.package_id,sub.slots),(small.pk,1))

    def test_checkout_uses_production_handoff_for_enrolled_email(self):
        self.join()
        sub=choose_plan(self.user,self.plan.pk)
        inv=sub.invoices.get()
        self.client.force_login(self.user)
        target='https://sandbox.nowpayments.io/payment/?iid=123'
        with patch('billing.nowpayments.minimum_payment',return_value=Decimal('1')), patch('billing.nowpayments.api',
                return_value={'id':'123','invoice_url':target}):
            result=self.client.post(f'/billing/invoices/{inv.pk}/crypto/',{'action':'pay'})
            self.assertRedirects(result,target,fetch_redirect_response=False)

    def test_profit_package_joining_and_daily_overdue_then_settled(self):
        from datetime import timedelta
        from .models import Invoice
        self.join()
        plan=PackageVersion.objects.create(name='Share',mode='fixed',billing_type='profit_share',bundle_size=1,price=18)
        sub=choose_plan(self.user,plan.pk)
        joining=sub.invoices.get(kind='joining')
        settle_test_checkout(self.open_checkout(joining).pk,actor=self.admin)
        sub.refresh_from_db()
        self.assertEqual(entitlement(sub)['state'],'paid')
        now=timezone.now()
        due=Invoice.objects.create(subscription=sub,kind='profit',issued_at=now,period_start=now-timedelta(days=1),
            period_end=now,access_end=now,maximum_access_end=now,due_at=now,amount=12,currency='USD')
        self.assertEqual(entitlement(sub)['reason'],'overdue_profit')
        settle_test_checkout(self.open_checkout(due).pk,actor=self.admin)
        self.assertEqual(entitlement(sub)['state'],'paid')

    def test_late_enrollment_only_allows_explicit_owner_simulation(self):
        from .models import BillingAudit
        item = self.open_checkout(choose_plan(self.user, self.plan.pk).invoices.get())
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.url), 'Add this customer to Sandbox subscription testers')
        action = {'action': 'simulate', 'checkout': item.pk}
        self.assertEqual(self.client.post(self.url, action).status_code, 400)
        self.join()
        self.assertEqual(self.receipt(item, '0').state, 'review')
        with self.assertRaises(ValidationError):
            settle_test_checkout(item.pk)
        item.refresh_from_db()
        self.assertIsNone(item.tester_grant_id)
        self.assertIsNone(item.invoice.paid_at)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url, action).status_code, 403)
        self.client.force_login(self.admin)
        page = self.client.get(self.url)
        self.assertContains(page, 'Simulate full payment', count=1)
        self.assertNotContains(page, 'blocked by tester enrollment')
        for _ in range(2):
            self.assertEqual(self.client.post(self.url, action).status_code, 200)
        item.refresh_from_db()
        self.assertTrue(item.invoice.test_settlement)
        self.assertEqual(item.tester_grant.email, self.user.email)
        self.assertTrue(BillingAudit.objects.get(action='sandbox_settlement').after['late_enrollment'])
        self.assertFalse(CryptoPayment.objects.filter(credited=True).exists())

    def test_verified_receipt_cannot_be_simulated_after_enrollment(self):
        item = self.open_checkout(choose_plan(self.user, self.plan.pk).invoices.get())
        self.assertEqual(self.receipt(item, '25').state, 'sandbox_verified')
        self.join()
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(self.url), 'Simulate full payment')
        with self.assertRaises(ValidationError):
            settle_test_checkout(item.pk, actor=self.admin)

    def test_unbound_checkout_rechecks_identity_provider_and_hold(self):
        sub = choose_plan(self.user, self.plan.pk)
        item = self.open_checkout(sub.invoices.get())
        self.join()
        self.client.force_login(self.admin)
        def blocked():
            self.assertNotContains(self.client.get(self.url), 'Simulate full payment')
            with self.assertRaises(ValidationError):
                settle_test_checkout(item.pk, actor=self.admin)
        with self.settings(NOWPAYMENTS_ENABLED=False):
            blocked()
        for record, field, value in ((self.user, 'email_verified_at', None), (self.user, 'email', 'other@example.test'),
                                     (sub, 'payment_hold', True), (item, 'environment', 'production'),
                                     (item, 'provider', 'other'), (item.invoice, 'review_required', True)):
            previous = getattr(record, field)
            type(record).objects.filter(pk=record.pk).update(**{field: value})
            blocked()
            type(record).objects.filter(pk=record.pk).update(**{field: previous})
        self.assertContains(self.client.get(self.url), 'Simulate full payment')
        set_membership(self.admin, 'sandbox', self.user.email, add=False)
        blocked()
        item.refresh_from_db()
        self.assertIsNone(item.tester_grant_id)
        self.assertIsNone(item.invoice.paid_at)

    def test_tester_queue_excludes_cash_evidence_before_pagination(self):
        from .models import ManualPayment
        users = get_user_model().objects
        items = []
        for i in range(12):
            self.user = users.create_user(f'member-{i}', f'pilot-{i}@example.test', email_verified_at=timezone.now())
            invoice = choose_plan(self.user, self.plan.pk).invoices.get()
            items.append(self.open_checkout(invoice))
            self.join()
        receipt = ManualPayment.objects.create(invoice=items[0].invoice, actor=self.admin, amount=1,
            reference='manual-pilot', currency='USD', method='bank', paid_at=timezone.now())
        self.client.force_login(self.admin)
        with self.assertRaises(ValidationError):
            settle_test_checkout(items[0].pk, actor=self.admin)
        first = self.client.get(self.url)
        self.assertNotContains(first, str(items[0].invoice_id))
        self.assertEqual(first.context['pending_page']['count'], 11)
        second = self.client.get(self.url + '?pending_page=2')
        self.assertContains(second, str(items[-1].invoice_id))
        self.assertEqual(second.context['pending_page']['start'], 11)
        self.assertContains(second, 'Simulate full payment', count=1)
        receipt.voided_at = timezone.now()
        receipt.save(update_fields=['voided_at'])
        self.assertEqual(self.client.get(self.url).context['pending_page']['count'], 12)

    def test_sandbox_cli_requires_confirmation_for_late_enrollment(self):
        from io import StringIO
        from django.core.management import call_command, CommandError
        item = self.open_checkout(choose_plan(self.user, self.plan.pk).invoices.get())
        self.join()
        args = ['product_billing_operations', '--owner', self.admin.username, 'simulate-sandbox',
                '--invoice', str(item.invoice_id)]
        with self.assertRaises(CommandError):
            call_command(*args)
        out = StringIO()
        call_command(*args, '--confirmed', stdout=out)
        self.assertIn('test_settled', out.getvalue())
        item.refresh_from_db()
        self.assertTrue(item.invoice.test_settlement)

    def test_switch_or_revocation_blocks_owner_simulation(self):
        self.join()
        sub=choose_plan(self.user,self.plan.pk)
        item=self.open_checkout(sub.invoices.get())
        with override_settings(NOWPAYMENTS_ENVIRONMENT='production'), self.assertRaises(ValidationError):
            settle_test_checkout(item.pk,actor=self.admin)
        set_membership(self.admin,'sandbox',self.user.email,add=False)
        with self.assertRaises(ValidationError):
            settle_test_checkout(item.pk,actor=self.admin)
        self.join()
        self.assertEqual(settle_test_checkout(item.pk,actor=self.admin).state, 'test_settled')

    def test_free_selection_paid_precedence_and_debt(self):
        self.join('free')
        first,second=[TradingAccount.objects.create(owner=self.user,broker='Exness',environment='live',label=label, server='Exness-Real')
                      for label in ('First','Second')]
        self.assertFalse(subscription_access(first)['eligible'])
        choose_free_account(self.user,first.pk)
        self.assertTrue(subscription_access(first)['eligible'])
        self.assertFalse(subscription_access(second)['eligible'])
        self.join()
        sub=choose_plan(self.user,self.plan.pk)
        settle_test_checkout(self.open_checkout(sub.invoices.get()).pk,actor=self.admin)
        self.assertTrue(subscription_access(second)['eligible'])
        end_test_period(self.admin,sub.pk)
        sub.refresh_from_db()
        self.assertEqual(trading_access(self.user,sub)['state'],'expired')
        set_membership(self.admin,'sandbox',self.user.email,add=False)
        self.assertEqual(trading_access(self.user,sub)['state'],'complimentary')
        issue_invoice(sub.pk)
        self.assertFalse(subscription_access(first)['eligible'])

    @override_settings(ACCOUNT_FINGERPRINT_KEY='fixture-only-pilot-key-for-trading-accounts')
    def test_free_allowance_enforced_during_registration(self):
        from trading.services import create_draft_account
        from tests.trial_fixtures import trial_host
        from uuid import uuid4
        # Both logins must fit so that only the complimentary account limit rejects the second.
        trial_host(self.admin, capacity=2)
        self.join('free')
        payload={'label':'First','broker':'Exness','server':'Exness-Real','environment':'live',
                 'login':'123456700','request_id':str(uuid4())}
        account, created = create_draft_account(self.user,payload)
        self.assertTrue(created)
        self.assertTrue(subscription_access(account)['eligible'])
        with self.assertRaisesMessage(ValidationError,'covers 1 trading account'):
            create_draft_account(self.user,{**payload,'login':'123456701','request_id':str(uuid4())})
        set_membership(self.admin,'free',self.user.email,add=False)
        self.assertFalse(subscription_access(account)['eligible'])

    def test_unverified_membership_never_grants_access(self):
        self.join('free')
        self.join()
        self.user.email_verified_at=None
        self.user.save()
        self.assertEqual(trading_access(self.user,None)['state'],'missing')
        sub=choose_plan(self.user,self.plan.pk)
        self.assertIsNone(self.open_checkout(sub.invoices.get()).tester_grant_id)

    @override_settings(DEBUG=True, IDENTITY_EMAIL_ENABLED=True,
                       PUBLIC_WEB_URL='http://127.0.0.1:8000', REQUIRE_VERIFIED_EMAIL=True)
    def test_registered_customer_verifies_then_joins_and_buys_first_package(self):
        import re
        from urllib.parse import parse_qs, urlsplit
        from django.core import mail
        from accounts.models import Country
        from .models import Subscription
        email='new-pilot@example.test'
        password='fixture-Pilot-signup-password-5723'
        Country.objects.get_or_create(code='BD',defaults={'name':'Bangladesh'})
        signup=self.client.post('/api/v1/register/',{'email':email,'username':'new-pilot','password':password,
            'first_name':'Pilot','country':'BD'},content_type='application/json')
        self.assertEqual(signup.status_code,202)
        self.user=get_user_model().objects.get(email=email)
        self.assertFalse(Subscription.objects.filter(owner=self.user).exists())
        query=parse_qs(urlsplit(re.search(r'https?://\S+',mail.outbox[-1].body).group()).query)
        verified=self.client.post('/api/v1/verify-email/confirm/',{**{k:v[0] for k,v in query.items()},'password':password},
                                  content_type='application/json')
        self.assertEqual(verified.status_code,200)
        self.user.refresh_from_db()
        self.join()
        sub=choose_plan(self.user,self.plan.pk)
        self.assertEqual(self.receipt(self.open_checkout(sub.invoices.get()),'25').state,'test_settled')


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class CustomerAccessPilotBrowserTests(StaticLiveServerTestCase):
    def test_owner_can_manage_both_lists_in_browser(self):
        from playwright.sync_api import sync_playwright, expect
        owner = get_user_model().objects.create_superuser('pilot-admin','owner@example.test')
        get_user_model().objects.create_user('qa','qa@example.test',first_name='Morgan',last_name='Young')
        self.client.force_login(owner)
        cookie = self.client.cookies['sessionid'].value
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([{'name':'sessionid','value':cookie,'url':self.live_server_url}])
            for width, button, title in [(1440,'Add tester','Sandbox subscription testers'),(390,'Add customer','One free account')]:
                page.set_viewport_size({'width':width,'height':900})
                page.goto(self.live_server_url+'/overview/')
                if width == 390:
                    page.get_by_role('navigation',name='Mobile navigation').get_by_role('button',name='Menu').click()
                nav=page.get_by_role('navigation',name='Workspace',include_hidden=True)
                nav.locator('summary').filter(has_text='Customer management').click()
                link=nav.get_by_role('link',name='Customer access',exact=True,include_hidden=True)
                link.click()
                expect(page).to_have_url(self.live_server_url+'/billing/customer-access/')
                expect(link).to_have_attribute('aria-current','page')
                section=page.locator('section').filter(has=page.get_by_role('heading',name=title,exact=True))
                # The initial native select also has role=combobox. Wait for the
                # searchable control, including after the list is refreshed.
                picker = section.locator('.select2-container').get_by_role('combobox')
                picker.click()
                page.get_by_role('searchbox').fill('Morgan Young' if width==1440 else 'qa@')
                page.get_by_role('option',name='Morgan Young · qa@example.test').click()
                section.get_by_role('button',name=button,exact=True).click()
                remove=section.get_by_role('button',name='Remove qa@example.test from '+title)
                expect(remove).to_be_visible()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width+1)
                remove.click()
                expect(section.get_by_text('qa@example.test removed.')).to_be_visible()
                picker.click()
                expect(page.get_by_role('option',name='Morgan Young · qa@example.test')).to_be_visible()
                page.keyboard.press('Escape')
            browser.close()
