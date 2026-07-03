from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest import TestCase

from tests.fixtures import xauusd_m1_bar
from trading_app.research.bar_resampling import resample_complete_m1_bars


class BarResamplingTests(TestCase):
    def test_builds_utc_aligned_m5_ohlc_from_complete_m1_bars(self) -> None:
        start = datetime(2026, 6, 22, 9, 0, tzinfo=UTC)
        bars = [_bar(start, minute) for minute in range(10)]

        result = resample_complete_m1_bars(bars, "M5")

        self.assertEqual(result.complete_bucket_count, 2)
        self.assertEqual(result.incomplete_bucket_count, 0)
        first = result.bars[0]
        self.assertEqual(first.bar.start_time, start)
        self.assertEqual(first.bar.open, Decimal("100.00"))
        self.assertEqual(first.bar.close, Decimal("104.25"))
        self.assertEqual(first.bar.high, Decimal("104.50"))
        self.assertEqual(first.bar.low, Decimal("99.50"))
        self.assertEqual(first.bar.tick_volume, 510)
        self.assertEqual(first.bar.spread_points, 14)
        self.assertEqual(first.source_bar_count, 5)

    def test_drops_and_reports_bucket_with_a_missing_m1_bar(self) -> None:
        start = datetime(2026, 6, 22, 9, 0, tzinfo=UTC)
        bars = [_bar(start, minute) for minute in (0, 1, 3, 4)]

        result = resample_complete_m1_bars(bars, "M5")

        self.assertEqual(result.complete_bucket_count, 0)
        self.assertEqual(result.incomplete_bucket_count, 1)
        self.assertEqual(result.ignored_source_bar_count, 4)

    def test_rejects_daily_until_session_completeness_is_defined(self) -> None:
        with self.assertRaisesRegex(ValueError, "derived timeframe"):
            resample_complete_m1_bars([], "D1")


def _bar(start: datetime, minute: int):
    price = Decimal("100") + Decimal(minute)
    return replace(
        xauusd_m1_bar(),
        start_time=start + timedelta(minutes=minute),
        retrieved_at=start + timedelta(days=1),
        open=price,
        high=price + Decimal("0.50"),
        low=price - Decimal("0.50"),
        close=price + Decimal("0.25"),
        tick_volume=100 + minute,
        spread_points=10 + minute,
        real_volume=Decimal(minute),
    )
