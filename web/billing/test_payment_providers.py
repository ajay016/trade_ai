"""A synthetic second adapter proves portability without implementing Cryptomus."""
from unittest.mock import patch
from django.test import TestCase,override_settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError,transaction
from . import test_nowpayments as fixtures
from .crypto import checkout,verify_payment,notification
from .models import CryptoCheckout,CryptoPayment,CryptoEvent
from .commercial import choose_plan
from .payment_providers import PROVIDERS


class FixtureProvider:
    code='fixture';label='Synthetic provider';checkout_hosts=('checkout.example.test',)
    def configuration(self):return 'production','https://billing.example.test'
    def identifier(self,value):return str(value)
    def prepare_payment(self, requested, currency, environment): return 'usdt', 0
    def create_invoice(self,item,invoice,origin):return '1001','https://checkout.example.test/pay'
    def fetch_receipt(self,item,payment_id):
        return {'invoice_id':'1001','payment_id':payment_id,'order_id':str(item.pk),
            'price_amount':str(item.amount),'price_currency':item.currency,'payment_status':'finished',
            'pay_amount':'100','actually_paid':'100','pay_currency':'usdt'}
    def notification_reference(self,raw,headers):return raw.decode(),'101'


@override_settings(CRYPTO_PROVIDER='nowpayments',NOWPAYMENTS_ENABLED=True,NOWPAYMENTS_ENVIRONMENT='production',
    NOWPAYMENTS_API_KEY='fixture',NOWPAYMENTS_IPN_SECRET='fixture',PUBLIC_WEB_URL='https://billing.example.test',
    REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ProviderBoundaryTests(TestCase):
    setUp=fixtures.CryptoTests.setUp
    create=fixtures.CryptoTests.create
    receipt=fixtures.CryptoTests.receipt

    def test_existing_checkout_keeps_provider_after_default_changes(self):
        old=self.create()
        with override_settings(CRYPTO_PROVIDER='not-implemented'),patch('billing.nowpayments.api',return_value=self.receipt(old)) as api:
            self.assertEqual(checkout(self.user,self.invoice.pk).pk,old.pk)
            api.assert_not_called()
            verify_payment(old.pk,'101')
        self.invoice.refresh_from_db();self.assertIsNotNone(self.invoice.paid_at)

    def test_unknown_provider_does_not_silently_fallback(self):
        with override_settings(CRYPTO_PROVIDER='cryptomus'),self.assertRaises(ValidationError):
            checkout(self.user,self.invoice.pk)
        self.assertFalse(CryptoCheckout.objects.exists())

    def test_two_adapters_can_reuse_external_ids_without_double_credit(self):
        old=self.create()
        other_sub=choose_plan(self.other,self.package.pk,slots=4)
        other_invoice=other_sub.invoices.get()
        with patch.dict(PROVIDERS,fixture=FixtureProvider()),override_settings(CRYPTO_PROVIDER='fixture'):
            new=checkout(self.other,other_invoice.pk)
            self.assertEqual(new.provider,'fixture')
            verify_payment(new.pk,'101',event_digest='a'*64)
            verify_payment(new.pk,'101',event_digest='a'*64)
            with patch('billing.nowpayments.api',return_value=self.receipt(old)):
                verify_payment(old.pk,'101',event_digest='a'*64)
        self.assertEqual(CryptoPayment.objects.filter(credited=True).count(),2)
        self.assertEqual(CryptoEvent.objects.count(),2)
        other_invoice.refresh_from_db();self.assertIsNotNone(other_invoice.paid_at)

    def test_valid_other_provider_notification_cannot_credit_original(self):
        old=self.create()
        with patch.dict(PROVIDERS,fixture=FixtureProvider()),patch('billing.nowpayments.api') as api,self.assertRaises(ValidationError):
            notification('fixture',str(old.pk).encode(),{})
        api.assert_not_called();self.assertFalse(CryptoPayment.objects.exists())

    def test_receipt_uniqueness_is_provider_and_environment_scoped(self):
        old=self.create()
        from django.utils import timezone
        CryptoPayment.objects.create(checkout=old,provider='nowpayments',environment='production',payment_id='same',verified_at=timezone.now())
        CryptoPayment.objects.create(checkout=old,provider='nowpayments',environment='sandbox',payment_id='same',verified_at=timezone.now())
        with self.assertRaises(IntegrityError),transaction.atomic():
            CryptoPayment.objects.create(checkout=old,provider='nowpayments',environment='production',payment_id='same',verified_at=timezone.now())

    def test_common_service_still_rejects_wrong_amount_from_second_adapter(self):
        adapter=FixtureProvider()
        with patch.dict(PROVIDERS,fixture=adapter),override_settings(CRYPTO_PROVIDER='fixture'):
            item=checkout(self.user,self.invoice.pk)
            receipt=adapter.fetch_receipt(item,'uuid-reference')
            receipt['price_amount']='1'
            with patch.object(adapter,'fetch_receipt',return_value=receipt),self.assertRaises(ValidationError):
                verify_payment(item.pk,'uuid-reference')
        self.assertFalse(CryptoPayment.objects.exists())

    def test_migration_backfills_existing_receipt_environment(self):
        from importlib import import_module
        from django.apps import apps
        from django.db import connection
        from django.utils import timezone
        item=self.create();item.environment='sandbox';item.save(update_fields=['environment'])
        receipt=CryptoPayment.objects.create(checkout=item,payment_id='old',verified_at=timezone.now(),environment='')
        event=CryptoEvent.objects.create(checkout=item,payment=receipt,digest='b'*64,environment='')
        with connection.schema_editor() as editor:
            import_module('billing.migrations.0016_crypto_provider_boundaries').backfill(apps,editor)
        receipt.refresh_from_db();event.refresh_from_db()
        self.assertEqual((receipt.provider,receipt.environment),('nowpayments','sandbox'))
        self.assertEqual((event.provider,event.environment),('nowpayments','sandbox'))
