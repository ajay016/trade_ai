from django.test import override_settings
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase
from django.utils import timezone
from .models import LoginAttempt
from trading.models import TradingAccount

User = get_user_model()


class HealthTests(TestCase):
    def test_database_is_required_for_web_health(self):
        from unittest.mock import patch
        from django.db import OperationalError

        url = '/api/v1/health/'
        with patch('accounts.views.connection') as db:
            db.cursor.side_effect = OperationalError('private connection details')
            response = self.client.get(url)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['status'], 'unavailable')
        self.assertNotIn(b'private connection details', response.content)
        self.assertIn('no-store', response['Cache-Control'])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'ok')
        self.assertIsNone(response.json()['execution_connected'])


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class IdentityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = User.objects.create_user("alice", "alice@example.test", "test-only-strong-password")
        cls.b = User.objects.create_user("bob", "bob@example.test", "test-only-strong-password")
        cls.root = User.objects.create_superuser("root", "root@example.test", "test-only-strong-password")
        cls.account_a = TradingAccount.objects.create(owner=cls.a, label="A", broker="Fixture", server="fixture", masked_login="***01")
        cls.account_b = TradingAccount.objects.create(owner=cls.b, label="B", broker="Fixture", server="fixture", masked_login="***02")

    def test_postgres_custom_user_initial_migration(self):
        self.assertEqual(connection.vendor, "postgresql")
        self.assertEqual(User.__name__, "User")
        self.assertEqual(User._meta.label, "accounts.User")
        self.assertNotIn("auth_user", connection.introspection.table_names())

    def test_case_insensitive_email_unique(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("other", "ALICE@example.test", "password")

    def test_anonymous_cannot_read_accounts(self):
        self.assertEqual(self.client.get("/api/v1/accounts/").status_code, 401)

    def test_user_only_sees_owned_accounts(self):
        self.client.force_login(self.a)
        response = self.client.get("/api/v1/accounts/")
        self.assertEqual([a["label"] for a in response.json()["accounts"]], ["A"])
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_guessed_other_uuid_is_not_found(self):
        self.client.force_login(self.a)
        self.assertEqual(self.client.get(f"/api/v1/accounts/{self.account_b.id}/").status_code, 404)

    def test_root_can_read_fleet(self):
        self.client.force_login(self.root)
        self.assertEqual(len(self.client.get("/api/v1/accounts/").json()["accounts"]), 2)
        self.assertFalse(self.client.get("/api/v1/root/status/").json()["controls_enabled"])

    def test_staff_is_not_root(self):
        self.a.is_staff = True
        self.a.save()
        self.client.force_login(self.a)
        self.assertEqual(self.client.get("/api/v1/root/status/").status_code, 403)
        self.assertEqual(len(self.client.get("/api/v1/accounts/").json()["accounts"]), 1)

    def test_invalid_account_creation_and_no_controller_endpoint(self):
        self.client.force_login(self.a)
        self.assertEqual(self.client.post("/api/v1/accounts/", {}).status_code, 400)
        self.assertEqual(self.client.post("/api/v1/root/start/", {}).status_code, 404)

    def test_csrf_required_and_session_rotates(self):
        client = Client(enforce_csrf_checks=True)
        body = {"email": "alice@example.test", "password": "test-only-strong-password"}
        self.assertEqual(client.post("/api/v1/login/", body, content_type="application/json").status_code, 403)
        token = client.get("/api/v1/session/").json()["csrf_token"]
        response = client.post("/api/v1/login/", body, content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(token, response.json()["csrf_token"])
        self.assertEqual(client.get("/api/v1/session/").json()["user"]["username"], "alice")
        self.assertEqual(client.post("/api/v1/logout/").status_code, 403)
        self.assertEqual(client.post("/api/v1/logout/", HTTP_X_CSRFTOKEN=response.json()["csrf_token"]).status_code, 200)
        self.assertEqual(client.get("/api/v1/accounts/").status_code, 401)

    def test_login_rate_limit_and_expiry(self):
        body = {"email": "alice@example.test", "password": "wrong"}
        for _ in range(5):
            self.assertEqual(self.client.post("/api/v1/login/", body, content_type="application/json").status_code, 401)
        self.assertEqual(self.client.post("/api/v1/login/", body, content_type="application/json").status_code, 429)
        LoginAttempt.objects.update(window_started_at=timezone.now() - timedelta(minutes=16))
        body["password"] = "test-only-strong-password"
        self.assertEqual(self.client.post("/api/v1/login/", body, content_type="application/json").status_code, 200)

    def test_invalid_login_payloads(self):
        for body in ["[1]", "null", "{}", '{"username":[],"password":{}}']:
            self.assertEqual(self.client.post("/api/v1/login/", body, content_type="application/json").status_code, 400)

    def test_inactive_user_denied(self):
        self.a.is_active = False
        self.a.save()
        response = self.client.post("/api/v1/login/", {"email": "alice@example.test", "password": "test-only-strong-password"}, content_type="application/json")
        self.assertEqual(response.status_code, 401)
