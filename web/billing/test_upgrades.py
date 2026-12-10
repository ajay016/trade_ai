from datetime import datetime, timedelta, timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from .commercial import request_renewal_invoice, record_payment
from .models import PackageVersion, Subscription
from .presentation import billing_summary
from .services import entitlement, issue_invoice, settle_verified_invoice
from .transitions import keep_current_and_renew, prepare_change, request_change


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class UpgradeTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('alice','alice@example.test')
        self.admin = get_user_model().objects.create_superuser('admin','admin@example.test')
        self.base = PackageVersion.objects.create(name='Single',mode='fixed',price=100)
        self.higher = PackageVersion.objects.create(name='Duo',mode='fixed',bundle_size=2,price=150)
        self.sub = Subscription.objects.create(owner=self.user,package=self.base,slots=1)
        self.start = datetime(2027,4,1,tzinfo=timezone.utc)
        self.now = self.start + timedelta(days=10)
        self.end = self.start + timedelta(days=30)
        bill = issue_invoice(self.sub.pk, at=self.start)
        settle_verified_invoice(bill.pk, 'first',bill.amount,bill.currency,self.start)
        self.client.force_login(self.user)

    def change(self):
        return request_change(self.user,self.sub.pk,self.higher.pk,2,at=self.now)

    def test_upgrade_invoice_partial_payment_and_repeated_upgrade(self):
        renewal = request_renewal_invoice(self.user,self.sub.pk,at=self.now)
        change = self.change()
        bill = change.invoice
        self.assertEqual(self.change().invoice_id,bill.pk)
        bill.refresh_from_db()
        self.assertEqual((bill.amount,bill.upgrade_terms['used_value'],bill.upgrade_terms['credit']),
                         (Decimal('33.33'),'33.33','66.67'))
        for suffix in ('','crypto/'):
            page=self.client.get(f'/billing/invoices/{bill.pk}/{suffix}')
            for text in ('New package for remaining time','Unused credit applied','66.67','33.33','150.00'):
                self.assertContains(page,text)
        def pay(amount,reference):
            record_payment(self.admin,bill.pk,amount=Decimal(amount),currency='USD',method='bank',
                           paid_at=self.now,at=self.now,reference=reference)
        pay('10','partial')
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.slots,1)
        pay('23.33','completion')
        pay('23.33','completion')
        self.sub.refresh_from_db()
        self.assertEqual((self.sub.slots,self.sub.paid_through),(2,self.end))
        renewal.refresh_from_db()
        self.assertTrue(renewal.withdrawn)
        replacement=request_renewal_invoice(self.user,self.sub.pk,at=self.now)
        self.assertEqual(replacement.amount,150)
        largest=PackageVersion.objects.create(name='Three',mode='fixed',bundle_size=3,price=210)
        second=request_change(self.user,self.sub.pk,largest.pk,3,at=self.start+timedelta(days=20)).invoice
        self.assertEqual(second.amount,Decimal('20.00'))
        self.assertEqual(second.upgrade_terms['old_rate'],'150.00')

    def test_prepaid_return_and_boundary(self):
        future = request_renewal_invoice(self.user,self.sub.pk,at=self.now)
        settle_verified_invoice(future.pk,'early',future.amount,'USD',self.now)
        bill=self.change().invoice
        settle_verified_invoice(bill.pk,'upgrade',Decimal('33.33'),'USD',self.now)
        self.sub.refresh_from_db()
        self.assertEqual(entitlement(self.sub,self.now)['slots'],2)
        self.assertEqual(entitlement(self.sub,self.end)['slots'],1)
        restore=self.sub.package_changes.get(state='prepaid_return')
        prepare_change(restore.pk,at=self.end)
        self.sub.refresh_from_db()
        self.assertEqual((self.sub.package_id,self.sub.paid_through),(self.base.pk,future.period_end))

    def test_expired_untouched_quote_reissued_as_fresh_cycle(self):
        change = self.change()
        old = change.invoice
        change = prepare_change(change.pk,at=self.end)
        old.refresh_from_db()
        self.assertTrue(old.withdrawn)
        self.assertEqual((change.invoice.amount,change.invoice.upgrade_terms),(150,None))

    def test_reminder_and_quote_boundary(self):
        self.assertFalse(billing_summary(self.user,at=self.end-timedelta(days=10,microseconds=1))['renewal_reminder'])
        self.assertTrue(billing_summary(self.user,at=self.end-timedelta(days=10))['renewal_reminder'])
        bill=self.change().invoice
        with self.assertRaisesMessage(ValidationError,'outside its billing period'):
            settle_verified_invoice(bill.pk,'late',Decimal('33.33'),'USD',self.end)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.package_id,self.base.pk)

    def test_paid_downgrade_survives_current_cycle_upgrade(self):
        cheap = PackageVersion.objects.create(name='Budget',mode='fixed',price=50)
        future = request_change(self.user,self.sub.pk,cheap.pk,1,at=self.now)
        settle_verified_invoice(future.invoice_id,'prepaid-smaller',Decimal(50),'USD',self.now)
        upgrade = self.change()
        settle_verified_invoice(upgrade.invoice_id,'upgrade-now',Decimal('33.33'),'USD',self.now)
        self.sub.refresh_from_db()
        self.assertEqual(entitlement(self.sub,self.now)['slots'],2)
        self.assertEqual(entitlement(self.sub,self.end)['slots'],1)
        prepare_change(future.pk,at=self.end)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.package_id,cheap.pk)
        self.assertEqual(self.sub.paid_through,future.invoice.period_end)

    def test_cancel_unpaid_change_and_keep_receipt_evidence(self):
        item = self.change()
        bill = keep_current_and_renew(self.user,self.sub.pk,item.pk)
        self.assertEqual((bill.kind,bill.amount,bill.period_start),('monthly',100,self.end))
        self.assertTrue(self.sub.invoices.get(pk=item.invoice_id).withdrawn)
        later=request_change(self.user,self.sub.pk,self.higher.pk,2,at=self.now+timedelta(seconds=1))
        record_payment(self.admin,later.invoice_id,amount=Decimal('1.00'),currency='USD',method='bank',
                       reference='part',paid_at=self.now+timedelta(seconds=2),at=self.now+timedelta(seconds=2))
        with self.assertRaisesMessage(ValidationError,'payment activity'):
            keep_current_and_renew(self.user,self.sub.pk,later.pk)
        self.assertFalse(self.sub.invoices.get(pk=later.invoice_id).withdrawn)

    def test_subcent_upgrade_never_opens_a_paid_checkout(self):
        change=request_change(self.user,self.sub.pk,self.higher.pk,2,at=self.end-timedelta(microseconds=1))
        self.assertEqual(change.state,'completed')
        self.assertEqual(change.invoice.amount,0)
        self.assertIsNotNone(change.invoice.paid_at)

    def test_reminder_persists_through_partial_payment_and_clears_on_full_payment(self):
        at = self.end - timedelta(days=10)
        bill = request_renewal_invoice(self.user, self.sub.pk, at=at)
        for amount, days in [(40, 10), (60, 9)]:
            at = self.end - timedelta(days=days)
            summary = billing_summary(self.user, at=at)
            self.assertIn(f'expires in {days} days', summary['renewal_message'])
            self.assertTrue(summary['renew_via_subscription'])
            record_payment(self.admin, bill.pk, amount=Decimal(amount), currency='USD', method='bank',
                           reference=f'partial-{amount}', paid_at=at, at=at)
        self.assertFalse(billing_summary(self.user, at=at)['renewal_reminder'])
        self.sub.refresh_from_db()
        self.assertGreater(self.sub.paid_through, self.end)

    def test_catalogue_revision_cannot_sell_the_active_term_twice(self):
        revision = PackageVersion.objects.create(name='Single revised', mode='fixed', price=120,
                                                 catalogue_key=self.base.pk)
        with self.assertRaisesMessage(ValidationError, 'already active'):
            request_change(self.user, self.sub.pk, revision.pk, 1, at=self.now)
        self.assertFalse(self.sub.package_changes.exists())
        self.assertEqual(self.sub.invoices.count(), 1)

    def test_stale_renew_button_returns_paid_invoice(self):
        marker = self.end.isoformat()
        bill=request_renewal_invoice(self.user,self.sub.pk,at=self.now,expected_start=marker)
        settle_verified_invoice(bill.pk,'early-renew',bill.amount,'USD',self.now)
        again=request_renewal_invoice(self.user,self.sub.pk,at=self.now,expected_start=marker)
        self.assertEqual(again.pk,bill.pk)
        self.assertFalse(self.sub.invoices.filter(paid_at__isnull=True).exists())

    def test_settlement_checks_current_allowance_again(self):
        bill = self.change().invoice
        Subscription.objects.filter(pk=self.sub.pk).update(slots=3)
        with self.assertRaisesMessage(ValidationError, 'allowance changed'):
            settle_verified_invoice(bill.pk,'stale-allowance',bill.amount,'USD',self.now)
        bill.refresh_from_db()
        self.assertIsNone(bill.paid_at)

    def test_expired_checkout_explains_the_next_step(self):
        from unittest.mock import patch
        bill = self.change().invoice
        with patch('billing.crypto_views.timezone') as checkout_clock:
            checkout_clock.now.return_value = self.end
            response = self.client.get(f'/billing/invoices/{bill.pk}/crypto/')
        self.assertContains(response, 'Upgrade quote expired')
        self.assertContains(response, 'View subscription')
        self.assertNotContains(response, 'arrange a manual payment')
