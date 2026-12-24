import re
from datetime import timedelta
from urllib.parse import urlsplit
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from .models import AuthenticationAudit, Country, EmailLoginCode, User


@override_settings(DEBUG=True, IDENTITY_EMAIL_ENABLED=True, REQUIRE_VERIFIED_EMAIL=True, REQUIRE_ROOT_MFA=True,
                   PUBLIC_WEB_URL='http://localhost:8000',
                   MFA_ENCRYPTION_KEY='MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=',
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CustomerEmailFlowTests(TestCase):
    password='Sturdy-test-password-8472'
    address='customer@example.test'

    def signup(self, **changes):
        Country.objects.get_or_create(code='BD',defaults={'name':'Bangladesh'})
        return self.client.post('/register/', {'first_name':'Aria','country':'BD','email':self.address,
                                'password':self.password,'confirm_password':self.password,**changes})

    def open_link(self, client):
        link=urlsplit(re.search(r'https?://\S+',mail.outbox[-1].body).group())
        return client.get(f'{link.path}?{link.query}',follow=True)

    def test_verification_preserves_signup_proof_and_finishes_sign_in(self):
        self.assertContains(self.signup(confirm_password='different'), 'passwords don’t match')
        self.assertFalse(User.objects.exists())
        self.assertRedirects(self.signup(), '/check-your-email/')
        self.assertIn('Verify email</a>',mail.outbox[-1].alternatives[0].content)
        self.assertNotContains(self.open_link(self.client), 'name="password"')
        self.assertTrue(User.objects.get().signup_pending)
        self.assertRedirects(self.client.post('/verify-email/'),'/billing/offers/')
        self.assertFalse(User.objects.get().signup_pending)
        self.assertIn('_auth_user_id',self.client.session)

    def test_cross_browser_checks_password_once_and_rejects_replay(self):
        self.signup()
        other=Client()
        self.assertContains(self.open_link(other),'name="password"')
        self.assertContains(other.post('/verify-email/',{'password':'wrong'}),'invalid, expired or already used')
        self.assertTrue(User.objects.get().signup_pending)
        self.assertRedirects(other.post('/verify-email/',{'password':self.password}),'/billing/offers/')
        self.open_link(self.client)
        self.assertContains(self.client.post('/verify-email/'),'invalid, expired or already used')

    def test_reset_password_mismatch_keeps_old_password_and_link_usable(self):
        user=User.objects.create_user('customer',self.address,self.password,email_verified_at=timezone.now())
        self.client.post('/forgot-password/',{'email':self.address})
        for part in (mail.outbox[-1].body, mail.outbox[-1].alternatives[0].content):
            self.assertNotIn('paid package', part)
        self.assertContains(self.open_link(self.client),'name="confirm_password"')
        self.assertContains(self.client.post('/reset-password/',{'password':self.password+'new','confirm_password':'different'}),'passwords don’t match')
        user.refresh_from_db()
        self.assertTrue(user.check_password(self.password))
        self.assertRedirects(self.client.post('/reset-password/',{'password':self.password+'new','confirm_password':self.password+'new'}),'/login/')
        user.refresh_from_db()
        self.assertTrue(user.check_password(self.password+'new'))

    @override_settings(IDENTITY_PUBLIC_URL='https://customer.example.test')
    def test_email_buttons_use_the_configured_public_identity_origin(self):
        self.signup()
        self.assertEqual(len(mail.outbox), 1)
        for part in (mail.outbox[-1].body,mail.outbox[-1].alternatives[0].content):
            self.assertIn('https://customer.example.test/verify-email/',part)
            self.assertNotIn('localhost',part)
            self.assertIn('we’ll email you when we’ve reserved it for you', part)
            self.assertIn('Free trials start only after approval', part)

    def test_unavailable_link_offers_the_correct_recovery_action(self):
        for path,action in (('/verify-email/','/resend-verification/'),('/reset-password/','/forgot-password/')):
            page=self.client.get(path,{'uid':'invalid','token':'bad'},follow=True)
            self.assertContains(page,'This link is unavailable.')
            self.assertContains(page,f'href="{action}"')
            self.assertNotContains(page,'name="password"')

    def test_code_is_bound_to_this_sign_in_single_use_and_cannot_unlock_admin(self):
        user=User.objects.create_user('customer',self.address,self.password,email_verified_at=timezone.now())
        AuthenticationAudit.objects.create(user=user, action='email_login_verified')
        other=Client()
        for client in (self.client,other):
            client.post('/login/',{'email':self.address,'password':self.password})
        self.assertRedirects(self.client.post('/login/verify/',{'action':'send_email'}),'/login/verify/')
        code=re.search(r'\b\d{6}\b',mail.outbox[-1].body).group()
        self.assertNotEqual(EmailLoginCode.objects.get().digest,code)
        self.assertContains(self.client.post('/login/verify/',{'action':'send_email'}),'Wait one minute')
        self.assertContains(other.post('/login/verify/',{'otp':code}), 'authenticator')
        self.assertNotIn('_auth_user_id',other.session)
        self.assertRedirects(self.client.post('/login/verify/',{'otp':code}),'/billing/offers/')
        self.assertFalse(EmailLoginCode.objects.exists())
        self.assertEqual(self.client.get('/api/v1/accounts/').status_code,200)
        user.is_superuser=True;user.save()
        self.assertEqual(self.client.get('/api/v1/accounts/').status_code,401)
        other.post('/login/',{'email':self.address,'password':self.password})
        self.assertNotContains(other.get('/login/verify/'),'Email me a sign-in code')
        self.assertContains(other.post('/login/verify/',{'action':'send_email'}),'unavailable')
        self.assertEqual(len(mail.outbox),1)

    def test_expired_email_code_and_replaced_code(self):
        from unittest.mock import patch
        user=User.objects.create_user('customer',self.address,self.password,email_verified_at=timezone.now())
        AuthenticationAudit.objects.create(user=user, action='email_login_verified')
        self.client.post('/login/',{'email':self.address,'password':self.password})
        with patch('accounts.email_login.secrets.randbelow',side_effect=[123456,654321]):
            self.client.post('/login/verify/',{'action':'send_email'})
            EmailLoginCode.objects.update(sent_at=timezone.now()-timedelta(minutes=2))
            self.client.post('/login/verify/',{'action':'send_email'})
        self.assertContains(self.client.post('/login/verify/',{'otp':'123456'}),'latest six-digit')
        EmailLoginCode.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertContains(self.client.post('/login/verify/',{'otp':'654321'}),'latest six-digit')
        self.assertNotIn('_auth_user_id',self.client.session)
