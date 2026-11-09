import hashlib
import hmac
import json
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.core.exceptions import PermissionDenied
from cryptography.fernet import Fernet
from .test_provisioning import PreparationFixtures
from .account_onboarding import connect_registered
from .models import BrokerEnrollment, TerminalPreparation, AccountRuntimeControl

KEY = 'onboarding-test-fingerprint-key-1234567890'


@override_settings(ACCOUNT_FINGERPRINT_KEY=KEY)
class AccountOnboardingTests(PreparationFixtures, TestCase):
    def setUp(self):
        super().setUp()
        for login, account in [('123', self.a), ('124', self.b)]:
            account.identity_fingerprint = None
            account.pending_fingerprint = hmac.new(KEY.encode(), json.dumps(['fixture','demo',login]).encode(), hashlib.sha256).hexdigest()
            account.save()
        cipher = Fernet(Fernet.generate_key())
        seal = patch('operations.enrollment.seal', side_effect=lambda value,*_:cipher.encrypt(json.dumps(value).encode()))
        seal.start(); self.addCleanup(seal.stop)

    def test_new_terminals_both_modes_and_verified_retry_do_not_reenroll(self):
        self.b.environment = 'live'; self.b.save()
        for account, login, code in [(self.a,'123','DEMO_LOGIN_VERIFIED'), (self.b,'124','LIVE_LOGIN_VERIFIED')]:
            with patch('operations.enrollment.run_connection', return_value={'status':code,'orders_sent':0,'snapshot':{'positions':0,'pending':0}}) as runner:
                result=connect_registered(self.user,account.pk,login,'synthetic-password')
                self.assertEqual(result['status'],code)
                version=BrokerEnrollment.objects.get(pk=account.pk).version
                result=connect_registered(self.user,account.pk,login,'different-not-saved')
                self.assertEqual(result['status'],code)
                self.assertEqual(runner.call_count,1)
                row=BrokerEnrollment.objects.get(pk=account.pk)
                self.assertEqual(row.version,version)
                self.assertNotIn(b'synthetic-password',bytes(row.protected_secret))
        paths=list(TerminalPreparation.objects.values_list('slot__terminal_path',flat=True))
        self.assertEqual(len(set(paths)),2)
        self.assertFalse(AccountRuntimeControl.objects.filter(desired='running').exists())

    def test_wrong_password_is_not_success_and_corrected_retry_uses_same_terminal(self):
        with patch('operations.enrollment.run_connection',return_value={'status':'BROKER_LOGIN_REJECTED','orders_sent':0}):
            self.assertEqual(connect_registered(self.user,self.a.pk,'123','wrong')['status'],'BROKER_LOGIN_REJECTED')
        original=TerminalPreparation.objects.get(pk=self.a.pk).slot_id
        with patch('operations.enrollment.run_connection',return_value={'status':'DEMO_LOGIN_VERIFIED','orders_sent':0,'snapshot':{'positions':0,'pending':0}}):
            self.assertEqual(connect_registered(self.user,self.a.pk,'123','correct')['status'],'DEMO_LOGIN_VERIFIED')
        self.assertEqual(TerminalPreparation.objects.get(pk=self.a.pk).slot_id,original)

    def test_other_customer_denied_before_provisioning(self):
        from django.contrib.auth import get_user_model
        other=get_user_model().objects.create_user('other','other@example.test')
        with self.assertRaises(PermissionDenied):
            connect_registered(other,self.a.pk,'123','secret')
        self.assertFalse(TerminalPreparation.objects.exists())
