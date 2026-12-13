from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from .models import PackageVersion, Subscription, Invoice, ManualPayment
from .services import issue_invoice
from .commercial import record_payment
from .presentation import billing_summary, invoice_rows


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,NOWPAYMENTS_ENABLED=False)
class BillingNavigationTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.owner=U.objects.create_superuser('owner','owner@example.test','test-password')
        self.user=U.objects.create_user('member','member@example.test','test-password')
        self.other=U.objects.create_user('other','other@example.test','test-password')
        self.now=timezone.now()
        self.package=PackageVersion.objects.create(name='Monthly',mode='bundle',bundle_size=2,price=100,currency='USD')
        self.sub=Subscription.objects.create(owner=self.user,package=self.package,slots=2,paid_through=self.now-timedelta(days=2))
        self.invoice=issue_invoice(self.sub.pk,at=self.now)
        self.url=f'/billing/invoices/{self.invoice.pk}/'

    def test_first_payment_has_no_past_due_date(self):
        from .presentation import invoice_state
        first_sub = Subscription.objects.create(owner=self.other, package=self.package, slots=2)
        first = issue_invoice(first_sub.pk, at=self.now)
        row = invoice_rows(Invoice.objects.all()).get(pk=first.pk)
        self.assertIsNone(row.deadline)
        self.assertEqual(invoice_state(row, at=self.now + timedelta(minutes=5))[0], 'due')
        self.client.force_login(self.other)
        for suffix in ('/', '/crypto/'):
            response = self.client.get(f'/billing/invoices/{first.pk}{suffix}')
            self.assertContains(response, 'Awaiting payment')
            self.assertContains(response, 'Pay before activation')
            self.assertNotContains(response, 'Overdue')
        renewal = invoice_rows(Invoice.objects.all()).get(pk=self.invoice.pk)
        self.assertEqual(invoice_state(renewal, at=renewal.deadline)[0], 'overdue')
        first.due_at = self.now
        first.save(update_fields=['due_at'])
        row = invoice_rows(Invoice.objects.all()).get(pk=first.pk)
        self.assertEqual(invoice_state(row, at=self.now)[0], 'overdue')

    def test_unpaid_checkout_in_review_links_to_status(self):
        from .models import CryptoCheckout
        sub = Subscription.objects.create(owner=self.other, package=self.package, slots=2)
        invoice = issue_invoice(sub.pk, at=self.now)
        CryptoCheckout.objects.create(invoice=invoice, environment='sandbox', state='review',
                                      amount=invoice.amount, currency=invoice.currency)
        self.client.force_login(self.other)
        path = f'/billing/invoices/{invoice.pk}/'
        checkout = path + 'crypto/'
        self.assertRedirects(self.client.get('/accounts/new/'), checkout, fetch_redirect_response=False)
        inline = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}
        modal = self.client.get('/accounts/new/', **inline)
        self.assertContains(modal, 'Monthly payment is under review')
        self.assertContains(modal, f'href="{checkout}"')
        self.assertNotContains(modal, 'name="password"')
        denied = self.client.post('/accounts/new/', {}, **inline)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()['payment_url'], checkout)
        for url in ('/billing/', '/billing/?payment=review', path, path + 'crypto/'):
            response = self.client.get(url)
            self.assertContains(response, 'Payment under review')
            self.assertNotContains(response, '>Pay now<')
            self.assertNotContains(response, 'Existing positions remain managed. Once dues clear')
        for user, url in ((self.other, '/billing/?payment=paid'), (self.owner, f'/users/{self.other.public_id}/billing/')):
            self.client.force_login(user)
            page = self.client.get(url)
            self.assertContains(page, f'href="{path}crypto/"')
            self.assertContains(page, '2 accounts after activation')
            for text in ('Expired', 'Continue with paid access', 'Requested paid account allowance',
                         'Cancel subscription', 'Change or resume package'):
                self.assertNotContains(page, text)
        self.client.force_login(self.other)
        for url in ('/pricing/', '/billing/offers/'):
            page = self.client.get(url)
            self.assertContains(page, f'href="{path}crypto/"')
            self.assertNotContains(page, 'Choose Monthly<')
        customer = self.client.get('/api/v1/subscription/').json()
        self.assertEqual(customer['subscription']['subscription_label'], 'Payment under review')
        self.assertEqual(customer['subscription']['state'], 'expired')
        self.assertFalse(customer['payments_connected'])
        self.assertEqual(customer['subscription']['invoices'][0]['payment_status'], 'Payment under review')
        self.assertIsNone(customer['subscription']['invoices'][0]['deadline'])
        self.client.force_login(self.owner)
        directory = self.client.get('/api/v1/root/customers/').json()['customers']
        member = next(member for member in directory if member['email'] == self.other.email)
        self.assertEqual(member['subscription']['subscription_label'], 'Payment under review')
        invoice.refresh_from_db()
        self.assertIsNone(invoice.paid_at)

    def test_unpaid_first_package_replaced_before_sandbox_checkout(self):
        from .commercial import choose_plan
        from .models import CryptoCheckout, CryptoPayment
        from .transitions import request_change
        duo = PackageVersion.objects.create(name='Duo', mode='fixed', bundle_size=2, price=75)
        desk = PackageVersion.objects.create(name='Desk', mode='fixed', bundle_size=4, price=100)
        sub = choose_plan(self.other, duo.pk)
        bill = request_change(self.other, sub.pk, desk.pk).invoice
        checkout = CryptoCheckout.objects.create(invoice=bill, environment='sandbox', state='review',
                                                 amount=bill.amount, currency=bill.currency)
        CryptoPayment.objects.create(checkout=checkout, environment='sandbox', payment_id='test-replacement',
                                     provider_status='finished', verified_at=self.now, evidence={'actually_paid':0})
        self.client.force_login(self.other)
        url = f'/billing/invoices/{bill.pk}/crypto/'
        for actor, page in ((self.owner, f'/users/{self.other.public_id}/billing/'), (self.other, '/billing/')):
            self.client.force_login(actor)
            response = self.client.get(page)
            self.assertContains(response, '<h2 id="billing-plan-name">Desk</h2>', html=True)
            self.assertContains(response, '4 accounts after activation')
            self.assertContains(response, 'Withdrawn')
            self.assertContains(response, 'sandbox reported zero received')
            self.assertContains(response, 'check eligibility for a simulated payment in Customer access')
            self.assertNotContains(response, '>Expired<')
            self.assertContains(response, f'href="{url}"')
        self.assertRedirects(self.client.get('/accounts/new/'), url, fetch_redirect_response=False)
        self.assertContains(self.client.get('/accounts/new/', HTTP_X_REQUESTED_WITH='XMLHttpRequest'),
                            'Desk: Sandbox payment unfunded')
        self.assertContains(self.client.get('/pricing/'), f'href="{url}"')
        bill.refresh_from_db()
        self.assertIsNone(bill.paid_at)
        self.assertEqual(Subscription.objects.get(pk=sub.pk).package_id, duo.pk)

    def test_expired_month_and_active_trial_keep_their_subscription_controls(self):
        self.client.force_login(self.user)
        page = self.client.get('/billing/')
        self.assertContains(page, 'Expired')
        self.assertContains(page, 'Change or resume package')
        self.assertNotContains(page, 'Continue with paid access')
        sub = Subscription.objects.create(owner=self.other, package=self.package, slots=2,
            trial_start=self.now, trial_end=self.now + timedelta(days=1))
        self.client.force_login(self.other)
        self.assertContains(self.client.get('/billing/'), 'Continue with paid access')
        issue_invoice(sub.pk, at=self.now)
        self.assertNotContains(self.client.get('/billing/'), 'Continue with paid access')

    def pay(self,amount,ref):
        return record_payment(self.owner,self.invoice.pk,amount=Decimal(amount),currency='USD',paid_at=self.now,
                              method='bank',reference=ref,at=self.now)

    def test_early_renewal_explains_issued_terms_after_allowance_changes(self):
        package = PackageVersion.objects.create(name='Seat bundle',mode='bundle',bundle_size=1,price=1,currency='USDT')
        self.invoice.delete()
        self.sub.package = package
        self.sub.paid_through = self.now + timedelta(days=27)
        self.sub.save()
        bill = issue_invoice(self.sub.pk, at=self.now)
        self.sub.package = self.package
        self.sub.slots = 4
        self.sub.save()
        self.client.force_login(self.user)
        for suffix in ('', 'crypto/'):
            page = self.client.get(f'/billing/invoices/{bill.pk}/{suffix}')
            self.assertContains(page, 'Upcoming renewal')
            self.assertContains(page, '2 account slots × USDT 1.00 per month')
            self.assertContains(page, 'USDT 2.00')
        self.assertContains(self.client.get('/billing/'), 'Upcoming monthly renewal')

    def test_legacy_customer_can_replace_account_handle_with_own_name(self):
        self.client.force_login(self.user)
        self.assertEqual(self.user.workspace_name, 'member')
        self.assertNotContains(self.client.get(self.url + 'crypto/'), 'Workspace member')
        self.client.post('/profile/', {'first_name':'  ', 'last_name':'', 'user': self.other.pk})
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, '')
        self.assertRedirects(self.client.post('/profile/', {'first_name':'Rina','last_name':'Roy','user':self.other.pk}), '/profile/')
        self.assertContains(self.client.get(self.url + 'crypto/'), 'Rina Roy')
        self.other.refresh_from_db()
        self.assertEqual(self.other.first_name, '')

    def test_no_gateway_invoice_details_and_repeated_gets_are_read_only(self):
        self.client.force_login(self.user)
        for _ in range(2):
            response=self.client.get(self.url)
            self.assertContains(response,'Continue to secure payment')
            checkout=self.client.get(f'{self.url}crypto/')
            self.assertContains(checkout,'Online checkout is unavailable')
            self.assertContains(checkout,str(self.invoice.pk))
            self.assertNotContains(checkout,'class="button primary header-pay"')
            self.assertNotContains(checkout,'Continue to crypto payment')
            self.assertNotContains(response,'Record verified payment')
        offline = self.client.post(f'{self.url}crypto/', {'action':'pay'}, follow=True)
        self.assertContains(offline, 'Online checkout is unavailable')
        self.assertNotContains(offline, 'role="alert"')
        from .models import CryptoCheckout
        self.assertEqual(self.client.post(f'{self.url}crypto/', {'action':'create'}).status_code,400)
        self.assertFalse(CryptoCheckout.objects.exists())
        self.invoice.refresh_from_db();self.assertIsNone(self.invoice.paid_at)
        self.assertFalse(ManualPayment.objects.exists())
        self.assertEqual(self.client.post(self.url,{'paid':True}).status_code,405)
        self.assertEqual(self.client.post(f'{self.url}payment/',{'paid':True}).status_code,403)

    def test_invoice_header_pays_the_bill_being_viewed(self):
        second = Invoice.objects.create(subscription=self.sub, kind='profit', currency='USD', amount=15,
            period_start=self.now, period_end=self.now+timedelta(days=1), access_end=self.now+timedelta(days=1),
            maximum_access_end=self.now+timedelta(days=1))
        self.client.force_login(self.user)
        response = self.client.get(f'/billing/invoices/{second.pk}/')
        self.assertContains(response, f'action="/billing/invoices/{second.pk}/crypto/"')
        self.assertNotContains(response, f'action="{self.url}crypto/"')

    def test_partial_balance_and_settled_checkout(self):
        from .models import WebsiteOperator
        WebsiteOperator.objects.create(pk=1,name='TradeHum',country='BD',email='billing@example.test')
        self.client.force_login(self.user)
        self.pay(25,'partial')
        document = self.client.get(self.url)
        self.assertContains(document, 'Payments received')
        self.assertContains(document, 'USD 25.00')
        checkout=self.client.get(f'{self.url}crypto/')
        self.assertContains(checkout,'<small>USD</small> 75.00')
        self.assertContains(checkout, 'Payments received')
        self.assertContains(checkout, 'USD 25.00')
        self.assertContains(checkout,'mailto:billing@example.test')
        self.pay(75,'remainder')
        self.assertNotContains(self.client.get(self.url),'Continue to secure payment')
        checkout=self.client.get(f'{self.url}crypto/')
        self.assertContains(checkout,'Payment confirmed')
        self.assertNotContains(checkout,'Online checkout is unavailable')

    def test_invoice_tenant_isolation_and_owner_manual_payment_link(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertEqual(self.client.get(f'{self.url}crypto/').status_code,404)
        self.client.force_login(self.owner)
        response=self.client.get(self.url)
        self.assertContains(response,'Record verified payment')
        self.assertContains(response,f'/users/{self.user.public_id}/billing/')

    def test_daily_invoice_and_correction_page_the_customer_statement(self):
        from .models import DailyProfit
        account = '00000000-0000-0000-0000-000000000001'
        positions = [dict(account=account, position=f'ticket-{i:03}', net='1.00',
                          closed_at=self.now.isoformat()) for i in range(23)]
        self.invoice.kind = 'profit'
        self.invoice.save()
        day = DailyProfit.objects.create(subscription=self.sub, day=self.now.date(), invoice=self.invoice,
            evidence=positions, net=23, threshold=10, rate=20, currency='USD')
        correction = Invoice.objects.create(subscription=self.sub, correction_day=day, kind='profit_adjustment',
            amount=1, currency='USD', period_start=self.now, period_end=self.now+timedelta(days=1),
            access_end=self.now, maximum_access_end=self.now)
        self.client.force_login(self.user)
        for url in (self.url, f'/billing/invoices/{correction.pk}/', f'/billing/days/{day.pk}/'):
            first = self.client.get(url)
            self.assertContains(first, 'ticket-009')
            self.assertNotContains(first, 'ticket-010')
            last = self.client.get(url, {'page': 3})
            self.assertContains(last, 'ticket-022')
            self.assertNotContains(last, 'ticket-019')
            self.assertContains(last, 'Archived account')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url, {'page': 2}).status_code, 404)

    def test_near_expiry_actions_lead_directly_to_offers_or_one_invoice(self):
        self.invoice.delete()
        self.sub.paid_through = self.now+timedelta(hours=20)
        self.sub.save()
        self.client.force_login(self.user)
        for url in ('/accounts/', '/overview/', '/billing/'):
            screen = self.client.get(url)
            self.assertContains(screen, 'Monthly subscription ending soon')
            self.assertContains(screen, 'Renew package')
            self.assertContains(screen, 'Choose another package')
        for url in ('/', '/pricing/', '/billing/offers/'):
            screen = self.client.get(url)
            self.assertContains(screen, 'expires in 1 day')
            self.assertContains(screen, 'href="/billing/"')
        self.assertFalse(self.sub.invoices.exists())
        for _ in range(2):
            result = self.client.post('/billing/', {'action': 'open_renewal'})
            self.assertRedirects(result, f'/billing/invoices/{self.sub.invoices.get().pk}/crypto/')

    def test_pay_links_on_overview_billing_and_filters(self):
        self.client.force_login(self.user)
        for path in ('/overview/','/accounts/','/billing/'):
            response=self.client.get(path)
            self.assertContains(response,'Monthly subscription expired')
            if path == '/billing/':
                self.assertContains(response, f'action="{self.url}crypto/"')
                self.assertContains(response,'Pay now')
            else:
                self.assertContains(response, 'href="/billing/">Renew package</a>')
        response=self.client.get('/billing/?payment=paid&charge=monthly')
        self.assertContains(response,'No matching invoices')
        self.assertEqual(self.client.get('/billing/?charge=invalid').status_code,403)

    def test_partial_and_duplicate_manual_payments_do_not_clear_the_bill_twice(self):
        self.pay('40','partial-proof')
        summary=billing_summary(self.user,viewer=self.user,at=self.now)
        self.assertTrue(summary['blocked'])
        self.assertEqual(summary['outstanding'],[{'currency':'USD','amount':Decimal('60')}])
        self.pay('40','partial-proof')
        self.assertEqual(ManualPayment.objects.count(),1)
        self.pay('60','final-proof')
        summary=billing_summary(self.user,viewer=self.user,at=self.now)
        self.assertFalse(summary['blocked']);self.assertEqual(summary['invoice_count'],0)
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url),'Payment confirmed')

    def test_review_hold_and_paid_admin_exemption(self):
        self.sub.payment_hold=True;self.sub.save()
        summary=billing_summary(self.user,viewer=self.user)
        self.assertEqual(summary['title'],'Payment needs review')
        self.assertEqual(summary['pay_url'],'/billing/')
        self.assertFalse(billing_summary(self.owner,viewer=self.owner)['blocked'])

    def test_reviewed_bills_are_not_in_collectable_total(self):
        self.invoice.review_required=True;self.invoice.save()
        summary=billing_summary(self.user,viewer=self.user)
        self.assertEqual(summary['invoice_count'],0)
        self.client.force_login(self.user)
        response=self.client.get(self.url)
        self.assertContains(response,'This bill is under review')
        self.assertNotContains(response,'Continue to secure payment')

    def test_remaining_total_counts_only_confirmed_receipts_without_join_multiplication(self):
        from .models import CryptoCheckout, CryptoPayment
        from .commercial import payment_balance
        self.pay('10','first');self.pay('15','second')
        checkout=CryptoCheckout.objects.create(invoice=self.invoice,environment='sandbox',amount=75,currency='USD')
        for key,amount,credited in [('a',20,True),('b',5,True),('pending',50,False)]:
            CryptoPayment.objects.create(checkout=checkout,environment='sandbox',payment_id=key,
                amount=amount,credited=credited,verified_at=self.now)
        row=invoice_rows(Invoice.objects.all()).get(pk=self.invoice.pk)
        self.assertEqual(row.remaining,Decimal('50'))
        self.assertEqual(row.remaining,payment_balance(self.invoice))
        self.assertEqual(billing_summary(self.user)['outstanding'],[{'currency':'USD','amount':Decimal('50')}])

    def test_missing_renewal_bill_is_prepared_once_without_payment(self):
        from .commercial import request_renewal_invoice
        self.invoice.delete()
        self.assertTrue(billing_summary(self.user)['can_prepare_renewal'])
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/billing/'),'Renew package')
        response=self.client.post('/billing/',{'action':'renewal_invoice'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,200)
        invoice=Invoice.objects.get(subscription=self.sub)
        repeated=request_renewal_invoice(self.user,self.sub.pk)
        self.assertEqual(repeated.pk,invoice.pk)
        self.assertIsNone(invoice.paid_at)
        self.assertFalse(ManualPayment.objects.exists())
        self.assertFalse(billing_summary(self.user)['can_prepare_renewal'])

    def test_renewal_fallback_rejects_other_customer_cancellation_and_hold(self):
        from .commercial import request_renewal_invoice
        from django.core.exceptions import PermissionDenied,ValidationError
        with self.assertRaises(PermissionDenied):request_renewal_invoice(self.other,self.sub.pk)
        for fields in ({'cancelled_at':self.now},{'payment_hold':True}):
            with self.subTest(fields=fields):
                Subscription.objects.filter(pk=self.sub.pk).update(cancelled_at=None,payment_hold=False,paid_through=self.now)
                Subscription.objects.filter(pk=self.sub.pk).update(**fields)
                with self.assertRaises(ValidationError):request_renewal_invoice(self.user,self.sub.pk)

    def test_renewal_command_uses_same_idempotent_service(self):
        from io import StringIO
        from django.core.management import call_command
        output=StringIO()
        call_command('product_billing','--owner',self.owner.username,'prepare-renewal','--subscription',str(self.sub.pk),stdout=output)
        self.assertIn(str(self.invoice.pk),output.getvalue())
        self.assertIn('"orders_sent": 0',output.getvalue())
        self.assertEqual(Invoice.objects.filter(subscription=self.sub).count(),1)
