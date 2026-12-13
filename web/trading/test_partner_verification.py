from tests.trial_fixtures import active_trial
import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from operations.entry_access import dispatch_checks
from operations.models import BrokerEnrollment, WorkerHost
from operations.runtime_controls import control
from . import exness_report
from .models import ExnessClientClaim, TradingAccount
from .partner_verification import check, require_verified, retry_due_partner_check
from .tests import KEY


@override_settings(ACCOUNT_FINGERPRINT_KEY=KEY, REQUIRE_VERIFIED_EMAIL=False, REQUIRE_ROOT_MFA=False)
class PartnerVerificationTests(TransactionTestCase):
    def setUp(self):
        self.one = get_user_model().objects.create_user('a', 'a@example.test')
        self.two = get_user_model().objects.create_user('b', 'b@example.test')
        self.host = WorkerHost.objects.create(name='partner-test')
        self.uid = uuid4()

    def account(self, owner, login):
        identity = json.dumps(['exness', 'exness-real', str(login)]).encode()
        account = TradingAccount.objects.create(owner=owner, label='Account', broker='Exness',
            environment='live', server='Exness-Real', partner_status='pending',
            identity_fingerprint=hmac.new(KEY.encode(), identity, hashlib.sha256).hexdigest())
        BrokerEnrollment.objects.create(account=account, host=self.host, code='LIVE_LOGIN_VERIFIED',
            verified_at=timezone.now(), protected_secret=b'unused')
        return account

    def report(self, *logins):
        return dict(data=[dict(platform='mt5', client_account=str(i), client_uid=str(self.uid)) for i in logins],
                    totals=dict(count=len(logins)))

    def test_two_logins_one_customer_recovery_uses_saved_proof(self):
        accounts = [self.account(self.one, i) for i in (10, 11)]
        with patch.object(exness_report, 'read_page', return_value=self.report(10, 11)) as read:
            for account in accounts:
                self.assertEqual(check(account.pk), 'verified')
                account.refresh_from_db()
                require_verified(account)
                self.assertEqual(check(account.pk), 'verified')
                self.assertNotIn('PARTNER_VERIFICATION_REQUIRED', dispatch_checks(account.pk)['issues'])
            self.assertEqual(read.call_count, 2)
        self.assertEqual(ExnessClientClaim.objects.count(), 1)
        other = self.account(self.two, 12)
        with patch.object(exness_report, 'read_page', return_value=self.report(12)):
            self.assertEqual(check(other.pk), 'conflict')
        other.refresh_from_db()
        with self.assertRaisesMessage(ValidationError, 'original profile'):
            require_verified(other)
        self.client.force_login(self.two)
        response = self.client.get(f'/accounts/{other.pk}/connection/')
        self.assertContains(response, 'Recover your original profile')

    def test_duplicate_debt_after_monthly_purchase(self):
        self.check_duplicate_purchase('monthly', 110)

    def test_duplicate_debt_after_lifetime_purchase(self):
        self.check_duplicate_purchase('profit_share', 18)

    def check_duplicate_purchase(self, billing_type, price):
        from billing.commercial import choose_plan, record_payment
        from billing.models import Invoice, PackageVersion, Subscription
        from decimal import Decimal
        from .partner_verification import original_payment_due
        from .services import create_draft_account
        from .tests import payload
        from operations.entry_access import subscription_access
        now = timezone.now()
        terms = dict(period_start=now-timedelta(days=1), period_end=now, access_end=now,
                     maximum_access_end=now, currency='USD')
        profit = PackageVersion.objects.create(name='Profit share', mode='bundle', billing_type='profit_share', price=18)
        offer = profit if billing_type == 'profit_share' else PackageVersion.objects.create(name='Monthly', mode='fixed', price=price)
        original = Subscription.objects.create(owner=self.one, package=profit, profit_started_at=now-timedelta(days=2))
        second = choose_plan(self.two, offer.pk, at=now)
        old = Invoice.objects.create(subscription=original, kind='profit', amount=150, due_at=now+timedelta(hours=6), **terms)
        receipt = second.invoices.get()
        root = get_user_model().objects.create_superuser('billing-root','billing@example.test')
        record_payment(root, receipt.pk, amount=Decimal(price), currency='USD', paid_at=now,
                       method='bank', reference='fixture-package', at=now)
        a, b = self.account(self.one, 10), self.account(self.two, 11)
        with patch.object(exness_report, 'lookup', return_value=self.uid):
            self.assertEqual(check(a.pk), 'verified')
            self.assertEqual(check(b.pk), 'conflict')
        BrokerEnrollment.objects.filter(account=b).delete()
        b.delete()
        other = self.account(self.two, 12)
        self.assertFalse(subscription_access(other)['eligible'])
        for mode in ['live', 'demo']:
            with self.assertRaisesMessage(ValidationError, 'Recover your original profile'):
                create_draft_account(self.two, dict(payload(), environment=mode))
        old.refresh_from_db()
        receipt.refresh_from_db()
        self.assertIsNone(old.paid_at)
        self.assertEqual((old.amount, receipt.amount, receipt.paid_at), (150, price, now))
        record_payment(root, old.pk, amount=Decimal(150), currency='USD', paid_at=now,
                       method='bank', reference='fixture-original', at=now)
        self.assertFalse(original_payment_due(self.two.pk))

    def test_concurrent_profiles_cannot_both_claim(self):
        a, b = self.account(self.one, 1), self.account(self.two, 2)
        both = Barrier(2)
        def lookup(account):
            both.wait(timeout=10)
            return self.uid
        def run(pk):
            try:
                return check(pk)
            finally:
                connections.close_all()
        with patch.object(exness_report, 'lookup', side_effect=lookup), ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(run, (a.pk, b.pk))), ['verified', 'conflict'])
        self.assertEqual(ExnessClientClaim.objects.count(), 1)

    def test_missing_unavailable_then_verified_retry_and_tenant_isolation(self):
        a = self.account(self.one, 21)
        self.client.force_login(self.two)
        url = f'/accounts/{a.pk}/connection/'
        with patch.object(exness_report, 'read_page') as read:
            self.assertEqual(self.client.post(url, {'action':'partner'}).status_code, 403)
            read.assert_not_called()
        self.client.force_login(self.one)
        self.assertRedirects(self.client.post(url, {'action':'partner'}), '/billing/offers/?access=required',
                             fetch_redirect_response=False)
        from billing.commercial import choose_plan
        from billing.models import PackageVersion
        tier = PackageVersion.objects.create(name='Customer test plan', price=25, mode='per_account')
        active_trial(self.one, tier)
        for reply, label in [(self.report(), 'Exness partner link required'),
                             (exness_report.ReportUnavailable(), 'Verification temporarily unavailable'),
                             (self.report(21), 'Exness partner verified')]:
            TradingAccount.objects.filter(pk=a.pk).update(partner_checked_at=timezone.now()-timedelta(minutes=6))
            with patch.object(exness_report, 'read_page', side_effect=[reply]) as read:
                retry_due_partner_check(self.host)
                retry_due_partner_check(self.host)
                response = self.client.get(url)
                self.assertContains(response, label)
                self.assertNotContains(response, 'Retry partner check')
                self.assertEqual(check(a.pk), TradingAccount.objects.get(pk=a.pk).partner_status)
                self.assertEqual(read.call_count, 1)

    def test_requires_mt5_proof_and_blocks_direct_runtime_and_entry_only(self):
        a = self.account(self.one, 30)
        BrokerEnrollment.objects.filter(pk=a.pk).update(code='BROKER_LOGIN_REJECTED')
        with patch.object(exness_report, 'lookup') as lookup, self.assertRaisesMessage(ValidationError, 'MT5 login'):
            check(a.pk)
        lookup.assert_not_called()

        root = get_user_model().objects.create_superuser('root', 'r@example.test')
        for action in ('start', 'restart', 'resume'):
            with self.assertRaisesMessage(ValidationError, 'Pending partner verification'):
                control(root, a.pk, action, uuid4(), 'test', source='cli')
        self.assertIn('PARTNER_VERIFICATION_REQUIRED', dispatch_checks(a.pk)['issues'])
        self.assertNotIn('PARTNER_VERIFICATION_REQUIRED', dispatch_checks(a.pk, operation='management')['issues'])

    def test_manual_affiliation_check_requires_ownership_post_and_valid_login(self):
        from billing.commercial import choose_plan
        from billing.models import PackageVersion
        account = self.account(self.one, 38)
        url = f'/accounts/{account.pk}/partner-check/'
        with patch.object(exness_report, 'lookup') as lookup:
            self.client.force_login(self.two)
            self.assertEqual(self.client.post(url).status_code, 403)
            self.client.force_login(self.one)
            self.assertEqual(self.client.get(url).status_code, 405)
            self.assertRedirects(self.client.post(url), '/billing/offers/?access=required', fetch_redirect_response=False)
            active_trial(self.one, PackageVersion.objects.create(name='Trial', mode='per_account', price=25))
            BrokerEnrollment.objects.filter(pk=account.pk).update(code='BROKER_LOGIN_REJECTED')
            self.assertEqual(self.client.post(url).status_code, 302)
            lookup.assert_not_called()

    def test_legacy_blank_is_pending_and_customer_can_verify_from_connection_page(self):
        from billing.commercial import choose_plan
        from billing.models import PackageVersion
        account = self.account(self.one, 31)
        TradingAccount.objects.filter(pk=account.pk).update(partner_status='')
        account.refresh_from_db()
        active_trial(self.one, PackageVersion.objects.create(name='Trial', mode='per_account', price=25))
        self.client.force_login(self.one)
        url = f'/accounts/{account.pk}/connection/'
        with self.assertRaisesMessage(ValidationError, 'Pending partner verification'):
            require_verified(account)
        self.assertNotContains(self.client.get(url), 'Retry partner check')
        with patch.object(exness_report, 'read_page', return_value=self.report(31)) as read:
            retry_due_partner_check(self.host)
            result = self.client.get(url)
            self.assertContains(result, 'Exness partner verified')
            read.assert_called_once()
        account.refresh_from_db()
        self.assertEqual(account.partner_status, 'verified')
        self.assertTrue(ExnessClientClaim.objects.filter(client_uid=self.uid, owner=self.one).exists())
        require_verified(account)

    def test_blank_admin_and_demo_accounts_keep_their_exemptions(self):
        owner = get_user_model().objects.create_superuser('operator', 'operator@example.test')
        for account, mode in ((self.account(owner, 32), 'live'), (self.account(self.two, 33), 'demo')):
            account.environment, account.partner_status = mode, ''
            account.save(update_fields=['environment', 'partner_status'])
            with self.subTest(mode=mode), patch.object(exness_report, 'read_page') as read:
                self.assertEqual(check(account.pk), '')
                require_verified(account)
                read.assert_not_called()

    def test_customer_registers_from_panel_then_retries_after_delayed_report(self):
        from billing.models import PackageVersion
        from tests.trial_fixtures import legacy_trial as grant_trial
        from trading.models import Broker
        root = get_user_model().objects.create_superuser('root', 'r@example.test')
        grant_trial(root, self.one, PackageVersion.objects.create(name='Trial', mode='per_account', price='25', bundle_size=1))
        broker = Broker.objects.create(name='Exness')
        def confirm(actor, account_id, login, password):
            a = TradingAccount.objects.get(pk=account_id)
            a.identity_fingerprint = a.pending_fingerprint
            a.save(update_fields=['identity_fingerprint'])
            BrokerEnrollment.objects.create(account=a, host=self.host, code='LIVE_LOGIN_VERIFIED',
                verified_at=timezone.now(), protected_secret=b'unused')
            return {'status':'LIVE_LOGIN_VERIFIED'}
        self.client.force_login(self.one)
        payload = dict(label='New real account', broker_id=broker.pk, server='Exness-Real', login='419',
            password='fixture-only', environment='live', request_id=uuid4())
        with patch('operations.account_onboarding.connect_registered', side_effect=confirm), patch.object(
                exness_report, 'read_page', return_value=self.report()):
            rejected = self.client.post('/accounts/new/', payload, secure=True, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(rejected.json()['reason'], 'partner_missing')
        self.assertFalse(TradingAccount.objects.exists())
        # The provider can change between admission and final authenticated proof.
        with patch('operations.account_onboarding.connect_registered', side_effect=confirm), patch.object(
                exness_report, 'read_page', side_effect=[self.report(419), self.report()]):
            response = self.client.post('/accounts/new/', payload, secure=True, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertContains(response, 'Exness partner link required')
        self.assertFalse(response.json()['verified'])
        self.assertNotContains(self.client.get('/accounts/'), 'Review partner verification')
        self.assertContains(self.client.get('/accounts/'), 'Exness partner link required')
        account = TradingAccount.objects.get(owner=self.one)
        TradingAccount.objects.filter(pk=account.pk).update(partner_checked_at=None)
        with patch.object(exness_report, 'read_page', return_value=self.report(419)):
            retry_due_partner_check(self.host)
        self.assertContains(self.client.get('/accounts/'), 'Exness partner verified')

    def test_first_conflicting_add_fails_inline_and_releases_the_login_and_plan_slot(self):
        from billing.models import Invoice, PackageVersion
        from tests.trial_fixtures import legacy_trial as grant_trial
        from trading.models import AccountIdentityClaim, Broker
        from trading.services import create_draft_account
        root = get_user_model().objects.create_superuser('root', 'root@example.test')
        plan = PackageVersion.objects.create(name='Test', mode='fixed', price=25, bundle_size=2)
        sub = grant_trial(root, self.one, plan)
        grant_trial(root, self.two, plan)
        now = timezone.now()
        invoice = Invoice.objects.create(subscription=sub, kind='profit', amount=150, currency='USD',
            period_start=now-timedelta(days=1), period_end=now, due_at=now,
            access_end=now, maximum_access_end=now)
        ExnessClientClaim.objects.create(owner=self.one, client_uid=self.uid)
        broker = Broker.objects.create(name='Exness')
        def authenticated(actor, account_id, login, password):
            row = TradingAccount.objects.get(pk=account_id)
            row.identity_fingerprint = row.pending_fingerprint
            row.save(update_fields=['identity_fingerprint'])
            BrokerEnrollment.objects.create(account=row, host=self.host, code='LIVE_LOGIN_VERIFIED',
                verified_at=now, protected_secret=b'unused')
            return {'status':'LIVE_LOGIN_VERIFIED', 'partner_status':check(row.pk)}
        self.client.force_login(self.two)
        payload = dict(label='Second account', broker_id=broker.pk, server='Exness-Real',
                       login='419', password='fixture', environment='live', request_id=uuid4())
        with patch('operations.account_onboarding.connect_registered',side_effect=authenticated), \
                patch.object(exness_report,'lookup_fingerprint',return_value=uuid4()), \
                patch.object(exness_report,'lookup',return_value=self.uid):
            response = self.client.post('/accounts/new/',payload,secure=True,HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,400)
        self.assertIn('outstanding payment',response.json()['error'])
        self.assertNotIn('url',response.json())
        self.assertFalse(TradingAccount.objects.filter(owner=self.two).exists())
        self.assertFalse(AccountIdentityClaim.objects.exists())
        self.assertTrue(ExnessClientClaim.objects.filter(owner=self.one,conflicting_profiles=self.two).exists())
        metadata = {k:payload[k] for k in ('label','server','login','environment','request_id')}
        with self.assertRaisesMessage(ValidationError,'outstanding payment'):
            create_draft_account(self.two,dict(metadata,broker='Exness'))
        with self.assertRaisesMessage(ValidationError,'daily profit-sharing payment is overdue'):
            create_draft_account(self.one,dict(metadata,broker='Exness'))
        self.client.force_login(self.one)
        self.assertRedirects(self.client.get('/accounts/new/'), '/billing/', fetch_redirect_response=False)
        denied = self.client.post('/accounts/new/', payload, secure=True, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(denied.status_code, 403)
        self.assertIn('daily profit-sharing payment is overdue', denied.json()['error'])
        from billing.commercial import record_payment
        record_payment(root, invoice.pk, amount=Decimal('150.00'), currency='USD', paid_at=timezone.now(),
                       method='bank', reference='test-original-customer-debt')
        with patch.object(exness_report, 'read_page', return_value=self.report(419)):
            self.assertTrue(create_draft_account(self.one,dict(metadata,broker='Exness'))[1])

    def test_pages_match_full_login_and_platform_and_reject_ambiguous_mapping(self):
        a = self.account(self.one, 654321)
        page = self.report(321, 654321)
        page['data'][1]['platform'] = 'mt4'
        page['totals']['count'] = 3
        final_page = self.report(654321) | {'totals': {'count': 3}}
        with patch.object(exness_report, 'read_page', side_effect=[page, final_page]) as read:
            self.assertEqual(exness_report.lookup(a), self.uid)
            self.assertEqual(read.call_args_list[1].args[0], 2)
        with patch.object(exness_report, 'read_page', return_value=page | {'totals': {'count': 2}}):
            self.assertIsNone(exness_report.lookup(a))
        ambiguous = self.report(654321, 654321)
        ambiguous['data'][1]['client_uid'] = str(uuid4())
        with patch.object(exness_report, 'read_page', return_value=ambiguous), self.assertRaises(exness_report.ReportUnavailable):
            exness_report.lookup(a)

    def test_incomplete_report_is_unavailable_and_failed_login_is_never_queried(self):
        verified = self.account(self.one, 41)
        rejected = self.account(self.two, 42)
        BrokerEnrollment.objects.filter(pk=rejected.pk).update(code='BROKER_LOGIN_REJECTED')
        with patch.object(exness_report, 'read_page', return_value={'data': [], 'totals': {'count': 1}}) as read:
            retry_due_partner_check(self.host)
            retry_due_partner_check(self.host)
            read.assert_called_once()
        verified.refresh_from_db()
        rejected.refresh_from_db()
        self.assertEqual(verified.partner_status, 'unavailable')
        self.assertIsNone(rejected.partner_checked_at)
        from operations.account_access_status import access_status
        with patch('operations.account_access_status.subscription_access', return_value={'eligible':True, 'code':'OK', 'state':'paid'}):
            notice = access_status(rejected)
        self.assertEqual(notice['title'], 'MT5 login rejected')
        self.assertEqual(notice['action'], 'Correct MT5 login')
