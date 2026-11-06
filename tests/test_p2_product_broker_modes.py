from datetime import UTC,datetime,timedelta
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
from trading_app.p2.demo.account_history import history_window,utc_fill_time
from trading_app.p2.demo.fill_mode import market_fill


class BrokerModeTests(TestCase):
    def test_icmarkets_queries_server_clock_and_returns_utc_fill(self):
        utc=datetime(2026,11,6,17,tzinfo=UTC)
        calls=Mock()
        source=SimpleNamespace(source_clock='icmarkets-server',module=calls)
        history_window(source,'history_deals_get',utc,utc+timedelta(minutes=1))
        calls.history_deals_get.assert_called_once_with(utc+timedelta(hours=2),utc+timedelta(hours=2,minutes=1))
        self.assertEqual(utc_fill_time(source,utc+timedelta(hours=2)),utc)
        utc_source=SimpleNamespace(source_clock='utc')
        self.assertEqual(utc_fill_time(utc_source,utc),utc)

    def test_market_fill_mode_is_symbol_and_product_specific(self):
        self.assertEqual(market_fill(SimpleNamespace(filling_mode=3),product=True),0)
        self.assertEqual(market_fill(SimpleNamespace(filling_mode=2),product=True),1)
        with self.assertRaises(ValueError):market_fill(SimpleNamespace(filling_mode=2))
        with self.assertRaises(ValueError):market_fill(SimpleNamespace(filling_mode=0),product=True)
