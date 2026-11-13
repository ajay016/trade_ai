import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import TestCase, override_settings
from django.utils import timezone
from .models import PackageVersion, Invoice, CryptoCheckout, CryptoPayment, CryptoEvent
from .commercial import choose_plan, record_payment, payment_balance
from .nowpayments import checkout, verify_payment, decode_signed
from .services import entitlement


@override_settings(NOWPAYMENTS_ENABLED=True,NOWPAYMENTS_ENVIRONMENT='production',
    NOWPAYMENTS_API_KEY='fixture-key',NOWPAYMENTS_IPN_SECRET='fixture-secret',PUBLIC_WEB_URL='https://billing.example.test',
    REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CryptoTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.owner=U.objects.create_superuser('root','root@example.test','fixture-password')
        self.user=U.objects.create_user('customer','customer@example.test','fixture-password')
        self.other=U.objects.create_user('other','other@example.test','fixture-password')
        self.package=PackageVersion.objects.create(name='Monthly',mode='bundle',price=100,bundle_size=4)
        self.sub=choose_plan(self.user,self.package.pk,slots=4,at=timezone.now()-timedelta(minutes=1))
        self.invoice=self.sub.invoices.get()

    def create(self):
        with patch('billing.nowpayments.api',return_value={'id':'1001','invoice_url':'https://nowpayments.io/payment/?iid=1001'}) as call:
            item=checkout(self.user,self.invoice.pk)
            self.assertEqual(call.call_args.args[:2],('POST','/invoice'))
        return item

    def receipt(self,item,**values):
        return dict({'payment_id':'101','invoice_id':'1001','order_id':str(item.pk),'payment_status':'finished',
            'price_amount':str(item.amount),'price_currency':'usd','pay_amount':'100.123456','actually_paid':'100.123456',
            'pay_currency':'usdtbsc'},**values)

    def verify(self,item,**values):
        with patch('billing.nowpayments.api',return_value=self.receipt(item,**values)):
            return verify_payment(item.pk,'101',event_digest='a'*64)

    def test_create_reuse_and_server_owned_amount(self):
        item=self.create()
        with patch('billing.nowpayments.api') as call:
            self.assertEqual(checkout(self.user,self.invoice.pk).pk,item.pk);call.assert_not_called()
        self.assertEqual(item.amount,100)

    def test_timeout_is_durable_without_duplicate_creation(self):
        with patch('billing.nowpayments.api',side_effect=ValidationError('Timeout')) as call:
            item=checkout(self.user,self.invoice.pk)
            self.assertEqual(item.state,'uncertain')
            checkout(self.user,self.invoice.pk);self.assertEqual(call.call_count,1)
        self.verify(item);self.invoice.refresh_from_db();self.assertIsNotNone(self.invoice.paid_at)

    def test_finished_duplicate_and_out_of_order_dont_extend_twice(self):
        item=self.create();self.verify(item);self.sub.refresh_from_db();expiry=self.sub.paid_through
        self.verify(item);self.verify(item,payment_status='waiting');self.sub.refresh_from_db()
        self.assertEqual(self.sub.paid_through,expiry)
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(),1)
        self.assertEqual(CryptoEvent.objects.count(),1)

    def test_incomplete_statuses_do_not_grant_access(self):
        item=self.create()
        for status in ('waiting','confirming','confirmed','partially_paid','sending','expired','failed','refunded'):
            self.verify(item,payment_status=status);self.invoice.refresh_from_db();self.assertIsNone(self.invoice.paid_at)

    def test_finished_underpayment_and_zero_do_not_settle(self):
        item=self.create()
        for value in ('99','0'):
            self.assertEqual(self.verify(item,actually_paid=value).state,'review')
        self.invoice.refresh_from_db();self.assertIsNone(self.invoice.paid_at)

    def test_mismatched_receipt_rejected(self):
        item=self.create()
        for values in ({'order_id':'other'},{'invoice_id':'999'},{'price_currency':'eur'},{'price_amount':'0'},
                       {'price_amount':'NaN'},{'payment_id':'999'},{'payment_status':'made_up'}):
            with self.subTest(values=values),self.assertRaises(ValidationError):self.verify(item,**values)
        self.assertEqual(CryptoPayment.objects.count(),0)

    def test_independent_verification_failure_does_not_settle(self):
        item=self.create()
        with patch('billing.nowpayments.api',side_effect=ValidationError('Unavailable')),self.assertRaises(ValidationError):
            verify_payment(item.pk,'101')
        self.assertEqual(CryptoPayment.objects.count(),0)

    def test_provider_completion_time_is_used_and_future_time_rejected(self):
        item=self.create();paid=timezone.now()-timedelta(seconds=30)
        with self.assertRaises(ValidationError):self.verify(item,updated_at=(timezone.now()+timedelta(days=1)).isoformat())
        self.verify(item,updated_at=paid.isoformat())
        self.invoice.refresh_from_db();self.assertEqual(self.invoice.paid_at,paid)

    def test_sandbox_receipt_never_grants_operational_access(self):
        with override_settings(NOWPAYMENTS_ENVIRONMENT='sandbox'):
            item=self.create();self.assertEqual(self.verify(item).state,'sandbox_verified')
        self.sub.refresh_from_db();self.assertIsNone(self.sub.paid_through)
        self.assertFalse(CryptoPayment.objects.get().credited)

    def test_partial_manual_then_remaining_crypto(self):
        record_payment(self.owner,self.invoice.pk,amount=Decimal(40),currency='USD',paid_at=timezone.now(),method='bank',reference='partial')
        item=self.create();self.assertEqual(item.amount,60)
        self.verify(item);self.invoice.refresh_from_db();self.assertEqual(payment_balance(self.invoice),0)

    def test_manual_payment_race_preserves_receipt_without_double_access(self):
        item=self.create()
        record_payment(self.owner,self.invoice.pk,amount=Decimal(100),currency='USD',paid_at=timezone.now(),method='cash',reference='manual')
        self.sub.refresh_from_db();expiry=self.sub.paid_through
        self.assertEqual(self.verify(item).state,'review')
        self.sub.refresh_from_db();self.assertEqual(self.sub.paid_through,expiry)
        self.assertFalse(CryptoPayment.objects.get().credited)

    def test_partial_manual_after_checkout_requires_review(self):
        item=self.create()
        record_payment(self.owner,self.invoice.pk,amount=Decimal(20),currency='USD',paid_at=timezone.now(),method='bank',reference='partial-later')
        self.assertEqual(self.verify(item).state,'review')
        self.invoice.refresh_from_db();self.assertIsNone(self.invoice.paid_at)

    def test_unauthorized_customer_cannot_read_or_pay_another_invoice(self):
        with self.assertRaises(PermissionDenied):checkout(self.other,self.invoice.pk)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f'/billing/invoices/{self.invoice.pk}/crypto/').status_code,404)

    def test_get_return_cannot_settle_or_create_checkout(self):
        self.client.force_login(self.user)
        with patch('billing.nowpayments.api') as call:
            self.assertEqual(self.client.get(f'/billing/invoices/{self.invoice.pk}/crypto/?status=finished').status_code,200)
            call.assert_not_called()
        self.assertEqual(CryptoCheckout.objects.count(),0)

    def test_signed_notification_refetches_and_settles(self):
        item=self.create();body={'order_id':str(item.pk),'payment_id':101,'payment_status':'finished'}
        raw=json.dumps(body).encode()
        signature=hmac.new(b'fixture-secret',json.dumps(body,sort_keys=True,separators=(',',':')).encode(),hashlib.sha512).hexdigest()
        with patch('billing.nowpayments.api',return_value=self.receipt(item)) as call:
            result=self.client.post('/payments/nowpayments/ipn/',data=raw,content_type='application/json',HTTP_X_NOWPAYMENTS_SIG=signature)
            self.assertEqual(result.status_code,200);self.assertEqual(call.call_args.args[:2],('GET','/payment/101'))
        self.invoice.refresh_from_db();self.assertIsNotNone(self.invoice.paid_at)

    def test_invalid_signature_duplicate_keys_and_nonfinite_rejected(self):
        for raw in (b'{}',b'{"a":1,"a":2}',b'{"value":NaN}',b'[]',b'invalid'):
            with self.assertRaises(ValidationError):decode_signed(raw,'bad')
        with patch('billing.nowpayments.api') as call:
            self.assertEqual(self.client.post('/payments/nowpayments/ipn/',data='{}',content_type='application/json').status_code,400)
            call.assert_not_called()

    def test_refund_keeps_audited_paid_evidence_for_review(self):
        item=self.create();self.verify(item)
        self.assertEqual(self.verify(item,payment_status='refunded').state,'review')
        self.assertTrue(CryptoPayment.objects.get().credited)

    def test_provider_link_must_be_https_official_host(self):
        with patch('billing.nowpayments.api',return_value={'id':'1001','invoice_url':'https://evil.test/'}):
            item=checkout(self.user,self.invoice.pk)
        self.assertEqual(item.state,'uncertain');self.assertEqual(item.url,'')

    def test_disabled_configuration_does_not_contact_provider(self):
        with override_settings(NOWPAYMENTS_ENABLED=False),patch('billing.nowpayments.api') as call,self.assertRaises(ValidationError):
            checkout(self.user,self.invoice.pk)
        call.assert_not_called()

    def test_joining_and_daily_profit_use_same_verified_payment_path(self):
        profit=PackageVersion.objects.create(name='Profit',mode='bundle',price=50,billing_type='profit_share')
        other_sub=choose_plan(self.other,profit.pk,at=timezone.now()-timedelta(minutes=1))
        self.invoice=other_sub.invoices.get();self.user=self.other
        item=self.create();self.verify(item);other_sub.refresh_from_db()
        self.assertIsNotNone(other_sub.profit_started_at)
        now=timezone.now()
        self.invoice=Invoice.objects.create(subscription=other_sub,kind='profit',amount=10,currency='USD',period_start=now-timedelta(days=1),period_end=now,
            access_end=now,maximum_access_end=now,due_at=now)
        with patch('billing.nowpayments.api',return_value={'id':'1002','invoice_url':'https://nowpayments.io/payment/?iid=1002'}):
            item=checkout(self.user,self.invoice.pk)
        with patch('billing.nowpayments.api',return_value=self.receipt(item,payment_id='102',invoice_id='1002')):
            verify_payment(item.pk,'102')
        self.assertEqual(entitlement(other_sub)['state'],'paid')
