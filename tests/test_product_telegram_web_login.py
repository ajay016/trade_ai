import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from trading_app.services.product_telegram_login import advance


class WebLoginSteps(TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "challenge.json"
        self.client = AsyncMock()
        self.client.is_user_authorized.return_value = False
        self.client.send_code_request.return_value = Mock(phone_code_hash="challenge")

    def step(self, action, value="", flow="a" * 32):
        return asyncio.run(advance(self.client, self.path, dict(action=action, value=value, flow=flow)))

    def test_code_then_password_and_cleanup(self):
        self.assertEqual(self.step("send", "+12345678910"), "code")
        self.client.sign_in.side_effect = type("SessionPasswordNeededError", (Exception,), {})()
        self.assertEqual(self.step("code", "23456"), "password")
        self.assertNotIn("23456\"", self.path.read_text())
        self.client.sign_in.side_effect = None
        self.client.is_user_authorized.side_effect = [False, True]
        self.assertEqual(self.step("password", "fixture-password"), "connected")
        self.client.sign_in.assert_awaited_with(password="fixture-password")
        self.assertFalse(self.path.exists())

    def test_code_only_verifies_real_authorization(self):
        self.step("send", "+12345678910")
        self.client.is_user_authorized.side_effect = [False, True]
        self.assertEqual(self.step("code", "67890"), "connected")
        self.client.sign_in.assert_awaited_with(phone="+12345678910", phone_code_hash="challenge", code="67890")

    def test_other_browser_expiry_wrong_code_and_resend_limit(self):
        with patch("trading_app.services.product_telegram_login.time.time", return_value=1000):
            self.assertEqual(self.step("send", "+12345678910"), "code")
            self.assertEqual(self.step("send", "+12345678910"), "wait")
            self.assertEqual(self.step("code", "12345", "b" * 32), "expired")
            self.client.sign_in.assert_not_awaited()
            self.client.sign_in.side_effect = type("PhoneCodeInvalidError", (Exception,), {})()
            for _ in range(5):
                self.assertEqual(self.step("code", "67890"), "invalid_code")
            self.assertEqual(self.step("code", "67890"), "expired")
        with patch("trading_app.services.product_telegram_login.time.time", return_value=1500):
            self.assertEqual(self.step("code", "12345"), "expired")
        self.client.send_code_request.assert_awaited_once()

    def test_existing_session_never_requests_new_code(self):
        self.client.is_user_authorized.return_value = True
        self.assertEqual(self.step("send", "+12345678910"), "connected")
        self.client.send_code_request.assert_not_awaited()

    def test_send_rejection_is_actionable_without_advancing(self):
        self.client.send_code_request.side_effect = type('PhoneNumberInvalidError', (Exception,), {})()
        self.assertEqual(self.step('send', '+12345678910'), 'rejected_phone')
        self.assertNotIn('"hash"', self.path.read_text())
