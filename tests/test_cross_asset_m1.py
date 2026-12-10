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
from trading_app.data_storage.bar_history import summarize_bar_chunk
from trading_app.data_storage.cross_asset_collection_protocols import (
    write_cross_asset_collection_protocol,
)
from trading_app.data_storage.cross_asset_m1 import (
    CrossAssetChunkStatus,
    load_cross_asset_m1_chunk,
    prepare_cross_asset_collection,
    write_cross_asset_m1_chunk,
)
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.mt5_gateway.real import MT5HistoryUnavailableError
from trading_app.research.cross_asset_collection_protocol import (
    build_cross_asset_collection_protocol,
)
from trading_app.schemas import BrokerSymbolMetadata, MT5DemoIdentity
from trading_app.services.mt5_cross_asset_m1 import (
    collect_cross_asset_m1,
    cross_asset_collection_status,
)
from tests.fixtures import xauusd_m1_bar

NOW = datetime(2026, 8, 3, 8, 0, tzinfo=UTC)
START = datetime(2024, 9, 10, tzinfo=UTC)
SYMBOLS = ("DXY_U6", "UST10Y_U6", "XAGUSD", "US500", "UST30Y_U6", "US30")
FUTURES = {"DXY_U6", "UST10Y_U6", "UST30Y_U6"}


class CrossAssetM1Tests(TestCase):
    def test_storage_writes_compressed_hash_verified_contract_specific_chunk(self) -> None:
        bar = _bar("DXY_U6")
        quality = summarize_bar_chunk(
            [bar], requested_start=START, requested_end=START + timedelta(days=7)
        )
        with TemporaryDirectory() as temporary:
            root = prepare_cross_asset_collection(
                data_dir=Path(temporary),
                collection_id="raw-context-01",
                request={"broker_symbols": list(SYMBOLS)},
            )
            manifest = write_cross_asset_m1_chunk(
                collection_root=root,
                collection_id="raw-context-01",
                protocol_id="protocol-01",
                protocol_sha256="a" * 64,
                category="USD_DXY_PROXY",
                source_role="REQUIRED",
                metadata=_metadata("DXY_U6"),
                bars=[bar],
                quality=quality,
                chunk_id="20240910-20240917-m1",
                requested_start=START,
                requested_end=START + timedelta(days=7),
                history_offset_mode="ICMARKETS_US_DST",
            )
            result = load_cross_asset_m1_chunk(manifest)
            with gzip.open(manifest.parent / "bars_m1.jsonl.gz", "rt", encoding="utf-8") as handle:
                record = json.loads(handle.readline())

        self.assertEqual(result.status, CrossAssetChunkStatus.SKIPPED_EXISTING)
        self.assertEqual(result.bar_count, 1)
        self.assertEqual(record["broker_symbol"], "DXY_U6")
        self.assertEqual(record["source_server_time_raw"]["time"], int(START.timestamp()))
        self.assertFalse(record["context_symbol_is_tradeable"])

    def test_storage_rejects_symbol_mixing_and_detects_tampering(self) -> None:
        dxy = _bar("DXY_U6")
        quality = summarize_bar_chunk(
            [dxy], requested_start=START, requested_end=START + timedelta(days=7)
        )
        with TemporaryDirectory() as temporary:
            root = prepare_cross_asset_collection(
                data_dir=Path(temporary),
                collection_id="raw-context-02",
                request={"broker_symbols": list(SYMBOLS)},
            )
            with self.assertRaisesRegex(ValueError, "another broker symbol"):
                write_cross_asset_m1_chunk(
                    collection_root=root,
                    collection_id="raw-context-02",
                    protocol_id="protocol-01",
                    protocol_sha256="a" * 64,
                    category="USD_DXY_PROXY",
                    source_role="REQUIRED",
                    metadata=_metadata("DXY_U6"),
                    bars=[replace(dxy, broker_symbol="US500")],
                    quality=quality,
                    chunk_id="20240910-20240917-m1",
                    requested_start=START,
                    requested_end=START + timedelta(days=7),
                    history_offset_mode="ICMARKETS_US_DST",
                )
            manifest = write_cross_asset_m1_chunk(
                collection_root=root,
                collection_id="raw-context-02",
                protocol_id="protocol-01",
                protocol_sha256="a" * 64,
                category="USD_DXY_PROXY",
                source_role="REQUIRED",
                metadata=_metadata("DXY_U6"),
                bars=[dxy],
                quality=quality,
                chunk_id="20240910-20240917-m1",
                requested_start=START,
                requested_end=START + timedelta(days=7),
                history_offset_mode="ICMARKETS_US_DST",
            )
            (manifest.parent / "bars_m1.jsonl.gz").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_cross_asset_m1_chunk(manifest)

    def test_service_collects_first_six_chunks_and_status_needs_no_mt5(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol_path = _write_protocol(root / "protocols")
            gateway = _gateway()
            report_path = collect_cross_asset_m1(
                _settings(root),
                collection_id="context-development-01",
                protocol_path=protocol_path.parent,
                maximum_new_chunks=6,
                gateway=gateway,
                clock=lambda: NOW,
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            refreshed = cross_asset_collection_status(
                _settings(root), "context-development-01"
            )
            status = json.loads(refreshed.read_text(encoding="utf-8"))
            manifests = sorted(root.rglob("cross_asset_context/**/manifest.json"))

        self.assertEqual(report["verified_saved_chunk_count"], 6)
        self.assertGreater(report["remaining_chunk_count"], 0)
        self.assertFalse(report["collection_complete"])
        self.assertEqual(status["last_run_statuses"], {"WRITTEN": 6})
        self.assertEqual(len(manifests), 6)
        self.assertEqual(gateway.calls[("get_demo_identity", "-")], 1)
        self.assertEqual(gateway.calls[("get_bars_range", "DXY_U6:M1")], 1)
        self.assertFalse(hasattr(gateway, "order_send"))

    def test_service_fails_before_prices_when_futures_expiry_is_missing(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol_path = _write_protocol(root / "protocols")
            gateway = _gateway()
            metadata = list(gateway.list_symbol_metadata())
            metadata[0] = replace(metadata[0], expiration_time=None)
            broken = FakeMT5Gateway(
                specifications={},
                ticks={},
                bars={(symbol, "M1"): [_bar(symbol)] for symbol in SYMBOLS},
                symbol_metadata=metadata,
                demo_identity=MT5DemoIdentity(
                    NOW, "ICMarketsSC-Demo", "Raw Trading Ltd", "USD", 0
                ),
            )
            with self.assertRaisesRegex(ValueError, "start/expiration"):
                collect_cross_asset_m1(
                    _settings(root),
                    collection_id="missing-expiry-01",
                    protocol_path=protocol_path.parent,
                    maximum_new_chunks=1,
                    gateway=broken,
                )
            # A status refresh must retain the preflight explanation instead of
            # replacing it with an empty last-run result.
            refreshed = cross_asset_collection_status(_settings(root), "missing-expiry-01")
            report = json.loads(refreshed.read_text(encoding="utf-8"))

        self.assertEqual(report["last_run_statuses"], {"FAILED": 1})
        self.assertEqual(report["last_run_failures"][0]["chunk_id"], "preflight")
        self.assertIn("start/expiration", report["last_run_failures"][0]["error"])

    def test_service_records_unavailable_real_history_without_writing_a_chunk(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol_path = _write_protocol(root / "protocols")
            gateway = _gateway()
            with patch.object(
                gateway,
                "get_bars_range",
                side_effect=MT5HistoryUnavailableError("MT5 returned no M1 bars"),
            ):
                report_path = collect_cross_asset_m1(
                    _settings(root),
                    collection_id="unavailable-history-01",
                    protocol_path=protocol_path.parent,
                    maximum_new_chunks=1,
                    gateway=gateway,
                )
            report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(report["verified_saved_chunk_count"], 0)
        self.assertEqual(report["last_run_statuses"], {"UNAVAILABLE": 1})
        self.assertIn("no M1 bars", report["last_run_failures"][0]["error"])


def _write_protocol(output: Path) -> Path:
    protocol = build_cross_asset_collection_protocol(
        protocol_id="cross-asset-protocol-01",
        created_at=NOW,
        availability_inventory={
            "status": "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED",
            "available_categories": [
                "EQUITY_RISK", "SILVER", "USD_DXY_PROXY", "YIELD_PROXY"
            ],
            "probe_failures": [],
        },
        candidates=_candidates(),
    )
    return write_cross_asset_collection_protocol(output_root=output, protocol=protocol)


def _candidates() -> list[dict[str, object]]:
    category = {
        "DXY_U6": "USD_DXY_PROXY",
        "UST10Y_U6": "YIELD_PROXY",
        "UST30Y_U6": "YIELD_PROXY",
        "XAGUSD": "SILVER",
        "US500": "EQUITY_RISK",
        "US30": "EQUITY_RISK",
    }
    semantics = {
        "DXY_U6": "DIRECT_DOLLAR_INDEX_FUTURE_OR_CFD",
        "UST10Y_U6": "TREASURY_PRICE_PROXY_MOVES_INVERSELY_TO_YIELD",
        "UST30Y_U6": "TREASURY_PRICE_PROXY_MOVES_INVERSELY_TO_YIELD",
        "XAGUSD": "DIRECT_SILVER_PRICE",
        "US500": "DIRECT_EQUITY_INDEX_OR_VOLATILITY_PRICE",
        "US30": "DIRECT_EQUITY_INDEX_OR_VOLATILITY_PRICE",
    }
    return [
        {
            "broker_symbol": symbol,
            "category": category[symbol],
            "proxy_semantics": semantics[symbol],
            "description": symbol,
            "path": f"Market\\{symbol}",
            "point": "0.01",
            "history_availability": [
                {"timeframe": timeframe, "state": "AVAILABLE"}
                for timeframe in ("M1", "M5", "M15", "H1")
            ],
        }
        for symbol in SYMBOLS
    ]


def _metadata(symbol: str) -> BrokerSymbolMetadata:
    future = symbol in FUTURES
    return BrokerSymbolMetadata(
        observed_at=NOW,
        broker_symbol=symbol,
        path=f"Market\\{symbol}",
        description=symbol,
        currency_base="USD",
        currency_profit="USD",
        digits=3,
        point=Decimal("0.001"),
        trade_mode=4,
        visible=False,
        selected=False,
        custom=False,
        start_time=START - timedelta(days=30) if future else None,
        expiration_time=NOW + timedelta(days=60) if future else None,
    )


def _bar(symbol: str):
    return replace(
        xauusd_m1_bar(),
        broker_symbol=symbol,
        start_time=START,
        retrieved_at=NOW,
        source_time_raw={"time": int(START.timestamp())},
    )


def _gateway() -> FakeMT5Gateway:
    return FakeMT5Gateway(
        specifications={},
        ticks={},
        bars={(symbol, "M1"): [_bar(symbol)] for symbol in SYMBOLS},
        symbol_metadata=[_metadata(symbol) for symbol in SYMBOLS],
        demo_identity=MT5DemoIdentity(
            NOW, "ICMarketsSC-Demo", "Raw Trading Ltd", "USD", 0
        ),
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
