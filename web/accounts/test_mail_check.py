import smtplib
from unittest.mock import patch
from django.test import SimpleTestCase,override_settings
from .mail_check import check


@override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',IDENTITY_EMAIL_ENABLED=True,EMAIL_HOST='smtp.gmail.com',EMAIL_HOST_USER='fixture@example.test',
                   EMAIL_HOST_PASSWORD='abcdefghijklmnop',DEFAULT_FROM_EMAIL='fixture@example.test')
class MailCheckTests(SimpleTestCase):
    @patch('accounts.mail_check.get_connection')
    def test_authentication_only_no_message(self,factory):
        self.assertEqual(check(),{'status':'SMTP_AUTHENTICATION_PASSED','emails_sent':0})
        factory.return_value.open.assert_called_once();factory.return_value.close.assert_called_once()
        factory.return_value.send_messages.assert_not_called()

    @override_settings(EMAIL_HOST_PASSWORD='short')
    @patch('accounts.mail_check.get_connection')
    def test_wrong_gmail_secret_shape_does_not_attempt_login(self,factory):
        self.assertEqual(check()['status'],'GMAIL_APP_PASSWORD_REQUIRED');factory.assert_not_called()

    @patch('accounts.mail_check.get_connection')
    def test_errors_are_sanitized(self,factory):
        for error,status in [(smtplib.SMTPAuthenticationError(535,b'private'),'SMTP_AUTHENTICATION_REJECTED'),
                             (smtplib.SMTPServerDisconnected('private'),'SMTP_CONNECTION_FAILED')]:
            factory.return_value.open.side_effect=error
            result=check();self.assertEqual(result['status'],status);self.assertNotIn('private',str(result))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    @patch('accounts.mail_check.get_connection')
    def test_fake_backend_cannot_be_reported_as_smtp_success(self,factory):
        self.assertEqual(check()['status'],'SMTP_BACKEND_REQUIRED');factory.assert_not_called()


from django.test import TestCase,Client
from django.contrib.auth import get_user_model
from django.core.management import call_command
from io import StringIO


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class EmailCheckScreenTests(TestCase):
    def test_owner_only_post_csrf_and_no_checks_on_get(self):
        owner=get_user_model().objects.create_superuser('owner','owner@example.test')
        customer=get_user_model().objects.create_user('customer','customer@example.test')
        self.client.force_login(owner)
        with patch('accounts.mail_check.check',return_value={'status':'SMTP_AUTHENTICATION_PASSED','emails_sent':0}) as check_mock:
            self.assertEqual(self.client.get('/controllers/email-check/').status_code,200);check_mock.assert_not_called()
            self.assertContains(self.client.post('/controllers/email-check/'),'SMTP_AUTHENTICATION_PASSED')
            self.assertEqual(check_mock.call_count,1)
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.assertEqual(self.client.post('/controllers/email-check/').status_code,302)
        self.client.force_login(customer)
        self.assertEqual(self.client.post('/controllers/email-check/').status_code,403)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(owner)
        self.assertEqual(csrf.post('/controllers/email-check/').status_code,403)

    def test_mfa_status_has_no_secret_or_enrollment_side_effect(self):
        from accounts.models import RootAuthenticator
        owner=get_user_model().objects.create_superuser('owner','owner@example.test')
        output=StringIO();call_command('root_mfa','owner',status=True,stdout=output)
        self.assertIn('NOT_ENROLLED',output.getvalue())
        self.assertFalse(RootAuthenticator.objects.filter(user=owner).exists())
