import hashlib
from uuid import uuid4
import hmac
import json
from io import StringIO
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import PackageVersion, Invoice, CryptoCheckout, CryptoPayment, CryptoEvent
from .commercial import choose_plan, record_payment, payment_balance
from .nowpayments import checkout, verify_payment, decode_signed
from .nowpayments import minimum_payment
from .services import entitlement


@override_settings(NOWPAYMENTS_ENABLED=True,NOWPAYMENTS_ENVIRONMENT='production',NOWPAYMENTS_PUBLIC_URL='',
    NOWPAYMENTS_API_KEY='fixture-key',NOWPAYMENTS_IPN_SECRET='fixture-secret',PUBLIC_WEB_URL='https://billing.example.test',
    REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CryptoTests(TestCase):
    def setUp(self):
        self.enterContext(patch('billing.nowpayments.merchant_currencies', return_value={'usdtbsc'}))
        self.enterContext(patch('billing.nowpayments.minimum_payment', return_value=Decimal('1')))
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

    @override_settings(META_PIXEL_ID="123456789")
    def test_measurement_requires_the_verified_production_receipt(self):
        from marketing.models import Signup
        from marketing.tracking import placement
        self.user.email_verified_at = timezone.now()
        self.user.save()
        Signup.objects.create(user=self.user, day=timezone.localdate(),
                              placement=placement(("facebook", "paid_social", "offer", "feed")))
        self.client.force_login(self.user)
        self.client.post("/ad-privacy/", {"choice": "allow"})
        item = self.create()
        self.assertEqual(self.client.get("/ad-measurement/").status_code, 204)
        self.verify(item)
        self.verify(item)
        events = self.client.get("/ad-measurement/").context["events"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["name"], "Purchase")
        self.assertEqual(events[0]["data"], {"value": "100.00", "currency": "USD"})

    def test_create_reuse_and_server_owned_amount(self):
        item=self.create()
        with patch('billing.nowpayments.api') as call:
            self.assertEqual(checkout(self.user,self.invoice.pk).pk,item.pk);call.assert_not_called()
        self.assertEqual(item.amount,100)

    def test_recorded_progress_is_private_and_read_only(self):
        item = self.create()
        self.verify(item, payment_status='waiting', actually_paid='0')
        url = reverse('invoice-progress', args=[self.invoice.pk])
        with patch('billing.nowpayments.api') as api:
            self.client.force_login(self.other)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.client.force_login(self.user)
            response = self.client.get(url)
            self.assertEqual(response.json(), {'status':'Awaiting transfer'})
            self.assertIn('no-store', response['Cache-Control'])
            api.assert_not_called()

    def test_missing_final_callback_reconciled_once(self):
        from .jobs import changes
        item = self.create()
        self.verify(item, payment_status='confirming', actually_paid='100.123456')
        now = timezone.now() + timedelta(minutes=1)
        with patch('billing.nowpayments.api', return_value=self.receipt(item)) as api:
            self.assertEqual(changes(now, 100)['receipts_checked'], 1)
            self.assertEqual(changes(now + timedelta(minutes=1), 100)['receipts_checked'], 0)
            api.assert_called_once_with('GET', '/payment/101', environment='production', timeout=3)
        self.invoice.refresh_from_db()
        self.assertIsNotNone(self.invoice.paid_at)
        self.assertEqual(CryptoPayment.objects.filter(checkout=item, credited=True).count(), 1)

    def test_recheck_requires_signed_reference_and_full_payment(self):
        from .jobs import recheck_receipts
        item = self.create()
        with patch('billing.nowpayments.api', return_value=self.receipt(item, payment_status='waiting')):
            verify_payment(item.pk, '101')
        now = timezone.now() + timedelta(minutes=1)
        with patch('billing.nowpayments.api') as api:
            self.assertEqual(recheck_receipts(now, 10)['receipts_checked'], 0)
            api.assert_not_called()
        self.verify(item, payment_status='waiting', actually_paid='0')
        with self.settings(NOWPAYMENTS_ENVIRONMENT='sandbox'), patch('billing.nowpayments.api') as api:
            recheck_receipts(now, 10)
            api.assert_not_called()
        with patch('billing.nowpayments.api', side_effect=ValidationError('unavailable')):
            self.assertEqual(recheck_receipts(now, 10)['receipts_deferred'], 1)
        with patch('billing.nowpayments.api', return_value=self.receipt(item, actually_paid='1')):
            self.assertEqual(recheck_receipts(now, 10)['receipts_checked'], 1)
        self.invoice.refresh_from_db()
        item.refresh_from_db()
        self.assertIsNone(self.invoice.paid_at)
        self.assertEqual(item.state, 'review')

    @override_settings(CAPACITY_HOSTLESS_FIXTURE=False)
    def test_can_pay_with_no_windows_hosts_and_add_account_waits(self):
        from operations.models import CapacityDelivery, CapacityNotice, WindowsSeat
        from trading.services import create_draft_account
        from trading.tests import KEY, paid_payload
        item = self.create()
        with self.captureOnCommitCallbacks(execute=True):
            self.verify(item)
        self.invoice.refresh_from_db()
        self.assertIsNotNone(self.invoice.paid_at)
        self.assertFalse(WindowsSeat.objects.filter(owner=self.user).exists())
        self.assertTrue(CapacityNotice.objects.filter(owner=self.user, stage='payment').exists())
        self.assertEqual(CapacityDelivery.objects.get(channel='wait_email').destination, self.user.email)
        with patch('trading.exness_report.lookup_fingerprint', return_value=uuid4()), \
                self.settings(ACCOUNT_FINGERPRINT_KEY=KEY), self.assertRaises(ValidationError) as wait:
            create_draft_account(self.user, paid_payload())
        self.assertEqual(wait.exception.message, 'We’ll email you as soon as you can add your MT5 account. There’s nothing you need to do in the meantime.')
        self.assertTrue(CapacityNotice.objects.filter(owner=self.user, stage='account').exists())

    def test_hosted_result_urls_and_customer_return_after_sign_in(self):
        url = f'/billing/invoices/{self.invoice.pk}/result/'
        with patch('billing.nowpayments.api', return_value={'id':'1001','invoice_url':'https://nowpayments.io/payment/?iid=1001'}) as api:
            checkout(self.user, self.invoice.pk)
        payload = api.call_args.args[2]
        self.assertEqual(payload['success_url'], 'https://billing.example.test'+url)
        self.assertEqual(payload['cancel_url'], payload['success_url']+'?cancelled=1')
        self.assertRedirects(self.client.get(url+'?cancelled=1'), '/login/', fetch_redirect_response=False)
        result = self.client.post('/login/', {'email':self.user.email,'password':'fixture-password'})
        self.assertRedirects(result, url+'?cancelled=1')
        self.assertContains(self.client.get(result.url), 'Checkout cancelled')
        self.assertContains(self.client.get(url+'?status=finished'), 'Awaiting payment confirmation')
        self.invoice.refresh_from_db()
        self.assertIsNone(self.invoice.paid_at)
        self.verify(CryptoCheckout.objects.get(invoice=self.invoice))
        self.assertContains(self.client.get(url+'?cancelled=1'), 'Payment successful')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_return_to_subscription_after_handoff_shows_result_once(self):
        self.create()
        self.client.force_login(self.user)
        checkout_url = f'/billing/invoices/{self.invoice.pk}/crypto/'
        handoff = self.client.post(checkout_url, {'action':'pay'})
        self.assertEqual(handoff.url, 'https://nowpayments.io/payment/?iid=1001')
        for page in (checkout_url, '/billing/'):
            self.assertEqual(self.client.get(page, HTTP_X_BILLING_REFRESH='1').status_code, 200)
        self.assertRedirects(self.client.get('/billing/'), f'/billing/invoices/{self.invoice.pk}/result/')
        self.assertEqual(self.client.get('/billing/').status_code, 200)

    def test_gateway_receives_the_invoiced_discount_after_the_offer_ends(self):
        from .commercial import revise_package
        revise_package(self.owner, self.package.pk, {
            'discount_percent':Decimal('25'), 'discount_reason':'black_friday',
            'discount_end':(timezone.now()+timedelta(days=1)).date(),
        })
        bill = choose_plan(self.other, self.package.pk, slots=4).invoices.get()
        revise_package(self.owner, self.package.pk,
                       {'discount_percent':None, 'discount_end':None, 'discount_reason':''})
        with patch('billing.nowpayments.api', return_value={
                'id':'1002','invoice_url':'https://nowpayments.io/payment/?iid=1002'}) as provider:
            item = checkout(self.other, bill.pk)
        self.assertEqual(item.amount, 75)
        self.assertEqual(Decimal(provider.call_args.args[2]['price_amount']), 75)
        bill.refresh_from_db()
        self.assertIsNone(bill.paid_at)

    @override_settings(NOWPAYMENTS_ENVIRONMENT='sandbox', NOWPAYMENTS_PUBLIC_URL='https://tunnel.example.test', PUBLIC_WEB_URL='http://localhost:8000')
    def test_sandbox_warns_before_external_handoff_with_separate_callback_origin(self):
        from .nowpayments import configuration
        self.assertEqual(configuration(), ('sandbox','https://tunnel.example.test'))
        self.client.force_login(self.user)
        url = f'/billing/invoices/{self.invoice.pk}/crypto/'
        with patch('billing.nowpayments.api') as api:
            response = self.client.post(url, {'action':'pay'}, follow=True)
            self.assertContains(response, 'NOWPayments sandbox')
            self.assertContains(response, 'Continue to test checkout')
            api.assert_not_called()

    def test_sandbox_requests_identify_the_billing_client(self):
        from .nowpayments import api
        with override_settings(NOWPAYMENTS_ENVIRONMENT='sandbox'), patch('billing.nowpayments.build_opener') as opener:
            transport = opener.return_value.open
            transport.return_value.__enter__.return_value.read.return_value = b'{"message":"OK"}'
            self.assertEqual(api('GET', '/status', environment='sandbox'), {'message':'OK'})
            request = transport.call_args.args[0]
            self.assertEqual(request.full_url, 'https://api-sandbox.nowpayments.io/v1/status')
            self.assertEqual(request.get_header('User-agent'), 'TradeHum-Billing/1.0')

    def test_network_choice_binds_hosted_invoice_and_receipt(self):
        path = f'/billing/invoices/{self.invoice.pk}/crypto/'
        self.client.force_login(self.user)
        with patch('billing.nowpayments.merchant_currencies', return_value={'usdtbsc','usdttrc20'}):
            self.assertRedirects(self.client.post(path, {'action':'pay'}), path)
            self.assertContains(self.client.get(path), 'Tron (TRC20)')
            with patch('billing.nowpayments.api') as api:
                for network in ('', 'btc', 'usdterc20'):
                    response = self.client.post(path, {'action':'create', 'network':network})
                    self.assertContains(response, 'Choose an available USDT network', status_code=400)
                api.assert_not_called()
                api.return_value = {'id':'1001','invoice_url':'https://nowpayments.io/payment/?iid=1001'}
                self.client.post(path, {'action':'create', 'network':'usdttrc20'})
                self.assertEqual(api.call_args.args[2]['pay_currency'], 'usdttrc20')
        item = CryptoCheckout.objects.get(invoice=self.invoice)
        self.assertEqual(item.pay_currency, 'usdttrc20')
        self.assertEqual(self.verify(item).state, 'review')
        self.invoice.refresh_from_db()
        self.assertIsNone(self.invoice.paid_at)
        self.assertFalse(CryptoPayment.objects.get().credited)

    def test_small_bill_offers_manual_and_later_retry(self):
        self.client.force_login(self.user)
        path = f'/billing/invoices/{self.invoice.pk}/crypto/'
        with patch('billing.nowpayments.minimum_payment', return_value=Decimal('100.01')), patch('billing.nowpayments.api') as api:
            response = self.client.post(path, {'action':'pay'})
            self.assertContains(response, 'at least USD 100.01', status_code=400)
            self.assertContains(response, 'manual payment', status_code=400)
            api.assert_not_called()
        self.assertFalse(CryptoCheckout.objects.exists())
        self.assertEqual(self.create().state, 'ready')

    @patch('billing.nowpayments.merchant_currencies', return_value={'btc','usdttrc20','usdtbsc','usdterc20'})
    def test_bitcoin_is_opt_in_and_verified_in_its_own_units(self, merchant):
        from .nowpayments import enabled_networks
        self.assertEqual(set(enabled_networks('USD', environment='production')), {'btc','usdttrc20','usdtbsc','usdterc20'})
        self.assertNotIn('btc', enabled_networks('USDT', environment='production'))
        path = f'/billing/invoices/{self.invoice.pk}/crypto/'
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(path, {'action':'pay'}), path)
        self.assertContains(self.client.get(path), 'Payment currency and network')
        with patch('billing.nowpayments.api') as api:
            for network in ('', 'eth', 'usdt', 'btcln'):
                self.assertEqual(self.client.post(path, {'action':'create','network':network}).status_code, 400)
            api.assert_not_called()
            api.return_value = {'id':'1001','invoice_url':'https://nowpayments.io/payment/?iid=1001'}
            self.client.post(path, {'action':'create','network':'btc'})
            payload = api.call_args.args[2]
            self.assertEqual(payload['pay_currency'], 'btc')
            self.assertEqual(payload['price_currency'], 'usd')
            self.assertEqual(payload['ipn_callback_url'], 'https://billing.example.test/payments/nowpayments/ipn/')
        item = CryptoCheckout.objects.get(invoice=self.invoice)
        self.assertEqual(item.pay_currency, 'btc')
        self.assertContains(self.client.get(path), 'Bitcoin (BTC)')
        for _ in range(2):
            self.verify(item, pay_currency='btc', pay_amount='0.00123456', actually_paid='0.00123456')
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(), 1)

    @patch('billing.nowpayments.merchant_currencies', return_value={'btc','usdtbsc'})
    def test_bitcoin_wrong_network_and_small_amount_are_not_credited(self, merchant):
        from .crypto import checkout as create_checkout
        with patch('billing.nowpayments.api', return_value={'id':'1001','invoice_url':'https://nowpayments.io/payment/?iid=1001'}):
            item = create_checkout(self.user, self.invoice.pk, network='btc')
        for code, amount in (('usdtbsc','1'), ('btc','0.00123455')):
            self.verify(item, pay_currency=code, pay_amount='0.00123456', actually_paid=amount)
            self.invoice.refresh_from_db()
            self.assertIsNone(self.invoice.paid_at)
            self.assertFalse(CryptoPayment.objects.get().credited)

    def test_bitcoin_minimum_requires_usd_quote(self):
        with patch('billing.nowpayments.api', return_value={'currency_from':'btc','min_amount':'0.0002'}) as api:
            with self.assertRaises(ValidationError):
                minimum_payment('btc', 'USDT', 'production')
            api.assert_not_called()
            with self.assertRaises(ValidationError):
                minimum_payment('btc', 'USD', 'production')
            self.assertIn('fiat_equivalent=usd', api.call_args.args[1])
            api.return_value['fiat_equivalent'] = '17.60'
            self.assertEqual(minimum_payment('btc', 'USD', 'production'), Decimal('17.60'))

    def test_minimum_uses_invoice_units_and_fails_closed(self):
        with patch('billing.nowpayments.api', return_value={'min_amount':4, 'fiat_equivalent':'4.02'}) as api:
            self.assertEqual(minimum_payment('usdtbsc','USD','sandbox'), Decimal('4.02'))
            self.assertIn('fiat_equivalent=usd', api.call_args.args[1])
            self.assertEqual(minimum_payment('usdtbsc','USDT','sandbox'), Decimal('4'))
            self.assertNotIn('fiat_equivalent', api.call_args.args[1])
        for result in ({}, {'fiat_equivalent':'NaN'}, {'fiat_equivalent':0}):
            with patch('billing.nowpayments.api', return_value=result), self.assertRaises(ValidationError):
                minimum_payment('usdtbsc','USD','sandbox')

    def test_legacy_checkout_keeps_receipt_for_review(self):
        item = self.create()
        item.pay_currency = ''
        item.save(update_fields=['pay_currency'])
        self.client.force_login(self.user)
        page = self.client.get(f'/billing/invoices/{self.invoice.pk}/crypto/')
        self.assertNotContains(page, item.url)
        self.assertEqual(self.verify(item).state, 'review')
        self.assertFalse(CryptoPayment.objects.get().credited)

    def test_timeout_is_durable_without_duplicate_creation(self):
        with patch('billing.nowpayments.api',side_effect=ValidationError('Timeout')) as call:
            item=checkout(self.user,self.invoice.pk)
            self.assertEqual(item.state,'uncertain')
            checkout(self.user,self.invoice.pk);self.assertEqual(call.call_count,1)
        self.verify(item);self.invoice.refresh_from_db();self.assertIsNotNone(self.invoice.paid_at)

    def test_finished_duplicate_and_out_of_order_dont_extend_twice(self):
        from marketing.models import Signup
        from marketing.tracking import placement
        from marketing.report import comparison
        day = timezone.localdate()
        Signup.objects.create(user=self.user, day=day,
                              placement=placement(("telegram", "channel", "welcome", "pin_signup")))
        item=self.create();self.verify(item);self.sub.refresh_from_db();expiry=self.sub.paid_through
        self.verify(item);self.verify(item,payment_status='waiting');self.sub.refresh_from_db()
        self.assertEqual(self.sub.paid_through,expiry)
        campaign = comparison((day, day)).get()
        self.assertEqual((campaign.payers, campaign.revenue), (1, 100))
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(),1)
        self.assertEqual(CryptoEvent.objects.count(),1)

    def test_incomplete_statuses_do_not_grant_access(self):
        item=self.create()
        for status in ('waiting','confirming','confirmed','partially_paid','sending','expired','failed','refunded'):
            self.verify(item,payment_status=status);self.invoice.refresh_from_db();self.assertIsNone(self.invoice.paid_at)

    def test_pay_click_after_network_confirmation_opens_local_status(self):
        item = self.create()
        self.verify(item, payment_status='confirming')
        with patch('billing.nowpayments.api', return_value=self.receipt(item, payment_id='202',
                payment_status='expired', actually_paid='0')):
            self.assertEqual(verify_payment(item.pk, '202').state, 'pending')
        # Earlier checkouts could be marked ready by the last refreshed reference.
        CryptoCheckout.objects.filter(pk=item.pk).update(state='ready')
        self.client.force_login(self.user)
        url = f'/billing/invoices/{self.invoice.pk}/crypto/'
        self.assertRedirects(self.client.post(url, {'action':'pay'}), url)
        self.assertNotContains(self.client.get(url), 'Open secure crypto checkout')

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

    def test_verified_provider_receipt_before_downgrade_start_schedules_one_cycle(self):
        from .transitions import request_change
        record_payment(self.owner, self.invoice.pk, amount=Decimal(100), currency='USD',
                       paid_at=timezone.now(), method='bank', reference='initial')
        self.sub.refresh_from_db()
        boundary = self.sub.paid_through
        smaller = PackageVersion.objects.create(name='Small', mode='fixed', price=50, bundle_size=2)
        change = request_change(self.user, self.sub.pk, smaller.pk)
        self.invoice = change.invoice
        checkout_item = self.create()
        paid = timezone.now()
        for _ in range(2):
            self.verify(checkout_item, updated_at=paid.isoformat())
        change.refresh_from_db()
        self.sub.refresh_from_db()
        self.assertEqual((change.state, change.invoice.paid_at), ('scheduled', paid))
        self.assertEqual((self.sub.paid_through, self.sub.slots), (boundary, 4))
        self.assertEqual(entitlement(self.sub, boundary)['slots'], 2)
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(), 1)

    def test_verified_upgrade_receipt_is_credited_once_and_keeps_renewal_date(self):
        from .transitions import request_change
        paid = timezone.now()
        record_payment(self.owner,self.invoice.pk,amount=Decimal(100),currency='USD',
                       paid_at=paid,method='bank',reference='paid-current')
        self.sub.refresh_from_db()
        end = self.sub.paid_through
        larger = PackageVersion.objects.create(name='Eight',mode='fixed',price=150,bundle_size=8)
        change = request_change(self.user,self.sub.pk,larger.pk,8)
        self.invoice = change.invoice
        item = self.create()
        for _ in range(2):
            self.verify(item)
        self.sub.refresh_from_db()
        self.assertEqual((self.sub.slots,self.sub.paid_through),(8,end))
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(),1)

    def test_sandbox_receipt_never_grants_operational_access(self):
        with override_settings(NOWPAYMENTS_ENVIRONMENT='sandbox'):
            item=self.create();self.assertEqual(self.verify(item).state,'sandbox_verified')
        self.sub.refresh_from_db();self.assertIsNone(self.sub.paid_through)
        self.assertFalse(CryptoPayment.objects.get().credited)

    def test_partial_manual_then_remaining_crypto(self):
        record_payment(self.owner,self.invoice.pk,amount=Decimal(40),currency='USD',paid_at=timezone.now(),method='bank',reference='partial')
        item=self.create();self.assertEqual(item.amount,60)
        self.verify(item);self.invoice.refresh_from_db();self.assertEqual(payment_balance(self.invoice),0)
        self.client.force_login(self.user)
        document = self.client.get(f'/billing/invoices/{self.invoice.pk}/')
        self.assertContains(document, 'Bank transfer')
        self.assertContains(document, 'nowpayments · 101')
        self.assertEqual([row['amount'] for row in document.context['receipts']], [60, 40])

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
        self.client.force_login(self.user)
        url = f'/billing/invoices/{self.invoice.pk}/crypto/'
        with patch('billing.nowpayments.api') as api:
            page = self.client.get(url)
            self.assertContains(page, 'The invoice balance has changed')
            self.assertContains(page, 'Check payment status')
            self.assertNotContains(page, item.url)
            for action in ('pay', 'create'):
                page = self.client.post(url, {'action': action, 'open_provider': '1'})
                self.assertContains(page, 'The invoice balance has changed', status_code=400)
                self.assertNotContains(page, item.url, status_code=400)
            api.assert_not_called()
        self.assertEqual(self.verify(item).state,'review')
        self.invoice.refresh_from_db();self.assertIsNone(self.invoice.paid_at)

    def test_manual_receipt_during_provider_creation_stops_redirect(self):
        def create_at_provider(*args, **kwargs):
            record_payment(self.owner,self.invoice.pk,amount=Decimal(20),currency='USD',
                           paid_at=timezone.now(),method='bank',reference='received-while-creating')
            return {'id':'1001', 'invoice_url':'https://nowpayments.io/payment/?iid=1001'}
        self.client.force_login(self.user)
        with patch('billing.nowpayments.api', side_effect=create_at_provider) as api:
            page = self.client.post(f'/billing/invoices/{self.invoice.pk}/crypto/', {'action':'pay'})
        self.assertContains(page, 'The invoice balance has changed', status_code=400)
        self.assertNotContains(page, 'https://nowpayments.io/payment/', status_code=400)
        api.assert_called_once()
        self.assertEqual(CryptoCheckout.objects.get().provider_invoice_id, '1001')
        self.assertEqual(payment_balance(self.invoice), 80)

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
        self.assertEqual(entitlement(self.sub)['state'], 'expired')
        with patch('billing.nowpayments.api',return_value=self.receipt(item)) as call:
            result=self.client.post('/payments/nowpayments/ipn/',data=raw,content_type='application/json',HTTP_X_NOWPAYMENTS_SIG=signature)
            self.assertEqual(result.status_code,200);self.assertEqual(call.call_args.args[:2],('GET','/payment/101'))
        self.invoice.refresh_from_db();self.assertIsNotNone(self.invoice.paid_at)
        self.sub.refresh_from_db()
        self.assertEqual(payment_balance(self.invoice), Decimal('0'))
        self.assertEqual(entitlement(self.sub)['state'], 'paid')
        self.client.force_login(self.user)
        page = self.client.get(f'/billing/invoices/{self.invoice.pk}/crypto/')
        self.assertContains(page, 'Payment confirmed. Your billing access has been updated.')
        expiry = self.sub.paid_through
        with patch('billing.nowpayments.api', return_value=self.receipt(item)):
            duplicate = self.client.post('/payments/nowpayments/ipn/', data=raw,
                content_type='application/json', HTTP_X_NOWPAYMENTS_SIG=signature)
        self.assertEqual(duplicate.status_code, 200)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.paid_through, expiry)
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(), 1)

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
        from trading.services import create_draft_account
        from trading.tests import KEY, paid_payload
        with patch('trading.exness_report.lookup_fingerprint', return_value=uuid4()), \
                self.settings(ACCOUNT_FINGERPRINT_KEY=KEY, CAPACITY_HOSTLESS_FIXTURE=False), self.assertRaisesMessage(
            ValidationError, 'We’ll email you as soon as you can add your MT5 account.'
        ):
            create_draft_account(self.other, paid_payload())
        now=timezone.now()
        self.invoice=Invoice.objects.create(subscription=other_sub,kind='profit',amount=10,currency='USD',period_start=now-timedelta(days=1),period_end=now,
            access_end=now,maximum_access_end=now,due_at=now)
        with patch('billing.nowpayments.api',return_value={'id':'1002','invoice_url':'https://nowpayments.io/payment/?iid=1002'}):
            item=checkout(self.user,self.invoice.pk)
        with patch('billing.nowpayments.api',return_value=self.receipt(item,payment_id='102',invoice_id='1002')):
            verify_payment(item.pk,'102')
        self.assertEqual(entitlement(other_sub)['state'],'paid')


@override_settings(NOWPAYMENTS_ENABLED=True, NOWPAYMENTS_ENVIRONMENT='production',
    NOWPAYMENTS_API_KEY='fixture-key', NOWPAYMENTS_IPN_SECRET='fixture-secret',
    NOWPAYMENTS_PUBLIC_URL='https://billing.example.test', REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class MerchantCoinTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('buyer', 'buyer@example.test')
        plan = PackageVersion.objects.create(name='Solo', mode='fixed', price=100)
        self.invoice = choose_plan(self.user, plan.pk).invoices.get()
        self.path = f'/billing/invoices/{self.invoice.pk}/crypto/'
        self.client.force_login(self.user)

    def test_all_four_methods_from_selection_through_signed_receipt_and_retry(self):
        from django.test import Client
        methods = ['btc', 'usdtbsc', 'usdttrc20', 'usdterc20']
        dashboard = {'selectedCurrencies': methods}
        for index, code in enumerate(methods):
            with self.subTest(method=code):
                user = get_user_model().objects.create_user(f'buyer{index}', f'buyer{index}@example.test')
                plan = self.invoice.subscription.package
                sub = choose_plan(user, plan.pk)
                invoice = sub.invoices.get()
                url = f'/billing/invoices/{invoice.pk}/crypto/'
                self.client.force_login(user)
                iid, pid = str(600 + index), str(700 + index)
                target = 'https://nowpayments.io/payment/?iid=' + iid
                with patch('billing.nowpayments.api', side_effect=[
                        dashboard, dashboard, {'currency_from':code, 'fiat_equivalent':'5.21'},
                        {'id':iid, 'invoice_url':target}]) as api:
                    page = self.client.get(url)
                    self.assertContains(page, f'value="{code}"')
                    self.assertRedirects(self.client.post(url, {'action':'create', 'network':code,
                        'open_provider':'1'}), target, fetch_redirect_response=False)
                    self.assertEqual(api.call_args.args[:2], ('POST', '/invoice'))
                    payload = api.call_args.args[2]
                self.assertEqual(payload['ipn_callback_url'], 'https://billing.example.test/payments/nowpayments/ipn/')
                self.assertEqual(payload['pay_currency'], code)
                self.assertTrue(payload['is_fixed_rate'])
                amount = '0.00123' if code == 'btc' else '100'
                receipt = {'payment_id':pid, 'invoice_id':iid, 'order_id':payload['order_id'],
                    'price_amount':payload['price_amount'], 'price_currency':'usd', 'payment_status':'finished',
                    'pay_currency':code, 'pay_amount':amount, 'actually_paid':amount}
                body = json.dumps(receipt)
                canonical = json.dumps(receipt, sort_keys=True, separators=(',', ':')).encode()
                hook = Client()
                def notify(secret):
                    sig = hmac.new(secret, canonical, hashlib.sha512).hexdigest()
                    return hook.post(reverse('nowpayments-ipn'), data=body,
                                     content_type='application/json', HTTP_X_NOWPAYMENTS_SIG=sig)
                with patch('billing.nowpayments.api', return_value=receipt) as api:
                    self.assertEqual(notify(b'wrong-secret').status_code, 400)
                    api.assert_not_called()
                    self.assertEqual(notify(b'fixture-secret').status_code, 200)
                    api.assert_called_once_with('GET', '/payment/' + pid, environment='production')
                    sub.refresh_from_db()
                    expiry = sub.paid_through
                    self.assertIsNotNone(expiry)
                    self.assertEqual(notify(b'fixture-secret').status_code, 200)
                sub.refresh_from_db()
                self.assertEqual(sub.paid_through, expiry)
                self.assertEqual(CryptoPayment.objects.filter(checkout__invoice=invoice, credited=True).count(), 1)
                self.assertEqual(CryptoEvent.objects.filter(checkout__invoice=invoice).count(), 1)
                self.assertEqual(payment_balance(invoice), 0)

    def test_dashboard_selection_uses_the_current_merchant_and_environment(self):
        from .nowpayments import enabled_networks
        for env, host in [('production', 'api.nowpayments.io'), ('sandbox', 'api-sandbox.nowpayments.io')]:
            with self.subTest(env=env), self.settings(NOWPAYMENTS_ENVIRONMENT=env), \
                    patch('billing.nowpayments.build_opener') as opener:
                transport = opener.return_value.open
                transport.return_value.__enter__.return_value.read.return_value = json.dumps({
                    'selectedCurrencies': ['BtC', 'USDTTRC20', 'USDTBSC', 'usdterc20', 'USDTBSC',
                                           'ETH', 'BTCLN', 'USDC', 'USDT', 'WBTC'],
                }).encode()
                self.assertEqual(set(enabled_networks('USD', environment=env)),
                                 {'btc', 'usdtbsc', 'usdttrc20', 'usdterc20'})
                request = transport.call_args.args[0]
                self.assertEqual(request.full_url, f'https://{host}/v1/merchant/coins')
                self.assertEqual(request.get_method(), 'GET')
                self.assertEqual(request.get_header('X-api-key'), 'fixture-key')

    def test_dashboard_change_never_substitutes_a_different_coin_on_submit(self):
        with patch('billing.nowpayments.api', return_value={'selectedCurrencies':['BTC']}) as provider:
            response = self.client.get(self.path)
            self.assertContains(response, 'name="network" value="btc"')
            missing = self.client.post(self.path, {'action':'create'})
            self.assertContains(missing, 'Choose a payment currency and network', status_code=400)
            self.assertFalse(CryptoCheckout.objects.exists())
            provider.return_value = {'selectedCurrencies':['USDTTRC20']}
            response = self.client.post(self.path, {'action':'create','network':'btc'})
            self.assertContains(response, 'Choose an available USDT network', status_code=400)
            self.assertContains(response, 'name="network" value="usdttrc20"', status_code=400)
            self.assertTrue(all(c.args == ('GET', '/merchant/coins') for c in provider.call_args_list))
            self.assertFalse(CryptoCheckout.objects.exists())

    def test_empty_invalid_and_unavailable_lists_never_enable_a_default(self):
        for data in ({}, {'selectedCurrencies':'BTC'}, {'selectedCurrencies':[None,'btc']},
                     {'selectedCurrencies':[]}, {'selectedCurrencies':['ETH']}, ValidationError('Unavailable')):
            with self.subTest(data=data), patch('billing.nowpayments.api') as provider:
                if isinstance(data, ValidationError):
                    provider.side_effect = data
                else:
                    provider.return_value = data
                response = self.client.get(self.path)
                self.assertContains(response, 'Reload payment methods')
                self.assertNotContains(response, 'Continue to crypto payment')
                provider.reset_mock()
                response = self.client.post(self.path, {'action':'pay'})
                self.assertContains(response, 'Online checkout is unavailable', status_code=400)
                provider.assert_called_once_with('GET', '/merchant/coins', environment='production', timeout=5)
                self.assertFalse(CryptoCheckout.objects.exists())

    def test_one_coin_direct_payment_existing_invoice_and_receipt_survive_dashboard_change(self):
        target = 'https://nowpayments.io/payment/?iid=501'
        with patch('billing.nowpayments.api', side_effect=[
                {'selectedCurrencies':['BTC', 'ETH']},
                {'currency_from':'btc', 'fiat_equivalent':5},
                {'id':'501', 'invoice_url':target}]) as provider:
            self.assertRedirects(self.client.post(self.path, {'action':'pay'}), target, fetch_redirect_response=False)
            self.assertEqual(provider.call_count, 3)
            self.assertEqual(provider.call_args.args[2]['pay_currency'], 'btc')
        item = CryptoCheckout.objects.get(invoice=self.invoice)
        with patch('billing.nowpayments.merchant_currencies', side_effect=AssertionError('Unexpected lookup')), \
                patch('billing.nowpayments.api', return_value={
                    'payment_id':'502','invoice_id':'501','order_id':str(item.pk),'payment_status':'finished',
                    'price_amount':'100','price_currency':'usd','pay_currency':'btc',
                    'pay_amount':'0.001','actually_paid':'0.001'}):
            self.assertEqual(checkout(self.user, self.invoice.pk).pk, item.pk)
            self.assertEqual(verify_payment(item.pk, '502').state, 'paid')


@override_settings(CRYPTO_PROVIDER='nowpayments', NOWPAYMENTS_ENABLED=True,
    NOWPAYMENTS_ENVIRONMENT='production', NOWPAYMENTS_PUBLIC_URL='https://billing.example.test',
    NOWPAYMENTS_API_KEY='fixture-private-key', NOWPAYMENTS_IPN_SECRET='fixture-private-secret',
    REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class MerchantSettingsTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser('admin', 'admin@example.test')
        self.path = reverse('nowpayments-settings')
        self.client.force_login(self.owner)
        self.api = self.enterContext(patch('billing.nowpayments.api'))

    def test_owner_only_including_fragment_navigation_and_command(self):
        from portal.navigation import destinations
        self.assertNotIn(self.path, [link['url'] for link in destinations(False, '/')])
        self.assertIn(self.path, [link['url'] for link in destinations(True, self.path) if link['active']])
        self.assertEqual(self.client.post(self.path).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.get(self.path + '?check=1').status_code, 302)
        self.client.force_login(get_user_model().objects.create_user('member', is_staff=True))
        self.assertEqual(self.client.get(self.path).status_code, 403)
        self.assertEqual(self.client.get(self.path + '?check=1', HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code, 403)
        with self.assertRaises(PermissionDenied):
            call_command('product_billing_operations', '--owner', 'member', 'nowpayments-status')
        self.api.assert_not_called()

    def test_status_and_command_are_read_only_and_exclude_unrelated_assets(self):
        responses = [{'selectedCurrencies':['USDTBSC','BNBBSC','BTC']},
                     {'currency_from':'usdtbsc','fiat_equivalent':'4.8531'}, ValidationError('private response')]
        self.api.side_effect = responses * 2
        response = self.client.get(self.path + '?check=1')
        for label in ('API key verified', '4.86', 'Minimum unavailable', 'None received', 'None yet',
                      'https://billing.example.test/payments/nowpayments/ipn/', '1 additional merchant selection'):
            self.assertContains(response, label)
        self.assertIn('no-store', response['Cache-Control'])
        output = StringIO()
        call_command('product_billing_operations', '--owner', 'admin', 'nowpayments-status', stdout=output)
        report = json.loads(output.getvalue())
        self.assertEqual([row['code'] for row in report['methods']], ['usdtbsc', 'btc'])
        self.assertEqual(report['methods'][0]['minimum_usd'], '4.86')
        self.assertTrue(report['api_verified'])
        for value in ('fixture-private', 'private response', 'BNBBSC'):
            self.assertNotContains(response, value)
            self.assertNotIn(value, output.getvalue())
        self.assertEqual(self.api.call_count, 6)
        self.assertTrue(all(c.args[0] == 'GET' for c in self.api.call_args_list))
        self.assertFalse(CryptoCheckout.objects.exists())
        self.assertFalse(Invoice.objects.exists())

    def test_configuration_error_merchant_failure_and_empty_selection_are_distinct(self):
        for config in ({'NOWPAYMENTS_IPN_SECRET':''}, {'NOWPAYMENTS_API_KEY':''},
                       {'NOWPAYMENTS_ENABLED':False}, {'CRYPTO_PROVIDER':'other'},
                       {'NOWPAYMENTS_PUBLIC_URL':'https://user:password@example.test'}):
            with self.subTest(config=config), self.settings(**config):
                response = self.client.get(self.path + '?check=1')
                self.assertContains(response, 'Connection unverified')
                self.assertNotContains(response, 'user:password')
        self.api.assert_not_called()
        self.api.side_effect = [ValidationError('fixture-private-key'), {'selectedCurrencies':[]}]
        failed = self.client.get(self.path + '?check=1')
        self.assertContains(failed, 'Could not load merchant coins')
        self.assertNotContains(failed, 'fixture-private')
        empty = self.client.get(self.path + '?check=1')
        self.assertContains(empty, 'API key verified')
        self.assertContains(empty, 'Choose a supported currency')

    def test_receipt_alone_does_not_prove_signed_delivery_or_cross_environments(self):
        self.api.return_value = {'selectedCurrencies':[]}
        user = get_user_model().objects.create_user('payer')
        plan = PackageVersion.objects.create(name='Solo', mode='fixed', price=100)
        invoice = choose_plan(user, plan.pk).invoices.get()
        item = CryptoCheckout.objects.create(invoice=invoice, environment='production', amount=100, currency='USD')
        payment = CryptoPayment.objects.create(checkout=item, environment='production', payment_id='901',
            provider_status='finished', credited=True, verified_at=timezone.now())
        report = self.client.get(self.path + '?check=1').context['report']
        self.assertIsNotNone(report['last_credit'])
        self.assertIsNone(report['last_notification'])
        CryptoEvent.objects.create(checkout=item, payment=payment, environment='production', digest='a' * 64)
        self.assertIsNotNone(self.client.get(self.path + '?check=1').context['report']['last_notification'])
        with self.settings(NOWPAYMENTS_ENVIRONMENT='sandbox'):
            response = self.client.get(self.path + '?check=1')
            self.assertNotContains(response, 'account.nowpayments.io')
            self.assertContains(response, 'None received')
            self.assertIsNone(response.context['report']['last_credit'])
