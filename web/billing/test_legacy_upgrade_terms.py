from datetime import timedelta
from decimal import Decimal
from importlib import import_module

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.utils import timezone

from .models import BillingAudit, Invoice, ManualPayment, PackageVersion, Subscription
from .proration import upgrade_terms


class LegacyUpgradeReceiptTests(TestCase):
    def test_attribute_only_an_unambiguous_initial_payment(self):
        customer = get_user_model().objects.create_user('legacy-member')
        plan = PackageVersion.objects.create(name='One per bundle', mode='bundle', price=1, bundle_size=1)
        start = timezone.now()
        end = start + timedelta(days=30)
        sub = Subscription.objects.create(owner=customer, package=plan, slots=2, paid_through=end)
        choice = BillingAudit.objects.create(actor=customer,subscription=sub,action='plan_selected',
                                            after={'package':str(plan.pk),'slots':1})
        BillingAudit.objects.filter(pk=choice.pk).update(recorded_at=start-timedelta(minutes=15))
        bill = Invoice.objects.create(subscription=sub,kind='monthly',period_start=start,period_end=end,
                                      service_end=end,access_end=start,maximum_access_end=start,amount=1,
                                      currency=plan.currency,paid_at=start)
        Invoice.objects.filter(pk=bill.pk).update(payment_reference=f'manual:{bill.pk}')
        receipt = ManualPayment.objects.create(invoice=bill,actor=customer,reference='original',amount=2,
                                               currency=plan.currency,method='other',paid_at=start)
        recover = import_module('billing.migrations.0030_initial_manual_receipt_terms').attribute_initial_manual_receipts
        with connection.schema_editor(atomic=False) as editor:
            recover(apps, editor)
            bill.refresh_from_db()
            self.assertIsNone(bill.billed_package_id)
            ManualPayment.objects.filter(pk=receipt.pk).update(amount=1)
            recover(apps, editor)
            recover(apps, editor)
        bill.refresh_from_db()
        self.assertEqual((bill.billed_package_id,bill.billed_slots,bill.amount),(plan.pk,1,Decimal('1.00')))
        terms = upgrade_terms(sub,plan,3,start + timedelta(days=15))
        self.assertEqual((terms['credit'],terms['charge'],terms['total']),('0.50','1.50','1.00'))
