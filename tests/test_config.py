from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.config import (
    AppMode,
    BrokerPricingType,
    HistoryOffsetMode,
    load_settings,
)


class SettingsTests(TestCase):
    def test_safe_defaults_require_no_credentials(self) -> None:
        settings = load_settings(env_file=None, environ={})

        self.assertEqual(settings.mode, AppMode.COLLECTION)
        self.assertEqual(settings.canonical_symbol, "XAUUSD")
        self.assertEqual(settings.account_type, "demo")
        self.assertEqual(settings.broker_pricing_type, BrokerPricingType.UNSPECIFIED)
        self.assertFalse(settings.allow_real_mt5)
        self.assertIsNone(settings.fred_api_key)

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

    def test_read_only_real_mt5_flag_can_be_enabled(self) -> None:
        settings = load_settings(
            env_file=None,
            environ={"TRADE_AI_ALLOW_REAL_MT5": "true"},
        )

        self.assertTrue(settings.allow_real_mt5)

    def test_broker_pricing_type_is_separate_from_demo_account_mode(self) -> None:
        settings = load_settings(
            env_file=None,
            environ={"TRADE_AI_BROKER_PRICING_TYPE": "standard"},
        )

        self.assertEqual(settings.account_type, "demo")
        self.assertEqual(settings.broker_pricing_type, BrokerPricingType.STANDARD)

    def test_mt5_tick_age_must_be_positive(self) -> None:
        with self.assertRaisesRegex(ValueError, "mt5_max_tick_age_seconds"):
            load_settings(
                env_file=None,
                environ={"TRADE_AI_MT5_MAX_TICK_AGE_SECONDS": "0"},
            )

    def test_history_time_offset_is_loaded_and_bounded(self) -> None:
        settings = load_settings(
            env_file=None,
            environ={"TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS": "3"},
        )
        self.assertEqual(settings.mt5_history_time_offset_hours, 3)

        with self.assertRaisesRegex(ValueError, "between -14 and 14"):
            load_settings(
                env_file=None,
                environ={"TRADE_AI_MT5_HISTORY_TIME_OFFSET_HOURS": "15"},
            )

    def test_icmarkets_seasonal_history_offset_mode_is_typed(self) -> None:
        settings = load_settings(
            env_file=None,
            environ={
                "TRADE_AI_MT5_HISTORY_OFFSET_MODE": "icmarkets_us_dst",
            },
        )

        self.assertEqual(
            settings.mt5_history_offset_mode,
            HistoryOffsetMode.ICMARKETS_US_DST,
        )

    def test_live_account_type_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "demo"):
            load_settings(
                env_file=None,
                environ={"TRADE_AI_ACCOUNT_TYPE": "live"},
            )

    def test_optional_fred_api_key_is_validated_without_exposing_it(self) -> None:
        key = "a" * 32
        settings = load_settings(
            env_file=None,
            environ={"TRADE_AI_FRED_API_KEY": key},
        )
        self.assertEqual(settings.fred_api_key, key)

        with self.assertRaisesRegex(ValueError, "fred_api_key"):
            load_settings(
                env_file=None,
                environ={"TRADE_AI_FRED_API_KEY": "not-a-valid-key"},
            )
