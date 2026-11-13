from unittest.mock import patch
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from django.test import TestCase,TransactionTestCase,override_settings
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import connections
from django.utils import timezone
from . import test_nowpayments as helpers
from .models import CryptoPayment,BillingNotice
from .notifications import deliver,resend
from .nowpayments import checkout,verify_payment
from .scheduler import configure


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,BILLING_EMAIL_ENABLED=True,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',PUBLIC_WEB_URL='https://billing.example.test',
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class DeliveryTests(TestCase):
    setUp=helpers.CryptoTests.setUp

    def test_email_once_and_explicit_retry_with_receipt_status(self):
        self.user.email_verified_at=timezone.now();self.user.save()
        self.assertEqual(deliver()['emails_sent'],1)
        self.assertEqual(deliver()['emails_sent'],0);self.assertEqual(len(mail.outbox),1)
        item=BillingNotice.objects.get();self.assertEqual(item.state,'sent')
        resend(self.owner,item.pk);self.assertEqual(deliver()['emails_sent'],1)

    def test_uncertain_smtp_response_not_blindly_retried(self):
        self.user.email_verified_at=timezone.now();self.user.save()
        with patch('billing.notifications.EmailMessage.send',side_effect=OSError('private sender detail')):
            self.assertEqual(deliver()['email_review'],1)
        item=BillingNotice.objects.get();self.assertEqual(item.state,'uncertain');self.assertNotIn('private',item.detail)
        with patch('billing.notifications.EmailMessage.send') as sender:
            deliver();sender.assert_not_called()

    def test_disabled_emails_and_unverified_address_never_send(self):
        with override_settings(BILLING_EMAIL_ENABLED=False),patch('billing.notifications.EmailMessage.send') as sender:
            self.assertFalse(deliver()['email_enabled']);sender.assert_not_called()
        self.assertEqual(deliver()['emails_sent'],0);self.assertEqual(BillingNotice.objects.get().state,'skipped')

    def test_windows_schedule_uses_fixed_script_and_hidden_process(self):
        with patch('billing.scheduler.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout='{"installed":true,"enabled":true}')) as run:
            self.assertTrue(configure(self.owner,'Install')['enabled'])
            args=run.call_args.args[0]
            self.assertIn('product_billing_task.ps1',args[6]);self.assertEqual(args[-1],'Install')
            self.assertIn('creationflags',run.call_args.kwargs)
        with patch('billing.scheduler.subprocess.run',return_value=SimpleNamespace(returncode=1,stdout='',stderr='private')):
            with self.assertRaises(ValidationError):configure(self.owner,'Install')


@override_settings(NOWPAYMENTS_ENABLED=True,NOWPAYMENTS_ENVIRONMENT='production',NOWPAYMENTS_API_KEY='fixture',
    NOWPAYMENTS_IPN_SECRET='fixture',PUBLIC_WEB_URL='https://billing.example.test',
    REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CryptoConcurrencyTests(TransactionTestCase):
    setUp=helpers.CryptoTests.setUp
    create=helpers.CryptoTests.create
    receipt=helpers.CryptoTests.receipt

    def test_two_completed_notifications_credit_exactly_once(self):
        item=self.create();receipt=self.receipt(item)
        def run():
            try:return verify_payment(item.pk,'101').state
            finally:connections.close_all()
        with patch('billing.nowpayments.api',return_value=receipt),ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:run(),range(2)))
        self.assertEqual(results,['paid','paid'])
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(),1)
        self.sub.refresh_from_db();self.assertIsNotNone(self.sub.paid_through)

    def test_two_checkout_clicks_share_one_provider_invoice(self):
        def run():
            try:return checkout(self.user,self.invoice.pk).pk
            finally:connections.close_all()
        with patch('billing.nowpayments.api',return_value={'id':'1001','invoice_url':'https://nowpayments.io/payment/?iid=1001'}) as provider,ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:run(),range(2)))
        self.assertEqual(results[0],results[1]);self.assertEqual(provider.call_count,1)
