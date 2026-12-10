from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, close_old_connections
from django.test import TestCase, TransactionTestCase, Client, override_settings
from django.utils import timezone
from .models import PackageVersion, Subscription, Invoice, PaymentRoute, PaymentQuote, PaymentClaim, BillingAudit
from .payments import create_route, invoice_customer, quote_invoice, submit_claim, review_claim
from .services import entitlement


class PaymentFixtures:
    def setUp(self):
        User=get_user_model()
        self.root=User.objects.create_superuser('payment-root','owner@example.test')
        self.owner=User.objects.create_user('payment-user','payer@example.test')
        self.other=User.objects.create_user('payment-other','other@example.test')
        self.package=PackageVersion.objects.create(name='Manual subscription',mode='per_account',price='25')
        self.route=create_route(self.root,self.route_body())
        self.invoice=invoice_customer(self.root,self.owner.public_id,self.package.pk,1)
        self.quote=quote_invoice(self.root,self.invoice.pk,self.route.pk,'25.50',timezone.now()+timedelta(hours=2))

    def route_body(self,**changes):
        return dict(label='Fixture BEP20',method='wallet',network='BEP20',destination='0x'+'1'*40,qr_payload='',receiving_verified=True,**{})|changes

    def evidence(self,**changes):
        return dict(approve=True,reason='Verified synthetic receipt',verified_reference='fixture-transaction-001',received_amount='25.50',received_at=timezone.now(),credited_confirmed=True)|changes


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class ManualPaymentTests(PaymentFixtures,TestCase):
    @override_settings(CAPACITY_HOSTLESS_FIXTURE=False)
    def test_manual_quote_available_when_all_windows_capacity_is_unavailable(self):
        quote = quote_invoice(self.root,self.invoice.pk,self.route.pk,'25.50',timezone.now()+timedelta(hours=1))
        self.assertTrue(quote.active)

    def test_claim_never_grants_access_until_root_verifies(self):
        claim=submit_claim(self.owner,self.quote.pk,'customer-says-paid')
        sub=Subscription.objects.get(owner=self.owner)
        self.assertEqual(entitlement(sub)['state'],'expired');self.assertIsNone(Invoice.objects.get(pk=self.invoice.pk).paid_at)
        reviewed=review_claim(self.root,claim.pk,**self.evidence())
        sub.refresh_from_db();self.assertEqual(reviewed.status,'approved');self.assertEqual(entitlement(sub)['state'],'paid')
        self.owner.refresh_from_db();self.assertIsNotNone(self.owner.ever_paid_at)
        # The invoice stays USD25; the explicit quote was USDT25.50, not an FX assumption.
        self.invoice.refresh_from_db();self.assertEqual(str(self.invoice.amount),'25.00');self.assertEqual(self.invoice.currency,'USD')

    def test_identical_claim_and_approval_retry_only_applies_once(self):
        claim=submit_claim(self.owner,self.quote.pk,'submitted-ref')
        self.assertEqual(submit_claim(self.owner,self.quote.pk,'submitted-ref').pk,claim.pk)
        evidence=self.evidence();review_claim(self.root,claim.pk,**evidence)
        expiry=Subscription.objects.get(owner=self.owner).paid_through
        review_claim(self.root,claim.pk,**evidence)
        self.assertEqual(Subscription.objects.get(owner=self.owner).paid_through,expiry)
        self.assertEqual(BillingAudit.objects.filter(action='manual_payment_approved').count(),1)
        with self.assertRaises(ValidationError):review_claim(self.root,claim.pk,**(evidence|{'reason':'Changed evidence'}))

    def test_receipt_cannot_be_reused_for_another_invoice(self):
        claim=submit_claim(self.owner,self.quote.pk,'one');review_claim(self.root,claim.pk,**self.evidence(verified_reference='0xABC'))
        invoice=invoice_customer(self.root,self.other.public_id,self.package.pk,1)
        quote=quote_invoice(self.root,invoice.pk,self.route.pk,'25.50',timezone.now()+timedelta(hours=1))
        claim2=submit_claim(self.other,quote.pk,'two')
        with self.assertRaises(IntegrityError):review_claim(self.root,claim2.pk,**self.evidence(verified_reference='abc'))
        invoice.refresh_from_db();claim2.refresh_from_db();self.other.refresh_from_db()
        self.assertIsNone(invoice.paid_at);self.assertEqual(claim2.status,'pending');self.assertIsNone(self.other.ever_paid_at)

    def test_insufficient_amount_or_missing_confirmation_cannot_activate(self):
        claim=submit_claim(self.owner,self.quote.pk,'test')
        for changes in ({'received_amount':'25.49'},{'credited_confirmed':False},{'received_amount':'NaN'},{'received_amount':25.5}):
            with self.assertRaises(ValidationError):review_claim(self.root,claim.pk,**self.evidence(**changes))
        self.assertIsNone(Invoice.objects.get(pk=self.invoice.pk).paid_at)

    def test_receipt_must_be_within_quote_window(self):
        claim=submit_claim(self.owner,self.quote.pk,'test')
        for received_at in (self.quote.created_at-timedelta(seconds=1),timezone.now()+timedelta(days=1),timezone.now().replace(tzinfo=None)):
            with self.assertRaises(ValidationError):review_claim(self.root,claim.pk,**self.evidence(received_at=received_at))
        PaymentQuote.objects.filter(pk=self.quote.pk).update(created_at=timezone.now()-timedelta(hours=3),expires_at=timezone.now()-timedelta(hours=1))
        with self.assertRaises(ValidationError):review_claim(self.root,claim.pk,**self.evidence())
        reviewed=review_claim(self.root,claim.pk,**self.evidence(received_at=timezone.now()-timedelta(hours=2)))
        self.assertEqual(reviewed.status,'approved')

    def test_rejection_leaves_access_unchanged_and_allows_corrected_claim(self):
        claim=submit_claim(self.owner,self.quote.pk,'wrong')
        review_claim(self.root,claim.pk,approve=False,reason='Not credited')
        self.assertIsNone(Invoice.objects.get(pk=self.invoice.pk).paid_at)
        corrected=submit_claim(self.owner,self.quote.pk,'corrected')
        self.assertNotEqual(corrected.pk,claim.pk)

    def test_overpayment_is_recorded_without_extra_subscription_credit(self):
        claim=submit_claim(self.owner,self.quote.pk,'overpaid')
        result=review_claim(self.root,claim.pk,**self.evidence(received_amount='50'))
        self.assertEqual(str(result.received_amount_usdt),'50.00000000')
        sub=Subscription.objects.get(owner=self.owner)
        self.assertLess(sub.paid_through-result.received_at,timedelta(days=32))

    def test_quote_replacement_preserves_old_terms_and_prior_receipt_review(self):
        received=timezone.now()
        replacement=quote_invoice(self.root,self.invoice.pk,self.route.pk,'26',timezone.now()+timedelta(hours=4))
        self.quote.refresh_from_db();self.assertFalse(self.quote.active);self.assertTrue(replacement.active)
        self.assertEqual(str(self.quote.amount_usdt),'25.50000000')
        claim=submit_claim(self.owner,self.quote.pk,'already-paid-old-quote')
        self.assertEqual(review_claim(self.root,claim.pk,**self.evidence(received_at=received)).status,'approved')

    def test_multiple_network_quotes_can_coexist_but_invoice_settles_once(self):
        tron=create_route(self.root,self.route_body(label='TRON fixture',network='TRC20',destination='T'+'1'*33))
        second=quote_invoice(self.root,self.invoice.pk,tron.pk,'25.5',timezone.now()+timedelta(hours=1))
        self.assertEqual(PaymentQuote.objects.filter(invoice=self.invoice,active=True).count(),2)
        claim=submit_claim(self.owner,self.quote.pk,'one');claim2=submit_claim(self.owner,second.pk,'two')
        review_claim(self.root,claim.pk,**self.evidence())
        with self.assertRaises(ValidationError):review_claim(self.root,claim2.pk,**self.evidence(verified_reference='other-receipt'))

    def test_receiving_route_validation_and_immutable_history(self):
        for change in ({'receiving_verified':False},{'network':'TEC20'},{'destination':'not-an-address'},
                       {'qr_payload':'a-different-destination'},{'method':'card'}):
            with self.assertRaises(ValidationError):create_route(self.root,self.route_body(**change))
        self.route.destination='0x'+'2'*40
        with self.assertRaises(ValidationError):self.route.save()
        self.quote.amount_usdt='99'
        with self.assertRaises(ValidationError):self.quote.save()

    def test_binance_pay_has_no_network_and_uses_original_share_link(self):
        data=self.route_body(method='binance_pay',network='',destination='12345678',qr_payload='https://pay.binance.com/fixture-only')
        route=create_route(self.root,data);self.assertEqual(route.network,'')
        for change in ({'network':'BEP20'},{'qr_payload':'javascript:alert(1)'},{'qr_payload':'https://binance.com.evil.test/pay'},{'qr_payload':'https://user@pay.binance.com/pay'}):
            with self.assertRaises(ValidationError):create_route(self.root,data|change)

    def test_tenant_scope_qr_and_root_permissions(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get('/api/v1/payments/').json()['quotes'],[])
        self.assertEqual(self.client.get(f'/api/v1/payments/quotes/{self.quote.pk}/qr/').status_code,404)
        self.assertEqual(self.client.post('/api/v1/payments/claims/',{'quote':str(self.quote.pk),'reference':'fake'},content_type='application/json').status_code,404)
        self.assertEqual(self.client.post('/api/v1/root/payments/routes/',{},content_type='application/json').status_code,403)
        self.client.force_login(self.owner)
        with patch('qrcode.make',wraps=__import__('qrcode').make) as make:
            response=self.client.get(f'/api/v1/payments/quotes/{self.quote.pk}/qr/')
            self.assertEqual(make.call_args.args[0],self.route.destination)
        self.assertEqual(response.status_code,200);self.assertIn('no-store',response['Cache-Control'])
        self.assertIn('sandbox',response['Content-Security-Policy']);self.assertNotIn(b'<script',response.content)

    def test_retirement_disables_payment_qr_but_preserves_history(self):
        self.client.force_login(self.root)
        url=f'/api/v1/root/payments/routes/{self.route.pk}/retire/'
        self.assertEqual(self.client.post(url,{'reason':'Rotated receiver'},content_type='application/json').status_code,200)
        self.client.force_login(self.owner)
        self.assertFalse(self.client.get('/api/v1/payments/').json()['quotes'][0]['can_pay'])
        self.assertEqual(self.client.get(f'/api/v1/payments/quotes/{self.quote.pk}/qr/').status_code,409)
        self.assertEqual(PaymentRoute.objects.count(),1)

    def test_no_customer_can_review_or_forge_status_and_csrf_is_required(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post('/api/v1/payments/claims/',{'quote':str(self.quote.pk),'reference':'x','status':'approved'},content_type='application/json').status_code,400)
        claim=submit_claim(self.owner,self.quote.pk,'x')
        self.assertEqual(self.client.post(f'/api/v1/root/payments/claims/{claim.pk}/review/',{},content_type='application/json').status_code,403)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.root)
        self.assertEqual(csrf.post('/api/v1/root/payments/routes/',self.route_body(),content_type='application/json').status_code,403)

    @override_settings(REQUIRE_ROOT_MFA=True)
    def test_root_payment_endpoint_requires_verified_mfa_session(self):
        self.client.force_login(self.root)
        self.assertEqual(self.client.post('/api/v1/root/payments/routes/',self.route_body(),content_type='application/json').status_code,401)
        self.assertEqual(PaymentRoute.objects.count(),1)

    def test_invoice_creation_is_repeatable_and_never_changes_existing_plan(self):
        again=invoice_customer(self.root,self.owner.public_id,self.package.pk,1)
        self.assertEqual(again.pk,self.invoice.pk)
        with self.assertRaises(ValidationError):invoice_customer(self.root,self.owner.public_id,self.package.pk,2)
        self.assertEqual(Subscription.objects.get(owner=self.owner).slots,1)

    def test_usdt_packages_need_no_conversion_and_quote_must_match(self):
        package=PackageVersion.objects.create(name='USDT native',mode='per_account',price='25',currency='USDT')
        invoice=invoice_customer(self.root,self.other.public_id,package.pk,1)
        self.assertEqual(invoice.currency,'USDT')
        with self.assertRaises(ValidationError):quote_invoice(self.root,invoice.pk,self.route.pk,'24',timezone.now()+timedelta(hours=1))
        quote=quote_invoice(self.root,invoice.pk,self.route.pk,'25',timezone.now()+timedelta(hours=1))
        from decimal import Decimal
        from .commercial import record_payment
        from .payment_views import quote_data
        record_payment(self.root,invoice.pk,amount=Decimal('5'),currency='USDT',paid_at=timezone.now(),method='cash',reference='first-five')
        self.assertFalse(quote_data(quote)['can_pay'])
        previous_claim = submit_claim(self.other,quote.pk,'old-quote')
        with self.assertRaisesMessage(ValidationError,'balance changed'):
            review_claim(self.root,previous_claim.pk,**self.evidence(received_amount='25'))
        quote=quote_invoice(self.root,invoice.pk,self.route.pk,'20',timezone.now()+timedelta(hours=1))
        self.assertTrue(quote_data(quote)['can_pay'])
        claim=submit_claim(self.other,quote.pk,'usdt-native')
        result=review_claim(self.root,claim.pk,**self.evidence(received_amount='20'))
        self.assertEqual(result.status,'approved')


class ManualPaymentRaceTests(PaymentFixtures,TransactionTestCase):
    def test_simultaneous_approval_extends_once(self):
        claim=submit_claim(self.owner,self.quote.pk,'parallel')
        evidence=self.evidence()
        def approve(_):
            close_old_connections()
            try:return review_claim(self.root,claim.pk,**evidence).status
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=3) as pool:result=list(pool.map(approve,range(3)))
        self.assertEqual(result,['approved']*3)
        self.assertEqual(BillingAudit.objects.filter(action='manual_payment_approved').count(),1)
        self.assertEqual(Invoice.objects.filter(paid_at__isnull=False).count(),1)

    def test_concurrent_receipt_reuse_cannot_settle_two_invoices(self):
        invoice2=invoice_customer(self.root,self.other.public_id,self.package.pk,1)
        quote2=quote_invoice(self.root,invoice2.pk,self.route.pk,'25.5',timezone.now()+timedelta(hours=1))
        claims=[submit_claim(self.owner,self.quote.pk,'a'),submit_claim(self.other,quote2.pk,'b')]
        evidence=self.evidence()
        def approve(claim):
            close_old_connections()
            try:
                try:review_claim(self.root,claim.pk,**evidence);return True
                except IntegrityError:return False
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(approve,claims))
        self.assertEqual(sum(result),1)
        self.assertEqual(Invoice.objects.filter(paid_at__isnull=False).count(),1)
        self.assertEqual(PaymentClaim.objects.filter(status='approved').count(),1)
