import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.config import load_settings
from trading_app.data_storage.cross_asset_collection_protocols import (
    write_cross_asset_collection_protocol,
)
from trading_app.data_storage.cross_asset_contract_inventories import (
    load_contract_inventory,
)
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.research.cross_asset_collection_protocol import (
    build_cross_asset_collection_protocol,
)
from trading_app.research.cross_asset_contract_inventory import (
    build_contract_inventory,
    contract_root,
)
from trading_app.schemas import BrokerSymbolMetadata, MT5DemoIdentity
from trading_app.services.mt5_cross_asset_contract_inventory import (
    inventory_mt5_cross_asset_contracts,
)

NOW = datetime(2026, 8, 6, 8, 0, tzinfo=UTC)
START = datetime(2024, 9, 10, tzinfo=UTC)
END = datetime(2026, 6, 30, tzinfo=UTC)
LOCKED = ("DXY_U6", "UST10Y_U6", "XAGUSD", "US500", "UST30Y_U6", "US30")


class CrossAssetContractInventoryTests(TestCase):
    def test_exact_roots_reject_prefix_lookalikes(self) -> None:
        self.assertEqual(contract_root("DXY_U6"), "DXY")
        self.assertEqual(contract_root("UST10Y-Z5"), "UST10Y")
        self.assertIsNone(contract_root("DXYZ_U6"))
        self.assertIsNone(contract_root("UST10YEAR"))

    def test_metadata_chain_is_only_a_history_probe_prerequisite(self) -> None:
        catalog = _complete_catalog()

        contracts, report = build_contract_inventory(
            catalog,
            requested_start=START,
            requested_end=END,
            minimum_overlap_days=3,
        )

        self.assertEqual(report["status"], "CONTRACT_CHAIN_METADATA_READY_FOR_HISTORY_PROBE")
        self.assertTrue(report["metadata_chain_ready_for_history_probe"])
        self.assertFalse(report["actual_bar_history_verified"])
        self.assertFalse(report["continuous_price_series_built"])
        self.assertNotIn("DXYZ_U6", {row["broker_symbol"] for row in contracts})

    def test_gap_in_one_root_fails_the_metadata_chain(self) -> None:
        catalog = _complete_catalog()
        catalog = [
            row
            for row in catalog
            if not (row.broker_symbol.startswith("UST10Y_") and row.broker_symbol != "UST10Y_U6")
        ]

        _contracts, report = build_contract_inventory(
            catalog,
            requested_start=START,
            requested_end=END,
            minimum_overlap_days=3,
        )

        self.assertEqual(report["status"], "HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED")
        family = next(row for row in report["families"] if row["contract_root"] == "UST10Y")
        self.assertEqual(family["status"], "METADATA_CHAIN_DOES_NOT_COVER_WINDOW")

    def test_service_writes_hash_verified_metadata_without_bar_reads(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = _write_protocol(root / "protocols")
            gateway = FakeMT5Gateway(
                specifications={},
                ticks={},
                symbol_metadata=_complete_catalog(),
                demo_identity=MT5DemoIdentity(
                    NOW, "ICMarketsSC-Demo", "IC Markets", "USD", 0
                ),
            )
            manifest = inventory_mt5_cross_asset_contracts(
                _settings(root),
                inventory_id="contract-inventory-01",
                protocol_path=protocol.parent,
                gateway=gateway,
                output_root=root / "inventories",
                clock=lambda: NOW,
            )
            loaded = load_contract_inventory(manifest)
            report = json.loads((manifest.parent / "report.json").read_text(encoding="utf-8"))
            (manifest.parent / "contracts.jsonl").write_text("tampered\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_contract_inventory(manifest)

        self.assertEqual(report["status"], "CONTRACT_CHAIN_METADATA_READY_FOR_HISTORY_PROBE")
        self.assertFalse(loaded["bar_history_opened"])
        self.assertFalse(loaded["price_values_persisted"])
        self.assertFalse(loaded["orders_enabled"])
        self.assertEqual(gateway.calls[("list_symbol_metadata", "-")], 1)
        self.assertFalse(any(name == "get_bars_range" for name, _value in gateway.calls))


def _complete_catalog() -> list[BrokerSymbolMetadata]:
    rows = [
        _symbol("XAGUSD"),
        _symbol("US500"),
        _symbol("US30"),
        _symbol("DXYZ_U6"),
    ]
    periods = (
        ("Z4", datetime(2024, 8, 1, tzinfo=UTC), datetime(2025, 1, 15, tzinfo=UTC)),
        ("M5", datetime(2025, 1, 10, tzinfo=UTC), datetime(2025, 7, 15, tzinfo=UTC)),
        ("Z5", datetime(2025, 7, 10, tzinfo=UTC), datetime(2026, 1, 15, tzinfo=UTC)),
        ("U6", datetime(2026, 1, 10, tzinfo=UTC), datetime(2026, 10, 1, tzinfo=UTC)),
    )
    for root in ("DXY", "UST10Y", "UST30Y"):
        for suffix, start, expiration in periods:
            rows.append(_symbol(f"{root}_{suffix}", start=start, expiration=expiration))
    return rows


def _symbol(
    name: str,
    *,
    start: datetime | None = None,
    expiration: datetime | None = None,
) -> BrokerSymbolMetadata:
    return BrokerSymbolMetadata(
        observed_at=NOW,
        broker_symbol=name,
        path=f"Market\\{name}",
        description=name,
        currency_base=None,
        currency_profit="USD",
        digits=2,
        point=Decimal("0.01"),
        trade_mode=4,
        visible=False,
        selected=False,
        custom=False,
        start_time=start,
        expiration_time=expiration,
    )


def _write_protocol(output: Path) -> Path:
    candidates = []
    categories = {
        "DXY_U6": "USD_DXY_PROXY",
        "UST10Y_U6": "YIELD_PROXY",
        "XAGUSD": "SILVER",
        "US500": "EQUITY_RISK",
        "UST30Y_U6": "YIELD_PROXY",
        "US30": "EQUITY_RISK",
    }
    for symbol in LOCKED:
        candidates.append(
            {
                "broker_symbol": symbol,
                "category": categories[symbol],
                "proxy_semantics": "TEST_CONTEXT",
                "history_availability": [
                    {"timeframe": timeframe, "state": "AVAILABLE"}
                    for timeframe in ("M1", "M5", "M15", "H1")
                ],
            }
        )
    protocol = build_cross_asset_collection_protocol(
        protocol_id="contract-protocol-01",
        created_at=NOW,
        availability_inventory={
            "status": "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED",
            "available_categories": [
                "EQUITY_RISK", "SILVER", "USD_DXY_PROXY", "YIELD_PROXY"
            ],
            "probe_failures": [],
        },
        candidates=candidates,
    )
    return write_cross_asset_collection_protocol(output_root=output, protocol=protocol)


def _settings(root: Path):
    return load_settings(
        env_file=None,
        environ={
            "TRADE_AI_DATA_DIR": str(root / "data"),
            "TRADE_AI_BROKER_NAME": "ICMarkets",
            "TRADE_AI_BROKER_SERVER": "ICMarkets-Demo",
            "TRADE_AI_BROKER_SYMBOL": "XAUUSD",
            "TRADE_AI_BROKER_PRICING_TYPE": "STANDARD",
            "TRADE_AI_ACCOUNT_TYPE": "demo",
            "TRADE_AI_ALLOW_REAL_MT5": "true",
            "TRADE_AI_MT5_HISTORY_OFFSET_MODE": "ICMARKETS_US_DST",
        },
    )
