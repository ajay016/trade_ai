"""Tests for explicit ICMarkets and Exness research assumptions."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest import TestCase

from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings
from trading_app.research.broker_profiles import (
    exness_gap_classifier,
    research_profile_for,
    validate_declared_commission,
)
from trading_app.services.barrier_label_dataset import _validate_settings as barrier_settings
from trading_app.services.feature_dataset import _validate_settings as feature_settings
from trading_app.services.path_label_dataset import _validate_settings as path_settings


class BrokerResearchProfileTests(TestCase):
    def test_exness_profile_accepts_only_measured_symbol_and_utc_history(self) -> None:
        settings = Settings(
            broker_name="Exness",
            broker_server="Exness-Demo",
            broker_symbol="XAUUSDm",
            mt5_history_time_offset_hours=0,
            mt5_history_offset_mode=HistoryOffsetMode.FIXED,
        )

        profile = research_profile_for(settings)

        self.assertEqual(profile.profile_id, "EXNESS_XAUUSDM_UTC_V1")
        self.assertEqual(profile.local_offset_resolver(datetime.now(UTC)), timedelta(0))
        self.assertEqual(profile.account_pricing_type, "EXNESS_STANDARD_SUFFIX_M")
        self.assertEqual(profile.expected_commission_per_lot_per_side, Decimal("0"))
        validate_declared_commission(profile, Decimal("0"))
        with self.assertRaisesRegex(ValueError, "requires commission"):
            validate_declared_commission(profile, Decimal("3.50"))
        self.assertEqual(feature_settings(settings).profile_id, profile.profile_id)
        self.assertEqual(path_settings(settings).profile_id, profile.profile_id)
        self.assertEqual(barrier_settings(settings).profile_id, profile.profile_id)

        with self.assertRaisesRegex(ValueError, "no reviewed"):
            research_profile_for(
                Settings(
                    broker_name="Exness",
                    broker_server="Exness-Demo",
                    broker_symbol="XAUUSDm",
                    mt5_history_time_offset_hours=1,
                )
            )

    def test_exness_daily_break_is_scheduled_but_weekend_is_closed(self) -> None:
        summer_before = datetime(2026, 6, 23, 20, 57, tzinfo=UTC)
        winter_before = datetime(2026, 1, 20, 21, 57, tzinfo=UTC)

        self.assertEqual(
            exness_gap_classifier(
                summer_before,
                datetime(2026, 6, 23, 22, 5, tzinfo=UTC),
            ),
            "SCHEDULED_ROLLOVER",
        )
        self.assertEqual(
            exness_gap_classifier(
                winter_before,
                datetime(2026, 1, 20, 23, 5, tzinfo=UTC),
            ),
            "SCHEDULED_ROLLOVER",
        )
        self.assertEqual(
            exness_gap_classifier(
                datetime(2026, 6, 26, 20, 57, tzinfo=UTC),
                datetime(2026, 6, 28, 22, 5, tzinfo=UTC),
            ),
            "MARKET_CLOSED",
        )
        self.assertEqual(
            exness_gap_classifier(
                datetime(2026, 6, 23, 12, 0, tzinfo=UTC),
                datetime(2026, 6, 23, 12, 5, tzinfo=UTC),
            ),
            "DATA_GAP",
        )

    def test_icmarkets_standard_and_raw_costs_cannot_be_mixed(self) -> None:
        common = {
            "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD",
            "mt5_history_time_offset_hours": 3,
            "mt5_history_offset_mode": HistoryOffsetMode.ICMARKETS_US_DST,
        }
        standard = research_profile_for(
            Settings(**common, broker_pricing_type=BrokerPricingType.STANDARD)
        )
        raw = research_profile_for(
            Settings(**common, broker_pricing_type=BrokerPricingType.RAW_SPREAD)
        )

        self.assertEqual(standard.account_pricing_type, "ICMARKETS_STANDARD")
        validate_declared_commission(standard, Decimal("0"))
        with self.assertRaisesRegex(ValueError, "requires commission"):
            validate_declared_commission(standard, Decimal("3.50"))
        validate_declared_commission(raw, Decimal("3.50"))
        with self.assertRaisesRegex(ValueError, "requires commission"):
            validate_declared_commission(raw, Decimal("0"))

        unspecified = research_profile_for(Settings(**common))
        with self.assertRaisesRegex(ValueError, "must be explicit"):
            validate_declared_commission(unspecified, Decimal("0"))
