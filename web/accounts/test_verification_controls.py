from datetime import timedelta
from io import StringIO
from unittest.mock import patch
import smtplib
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, Client, override_settings
from django.utils import timezone
from .models import User, AuthenticationAudit
from .verification import with_verification, summary

PASSWORD='fixture-Customer-strong-password-8391'


@override_settings(DEBUG=True,IDENTITY_EMAIL_ENABLED=True,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',PUBLIC_WEB_URL='http://127.0.0.1:8000',
    REQUIRE_VERIFIED_EMAIL=True,REQUIRE_ROOT_MFA=False)
class VerificationControlsTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_superuser('owner','owner@example.test',PASSWORD)
        self.user=User.objects.create_user('customer','customer@example.test',PASSWORD,is_active=False,signup_pending=True)
        self.url=f'/users/{self.user.public_id}/verification/'

    def send(self):
        self.client.force_login(self.owner)
        return self.client.post(self.url,HTTP_X_REQUESTED_WITH='XMLHttpRequest')

    def test_owner_send_and_status_no_activation_no_subscription(self):
        response=self.send()
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()['sent'])
        self.assertIn('Sent · awaiting verification',response.json()['html'])
        self.assertIn('Last sent:',response.json()['html'])
        self.assertIn('Resend verification email',response.json()['html'])
        self.assertEqual(mail.outbox[0].to,[self.user.email])
        self.assertNotIn(PASSWORD,mail.outbox[0].body)
        self.assertNotIn('token=',response.content.decode())
        self.user.refresh_from_db();self.assertFalse(self.user.is_active)
        self.assertFalse(hasattr(self.user,'subscription'))
        self.assertEqual(AuthenticationAudit.objects.filter(action='verification_requested').get().reason,f'owner:{self.owner.public_id}')
        self.assertEqual(self.send().status_code,400)
        self.assertEqual(len(mail.outbox),1)

    def test_directory_sent_status_remains_visible_and_failure_does_not_erase_it(self):
        self.send()
        AuthenticationAudit.objects.update(recorded_at=timezone.now()-timedelta(minutes=2))
        with patch('accounts.identity.send_mail',side_effect=smtplib.SMTPException('private smtp secret')):
            response=self.send()
        self.assertEqual(response.status_code,503)
        self.assertIn('Sending failed',response.json()['html'])
        self.assertIn('Last sent:',response.json()['html'])
        self.assertNotIn('private smtp secret',str(response.json()))
        page=self.client.get('/users/')
        self.assertContains(page,'Sending failed');self.assertContains(page,'Last sent:')

    def test_failure_first_attempt_and_disabled_mail_are_visible(self):
        with override_settings(IDENTITY_EMAIL_ENABLED=False):response=self.send()
        self.assertEqual(response.status_code,503)
        self.assertIn('Sending failed',response.json()['html'])
        self.assertNotIn('Last sent:',response.json()['html'])
        self.assertFalse(AuthenticationAudit.objects.filter(action='identity_email_sent').exists())

    def test_verified_disabled_and_owner_targets_cannot_send(self):
        for changes in ({'email_verified_at':timezone.now()}, {'is_active':False,'signup_pending':False}, {'is_superuser':True}):
            User.objects.filter(pk=self.user.pk).update(email_verified_at=None,signup_pending=True,is_superuser=False)
            User.objects.filter(pk=self.user.pk).update(**changes)
            self.assertEqual(self.send().status_code,400)
        self.assertFalse(AuthenticationAudit.objects.filter(action='verification_requested').exists())

    def test_customer_anonymous_csrf_get_and_mfa_rejected(self):
        self.assertEqual(self.client.post(self.url,HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code,401)
        other=User.objects.create_user('other','other@example.test',PASSWORD,email_verified_at=timezone.now())
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.url).status_code,403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.url).status_code,405)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.owner)
        self.assertEqual(csrf.post(self.url).status_code,403)
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.assertEqual(self.client.post(self.url,HTTP_X_REQUESTED_WITH='XMLHttpRequest').status_code,401)
        self.assertFalse(AuthenticationAudit.objects.filter(action='verification_requested').exists())

    def test_correct_password_explains_pending_wrong_password_does_not_disclose(self):
        response=self.client.post('/login/',{'email':self.user.email,'password':PASSWORD})
        self.assertContains(response,'waiting for email verification')
        self.assertNotIn('_auth_user_id',self.client.session)
        for email in (self.user.email,'unknown@example.test'):
            response=self.client.post('/login/',{'email':email,'password':'wrong'})
            self.assertContains(response,'Check your email and password')
            self.assertNotContains(response,'waiting for email verification')
        response=self.client.post('/api/v1/login/',{'email':self.user.email,'password':PASSWORD},content_type='application/json')
        self.assertEqual(response.json()['error'],'email_verification_required')
        self.assertNotIn('_auth_user_id',self.client.session)

    def test_nonpending_disabled_user_has_no_signup_hint(self):
        User.objects.filter(pk=self.user.pk).update(signup_pending=False)
        response=self.client.post('/login/',{'email':self.user.email,'password':PASSWORD})
        self.assertContains(response,'Check your email and password')
        self.assertNotContains(response,'waiting for email verification')

    def test_reset_email_never_counts_as_verification_send(self):
        AuthenticationAudit.objects.create(user=self.user,action='identity_email_sent',reason='reset')
        state=summary(with_verification(User.objects.all()).get(pk=self.user.pk))
        self.assertIsNone(state['sent_at'])
        self.assertIn('Not sent',state['state'])

    def test_cli_uses_same_service_and_cooldown(self):
        out=StringIO()
        call_command('product_customer_verification',owner='owner',customer=str(self.user.public_id),send=True,stdout=out)
        self.assertIn('awaiting verification',out.getvalue())
        self.assertEqual(self.send().status_code,400)

    def test_no_js_post_has_visible_flash(self):
        self.client.force_login(self.owner)
        response=self.client.post(self.url,follow=True)
        self.assertContains(response,'Verification email accepted by the email server.')


from concurrent.futures import ThreadPoolExecutor
from django.test import TransactionTestCase
from django.db import close_old_connections
from django.core.exceptions import ValidationError
from .verification import send_for_customer


@override_settings(DEBUG=True,IDENTITY_EMAIL_ENABLED=True,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',PUBLIC_WEB_URL='http://127.0.0.1:8000')
class ConcurrentVerificationTests(TransactionTestCase):
    def test_two_admin_requests_send_once(self):
        owner=User.objects.create_superuser('owner','owner@example.test',PASSWORD)
        user=User.objects.create_user('customer','customer@example.test',PASSWORD,is_active=False,signup_pending=True)
        def attempt():
            try:
                return send_for_customer(owner,user.public_id)['sent']
            except ValidationError:return False
            finally:close_old_connections()
        with patch('accounts.identity.send_mail',return_value=1) as sender:
            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes=list(pool.map(lambda _:attempt(),range(2)))
        self.assertEqual(sorted(outcomes),[False,True])
        sender.assert_called_once()
        self.assertEqual(AuthenticationAudit.objects.filter(action='identity_email_sent').count(),1)
