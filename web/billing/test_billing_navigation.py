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

    def pay(self,amount,ref):
        return record_payment(self.owner,self.invoice.pk,amount=Decimal(amount),currency='USD',paid_at=self.now,
                              method='bank',reference=ref,at=self.now)

    def test_no_gateway_invoice_details_and_repeated_gets_are_read_only(self):
        self.client.force_login(self.user)
        for _ in range(2):
            response=self.client.get(self.url)
            self.assertContains(response,'Online payment is not enabled yet')
            self.assertNotContains(response,'Record verified payment')
            self.assertNotContains(response,'Continue to secure payment')
        self.invoice.refresh_from_db();self.assertIsNone(self.invoice.paid_at)
        self.assertFalse(ManualPayment.objects.exists())
        self.assertEqual(self.client.post(self.url,{'paid':True}).status_code,405)
        self.assertEqual(self.client.post(f'{self.url}payment/',{'paid':True}).status_code,403)

    def test_invoice_tenant_isolation_and_owner_manual_payment_link(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code,404)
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
        self.assertFalse(self.sub.invoices.exists())
        for _ in range(2):
            result = self.client.post('/billing/', {'action': 'open_renewal'})
            self.assertRedirects(result, f'/billing/invoices/{self.sub.invoices.get().pk}/')

    def test_pay_links_on_overview_billing_and_filters(self):
        self.client.force_login(self.user)
        for path in ('/overview/','/accounts/','/billing/'):
            response=self.client.get(path)
            self.assertContains(response,'Monthly subscription expired')
            self.assertContains(response,self.url)
            self.assertContains(response,'Pay now')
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
        self.assertContains(self.client.get('/billing/'),'Prepare renewal bill')
        response=self.client.post('/billing/',{'action':'renewal_invoice'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,200)
        invoice=Invoice.objects.get(subscription=self.sub)
        repeated=request_renewal_invoice(self.user,self.sub.pk)
        self.assertEqual(repeated.pk,invoice.pk)
        self.assertIsNone(invoice.paid_at)
        self.assertFalse(ManualPayment.objects.exists())
        self.assertFalse(billing_summary(self.user)['can_prepare_renewal'])

    def test_renewal_fallback_rejects_other_customer_cancelled_hold_and_early(self):
        from .commercial import request_renewal_invoice
        from django.core.exceptions import PermissionDenied,ValidationError
        with self.assertRaises(PermissionDenied):request_renewal_invoice(self.other,self.sub.pk)
        for fields in ({'cancelled_at':self.now},{'payment_hold':True},{'paid_through':self.now+timedelta(days=4)}):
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
