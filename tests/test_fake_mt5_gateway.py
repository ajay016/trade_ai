from datetime import UTC, datetime
from decimal import Decimal
from unittest import TestCase

from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.schemas import BrokerSymbolMetadata, MT5DemoIdentity
from tests.fixtures import xauusd_m1_bar, xauusd_specification, xauusd_tick


class FakeMT5GatewayTests(TestCase):
    def test_returns_configured_read_only_responses(self) -> None:
        specification = xauusd_specification()
        tick = xauusd_tick()
        gateway = FakeMT5Gateway(
            specifications={"XAUUSD": specification},
            ticks={"XAUUSD": [tick]},
        )

        self.assertEqual(gateway.get_symbol_specification("XAUUSD"), specification)
        self.assertEqual(gateway.get_latest_tick("XAUUSD"), tick)
        self.assertEqual(gateway.calls[("get_latest_tick", "XAUUSD")], 1)

    def test_unknown_symbol_is_explicit(self) -> None:
        gateway = FakeMT5Gateway(specifications={}, ticks={})

        with self.assertRaisesRegex(LookupError, "unknown fake MT5 symbol"):
            gateway.get_latest_tick("BTCUSD")

    def test_gateway_exposes_no_order_submission_method(self) -> None:
        gateway = FakeMT5Gateway(specifications={}, ticks={})

        self.assertFalse(hasattr(gateway, "order_send"))
        self.assertFalse(hasattr(gateway, "place_order"))

    def test_returns_catalog_identity_and_capped_history_metadata(self) -> None:
        now = datetime(2026, 8, 3, 8, 0, tzinfo=UTC)
        metadata = BrokerSymbolMetadata(
            observed_at=now,
            broker_symbol="DXY",
            path="Indices\\DXY",
            description="US Dollar Index",
            currency_base=None,
            currency_profit="USD",
            digits=2,
            point=Decimal("0.01"),
            trade_mode=4,
            visible=True,
            selected=True,
            custom=False,
        )
        identity = MT5DemoIdentity(now, "ICMarketsSC-Demo", "IC Markets", "USD", 0)
        gateway = FakeMT5Gateway(
            specifications={},
            ticks={},
            bars={("DXY", "M1"): [xauusd_m1_bar()]},
            symbol_metadata=[metadata],
            demo_identity=identity,
        )

        self.assertEqual(gateway.get_demo_identity(), identity)
        self.assertEqual(gateway.list_symbol_metadata(), [metadata])
        availability = gateway.probe_bar_availability("DXY", "M1", 1)
        self.assertEqual(availability.bar_count, 1)
        self.assertTrue(availability.cap_reached)
