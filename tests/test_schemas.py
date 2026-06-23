from datetime import datetime
from decimal import Decimal
from unittest import TestCase

from trading_app.schemas import MarketTick, SpreadObservation
from tests.fixtures import xauusd_specification, xauusd_tick


class SchemaTests(TestCase):
    def test_spread_observation_uses_broker_point_size(self) -> None:
        observation = SpreadObservation.from_tick(
            xauusd_tick(bid="2330.10", ask="2330.25"),
            xauusd_specification(),
        )

        self.assertEqual(observation.spread_price, Decimal("0.15"))
        self.assertEqual(observation.spread_points, Decimal("15"))
        self.assertEqual(observation.tick_age_ms, 125)

    def test_crossed_market_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "ask"):
            MarketTick(
                canonical_symbol=xauusd_specification().canonical_symbol,
                broker_symbol="XAUUSD",
                event_time=xauusd_specification().observed_at,
                received_at=xauusd_specification().observed_at,
                bid=Decimal("2331"),
                ask=Decimal("2330"),
            )

    def test_naive_timestamp_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            MarketTick(
                canonical_symbol=xauusd_specification().canonical_symbol,
                broker_symbol="XAUUSD",
                event_time=datetime(2026, 6, 23, 8, 0),
                received_at=xauusd_specification().observed_at,
                bid=Decimal("2330"),
                ask=Decimal("2331"),
            )
