import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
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
from .partner_verification import check, require_verified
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
        for reply, label in [(self.report(), 'Pending partner verification'),
                             (exness_report.ReportUnavailable(), 'Verification temporarily unavailable'),
                             (self.report(21), 'Exness partner verified')]:
            TradingAccount.objects.filter(pk=a.pk).update(partner_checked_at=timezone.now()-timedelta(minutes=1))
            with patch.object(exness_report, 'read_page', side_effect=[reply]) as read:
                response = self.client.post(url, {'action':'partner'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
                self.assertContains(response, label)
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

    def test_customer_registers_from_panel_then_retries_after_delayed_report(self):
        from billing.models import PackageVersion
        from billing.services import grant_trial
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
            response = self.client.post('/accounts/new/', payload, secure=True, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertContains(response, 'Pending partner verification')
        self.assertFalse(response.json()['verified'])
        self.assertContains(self.client.get('/accounts/'), 'Review partner verification')
        account = TradingAccount.objects.get(owner=self.one)
        TradingAccount.objects.filter(pk=account.pk).update(partner_checked_at=None)
        with patch.object(exness_report, 'read_page', return_value=self.report(419)):
            self.client.post(response.json()['url'], {'action':'partner'}, secure=True)
        self.assertContains(self.client.get('/accounts/'), 'Exness partner verified')

    def test_pages_match_full_login_and_platform_and_reject_ambiguous_mapping(self):
        a = self.account(self.one, 654321)
        page = self.report(321, 654321)
        page['data'][1]['platform'] = 'mt4'
        page['totals']['count'] = 3
        with patch.object(exness_report, 'read_page', side_effect=[page, self.report(654321)]) as read:
            self.assertEqual(exness_report.lookup(a), self.uid)
            self.assertEqual(read.call_args_list[1].args[0], 2)
        with patch.object(exness_report, 'read_page', return_value=page | {'totals': {'count': 2}}):
            self.assertIsNone(exness_report.lookup(a))
        ambiguous = self.report(654321, 654321)
        ambiguous['data'][1]['client_uid'] = str(uuid4())
        with patch.object(exness_report, 'read_page', return_value=ambiguous), self.assertRaises(exness_report.ReportUnavailable):
            exness_report.lookup(a)
