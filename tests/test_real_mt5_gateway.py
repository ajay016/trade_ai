from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest import TestCase

from trading_app.mt5_gateway.real import (
    MT5DemoAccountRequiredError,
    MT5ReadOnlyGateway,
    MT5HistoryUnavailableError,
    MT5StaleTickError,
    MT5SymbolMissingError,
    MT5UnavailableError,
    icmarkets_us_dst_history_offset,
)
from trading_app.schemas import CanonicalSymbol
from trading_app.schemas import SourceTimestampStatus


NOW = datetime(2026, 6, 25, 8, 0, tzinfo=UTC)


class FakeMT5Module:
    ACCOUNT_TRADE_MODE_DEMO = 0
    ACCOUNT_TRADE_MODE_REAL = 2
    SYMBOL_TRADE_MODE_DISABLED = 0
    COPY_TICKS_ALL = 0
    TIMEFRAME_M1 = 1
    TIMEFRAME_M5 = 5
    TIMEFRAME_M15 = 15
    TIMEFRAME_H1 = 16385
    TIMEFRAME_H4 = 16388
    TIMEFRAME_D1 = 16408

    def __init__(self) -> None:
        self.initialize_result = True
        self.account = SimpleNamespace(
            trade_mode=self.ACCOUNT_TRADE_MODE_DEMO,
            server="ICMarketsSC-Demo",
            company="IC Markets",
            currency="USD",
        )
        self.symbol = _symbol_info()
        self.symbols = [self.symbol]
        self.tick = _tick_info()
        self.history_ticks = [_history_tick_info()]
        self.history_bars = [_history_bar_info()]
        self.tick_range_calls = []
        self.bar_range_calls = []
        self.bar_position_calls = []
        self.selected: list[tuple[str, bool]] = []
        self.shutdown_called = False

    def initialize(self, **_kwargs: object) -> bool:
        return self.initialize_result

    def shutdown(self) -> None:
        self.shutdown_called = True

    def last_error(self) -> tuple[int, str]:
        return (1, "fake MT5 unavailable")

    def account_info(self) -> SimpleNamespace | None:
        return self.account

    def symbol_info(self, symbol: str) -> SimpleNamespace | None:
        return next((row for row in self.symbols if row.name == symbol), None)

    def symbols_get(self) -> list[SimpleNamespace]:
        return self.symbols

    def symbol_select(self, symbol: str, visible: bool) -> bool:
        self.selected.append((symbol, visible))
        return any(row.name == symbol for row in self.symbols)

    def symbol_info_tick(self, symbol: str) -> SimpleNamespace | None:
        return self.tick if symbol == "XAUUSD" else None

    def copy_ticks_range(self, symbol, start, end, _flags):
        self.tick_range_calls.append((symbol, start, end))
        return self.history_ticks if symbol == "XAUUSD" else None

    def copy_rates_range(self, symbol, _timeframe, start, end):
        self.bar_range_calls.append((symbol, start, end))
        return self.history_bars if symbol == "XAUUSD" else None

    def copy_rates_from_pos(self, symbol, timeframe, start, count):
        self.bar_position_calls.append((symbol, timeframe, start, count))
        return self.history_bars if any(row.name == symbol for row in self.symbols) else None


class MT5ReadOnlyGatewayTests(TestCase):
    def test_reads_xauusd_specification_and_latest_tick(self) -> None:
        mt5 = FakeMT5Module()
        gateway = MT5ReadOnlyGateway(mt5_module=mt5, clock=lambda: NOW)

        specification = gateway.get_symbol_specification("XAUUSD")
        tick = gateway.get_latest_tick("XAUUSD")

        self.assertEqual(specification.canonical_symbol, CanonicalSymbol.XAUUSD)
        self.assertEqual(specification.broker_symbol, "XAUUSD")
        self.assertEqual(specification.point, specification.tick_size)
        self.assertEqual(tick.bid, tick.last)
        self.assertEqual(tick.spread, tick.ask - tick.bid)
        self.assertEqual(tick.source_event_time, NOW)
        self.assertEqual(tick.source_timestamp_status, SourceTimestampStatus.OK)
        self.assertEqual(tick.source_time_offset_ms, 0)
        self.assertEqual(mt5.selected, [("XAUUSD", True), ("XAUUSD", True)])
        self.assertFalse(hasattr(gateway, "order_send"))

    def test_initialize_failure_is_safe_error(self) -> None:
        mt5 = FakeMT5Module()
        mt5.initialize_result = False
        gateway = MT5ReadOnlyGateway(mt5_module=mt5)

        with self.assertRaises(MT5UnavailableError):
            gateway.initialize()

    def test_non_demo_account_is_rejected(self) -> None:
        mt5 = FakeMT5Module()
        mt5.account = SimpleNamespace(trade_mode=mt5.ACCOUNT_TRADE_MODE_REAL)
        gateway = MT5ReadOnlyGateway(mt5_module=mt5)

        with self.assertRaises(MT5DemoAccountRequiredError):
            gateway.initialize()

    def test_missing_symbol_is_safe_error(self) -> None:
        gateway = MT5ReadOnlyGateway(mt5_module=FakeMT5Module())

        with self.assertRaises(MT5SymbolMissingError):
            gateway.get_symbol_specification("EURUSD")

    def test_stale_tick_is_rejected(self) -> None:
        mt5 = FakeMT5Module()
        mt5.tick = _tick_info(time_msc=int((NOW - timedelta(minutes=10)).timestamp() * 1000))
        gateway = MT5ReadOnlyGateway(
            mt5_module=mt5,
            clock=lambda: NOW,
            max_tick_age=timedelta(seconds=30),
        )

        with self.assertRaises(MT5StaleTickError):
            gateway.get_latest_tick("XAUUSD")

    def test_future_source_timestamp_is_recorded_but_not_trusted(self) -> None:
        mt5 = FakeMT5Module()
        future_time = NOW + timedelta(hours=3)
        mt5.tick = _tick_info(time_msc=int(future_time.timestamp() * 1000))
        gateway = MT5ReadOnlyGateway(mt5_module=mt5, clock=lambda: NOW)

        tick = gateway.get_latest_tick("XAUUSD")

        self.assertEqual(tick.event_time, NOW)
        self.assertEqual(tick.source_event_time, future_time)
        self.assertEqual(tick.source_timestamp_status, SourceTimestampStatus.FUTURE_ADJUSTED)
        self.assertLess(tick.source_time_offset_ms, 0)

    def test_only_xauusd_is_supported_for_real_reader(self) -> None:
        with self.assertRaisesRegex(ValueError, "XAUUSD only"):
            MT5ReadOnlyGateway(canonical_symbol=CanonicalSymbol.BTCUSD, mt5_module=FakeMT5Module())

    def test_reads_historical_ticks_and_m1_bars(self) -> None:
        mt5 = FakeMT5Module()
        gateway = MT5ReadOnlyGateway(mt5_module=mt5, clock=lambda: NOW + timedelta(hours=1))

        ticks = gateway.get_ticks_range("XAUUSD", NOW, NOW + timedelta(minutes=1))
        bars = gateway.get_bars_range("XAUUSD", "M1", NOW, NOW + timedelta(minutes=1))

        self.assertEqual(len(ticks), 1)
        self.assertEqual(ticks[0].event_time, NOW)
        self.assertEqual(ticks[0].spread, ticks[0].ask - ticks[0].bid)
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0].timeframe, "M1")
        self.assertEqual(bars[0].tick_volume, 120)
        self.assertEqual(bars[0].source_time_raw["time"], int(NOW.timestamp()))
        self.assertFalse(hasattr(gateway, "order_send"))

    def test_reads_supported_native_h4_and_d1_bars(self) -> None:
        mt5 = FakeMT5Module()
        gateway = MT5ReadOnlyGateway(mt5_module=mt5, clock=lambda: NOW + timedelta(days=2))

        h4 = gateway.get_bars_range("XAUUSD", "H4", NOW, NOW + timedelta(days=1))
        d1 = gateway.get_bars_range("XAUUSD", "D1", NOW, NOW + timedelta(days=1))

        self.assertEqual(h4[0].timeframe, "H4")
        self.assertEqual(d1[0].timeframe, "D1")

    def test_bar_range_restores_a_hidden_symbol_after_reading(self) -> None:
        mt5 = FakeMT5Module()
        mt5.symbol.visible = False
        gateway = MT5ReadOnlyGateway(mt5_module=mt5, clock=lambda: NOW + timedelta(hours=1))

        bars = gateway.get_bars_range("XAUUSD", "M1", NOW, NOW + timedelta(minutes=1))

        self.assertEqual(len(bars), 1)
        self.assertEqual(mt5.selected, [("XAUUSD", True), ("XAUUSD", False)])

    def test_reads_safe_demo_identity_symbol_catalog_and_history_metadata(self) -> None:
        mt5 = FakeMT5Module()
        mt5.symbols.append(_symbol_info(name="DXY", visible=False))
        gateway = MT5ReadOnlyGateway(mt5_module=mt5, clock=lambda: NOW)

        identity = gateway.get_demo_identity()
        catalog = gateway.list_symbol_metadata()
        availability = gateway.probe_bar_availability("DXY", "M15", 100)

        self.assertEqual(identity.server, "ICMarketsSC-Demo")
        self.assertEqual([row.broker_symbol for row in catalog], ["XAUUSD", "DXY"])
        self.assertEqual(catalog[1].start_time, NOW - timedelta(days=30))
        self.assertEqual(catalog[1].expiration_time, NOW + timedelta(days=60))
        self.assertEqual(availability.bar_count, 1)
        self.assertEqual(availability.first_bar_time, NOW)
        self.assertFalse(availability.cap_reached)
        self.assertIn(("DXY", True), mt5.selected)
        self.assertIn(("DXY", False), mt5.selected)
        self.assertFalse(hasattr(gateway, "order_send"))

    def test_rejects_non_native_timeframe(self) -> None:
        gateway = MT5ReadOnlyGateway(mt5_module=FakeMT5Module())

        with self.assertRaisesRegex(ValueError, "native MT5 timeframe"):
            gateway.get_bars_range("XAUUSD", "M45", NOW, NOW + timedelta(days=1))

    def test_empty_history_is_a_safe_error(self) -> None:
        mt5 = FakeMT5Module()
        mt5.history_ticks = []
        gateway = MT5ReadOnlyGateway(mt5_module=mt5)

        with self.assertRaises(MT5HistoryUnavailableError):
            gateway.get_ticks_range("XAUUSD", NOW, NOW + timedelta(minutes=1))

    def test_historical_server_clock_offset_is_normalized_to_utc(self) -> None:
        mt5 = FakeMT5Module()
        raw_time = NOW + timedelta(hours=3)
        mt5.history_ticks = [_history_tick_info(raw_time)]
        mt5.history_bars = [_history_bar_info(raw_time)]
        gateway = MT5ReadOnlyGateway(
            mt5_module=mt5,
            clock=lambda: NOW + timedelta(hours=4),
            history_time_offset=timedelta(hours=3),
        )

        ticks = gateway.get_ticks_range("XAUUSD", NOW, NOW + timedelta(minutes=1))
        bars = gateway.get_bars_range("XAUUSD", "M1", NOW, NOW + timedelta(minutes=1))

        self.assertEqual(ticks[0].event_time, NOW)
        self.assertEqual(bars[0].start_time, NOW)
        self.assertEqual(mt5.tick_range_calls[0][1], NOW + timedelta(hours=3))
        self.assertEqual(mt5.bar_range_calls[0][1], NOW + timedelta(hours=3))

    def test_icmarkets_seasonal_offset_normalizes_winter_and_summer(self) -> None:
        for canonical_time, expected_hours in (
            (datetime(2026, 1, 15, 9, 0, tzinfo=UTC), 2),
            (datetime(2026, 6, 15, 9, 0, tzinfo=UTC), 3),
        ):
            with self.subTest(canonical_time=canonical_time):
                mt5 = FakeMT5Module()
                raw_time = canonical_time + timedelta(hours=expected_hours)
                mt5.history_bars = [_history_bar_info(raw_time)]
                gateway = MT5ReadOnlyGateway(
                    mt5_module=mt5,
                    clock=lambda: canonical_time + timedelta(days=1),
                    history_time_offset_resolver=icmarkets_us_dst_history_offset,
                )

                bars = gateway.get_bars_range(
                    "XAUUSD",
                    "M1",
                    canonical_time,
                    canonical_time + timedelta(minutes=1),
                )

                self.assertEqual(bars[0].start_time, canonical_time)
                self.assertEqual(
                    mt5.bar_range_calls[0][1],
                    canonical_time + timedelta(hours=expected_hours),
                )

    def test_icmarkets_offset_switches_on_us_dst_boundaries(self) -> None:
        self.assertEqual(
            icmarkets_us_dst_history_offset(
                datetime(2026, 3, 8, 6, 59, tzinfo=UTC)
            ),
            timedelta(hours=2),
        )
        self.assertEqual(
            icmarkets_us_dst_history_offset(
                datetime(2026, 3, 8, 7, 0, tzinfo=UTC)
            ),
            timedelta(hours=3),
        )
        self.assertEqual(
            icmarkets_us_dst_history_offset(
                datetime(2026, 11, 1, 6, 0, tzinfo=UTC)
            ),
            timedelta(hours=2),
        )


def _symbol_info(name: str = "XAUUSD", visible: bool = True) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        path=f"Market\\{name}",
        description=name,
        digits=2,
        point=0.01,
        trade_tick_size=0.01,
        trade_tick_value=1.0,
        trade_contract_size=100.0,
        volume_min=0.01,
        volume_max=100.0,
        volume_step=0.01,
        trade_stops_level=20,
        trade_freeze_level=10,
        trade_mode=4,
        visible=visible,
        select=visible,
        custom=False,
        start_time=(
            int((NOW - timedelta(days=30)).timestamp()) if name != "XAUUSD" else 0
        ),
        expiration_time=(
            int((NOW + timedelta(days=60)).timestamp()) if name != "XAUUSD" else 0
        ),
        filling_mode=3,
        currency_base="XAU",
        currency_profit="USD",
    )


def _tick_info(time_msc: int | None = None) -> SimpleNamespace:
    if time_msc is None:
        time_msc = int(NOW.timestamp() * 1000)
    return SimpleNamespace(
        time=int(time_msc / 1000),
        time_msc=time_msc,
        bid=2330.10,
        ask=2330.25,
        last=2330.10,
        volume=4,
        flags=6,
    )


def _history_tick_info(event_time: datetime = NOW) -> dict[str, object]:
    return {
        "time": int(event_time.timestamp()),
        "time_msc": int(event_time.timestamp() * 1000),
        "bid": 2330.10,
        "ask": 2330.25,
        "last": 2330.10,
        "volume": 4,
        "volume_real": 0.0,
        "flags": 6,
    }


def _history_bar_info(start_time: datetime = NOW) -> dict[str, object]:
    return {
        "time": int(start_time.timestamp()),
        "open": 2330.10,
        "high": 2331.00,
        "low": 2329.80,
        "close": 2330.50,
        "tick_volume": 120,
        "spread": 15,
        "real_volume": 0.0,
    }
