import gzip
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.config import load_settings
from trading_app.data_storage.cross_asset_hybrid_protocols import (
    write_hybrid_context_protocol,
)
from trading_app.data_storage.hybrid_context_quality import (
    load_hybrid_quality_artifact,
)
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.research.cross_asset_hybrid_protocol import (
    build_hybrid_context_protocol,
)
from trading_app.schemas import BrokerSymbolMetadata, MT5DemoIdentity
from trading_app.services.hybrid_context_quality_audit import (
    audit_hybrid_context_quality,
)
from trading_app.services.mt5_hybrid_context_m1 import (
    collect_hybrid_context_m1,
    hybrid_context_collection_status,
)
from tests.fixtures import xauusd_m1_bar

NOW = datetime(2026, 8, 6, 12, 0, tzinfo=UTC)
START = datetime(2024, 9, 10, tzinfo=UTC)
SYMBOLS = ("XAGUSD", "US500", "US30")


class HybridContextCollectionQualityTests(TestCase):
    def test_collector_is_limited_to_three_hybrid_symbols_and_resumes(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = _write_protocol(root / "protocols")
            gateway = _gateway()
            report_path = collect_hybrid_context_m1(
                _settings(root),
                collection_id="hybrid-raw-01",
                protocol_path=protocol.parent,
                maximum_new_chunks=3,
                gateway=gateway,
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            status_path = hybrid_context_collection_status(
                _settings(root), "hybrid-raw-01"
            )
            status = json.loads(status_path.read_text(encoding="utf-8"))
            request = json.loads(
                (report_path.parent / "request.json").read_text(encoding="utf-8")
            )

        self.assertEqual(request["broker_symbols"], list(SYMBOLS))
        self.assertEqual(report["verified_saved_chunk_count"], 3)
        self.assertEqual(status["last_run_statuses"], {"WRITTEN": 3})
        self.assertEqual(
            {key[1] for key in gateway.calls if key[0] == "get_bars_range"},
            {f"{symbol}:M1" for symbol in SYMBOLS},
        )
        self.assertFalse(hasattr(gateway, "order_send"))

    def test_partial_audit_derives_bars_but_cannot_pass_quality_gate(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = _write_protocol(root / "protocols")
            collection_id = "hybrid-raw-02"
            collect_hybrid_context_m1(
                _settings(root),
                collection_id=collection_id,
                protocol_path=protocol.parent,
                maximum_new_chunks=3,
                gateway=_gateway(),
            )
            collection = (
                root
                / "data"
                / "raw"
                / "mt5"
                / "xauusd"
                / "cross_asset_context"
                / collection_id
            )
            with patch(
                "trading_app.services.hybrid_context_quality_audit._xauusd_days",
                return_value=(
                    {START.date()},
                    "a" * 64,
                    {"xauusd-manifest": "b" * 64},
                ),
            ):
                manifest = audit_hybrid_context_quality(
                    _settings(root),
                    collection_root=collection,
                    audit_id="hybrid-quality-01",
                    xauusd_source=root / "unused-xauusd",
                    protocol_path=protocol.parent,
                )
            report = load_hybrid_quality_artifact(manifest)
            derived = sorted(manifest.parent.glob("derived/*/*/bars_*.jsonl.gz"))
            with gzip.open(derived[0], "rt", encoding="utf-8") as handle:
                first = json.loads(handle.readline())

        self.assertEqual(report["status"], "PARTIAL_COLLECTION_QUALITY_NOT_DECIDABLE")
        self.assertEqual(report["verified_chunk_count"], 3)
        self.assertEqual(report["required_common_trading_day_count"], 1)
        self.assertEqual(len(derived), 9)
        self.assertTrue(first["complete"])
        self.assertFalse(report["ml_training_performed"])
        self.assertFalse(report["orders_enabled"])

    def test_quality_artifact_detects_derived_bar_tampering(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = _write_protocol(root / "protocols")
            collection_id = "hybrid-raw-03"
            collect_hybrid_context_m1(
                _settings(root),
                collection_id=collection_id,
                protocol_path=protocol.parent,
                maximum_new_chunks=3,
                gateway=_gateway(),
            )
            collection = root / "data/raw/mt5/xauusd/cross_asset_context" / collection_id
            with patch(
                "trading_app.services.hybrid_context_quality_audit._xauusd_days",
                return_value=({START.date()}, "a" * 64, {}),
            ):
                manifest = audit_hybrid_context_quality(
                    _settings(root),
                    collection_root=collection,
                    audit_id="hybrid-quality-02",
                    xauusd_source=root / "unused-xauusd",
                    protocol_path=protocol.parent,
                )
            derived = next(manifest.parent.glob("derived/*/*/bars_*.jsonl.gz"))
            derived.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "derived bars hash mismatch"):
                load_hybrid_quality_artifact(manifest)


def _write_protocol(output: Path) -> Path:
    protocol = build_hybrid_context_protocol(
        protocol_id="hybrid-protocol-collection-test",
        created_at=NOW,
        contract_inventory={
            "inventory_id": "inventory-01",
            "status": "HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED",
            "missing_locked_symbols": [],
            "actual_bar_history_verified": False,
            "manifest_sha256": "a" * 64,
            "report_sha256": "b" * 64,
        },
        mt5_availability={
            "probe_id": "availability-01",
            "status": "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED",
            "manifest_sha256": "c" * 64,
            "report_sha256": "d" * 64,
            "candidates_sha256": "e" * 64,
        },
        mt5_candidates=[
            {
                "broker_symbol": symbol,
                "history_availability": [
                    {"timeframe": "M1", "state": "AVAILABLE", "bar_count": 100}
                ],
            }
            for symbol in SYMBOLS
        ],
        fred_snapshot={
            "collection_id": "fred-01",
            "series_counts": {
                series: 2 for series in ("DTWEXBGS", "DGS2", "DGS10", "DFII10")
            },
            "first_observation_dates": {
                series: "2024-06-03"
                for series in ("DTWEXBGS", "DGS2", "DGS10", "DFII10")
            },
            "last_observation_dates": {
                series: "2026-06-29"
                for series in ("DTWEXBGS", "DGS2", "DGS10", "DFII10")
            },
            "availability_bases": ["FRED_REALTIME_DATE_NEXT_DAY"],
            "api_key_persisted": False,
            "paid_api_used": False,
            "observation_values_opened": False,
        },
    )
    return write_hybrid_context_protocol(output_root=output, protocol=protocol)


def _gateway() -> FakeMT5Gateway:
    return FakeMT5Gateway(
        specifications={},
        ticks={},
        bars={(symbol, "M1"): _bars(symbol) for symbol in SYMBOLS},
        symbol_metadata=[_metadata(symbol) for symbol in SYMBOLS],
        demo_identity=MT5DemoIdentity(
            observed_at=NOW,
            server="ICMarketsSC-Demo",
            company="Raw Trading Ltd",
            currency="USD",
            trade_mode=0,
        ),
    )


def _bars(symbol: str):
    base = xauusd_m1_bar()
    return [
        replace(
            base,
            broker_symbol=symbol,
            start_time=START + timedelta(minutes=index),
            retrieved_at=NOW,
            open=Decimal("100") + index,
            high=Decimal("101") + index,
            low=Decimal("99") + index,
            close=Decimal("100.5") + index,
            source_time_raw={"time": int((START + timedelta(minutes=index)).timestamp())},
        )
        for index in range(60)
    ]


def _metadata(symbol: str) -> BrokerSymbolMetadata:
    return BrokerSymbolMetadata(
        observed_at=NOW,
        broker_symbol=symbol,
        path=f"Market\\{symbol}",
        description=symbol,
        currency_base="USD",
        currency_profit="USD",
        digits=2,
        point=Decimal("0.01"),
        trade_mode=4,
        visible=True,
        selected=True,
        custom=False,
    )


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
