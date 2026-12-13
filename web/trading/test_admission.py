from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections, connection
from django.test import TransactionTestCase, override_settings

from billing.models import PackageVersion
from operations.models import PendingAccountSetup, WindowsSeat
from tests.trial_fixtures import legacy_trial
from . import exness_report
from .models import AccountIdentityClaim, ExnessClientClaim, PartnerAdmission, TradingAccount
from .services import create_draft_account
from .tests import KEY, paid_payload


@override_settings(ACCOUNT_FINGERPRINT_KEY=KEY, REQUIRE_VERIFIED_EMAIL=False, REQUIRE_ROOT_MFA=False)
class PartnerAdmissionTests(TransactionTestCase):
    def setUp(self):
        from .models import Broker
        Broker.objects.get_or_create(name='Exness')
        users = get_user_model().objects
        self.root = users.create_superuser('root', 'root@example.test')
        plan = PackageVersion.objects.create(name='Test', mode='fixed', price=25, bundle_size=2)
        self.a, self.b = [users.create_user(name, name+'@example.test') for name in ('one', 'two')]
        for owner in (self.a, self.b):
            legacy_trial(self.root, owner, plan)
        self.uid = uuid4()

    def test_ineligible_requests_cannot_stage_secrets_or_block_ownership(self):
        self.client.force_login(self.a)
        ExnessClientClaim.objects.create(client_uid=self.uid, owner=self.b)
        for outcome, reason, status in [(None, 'partner_missing', 400), (self.uid, 'partner_conflict', 400),
                                        (exness_report.ReportUnavailable(), 'partner_unavailable', 503)]:
            with self.subTest(reason=reason), patch.object(exness_report, 'lookup_fingerprint', side_effect=[outcome]):
                response = self.client.post('/api/v1/accounts/', paid_payload(), content_type='application/json')
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json()['reason'], reason)
                self.assertNotIn(self.b.email, response.json()['detail'])
        self.assertFalse(TradingAccount.objects.exists())
        self.assertFalse(AccountIdentityClaim.objects.exists())
        self.assertFalse(PartnerAdmission.objects.exists())
        self.assertFalse(PendingAccountSetup.objects.exists())
        self.assertFalse(WindowsSeat.objects.filter(account__isnull=False).exists())
        self.assertFalse(ExnessClientClaim.objects.get().conflicting_profiles.exists())

    def test_saved_demo_correction_cannot_bypass_profile_ownership(self):
        from operations.account_onboarding import correct_unverified_type
        draft = TradingAccount.objects.create(owner=self.a, broker='Exness', server='Exness-MT5Real7',
            environment='demo', label='Old', pending_fingerprint='a'*64)
        ExnessClientClaim.objects.create(client_uid=self.uid,owner=self.b)
        with patch.object(exness_report,'lookup_fingerprint',return_value=self.uid):
            with self.assertRaisesMessage(ValidationError,'already linked'):
                correct_unverified_type(self.a,draft.pk,'live')
        draft.refresh_from_db()
        self.assertEqual(draft.environment,'demo')
        self.assertFalse(PartnerAdmission.objects.exists())

    def test_race_for_one_client_has_one_winner_and_no_permanent_claim(self):
        barrier = Barrier(2)

        def report(*args):
            self.assertFalse(connection.in_atomic_block)
            barrier.wait(10)
            return self.uid

        def submit(owner):
            try:
                data = paid_payload(str(100+owner.pk))
                account, created = create_draft_account(owner, data)
                self.assertTrue(created)
                self.assertEqual(create_draft_account(owner, data), (account, False))
                return 'added'
            except ValidationError as exc:
                return exc.code
            finally:
                connections.close_all()

        with patch.object(exness_report, 'lookup_fingerprint', side_effect=report), ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(submit, (self.a, self.b)), ['added', 'partner_busy'])
        self.assertEqual(PartnerAdmission.objects.count(), 1)
        self.assertFalse(ExnessClientClaim.objects.exists())
