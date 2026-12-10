from datetime import datetime, timedelta, timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from unittest.mock import patch
from operations.entry_access import subscription_access
from trading.models import TradingAccount

from .commercial import record_payment, request_renewal_invoice
from .jobs import tick
from .models import Invoice, PackageAccountChoice, PackageVersion, Subscription
from .services import entitlement
from .transitions import prepare_change, request_change


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class PrepaidCycleTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('owner','owner@example.test')
        self.user = get_user_model().objects.create_user('member','member@example.test')
        self.current = PackageVersion.objects.create(name='Four', mode='fixed', bundle_size=4, price=100)
        self.smaller = PackageVersion.objects.create(name='Two', mode='fixed', bundle_size=2, price=50)
        self.boundary = datetime(2027,2,28,10,30,tzinfo=timezone.utc)
        self.end = datetime(2027,3,31,10,30,tzinfo=timezone.utc)
        self.early = self.boundary - timedelta(days=14)
        self.sub = Subscription.objects.create(owner=self.user,package=self.current,slots=4,
            anchor_day=31,anchor_time=self.boundary.time(),paid_through=self.boundary)

    def test_hosting_selection_authentication_boundary_and_expansion(self):
        from django.core.exceptions import PermissionDenied
        from .downgrade import save_selection
        from .account_choices import allocate
        own = [TradingAccount.objects.create(owner=self.user,environment='live',label=str(i)) for i in range(4)]
        stranger = get_user_model().objects.create_user('stranger','stranger@example.test')
        foreign = TradingAccount.objects.create(owner=stranger)
        change = request_change(self.user,self.sub.pk,self.smaller.pk,2,at=self.early)
        self.pay(change.invoice,50,'smaller-hosting',self.early)
        choice = [own[2].pk, own[3].pk]
        from operations.models import AccountRuntimeControl
        AccountRuntimeControl.objects.create(account=own[2], desired='running')
        with patch('django.utils.timezone.now',return_value=self.early):
            with self.assertRaises(PermissionDenied):
                save_selection(stranger,self.sub.pk,change.pk,choice)
            for invalid in ([own[0].pk,foreign.pk], [own[0].pk]*2, [own[0].pk], ['bad', own[0].pk]):
                with self.assertRaises(ValidationError):
                    save_selection(self.user,self.sub.pk,change.pk,invalid)
            save_selection(self.user,self.sub.pk,change.pk,choice)
            self.assertFalse(PackageAccountChoice.objects.filter(hosting_retained=False).exists())
        with patch('django.utils.timezone.now',return_value=self.boundary):
            with self.assertRaises(ValidationError):
                save_selection(self.user,self.sub.pk,change.pk,[own[0].pk,own[1].pk])
            prepare_change(change.pk,at=self.boundary)
            self.assertEqual(set(PackageAccountChoice.objects.filter(hosting_retained=True).values_list('pk',flat=True)),set(choice))
            self.sub.refresh_from_db()
            active = PackageAccountChoice.objects.get(pk=own[2].pk)
            self.assertTrue(active.selected)
            allocate(self.sub, self.boundary)
            active.refresh_from_db()
            self.assertTrue(active.selected)
            self.assertIsNone(active.retry_at)
            self.assertFalse(PackageAccountChoice.objects.get(pk=own[3].pk).selected)
            self.sub.slots = 3
            self.sub.save(update_fields=['slots'])
            allocate(self.sub,self.boundary)
            self.assertEqual(set(PackageAccountChoice.objects.filter(hosting_retained=True).values_list('pk',flat=True)),{*choice,own[0].pk})
            self.assertTrue(PackageAccountChoice.objects.get(pk=own[2].pk).selected)

    def test_unused_renewal_is_withdrawn_while_switch_waits_for_paid_term_to_end(self):
        from .presentation import billing_summary
        from .crypto import checkout
        from .commercial import payment_balance
        renewal = request_renewal_invoice(self.user, self.sub.pk, at=self.early)
        summary = billing_summary(self.user, at=self.early)
        self.assertEqual(summary['outstanding'], [])
        self.assertEqual(summary['upcoming'], [{'currency':'USD', 'amount':100}])
        next_plan = PackageVersion.objects.create(name='Share', mode='fixed', billing_type='profit_share', price=19)
        change = request_change(self.user, self.sub.pk, next_plan.pk, at=self.early)
        self.assertEqual(change.state, 'waiting')
        renewal.refresh_from_db()
        self.sub.refresh_from_db()
        self.assertTrue(renewal.withdrawn)
        self.assertEqual((renewal.amount, payment_balance(renewal), renewal.paid_at), (100, 0, None))
        self.assertEqual(billing_summary(self.user, at=self.early)['invoice_count'], 0)
        account = TradingAccount.objects.create(owner=self.user, environment='live', label='Customer')
        self.assertTrue(subscription_access(account, at=self.boundary-timedelta(microseconds=1))['eligible'])
        self.assertFalse(subscription_access(account, at=self.boundary)['eligible'])
        with self.assertRaises(ValidationError):
            checkout(self.user, renewal.pk)
        with self.assertRaises(ValidationError):
            self.pay(renewal, 100, 'withdrawn-renewal', self.early)
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/billing/?payment=withdrawn'), 'Withdrawn')
        self.assertContains(self.client.get('/billing/?payment=unpaid'), 'No matching invoices')
        for suffix in ('','crypto/'):
            response = self.client.get(f'/billing/invoices/{renewal.pk}/{suffix}')
            self.assertContains(response, 'Withdrawn')
            self.assertContains(response, 'Withdrawn charge')
            self.assertNotContains(response, 'Payments received')
            self.assertNotContains(response, 'Continue to secure payment')
            self.assertNotContains(response, 'Continue to test checkout')

    def test_cancel_before_cycle_closes_monthly_renewal_and_new_manual_quotes(self):
        from .commercial import cancel_subscription
        from .payments import create_route, quote_invoice
        from .presentation import invoice_rows
        bill = request_renewal_invoice(self.user, self.sub.pk, at=self.early)
        route = create_route(self.admin, dict(label='Test route', method='binance_pay', network='',
            destination='12345678', qr_payload='', receiving_verified=True))
        with patch('django.utils.timezone.now', return_value=self.early):
            cancel_subscription(self.user, self.sub.pk)
            with self.assertRaisesMessage(ValidationError, 'closed to payments'):
                quote_invoice(self.admin, bill.pk, route.pk, 100, self.boundary)
        closed = invoice_rows(Invoice.objects.all()).get(pk=bill.pk)
        self.assertTrue(closed.withdrawn)
        self.assertEqual(closed.remaining, 0)

    def test_cancellation_keeps_partial_receipt_for_reconciliation(self):
        from .commercial import cancel_subscription, payment_balance
        bill = request_renewal_invoice(self.user, self.sub.pk, at=self.early)
        self.pay(bill, 30, 'partly-paid-renewal', self.early)
        with patch('django.utils.timezone.now', return_value=self.early):
            cancel_subscription(self.user, self.sub.pk)
        bill.refresh_from_db()
        self.assertFalse(bill.withdrawn)
        self.assertEqual(payment_balance(bill), 70)

    def pay(self, invoice, amount, reference, when):
        return record_payment(self.admin,invoice.pk,amount=Decimal(amount),currency='USD',
            paid_at=when,method='bank',reference=reference,at=when)

    def test_same_rate_switch_and_cancelled_package_resumption_can_prepay(self):
        equivalent = PackageVersion.objects.create(name='Alternative four', mode='fixed', bundle_size=4, price=100)
        for target in (equivalent, self.current):
            with self.subTest(target=target.name):
                user = get_user_model().objects.create_user('return-' + str(target.pk), f'{target.pk}@example.test')
                sub = Subscription.objects.create(owner=user, package=self.current, slots=4,
                    anchor_day=31, anchor_time=self.boundary.time(), paid_through=self.boundary,
                    cancelled_at=self.early if target == self.current else None)
                with patch('django.utils.timezone.now', return_value=self.early):
                    self.client.force_login(user)
                    if target == self.current:
                        self.assertContains(self.client.get('/billing/offers/'), 'disabled>Current package</button>')
                        self.assertRedirects(self.client.post('/billing/offers/', {'accounts':4, 'package':target.pk}), '/billing/')
                        response = self.client.post(f'/billing/subscriptions/{sub.pk}/change/',
                                                    {'action':'select_package', 'slots':4, 'package':target.pk})
                    else:
                        self.assertContains(self.client.get('/billing/offers/', {'accounts':4}), f'Switch to {target.name}')
                        response = self.client.post('/billing/offers/', {'accounts':4, 'package':target.pk})
                change = sub.package_changes.get()
                self.assertRedirects(response, f'/billing/invoices/{change.invoice_id}/crypto/', fetch_redirect_response=False)
                self.assertEqual(change.state, 'payment')
                self.assertEqual((change.invoice.amount, change.invoice.period_start), (100, self.boundary))
                self.pay(change.invoice, 100, str(change.pk), self.early)
                self.assertEqual(prepare_change(change.pk, at=self.early).state, 'scheduled')
                self.assertEqual(prepare_change(change.pk, at=self.boundary).state, 'completed')

    def test_prepaid_downgrade_preserves_slots_and_starts_at_paid_boundary(self):
        accounts = [TradingAccount.objects.create(owner=self.user, broker='Exness', environment='live',
                    server='Test', label=f'Account {i}') for i in range(4)]
        for account in accounts:
            PackageAccountChoice.objects.create(account=account, selected=True)
        change=request_change(self.user,self.sub.pk,self.smaller.pk,2,at=self.early)
        invoice=change.invoice
        self.assertEqual((invoice.amount,invoice.period_start,invoice.period_end),(50,self.boundary,self.end))
        self.pay(invoice,20,'part',self.early)
        change.refresh_from_db()
        self.assertEqual(change.state,'payment')
        self.pay(invoice,30,'rest',self.early)
        self.pay(invoice,30,'rest',self.early)
        change.refresh_from_db()
        self.sub.refresh_from_db()
        self.assertEqual(change.state,'scheduled')
        self.assertEqual(self.sub.package_id,self.current.pk)
        self.assertEqual(entitlement(self.sub,self.boundary-timedelta(microseconds=1))['slots'],4)
        with patch('django.utils.timezone.now', return_value=self.early):
            self.client.force_login(self.user)
            self.assertContains(self.client.get('/billing/'),'Next package paid')
            self.assertContains(self.client.get(f'/billing/invoices/{invoice.pk}/'),'Two')
        self.assertEqual(request_change(self.user,self.sub.pk,self.smaller.pk,2,at=self.early).pk,change.pk)
        self.assertEqual(prepare_change(change.pk,at=self.early).state,'scheduled')
        # Eligibility must already see the smaller allowance before the next worker tick.
        self.assertEqual(entitlement(self.sub,self.boundary),dict(state='paid',slots=2,access_until=self.end.isoformat()))
        self.assertEqual(self.sub.active_catalogue_key(self.boundary), self.smaller.catalogue_key or self.smaller.pk)
        for account in accounts:
            self.assertTrue(subscription_access(account, at=self.boundary-timedelta(seconds=1))['eligible'])
            self.assertFalse(subscription_access(account, at=self.boundary)['eligible'])
        with patch('django.utils.timezone.now', return_value=self.boundary):
            self.client.force_login(self.user)
            page = self.client.get('/billing/')
            self.assertEqual(page.context['renewal_price'], 50)
            self.assertContains(page, 'New billing period')
        for _ in range(2):
            self.assertEqual(tick(at=self.boundary+timedelta(hours=3))['errors'],0)
        change.refresh_from_db()
        self.sub.refresh_from_db()
        self.assertEqual((change.completed_at,self.sub.package_id,self.sub.paid_through),(self.boundary,self.smaller.pk,self.end))
        self.assertEqual(Invoice.objects.count(),1)
        self.assertFalse(PackageAccountChoice.objects.filter(selected=True).exists())

    def test_customer_package_selection_opens_payable_change_directly(self):
        with patch('django.utils.timezone.now', return_value=self.early):
            self.client.force_login(self.user)
            self.assertContains(self.client.get('/billing/offers/'), 'Downgrade to Two')
            for url, fields in [
                ('/billing/offers/', {'accounts': 2}),
                (f'/billing/subscriptions/{self.sub.pk}/change/', {'slots': 2, 'action': 'select_package'}),
            ]:
                response = self.client.post(url, {'package': self.smaller.pk, **fields})
                change = self.sub.package_changes.get()
                self.assertRedirects(response, f'/billing/invoices/{change.invoice_id}/crypto/')
                self.assertEqual(change.invoice.period_start, self.boundary)
                self.assertIsNone(change.invoice.paid_at)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.package_id, self.current.pk)
        self.assertEqual(self.sub.invoices.count(), 1)

    def test_unpaid_or_partly_paid_downgrade_waits_for_balance(self):
        change=request_change(self.user,self.sub.pk,self.smaller.pk,2,at=self.early)
        self.pay(change.invoice,20,'part',self.early)
        tick(at=self.boundary)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.package_id,self.current.pk)
        self.assertEqual(entitlement(self.sub,self.boundary)['state'],'expired')
        late=self.boundary+timedelta(days=2)
        self.pay(change.invoice,30,'rest',late)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.package_id,self.smaller.pk)
        self.assertEqual(self.sub.paid_through,datetime(2027,4,2,10,30,tzinfo=timezone.utc))

    def test_higher_priced_package_keeps_existing_switch_timing(self):
        higher = PackageVersion.objects.create(name='Higher', mode='fixed', bundle_size=6, price=150)
        change = request_change(self.user, self.sub.pk, higher.pk, at=self.early)
        self.assertEqual((change.state, change.invoice_id), ('waiting', None))
        change = prepare_change(change.pk, at=self.boundary)
        self.assertEqual((change.state, change.invoice.amount), ('payment', 150))

    def test_renewal_payment_two_weeks_early_appends_exactly_one_calendar_month(self):
        with patch('django.utils.timezone.now', return_value=self.early):
            self.client.force_login(self.user)
            for url in ('/', '/pricing/', '/billing/offers/'):
                self.assertContains(self.client.get(url), 'disabled>Current package</button>')
            self.assertRedirects(self.client.post('/billing/offers/', {'accounts':1, 'package':self.current.pk}), '/billing/')
            self.assertFalse(self.sub.invoices.exists())
            self.assertContains(self.client.get('/billing/'), 'Renew package')
            response = self.client.post('/billing/', {'action':'open_renewal'})
            invoice=self.sub.invoices.get()
            self.assertRedirects(response, f'/billing/invoices/{invoice.pk}/crypto/')
        self.assertEqual(request_renewal_invoice(self.user,self.sub.pk,at=self.early).pk,invoice.pk)
        with self.assertRaises(ValidationError):
            self.pay(invoice,100,'invalid',self.early-timedelta(seconds=1))
        for _ in range(2):
            self.pay(invoice,100,'renew',self.early)
        invoice.refresh_from_db()
        self.sub.refresh_from_db()
        self.assertEqual((invoice.paid_at,invoice.period_start,invoice.service_end),(self.early,self.boundary,self.end))
        for instant in (self.boundary-timedelta(seconds=1),self.boundary,self.boundary+timedelta(seconds=1)):
            self.assertEqual(entitlement(self.sub,instant),dict(state='paid',slots=4,access_until=self.end.isoformat()))
        self.assertEqual(self.sub.package_id,self.current.pk)
        self.assertEqual(Invoice.objects.count(),1)
