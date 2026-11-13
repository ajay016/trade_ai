from datetime import timedelta
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
import re
import smtplib
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase, Client, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from billing.models import Subscription
from .identity import verification_token
from .models import AuthenticationAudit

PASSWORD='fixture-Customer-strong-password-8391'
NEW_PASSWORD='fixture-Replacement-strong-password-5192'


@override_settings(DEBUG=True,IDENTITY_EMAIL_ENABLED=True,EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',PUBLIC_WEB_URL='http://127.0.0.1:5178',REQUIRE_VERIFIED_EMAIL=True,REQUIRE_ROOT_MFA=False)
class IdentityFlowTests(TestCase):
    def register(self, **changes):
        return self.client.post('/api/v1/register/',{'username':'new-user','email':'new@example.test','password':PASSWORD,**changes},content_type='application/json')

    def link(self):
        link=re.search(r'https?://\S+',mail.outbox[-1].body).group()
        return {k:v[0] for k,v in parse_qs(urlsplit(link).query).items()}

    def post(self,route,body):
        return self.client.post('/api/v1/'+route,body,content_type='application/json')

    def test_signup_stays_inactive_until_email_and_password_confirmed(self):
        self.assertEqual(self.register().status_code,202)
        user=get_user_model().objects.get(username='new-user')
        self.assertFalse(user.is_active);self.assertTrue(user.signup_pending)
        self.assertFalse(user.is_superuser);self.assertIsNone(user.email_verified_at)
        self.assertEqual(self.post('login/',{'email':'new@example.test','password':PASSWORD}).status_code,401)
        self.assertEqual(self.post('verify-email/confirm/',dict(self.link(),password=PASSWORD)).status_code,200)
        user.refresh_from_db();self.assertTrue(user.is_active);self.assertIsNotNone(user.email_verified_at)
        self.assertFalse(user.signup_pending);self.assertEqual(Subscription.objects.count(),0)
        self.assertEqual(self.post('login/',{'email':'new@example.test','password':PASSWORD}).status_code,200)

    def test_confirmation_does_not_grant_session_or_replay(self):
        self.register();data=dict(self.link(),password=PASSWORD)
        self.assertEqual(self.post('verify-email/confirm/',data).status_code,200)
        self.assertIsNone(self.client.get('/api/v1/session/').json()['user'])
        self.assertEqual(self.post('verify-email/confirm/',data).status_code,400)

    def test_selected_trial_begins_only_after_verification(self):
        from billing.models import PackageVersion, SignupSelection
        package=PackageVersion.objects.create(name='Signup trial',mode='bundle',bundle_size=4,price=100)
        self.assertEqual(self.register(billing_selection='trial:'+str(package.pk)).status_code,202)
        self.assertFalse(Subscription.objects.exists())
        self.assertEqual(self.post('verify-email/confirm/',dict(self.link(),password=PASSWORD)).status_code,200)
        sub=Subscription.objects.get();self.assertEqual(sub.slots,1)
        self.assertIsNotNone(sub.trial_end);self.assertFalse(sub.invoices.exists())
        self.assertIsNotNone(SignupSelection.objects.get().fulfilled_at)

    def test_paid_signup_is_unpaid_until_verified_receipt(self):
        from billing.models import PackageVersion
        from billing.services import entitlement
        package=PackageVersion.objects.create(name='Signup paid',mode='bundle',bundle_size=4,price=100)
        self.assertEqual(self.register(billing_selection='paid:'+str(package.pk)).status_code,202)
        self.assertEqual(self.post('verify-email/confirm/',dict(self.link(),password=PASSWORD)).status_code,200)
        sub=Subscription.objects.get();self.assertEqual(sub.slots,4)
        self.assertEqual(entitlement(sub)['state'],'expired')
        self.assertIsNone(sub.invoices.get().paid_at)

    def test_mail_contains_no_password_and_uses_fixed_origin(self):
        response=self.client.post('/api/v1/register/',{'username':'new-user','email':'new@example.test','password':PASSWORD},content_type='application/json',HTTP_HOST='attacker.example')
        self.assertEqual(response.status_code,400)
        self.assertEqual(len(mail.outbox),0)
        # Even a secondary allowed host must not become the emailed link origin.
        with override_settings(ALLOWED_HOSTS=['testserver','attacker.example']):
            self.client.post('/api/v1/register/',{'username':'new-user','email':'new@example.test','password':PASSWORD},content_type='application/json',HTTP_HOST='attacker.example')
        self.assertNotIn(PASSWORD,mail.outbox[-1].body)
        self.assertNotIn('attacker.example',mail.outbox[-1].body)
        self.assertIn('http://127.0.0.1:5178/verify-email?',mail.outbox[-1].body)

    def test_link_alone_does_not_confirm_password_chosen_by_someone_else(self):
        self.register()
        self.assertEqual(self.post('verify-email/confirm/',dict(self.link(),password='wrong')).status_code,400)
        self.assertFalse(get_user_model().objects.get(username='new-user').is_active)

    def test_expired_verification_and_wrong_token_denied(self):
        self.register();data=dict(self.link(),password=PASSWORD)
        future=verification_token._now()+timedelta(seconds=1801)
        with patch.object(verification_token,'_now',return_value=future):
            self.assertEqual(self.post('verify-email/confirm/',data).status_code,400)
        self.assertEqual(self.post('verify-email/confirm/',dict(data,token='wrong')).status_code,400)

    def test_duplicate_registration_is_generic_and_cannot_replace_password(self):
        first=self.register()
        second=self.register(username='other-user',email='NEW@example.test',password=NEW_PASSWORD)
        self.assertEqual(first.json(),second.json());self.assertEqual(second.status_code,202)
        self.assertEqual(get_user_model().objects.count(),1)
        self.assertTrue(get_user_model().objects.get().check_password(PASSWORD))

    def test_registration_rejects_privilege_fields_and_weak_password(self):
        self.assertEqual(self.register(is_superuser='true').status_code,400)
        self.assertEqual(self.register(password='123').status_code,400)
        self.assertEqual(get_user_model().objects.count(),0)

    def test_delivery_disabled_does_not_create_pending_accounts(self):
        with override_settings(IDENTITY_EMAIL_ENABLED=False):
            self.assertEqual(self.register().status_code,503)
        self.assertEqual(get_user_model().objects.count(),0)

    def test_smtp_failure_does_not_disclose_account_existence(self):
        self.register()
        with patch('accounts.identity.send_mail',side_effect=smtplib.SMTPException('private smtp detail')):
            known=self.post('password-reset/request/',{'email':'new@example.test'})
            unknown=self.post('password-reset/request/',{'email':'unknown@example.test'})
        self.assertEqual(known.status_code,202);self.assertEqual(known.json(),unknown.json())
        self.assertEqual(AuthenticationAudit.objects.filter(action='identity_delivery_failed').count(),1)
        self.assertNotIn('private smtp detail',str(known.json()))

    def test_password_reset_revokes_old_password_and_session(self):
        self.register();self.post('verify-email/confirm/',dict(self.link(),password=PASSWORD))
        self.post('login/',{'email':'new@example.test','password':PASSWORD})
        self.post('password-reset/request/',{'email':'new@example.test'})
        data=dict(self.link(),password=NEW_PASSWORD)
        self.assertEqual(self.post('password-reset/confirm/',data).status_code,200)
        self.assertIsNone(self.client.get('/api/v1/session/').json()['user'])
        self.assertEqual(self.post('password-reset/confirm/',data).status_code,400)
        self.assertEqual(self.post('login/',{'email':'new@example.test','password':PASSWORD}).status_code,401)
        self.assertEqual(self.post('login/',{'email':'new@example.test','password':NEW_PASSWORD}).status_code,200)

    def test_disabled_nonpending_account_cannot_be_reactivated(self):
        user=get_user_model().objects.create_user('disabled','disabled@example.test',PASSWORD,is_active=False)
        data={'uid':urlsafe_base64_encode(force_bytes(user.public_id)),'token':default_token_generator.make_token(user),'password':NEW_PASSWORD}
        self.assertEqual(self.post('password-reset/confirm/',data).status_code,400)
        user.refresh_from_db();self.assertFalse(user.is_active)

    def test_pending_user_can_recover_forgotten_registration_password(self):
        self.register();self.post('password-reset/request/',{'email':'new@example.test'})
        self.assertEqual(self.post('password-reset/confirm/',dict(self.link(),password=NEW_PASSWORD)).status_code,200)
        self.assertEqual(self.post('login/',{'email':'new@example.test','password':NEW_PASSWORD}).status_code,200)

    def test_request_throttling_and_csrf(self):
        for _ in range(5):self.assertEqual(self.post('password-reset/request/',{'email':'missing@example.test'}).status_code,202)
        self.assertEqual(self.post('password-reset/request/',{'email':'missing@example.test'}).status_code,429)
        client=Client(enforce_csrf_checks=True)
        self.assertEqual(client.post('/api/v1/register/',{},content_type='application/json').status_code,403)

    def test_unverified_active_customer_cannot_read_private_api(self):
        user=get_user_model().objects.create_user('pending','pending@example.test',PASSWORD)
        self.client.force_login(user)
        self.assertEqual(self.client.get('/api/v1/accounts/').status_code,401)
        self.assertIsNone(self.client.get('/api/v1/session/').json()['user'])

    def test_production_plain_http_identity_origin_rejected(self):
        with override_settings(DEBUG=False,PUBLIC_WEB_URL='http://example.test'):
            self.assertEqual(self.register().status_code,503)

    def test_reset_expiry_and_unknown_uid(self):
        self.register();self.post('password-reset/request/',{'email':'new@example.test'});data=dict(self.link(),password=NEW_PASSWORD)
        with patch.object(default_token_generator,'_now',return_value=default_token_generator._now()+timedelta(seconds=1801)):
            self.assertEqual(self.post('password-reset/confirm/',data).status_code,400)
        self.assertEqual(self.post('password-reset/confirm/',dict(data,uid='not-a-uuid')).status_code,400)
