from unittest import TestCase

from trading_app.mt5_gateway.fake import FakeMT5Gateway
from tests.fixtures import xauusd_specification, xauusd_tick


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
