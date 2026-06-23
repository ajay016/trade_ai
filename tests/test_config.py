from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.config import AppMode, load_settings


class SettingsTests(TestCase):
    def test_safe_defaults_require_no_credentials(self) -> None:
        settings = load_settings(env_file=None, environ={})

        self.assertEqual(settings.mode, AppMode.COLLECTION)
        self.assertEqual(settings.canonical_symbol, "XAUUSD")
        self.assertEqual(settings.account_type, "demo")
        self.assertFalse(settings.allow_real_mt5)

    def test_environment_overrides_dotenv(self) -> None:
        with TemporaryDirectory() as directory:
            env_path = Path(directory) / ".env"
            env_path.write_text(
                "TRADE_AI_MODE=RESEARCH\nTRADE_AI_BROKER_SYMBOL=XAUUSD.a\n",
                encoding="utf-8",
            )

            settings = load_settings(
                env_file=env_path,
                environ={"TRADE_AI_MODE": "SHADOW"},
            )

        self.assertEqual(settings.mode, AppMode.SHADOW)
        self.assertEqual(settings.broker_symbol, "XAUUSD.a")

    def test_real_mt5_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "real MT5 connectivity is disabled"):
            load_settings(
                env_file=None,
                environ={"TRADE_AI_ALLOW_REAL_MT5": "true"},
            )

    def test_live_account_type_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "demo"):
            load_settings(
                env_file=None,
                environ={"TRADE_AI_ACCOUNT_TYPE": "live"},
            )
