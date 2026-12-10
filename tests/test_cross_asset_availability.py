import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.config import Settings
from trading_app.data_storage.cross_asset_availability import (
    load_cross_asset_availability,
    write_cross_asset_availability,
)
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.research.cross_asset_availability import (
    classify_cross_asset_symbols,
    summarize_cross_asset_availability,
)
from trading_app.schemas import BrokerSymbolMetadata, MT5DemoIdentity
from trading_app.services.mt5_cross_asset_probe import (
    probe_mt5_cross_asset_availability,
)
from tests.fixtures import xauusd_m1_bar

NOW = datetime(2026, 8, 3, 8, 0, tzinfo=UTC)


class CrossAssetAvailabilityTests(TestCase):
    def test_classifies_context_aliases_but_not_generic_usd_fx_pairs(self) -> None:
        candidates = classify_cross_asset_symbols(
            [
                _symbol("DXY", "US Dollar Index"),
                _symbol("US10Y", "US Treasury 10 Year"),
                _symbol("XAGUSD", "Silver vs US Dollar"),
                _symbol("US500", "S&P 500"),
                _symbol("EURUSD", "Euro vs US Dollar"),
                _symbol("DXYZ.NYSE-24", "Destiny Tech100"),
                _symbol("AG.NYSE", "First Majestic Silver Corp"),
            ]
        )

        self.assertEqual(
            {row["category"] for row in candidates},
            {"USD_DXY_PROXY", "YIELD_PROXY", "SILVER", "EQUITY_RISK"},
        )
        self.assertNotIn("EURUSD", {row["broker_symbol"] for row in candidates})
        self.assertNotIn("DXYZ.NYSE-24", {row["broker_symbol"] for row in candidates})
        self.assertNotIn("AG.NYSE", {row["broker_symbol"] for row in candidates})

    def test_summary_does_not_promote_an_available_context_feed(self) -> None:
        candidates = classify_cross_asset_symbols([_symbol("DXY", "US Dollar Index")])
        candidates[0]["history_availability"] = [
            {
                "timeframe": "M1",
                "state": "AVAILABLE",
                "bar_count": 100,
                "cap_reached": True,
            }
        ]

        report = summarize_cross_asset_availability(
            catalog_count=20, candidates=candidates
        )

        self.assertEqual(report["available_categories"], ["USD_DXY_PROXY"])
        self.assertFalse(report["decision"]["new_model_branch_ready"])
        self.assertTrue(report["interpretation"]["availability_is_not_model_training"])

    def test_service_uses_fake_mt5_and_writes_hash_verified_metadata(self) -> None:
        symbols = [
            _symbol("DXY", "US Dollar Index"),
            _symbol("US10Y", "US Treasury 10 Year"),
            _symbol("XAGUSD", "Silver"),
            _symbol("US500", "S&P 500"),
        ]
        bars = {
            (symbol.broker_symbol, timeframe): [xauusd_m1_bar()]
            for symbol in symbols
            for timeframe in ("M1", "M5", "M15", "H1")
        }
        gateway = FakeMT5Gateway(
            specifications={},
            ticks={},
            bars=bars,
            symbol_metadata=symbols,
            demo_identity=MT5DemoIdentity(
                NOW, "ICMarketsSC-Demo", "IC Markets", "USD", 0
            ),
        )
        settings = Settings(
            broker_name="ICMarkets",
            broker_server="ICMarkets-Demo",
            allow_real_mt5=True,
        )
        with TemporaryDirectory() as temporary:
            manifest = probe_mt5_cross_asset_availability(
                settings,
                probe_id="fake-cross-asset-01",
                maximum_bars=100,
                gateway=gateway,
                output_root=Path(temporary),
                clock=lambda: NOW,
            )
            loaded = load_cross_asset_availability(manifest)
            report = json.loads(
                (manifest.parent / "report.json").read_text(encoding="utf-8")
            )

        self.assertEqual(len(report["available_categories"]), 4)
        self.assertFalse(loaded["price_values_persisted"])
        self.assertFalse(loaded["ml_training_performed"])
        self.assertFalse(loaded["orders_enabled"])
        self.assertFalse(hasattr(gateway, "order_send"))
        self.assertEqual(
            gateway.calls[("probe_bar_availability", "DXY:M1")], 1
        )

    def test_storage_rejects_market_price_fields(self) -> None:
        payload = {
            "schema_version": 1,
            "source": "mt5_cross_asset_availability",
            "probe_id": "unsafe-01",
            **_flags(),
        }
        with TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "market prices"):
                write_cross_asset_availability(
                    output_root=Path(temporary),
                    probe_id="unsafe-01",
                    request=payload,
                    candidates=[{"broker_symbol": "DXY", "close": "100"}],
                    report=payload,
                )


def _symbol(name: str, description: str) -> BrokerSymbolMetadata:
    return BrokerSymbolMetadata(
        observed_at=NOW,
        broker_symbol=name,
        path=f"Market\\{name}",
        description=description,
        currency_base=None,
        currency_profit="USD",
        digits=2,
        point=Decimal("0.01"),
        trade_mode=4,
        visible=True,
        selected=True,
        custom=False,
    )


def _flags() -> dict[str, bool]:
    return {
        "mt5_connected": True,
        "symbol_catalog_opened": True,
        "bar_history_metadata_opened": True,
        "price_values_persisted": False,
        "source_feature_values_opened": False,
        "source_target_values_opened": False,
        "source_outcome_tables_opened": False,
        "development_outcomes_opened": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
