import smtplib
from unittest.mock import patch
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import mailers
from django.test import SimpleTestCase,override_settings
from .identity import mail_ready
from .mail_check import check


def smtp_mailers(password="abcdefghijklmnop"):
    return {"default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {"host": "smtp.gmail.com", "username": "fixture@example.test",
                    "password": password, "port": 587, "use_tls": True, "timeout": 5},
    }}


@override_settings(MAILERS=smtp_mailers(), IDENTITY_EMAIL_ENABLED=True, DEFAULT_FROM_EMAIL="fixture@example.test")
@patch("django.core.mail.backends.smtp.smtplib.SMTP")
class MailCheckTests(SimpleTestCase):
    def test_authentication_only_no_message(self, factory):
        self.assertEqual(check(), {"status": "SMTP_AUTHENTICATION_PASSED", "emails_sent": 0})
        self.assertEqual(factory.call_args.args, ("smtp.gmail.com", 587))
        self.assertEqual(factory.call_args.kwargs["timeout"], 20)
        self.assertEqual(mailers.default.timeout, 5)
        factory.return_value.starttls.assert_called_once()
        factory.return_value.login.assert_called_once_with("fixture@example.test", "abcdefghijklmnop")
        factory.return_value.quit.assert_called_once()
        factory.return_value.sendmail.assert_not_called()

    @override_settings(MAILERS=smtp_mailers("short"))
    def test_wrong_gmail_secret_shape_does_not_attempt_login(self, factory):
        self.assertEqual(check()["status"], "GMAIL_APP_PASSWORD_REQUIRED")
        factory.assert_not_called()

    def test_errors_are_sanitized(self, factory):
        for error, status in [(smtplib.SMTPAuthenticationError(535, b"private"), "SMTP_AUTHENTICATION_REJECTED"),
                              (smtplib.SMTPServerDisconnected("private"), "SMTP_CONNECTION_FAILED")]:
            factory.return_value.login.side_effect = error
            result = check()
            self.assertEqual(result["status"], status)
            self.assertNotIn("private", str(result))

    @override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
    def test_fake_backend_cannot_be_reported_as_smtp_success(self, factory):
        self.assertEqual(check()["status"], "SMTP_BACKEND_REQUIRED")
        factory.assert_not_called()

    @override_settings(DEBUG=False, IDENTITY_PUBLIC_URL="https://example.test")
    def test_production_identity_still_requires_tls_and_a_host(self, factory):
        self.assertEqual(mail_ready(), "https://example.test")
        for missing in ({"use_tls": False}, {"host": ""}):
            config = smtp_mailers()
            config["default"]["OPTIONS"].update(missing)
            with self.subTest(missing=missing), override_settings(MAILERS=config):
                with self.assertRaisesMessage(ImproperlyConfigured, "TLS mail service"):
                    mail_ready()
        factory.assert_not_called()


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
