from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from unittest.mock import patch

import pyotp
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .identity_delivery import poll, queue_if_ready
from .models import AuthenticationAudit, Country, IdentityDelivery, IdentityMailer, RootAuthenticator, User
from .verification import send_for_customer, summary, with_verification
from .web_login import PENDING

TEST = dict(DEBUG=True, IDENTITY_EMAIL_ENABLED=True, IDENTITY_PUBLIC_URL="https://example.test",
            REQUIRE_VERIFIED_EMAIL=True, REQUIRE_ROOT_MFA=True,
            MFA_ENCRYPTION_KEY="MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=",
            PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
PASSWORD = "Customer-fixture-8397!"


@override_settings(**TEST)
class OptionalFactor(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("new", "new@example.test", PASSWORD, email_verified_at=timezone.now())
        self.credentials = {"email": self.user.email, "password": PASSWORD}

    def start(self):
        self.assertRedirects(self.client.post("/login/", self.credentials), "/billing/offers/")
        self.assertContains(self.client.get("/profile/security/"), "Set up two-factor authentication")
        self.assertRedirects(self.client.post("/profile/security/", {"action": "setup", "password": PASSWORD}),
                             "/login/verify/")
        return self.client.get("/login/verify/").context["setup_secret"]

    def test_enrollment_is_opt_in_proven_and_enforced_in_browser_and_api(self):
        previous = Client()
        self.assertEqual(previous.post("/api/v1/login/", self.credentials, content_type="application/json").status_code, 200)
        self.assertEqual(previous.get("/api/v1/accounts/").status_code, 200)
        secret = self.start()
        self.assertTrue(secret)
        self.assertContains(self.client.post("/login/verify/", {"action": "send_email"}), "unavailable")
        self.assertEqual(len(mail.outbox), 0)
        self.assertContains(self.client.post("/login/verify/", {"otp": "invalid"}), "six-digit")
        self.assertFalse(RootAuthenticator.objects.exists())
        self.assertRedirects(self.client.post("/login/verify/", {"otp": pyotp.TOTP(secret).now()}), "/profile/security/")
        self.assertTrue(RootAuthenticator.objects.get().confirmed)
        self.assertNotIn(PENDING, self.client.session)
        self.assertContains(self.client.get("/profile/security/"), "Authenticator enabled")
        self.assertEqual(previous.get("/api/v1/accounts/").status_code, 401)
        api = Client().post("/api/v1/login/", self.credentials, content_type="application/json")
        self.assertEqual(api.json()["error"], "root_mfa_required")
        fresh = Client()
        self.assertRedirects(fresh.post("/login/", self.credentials), "/login/verify/")
        self.assertNotIn("_auth_user_id", fresh.session)

    def test_wrong_password_cancel_and_expiry_do_not_enroll_or_lock_out(self):
        self.client.force_login(self.user)
        path = "/profile/security/"
        self.assertContains(self.client.post(path, {"action": "setup", "password": "wrong"}), "Check your current password")
        self.assertNotIn(PENDING, self.client.session)
        for cancel in (True, False):
            self.client.post(path, {"action": "setup", "password": PASSWORD})
            secret = self.client.get("/login/verify/").context["setup_secret"]
            if cancel:
                self.client.get(path)
            else:
                session = self.client.session
                session[PENDING]["expires"] = 0
                session.save()
            self.assertEqual(self.client.get("/login/verify/qr/").status_code, 404)
            self.client.post("/login/verify/", {"otp": pyotp.TOTP(secret).now()})
            self.assertFalse(RootAuthenticator.objects.exists())
            self.assertEqual(self.client.get("/api/v1/accounts/").status_code, 200)

    def test_password_change_kills_pending_setup(self):
        secret = self.start()
        self.user.set_password("replacement")
        self.user.save()
        self.client.post("/login/verify/", {"otp": pyotp.TOTP(secret).now()})
        self.assertFalse(RootAuthenticator.objects.exists())

    def test_staff_and_promoted_users_never_keep_password_only_access(self):
        self.client.post("/login/", self.credentials)
        self.user.is_staff = True
        self.user.save()
        self.assertEqual(self.client.get("/api/v1/accounts/").status_code, 401)
        fresh = Client()
        self.assertRedirects(fresh.post("/login/", self.credentials), "/login/verify/")
        self.assertNotContains(fresh.get("/login/verify/"), "Email me a sign-in code")

    def test_unverified_hint_costs_one_password_check_and_requires_proof(self):
        self.user.is_active = False
        self.user.signup_pending = True
        self.user.email_verified_at = None
        self.user.save()
        with patch.object(User, "check_password", autospec=True, side_effect=User.check_password) as check:
            self.assertContains(self.client.post("/login/", self.credentials), "waiting for email verification")
            self.assertEqual(check.call_count, 1)
            self.assertNotContains(self.client.post("/login/", dict(self.credentials, password="wrong")), "waiting for email")
            self.assertEqual(check.call_count, 2)
        self.assertNotIn("_auth_user_id", self.client.session)


@override_settings(**TEST)
class MailOutbox(TestCase):
    def setUp(self):
        Country.objects.get_or_create(code="BD", defaults={"name": "Bangladesh"})
        poll()

    def signup(self, address="aria@example.test"):
        return self.client.post("/register/", dict(first_name="Aria", email=address, country="BD",
                                                  password=PASSWORD, confirm_password=PASSWORD))

    def test_signup_avoids_smtp_worker_sends_once_and_owner_sees_progress(self):
        with patch("accounts.identity.send_mail", side_effect=AssertionError("blocking mail")):
            self.assertRedirects(self.signup(), "/check-your-email/")
        user = with_verification(User.objects.all()).get()
        self.assertEqual(summary(user)["state"], "Sending verification email")
        owner = User.objects.create_superuser("owner", "owner@example.test")
        with self.assertRaises(ValidationError):
            send_for_customer(owner, user.public_id)
        self.assertFalse(AuthenticationAudit.objects.filter(action="identity_email_sent").exists())
        self.assertEqual(IdentityDelivery.objects.count(), 1)
        poll()
        poll()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("https://example.test/verify-email/", mail.outbox[0].body)
        self.assertTrue(AuthenticationAudit.objects.filter(action="identity_email_sent").exists())
        self.assertFalse(IdentityDelivery.objects.exists())
        self.assertTrue(User.objects.get(pk=user.pk).signup_pending)

    def test_queue_rechecks_email_password_and_verification_before_sending(self):
        self.signup()
        user = User.objects.get()
        user.email = "changed@example.test"
        user.save()
        poll()
        self.assertTrue(queue_if_ready(user, "reset"))
        user.set_password("replacement")
        user.save()
        poll()
        self.assertTrue(queue_if_ready(user, "verify"))
        user.email_verified_at = timezone.now()
        user.save()
        poll()
        self.assertFalse(IdentityDelivery.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_worker_timeout_and_config_mismatch_fall_back_to_direct_delivery(self):
        with override_settings(IDENTITY_PUBLIC_URL="https://different.example.test"):
            self.signup()
        IdentityMailer.objects.update(checked_at=timezone.now()-timedelta(minutes=1))
        self.signup("second@example.test")
        self.assertFalse(IdentityDelivery.objects.exists())
        self.assertEqual(len(mail.outbox), 2)

    def test_failure_expired_job_and_explicit_resend(self):
        self.signup()
        with patch("accounts.identity.send_mail", side_effect=OSError):
            poll()
        self.assertFalse(IdentityDelivery.objects.exists())
        self.assertTrue(self.client.get("/check-your-email/?delivery=1").json()["failed"])
        email = {"email": User.objects.get().email}
        other = Client()
        other.post("/resend-verification/", email)
        self.assertFalse(other.get("/check-your-email/?delivery=1").json()["failed"])
        poll()
        mail.outbox.clear()
        self.client.post("/resend-verification/", email)
        IdentityDelivery.objects.update(created_at=timezone.now()-timedelta(minutes=6))
        poll()
        self.assertEqual(AuthenticationAudit.objects.filter(action="identity_delivery_failed").count(), 2)
        self.assertEqual(len(mail.outbox), 0)
        self.client.post("/resend-verification/", email)
        poll()
        self.assertEqual(len(mail.outbox), 1)

    def test_queued_reset_link_and_unknown_address(self):
        user = User.objects.create_user("active", "reset@example.test", PASSWORD, email_verified_at=timezone.now())
        for email in ("unknown@example.test", user.email):
            self.assertRedirects(self.client.post("/forgot-password/", {"email": email}), "/check-your-email/")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(IdentityDelivery.objects.count(), 1)
        poll()
        self.assertIn("/reset-password/", mail.outbox[0].body)


@override_settings(**TEST)
class ConcurrentMailer(TransactionTestCase):
    def test_second_worker_skips_active_delivery_and_a_crashed_claim_is_recoverable(self):
        poll()
        user = User.objects.create_user("queue", "queue@example.test", PASSWORD, signup_pending=True, is_active=False)
        self.assertTrue(queue_if_ready(user, "verify"))
        with patch("accounts.identity.send_mail", side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                poll()
        self.assertEqual(IdentityDelivery.objects.count(), 1)
        mailing, release = Event(), Event()

        def delayed_smtp(*args, **kwargs):
            mailing.set()
            self.assertTrue(release.wait(10))
            return 1

        def consumer():
            try:
                poll()
            finally:
                close_old_connections()

        with patch("accounts.identity.send_mail", side_effect=delayed_smtp) as smtp:
            with ThreadPoolExecutor(max_workers=1) as pool:
                worker = pool.submit(consumer)
                try:
                    self.assertTrue(mailing.wait(10))
                    poll()
                    self.assertEqual(smtp.call_count, 1)
                finally:
                    release.set()
                worker.result()
        self.assertEqual(AuthenticationAudit.objects.filter(action="identity_email_sent").count(), 1)
        self.assertFalse(IdentityDelivery.objects.exists())
