from unittest.mock import patch
from cryptography.fernet import Fernet
import pyotp
from django.test import TestCase, Client, override_settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import User, RootAuthenticator, MfaRecoveryCode, AuthenticationAudit
from .mfa import enroll_user
from .recovery import generate_codes, recover, notify
from .web_login import PENDING
from concurrent.futures import ThreadPoolExecutor
from django.db import close_old_connections
from django.test import TransactionTestCase


@override_settings(REQUIRE_ROOT_MFA=True, REQUIRE_VERIFIED_EMAIL=False, IDENTITY_EMAIL_ENABLED=False,
    MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(), PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RecoveryTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('recover','recover@example.test','fixture-password')
        self.secret=enroll_user(self.user)
        RootAuthenticator.objects.filter(user=self.user).update(confirmed=True)
        self.device=RootAuthenticator.objects.get(user=self.user)
        self.codes=generate_codes(self.user,'fixture-password',pyotp.TOTP(self.secret).now(),str(self.device.version))

    def begin(self, client=None):
        client=client or self.client
        client.post('/login/',dict(email=self.user.email,password='fixture-password'))
        return client

    def authenticated(self):
        client=Client();client.force_login(self.user)
        session=client.session;session['root_mfa_version']=str(self.device.version);session.save()
        return client

    def test_codes_hashed_user_bound_and_require_password_and_fresh_totp(self):
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user).count(),10)
        self.assertNotIn(self.codes[0],str(list(MfaRecoveryCode.objects.values())))
        for password,otp in [('wrong',pyotp.TOTP(self.secret).now()),('fixture-password',pyotp.TOTP(self.secret).now())]:
            with self.assertRaises(ValidationError):generate_codes(self.user,password,otp,str(self.device.version))
        other=User.objects.create_user('other','other@example.test','fixture-password')
        enroll_user(other);dev=RootAuthenticator.objects.get(user=other)
        with self.assertRaises(ValidationError):recover(other,self.codes[0],str(dev.version),other.get_session_auth_hash())

    def test_full_recovery_revokes_sessions_and_pending_login_then_requires_new_factor(self):
        signed=self.authenticated();stale=self.begin(Client());self.begin()
        self.assertEqual(signed.get('/api/v1/accounts/').status_code,200)
        response=self.client.post('/login/recover/',{'backup_code':self.codes[0]})
        self.assertRedirects(response,'/login/verify/')
        self.assertNotIn('_auth_user_id',self.client.session)
        self.assertEqual(signed.get('/api/v1/accounts/').status_code,401)
        self.assertRedirects(stale.get('/login/verify/'),'/login/')
        self.assertEqual(stale.get('/login/verify/qr/').status_code,404)
        page=self.client.get('/login/verify/')
        new_secret=page.context['setup_secret'];self.assertNotEqual(new_secret,self.secret)
        self.assertContains(self.client.post('/login/verify/',{'otp':'invalid'}),'valid authenticator')
        self.assertRedirects(self.client.post('/login/verify/',{'otp':pyotp.TOTP(new_secret).now()}),'/billing/offers/')
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user,used_at__isnull=True).count(),0)
        self.assertTrue(AuthenticationAudit.objects.filter(user=self.user,action='mfa_recovery_completed').exists())
        self.assertEqual(self.client.get('/login/verify/qr/').status_code,404)

    def test_expired_recovery_can_retry_with_another_code_not_same_code(self):
        self.begin();self.client.post('/login/recover/',{'backup_code':self.codes[0]})
        session=self.client.session;challenge=session[PENDING];challenge['expires']=0;session[PENDING]=challenge;session.save()
        self.assertRedirects(self.client.get('/login/verify/'),'/login/')
        self.begin()
        self.assertIsNone(self.client.get('/login/verify/').context['setup_secret'])
        self.assertContains(self.client.post('/login/recover/',{'backup_code':self.codes[0]}),'invalid or already used')
        self.assertRedirects(self.client.post('/login/recover/',{'backup_code':self.codes[1]}),'/login/verify/')
        self.assertIsNotNone(self.client.get('/login/verify/').context['setup_secret'])

    def test_second_recovery_invalidates_first_setup_and_code_replay(self):
        self.begin();self.client.post('/login/recover/',{'backup_code':self.codes[0]})
        other=self.begin(Client())
        self.assertContains(other.post('/login/recover/',{'backup_code':self.codes[0]}),'invalid or already used')
        other.post('/login/recover/',{'backup_code':self.codes[1]})
        self.assertEqual(self.client.get('/login/verify/qr/').status_code,404)
        self.assertRedirects(self.client.get('/login/verify/'),'/login/')

    def test_no_password_challenge_csrf_rate_limit_and_password_change(self):
        self.assertRedirects(self.client.post('/login/recover/',{'backup_code':self.codes[0]}),'/login/')
        self.assertEqual(Client(enforce_csrf_checks=True).post('/login/recover/',{}).status_code,403)
        self.begin()
        for _ in range(5):self.client.post('/login/recover/',{'backup_code':'wrong'})
        self.assertContains(self.client.post('/login/recover/',{'backup_code':self.codes[0]}),'wait 15 minutes')
        self.user.set_password('changed');self.user.save()
        self.assertRedirects(self.client.get('/login/recover/'),'/login/')
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user,used_at__isnull=True).count(),10)

    def test_generate_response_only_and_failed_verifications_commit(self):
        client=self.authenticated()
        response=client.post('/profile/security/',{'password':'fixture-password','otp':'invalid'})
        self.assertContains(response,'fresh authenticator')
        self.device.refresh_from_db();self.assertGreater(self.device.failures,0)
        with patch('accounts.mfa.timezone.now',return_value=timezone.now()+timezone.timedelta(seconds=30)):
            response=client.post('/profile/security/',{'password':'fixture-password','otp':pyotp.TOTP(self.secret).at(timezone.now()+timezone.timedelta(seconds=30))})
        self.assertIsNotNone(response.context['codes'])
        self.assertIn('no-store',response['Cache-Control'])
        raw=response.context['codes'][0]
        self.assertNotContains(client.get('/profile/security/'),raw)
        self.assertNotIn(raw,str(dict(client.session)))
        self.assertNotIn(raw,str(list(AuthenticationAudit.objects.values())))

    def test_stale_version_cannot_generate_or_consume_after_reset(self):
        recover(self.user,self.codes[0],str(self.device.version),self.user.get_session_auth_hash())
        with self.assertRaises(ValidationError):generate_codes(self.user,'fixture-password',pyotp.TOTP(self.secret).now(),str(self.device.version))
        with self.assertRaises(ValidationError):recover(self.user,self.codes[1],str(self.device.version),self.user.get_session_auth_hash())

    def test_json_login_confirmation_also_retires_remaining_old_codes(self):
        from .mfa import cipher
        recover(self.user,self.codes[0],str(self.device.version),self.user.get_session_auth_hash())
        secret=cipher().decrypt(RootAuthenticator.objects.get(user=self.user).encrypted_secret.encode()).decode()
        result=self.client.post('/api/v1/login/',dict(email=self.user.email,password='fixture-password',otp=pyotp.TOTP(secret).now()),content_type='application/json')
        self.assertEqual(result.status_code,200)
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user,used_at__isnull=True).count(),0)

    def test_console_generation_requires_same_password_and_fresh_code(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from io import StringIO
        output=StringIO()
        with patch('accounts.management.commands.product_mfa_codes.getpass',side_effect=['wrong','000000']):
            with self.assertRaises(CommandError):call_command('product_mfa_codes',username=self.user.username,stdout=output)
        self.assertEqual(output.getvalue(),'')
        RootAuthenticator.objects.filter(user=self.user).update(last_step=-1)
        with patch('accounts.management.commands.product_mfa_codes.getpass',side_effect=['fixture-password',pyotp.TOTP(self.secret).now()]):
            call_command('product_mfa_codes',username=self.user.username,stdout=output)
        lines=output.getvalue().splitlines()
        self.assertEqual(len(lines),11)
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user,used_at__isnull=True).count(),10)
        self.assertNotIn(lines[-1],str(list(MfaRecoveryCode.objects.values())))

    @override_settings(IDENTITY_EMAIL_ENABLED=True)
    def test_email_failure_audited_without_reversing_recovery(self):
        with patch('accounts.identity.mail_ready'),patch('accounts.recovery.send_mail',side_effect=OSError):
            notify(self.user.pk,'MFA changed')
        self.assertTrue(AuthenticationAudit.objects.filter(user=self.user,action='mfa_notice_failed').exists())


@override_settings(IDENTITY_EMAIL_ENABLED=False,MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RecoveryConcurrencyTests(TransactionTestCase):
    def test_same_code_has_only_one_successful_concurrent_consumer(self):
        user=User.objects.create_user('race','race@example.test','fixture-password')
        secret=enroll_user(user)
        RootAuthenticator.objects.filter(user=user).update(confirmed=True)
        version=str(RootAuthenticator.objects.get(user=user).version)
        code=generate_codes(user,'fixture-password',pyotp.TOTP(secret).now(),version)[0]
        def consume(_):
            close_old_connections()
            try:
                recover(user,code,version,user.get_session_auth_hash())
                return 'accepted'
            except ValidationError:return 'rejected'
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(consume,range(2)))
        self.assertCountEqual(outcomes,['accepted','rejected'])
        self.assertEqual(MfaRecoveryCode.objects.filter(user=user,used_at__isnull=False).count(),1)
