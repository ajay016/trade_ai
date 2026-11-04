import io
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
import pyotp
from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.core.management import call_command
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase, Client, override_settings
from django.utils import timezone
from .models import RootAuthenticator, AuthenticationAudit
from .mfa import enroll_root, verify_root_code

KEY=Fernet.generate_key().decode()
PASSWORD='fixture-only-root-password'


@override_settings(REQUIRE_ROOT_MFA=True,MFA_ENCRYPTION_KEY=KEY)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class RootMfaTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.root=User.objects.create_superuser('root','root@example.test',PASSWORD)
        self.user=User.objects.create_user('customer','customer@example.test',PASSWORD)
        self.secret=enroll_root(self.root)

    def sign_in(self,code):
        return self.client.post('/api/v1/login/',{'email':'root@example.test','password':PASSWORD,'otp':code},content_type='application/json')

    def test_root_password_alone_cannot_create_session(self):
        self.assertEqual(self.sign_in('').status_code,400)
        self.assertIsNone(self.client.get('/api/v1/session/').json()['user'])
        self.assertEqual(self.client.get('/api/v1/root/status/').status_code,401)

    def test_valid_mfa_session_and_replay_rejected(self):
        now=timezone.now();code=pyotp.TOTP(self.secret).at(now)
        with patch('accounts.mfa.timezone.now',return_value=now):
            self.assertEqual(self.sign_in(code).status_code,200)
            self.assertEqual(self.client.get('/api/v1/root/status/').status_code,200)
            self.client.post('/api/v1/logout/',{},content_type='application/json')
            self.assertEqual(self.sign_in(code).status_code,400)
        device=RootAuthenticator.objects.get(user=self.root)
        self.assertTrue(device.confirmed);self.assertNotIn(self.secret,device.encrypted_secret)

    def test_session_without_mfa_stamp_denied_and_reset_revokes_old_stamp(self):
        self.client.force_login(self.root)
        self.assertEqual(self.client.get('/api/v1/root/status/').status_code,401)
        self.client.logout()
        self.assertEqual(self.sign_in(pyotp.TOTP(self.secret).now()).status_code,200)
        enroll_root(self.root,reset=True,reason='Fixture recovery')
        self.assertEqual(self.client.get('/api/v1/root/status/').status_code,401)
        self.assertIsNone(self.client.get('/api/v1/session/').json()['user'])

    def test_customer_login_requires_own_authenticator(self):
        response=self.client.post('/api/v1/login/',{'email':'customer@example.test','password':PASSWORD},content_type='application/json')
        self.assertEqual(response.status_code,400)
        from .mfa import enroll_user
        secret=enroll_user(self.user)
        response=self.client.post('/api/v1/login/',{'email':'customer@example.test','password':PASSWORD,'otp':pyotp.TOTP(secret).now()},content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.get('/api/v1/accounts/').status_code,200)

    def test_throttling_persists_across_client_sessions(self):
        now=timezone.now();valid=pyotp.TOTP(self.secret).at(now);wrong=str((int(valid)+1)%1000000).zfill(6)
        for _ in range(5):self.assertIsNone(verify_root_code(self.root,wrong,at=now))
        self.assertIsNone(verify_root_code(self.root,valid,at=now))
        later=now+timedelta(minutes=16)
        self.assertIsNotNone(verify_root_code(self.root,pyotp.TOTP(self.secret).at(later),at=later))

    def test_clock_window_rejects_old_and_far_future_codes(self):
        now=timezone.now()
        for shift in (-120,120):self.assertIsNone(verify_root_code(self.root,pyotp.TOTP(self.secret).at(now+timedelta(seconds=shift)),at=now))
        self.assertIsNotNone(verify_root_code(self.root,pyotp.TOTP(self.secret).at(now-timedelta(seconds=30)),at=now))

    def test_bad_encryption_key_never_falls_back_to_password_only(self):
        with override_settings(MFA_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            self.assertEqual(self.sign_in('123456').status_code,503)
        self.assertEqual(self.client.get('/api/v1/root/status/').status_code,401)

    def test_enrollment_requires_explicit_reset_and_active_root(self):
        with self.assertRaises(ValidationError):enroll_root(self.root)
        with self.assertRaises(ValidationError):enroll_root(self.root,reset=True)
        with self.assertRaises(ValidationError):enroll_root(self.user)
        self.assertEqual(AuthenticationAudit.objects.filter(action='mfa_enrolled').count(),1)

    def test_admin_login_cannot_bypass_mfa(self):
        response=self.client.post('/admin/login/',{'username':'root@example.test','password':PASSWORD,'next':'/admin/'})
        self.assertRedirects(response,'/login/verify/')
        self.assertNotIn('_auth_user_id',self.client.session)
        response=self.client.post('/login/verify/',{'otp':pyotp.TOTP(self.secret).now()})
        self.assertEqual(response.status_code,302)
        self.assertEqual(self.client.get('/admin/').status_code,200)

    def test_recovery_command_audits_and_does_not_print_encryption_key(self):
        output=io.StringIO()
        call_command('root_mfa','root',confirm_reset=True,reason='Fixture reset',stdout=output)
        self.assertNotIn(KEY,output.getvalue())
        self.assertEqual(AuthenticationAudit.objects.filter(action='mfa_reset').count(),1)

    def test_csrf_protects_mfa_login(self):
        client=Client(enforce_csrf_checks=True)
        self.assertEqual(client.post('/api/v1/login/',{'email':'root@example.test','password':PASSWORD,'otp':pyotp.TOTP(self.secret).now()},content_type='application/json').status_code,403)

    def test_admin_password_failures_are_rate_limited(self):
        for _ in range(5):self.client.post('/admin/login/',{'username':'root@example.test','password':'wrong','next':'/admin/'})
        response=self.client.post('/admin/login/',{'username':'root@example.test','password':PASSWORD,'otp':pyotp.TOTP(self.secret).now(),'next':'/admin/'})
        self.assertContains(response,'wait 15 minutes')


@override_settings(REQUIRE_ROOT_MFA=True,MFA_ENCRYPTION_KEY=KEY)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class RootMfaRaceTests(TransactionTestCase):
    def test_only_one_concurrent_verification_consumes_time_step(self):
        root=get_user_model().objects.create_superuser('root','root@example.test',PASSWORD)
        secret=enroll_root(root);now=timezone.now();code=pyotp.TOTP(secret).at(now)
        def verify(_):
            close_old_connections()
            try:return bool(verify_root_code(root,code,at=now))
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(verify,range(3)))
        self.assertEqual(sum(results),1)
