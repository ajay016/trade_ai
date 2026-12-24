from django.test import TestCase,Client,override_settings
from django.utils import timezone
from cryptography.fernet import Fernet
import pyotp
from .models import User,RootAuthenticator
from .mfa import enroll_user,cipher
from .web_login import PENDING


@override_settings(REQUIRE_ROOT_MFA=True,REQUIRE_VERIFIED_EMAIL=False,
    MFA_ENCRYPTION_KEY=Fernet.generate_key().decode(),
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class TwoStepLoginTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('customer','customer@example.test','fixture-password')
        self.owner=User.objects.create_superuser('owner','owner@example.test','fixture-password')

    def begin(self,user=None,path='/login/'):
        user=user or self.user
        return self.client.post(path,dict(email=user.email,password='fixture-password'))

    def test_customer_and_owner_password_only_never_grants_access(self):
        for user in (self.user,self.owner):
            self.client=Client()
            self.assertRedirects(self.begin(user),'/login/verify/')
            self.assertNotIn('_auth_user_id',self.client.session)
            self.assertEqual(self.client.get('/api/v1/accounts/').status_code,401)
            self.assertNotContains(self.client.get('/login/'),'name="otp"')

    @override_settings(MFA_ENCRYPTION_KEY='')
    def test_first_owner_login_with_missing_key_explains_setup_failure(self):
        self.begin(self.owner)
        page = self.client.get('/login/verify/')
        self.assertContains(page, 'Authenticator setup unavailable')
        self.assertNotContains(page, 'name="otp"')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_first_owner_login_shows_qr_before_requesting_first_code(self):
        self.begin(self.owner)
        self.assertContains(self.client.get('/login/verify/'), 'Scan with your app')
        self.assertEqual(self.client.get('/login/verify/qr/').status_code, 200)
        self.assertFalse(RootAuthenticator.objects.filter(user=self.owner).exists())

    def test_customer_setup_and_next_login(self):
        self.begin();page=self.client.get('/login/verify/')
        self.assertContains(page,'Secure your account.')
        secret=cipher().decrypt(self.client.session[PENDING]['setup_secret'].encode()).decode()
        self.assertNotIn(secret,str(dict(self.client.session)))
        qr=self.client.get('/login/verify/qr/')
        self.assertEqual(qr.status_code,200);self.assertIn('no-store',qr['Cache-Control'])
        code = pyotp.TOTP(secret).now()
        response=self.client.post('/login/verify/',dict(otp=code))
        self.assertRedirects(response,'/billing/offers/')
        self.assertTrue(RootAuthenticator.objects.get(user=self.user).confirmed)
        self.assertNotIn(PENDING,self.client.session)
        self.assertEqual(self.client.get('/login/verify/qr/').status_code,404)
        self.client.post('/logout/');self.begin()
        self.assertNotContains(self.client.get('/login/verify/'),'Secure your account.')
        # Consumed codes cannot be reused to authenticate a new session.
        self.client.post('/login/verify/',dict(otp=code))
        self.assertNotIn('_auth_user_id',self.client.session)

    def test_enrolled_owner_goes_to_admin_only_after_verification(self):
        secret=enroll_user(self.owner)
        self.begin(self.owner,'/admin/login/')
        self.assertNotIn('_auth_user_id',self.client.session)
        response=self.client.post('/login/verify/',dict(otp=pyotp.TOTP(secret).now()))
        self.assertRedirects(response,'/admin/')

    def test_customer_cannot_use_owner_login(self):
        self.assertEqual(self.begin(self.user,'/admin/login/').status_code,200)
        self.assertNotIn(PENDING,self.client.session)

    def test_expired_or_password_changed_challenge_cannot_authenticate(self):
        for change in ('expired','password'):
            self.user.set_password('fixture-password');self.user.save()
            self.begin()
            if change=='expired':
                session=self.client.session;pending=session[PENDING];pending['expires']=0
                session[PENDING]=pending;session.save()
            else:self.user.set_password('changed-password');self.user.save()
            self.assertRedirects(self.client.post('/login/verify/',dict(otp='123456')),'/login/')
            self.assertNotIn('_auth_user_id',self.client.session)

    def test_unverified_and_inactive_users_cannot_start_setup(self):
        with override_settings(REQUIRE_VERIFIED_EMAIL=True):
            self.assertContains(self.begin(),'Verify your email')
            self.assertNotIn(PENDING,self.client.session)
        self.user.is_active=False;self.user.save();self.begin()
        self.assertNotIn(PENDING,self.client.session)

    def test_wrong_setup_codes_are_limited_without_enrolling(self):
        self.begin();self.client.get('/login/verify/')
        for _ in range(5):self.client.post('/login/verify/',dict(otp='invalid'))
        self.assertContains(self.client.post('/login/verify/',dict(otp='invalid')),'wait 15 minutes')
        self.assertFalse(RootAuthenticator.objects.filter(user=self.user).exists())

    def test_customer_session_without_mfa_is_denied(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/api/v1/accounts/').status_code,401)

    def test_no_challenge_no_qr_and_csrf_required(self):
        self.assertRedirects(self.client.get('/login/verify/'),'/login/')
        self.assertEqual(self.client.get('/login/verify/qr/').status_code,404)
        client=Client(enforce_csrf_checks=True)
        self.assertEqual(client.post('/login/',dict(email=self.user.email,password='fixture-password')).status_code,403)
        self.assertEqual(client.post('/login/verify/',dict(otp='123456')).status_code,403)
