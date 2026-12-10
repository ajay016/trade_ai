import json
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.config import load_settings
from trading_app.data_storage.cross_asset_hybrid_protocols import (
    write_hybrid_context_protocol,
)
from trading_app.data_storage.hybrid_context_quality import (
    write_hybrid_quality_artifact,
)
from trading_app.data_storage.hybrid_fred_asof import (
    load_hybrid_fred_asof_audit,
    sha256_file,
)
from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.macro_data.schemas import AvailabilityBasis, MacroObservation
from trading_app.research.cross_asset_hybrid_protocol import (
    build_hybrid_context_protocol,
)
from trading_app.research.hybrid_fred_asof import audit_hybrid_fred_asof
from trading_app.services.hybrid_fred_asof_audit import run_hybrid_fred_asof_audit

CHECKPOINTS = (
    datetime(2026, 1, 3, tzinfo=UTC),
    datetime(2026, 1, 4, tzinfo=UTC),
)
SERIES = ("DTWEXBGS", "DGS10", "DGS2", "DFII10")


class HybridFredAsOfAuditTests(TestCase):
    def test_pure_audit_requires_available_and_fresh_required_series(self) -> None:
        result = audit_hybrid_fred_asof(
            observations=_observations(),
            checkpoints=CHECKPOINTS,
            required_series=("DTWEXBGS", "DGS10"),
            auxiliary_series=("DGS2", "DFII10"),
            maximum_age_days=8,
            required_coverage=1.0,
        )
        stale = audit_hybrid_fred_asof(
            observations=[
                _observation(series, date(2025, 12, 1), datetime(2025, 12, 2, tzinfo=UTC))
                for series in SERIES
            ],
            checkpoints=CHECKPOINTS,
            required_series=("DTWEXBGS", "DGS10"),
            auxiliary_series=("DGS2", "DFII10"),
            maximum_age_days=8,
            required_coverage=1.0,
        )

        self.assertTrue(result["gate_passed"])
        self.assertEqual(result["all_required_fresh_coverage_fraction"], 1.0)
        self.assertFalse(stale["gate_passed"])
        self.assertEqual(stale["all_required_fresh_coverage_fraction"], 0.0)

    def test_service_binds_passed_mt5_quality_and_writes_no_macro_values(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            macro = _write_macro(root / "macro")
            protocol = _write_protocol(root / "protocols", macro.parent)
            protocol_value = json.loads(
                (protocol.parent / "protocol.json").read_text(encoding="utf-8")
            )
            quality = _write_quality(root / "quality", protocol_value)
            collection = root / "collection"
            xauusd = root / "xauusd"
            collection.mkdir()
            xauusd.mkdir()
            (collection / "request.json").write_text("{}\n", encoding="utf-8")
            (xauusd / "request.json").write_text("{}\n", encoding="utf-8")
            with patch(
                "trading_app.services.hybrid_fred_asof_audit._common_checkpoints",
                return_value=list(CHECKPOINTS),
            ):
                manifest = run_hybrid_fred_asof_audit(
                    _settings(root),
                    audit_id="hybrid-fred-01",
                    mt5_quality=quality.parent,
                    collection_root=collection,
                    xauusd_source=xauusd,
                    macro_snapshot=macro.parent,
                    protocol_path=protocol.parent,
                )
            report = load_hybrid_fred_asof_audit(manifest)
            report_text = (manifest.parent / "report.json").read_text(encoding="utf-8")

        self.assertEqual(
            report["status"],
            "HYBRID_SOURCE_QUALITY_GATE_PASSED_FEATURE_PROTOCOL_ALLOWED",
        )
        self.assertTrue(report["interpretation"]["feature_protocol_allowed"])
        self.assertNotIn('"value"', report_text)
        self.assertFalse(report["ml_training_performed"])
        self.assertFalse(report["orders_enabled"])

    def test_storage_detects_report_tampering(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            macro = _write_macro(root / "macro")
            protocol = _write_protocol(root / "protocols", macro.parent)
            protocol_value = json.loads(
                (protocol.parent / "protocol.json").read_text(encoding="utf-8")
            )
            quality = _write_quality(root / "quality", protocol_value)
            collection = root / "collection"
            xauusd = root / "xauusd"
            collection.mkdir()
            xauusd.mkdir()
            (collection / "request.json").write_text("{}\n", encoding="utf-8")
            (xauusd / "request.json").write_text("{}\n", encoding="utf-8")
            with patch(
                "trading_app.services.hybrid_fred_asof_audit._common_checkpoints",
                return_value=list(CHECKPOINTS),
            ):
                manifest = run_hybrid_fred_asof_audit(
                    _settings(root),
                    audit_id="hybrid-fred-02",
                    mt5_quality=quality.parent,
                    collection_root=collection,
                    xauusd_source=xauusd,
                    macro_snapshot=macro.parent,
                    protocol_path=protocol.parent,
                )
            (manifest.parent / "report.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "report hash mismatch"):
                load_hybrid_fred_asof_audit(manifest)


def _observations():
    return [
        _observation(series, date(2026, 1, 1), datetime(2026, 1, 2, tzinfo=UTC))
        for series in SERIES
    ]


def _observation(series: str, observed: date, available: datetime) -> MacroObservation:
    return MacroObservation(
        series_id=series,
        observation_date=observed,
        value=1.0,
        retrieved_at=datetime(2026, 2, 1, tzinfo=UTC),
        available_at=available,
        availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
        revision_identity=f"{series}-{observed}",
        source_url="https://example.invalid/fred",
    )


def _write_macro(output: Path) -> Path:
    return write_macro_snapshot(
        output_root=output,
        collection_id="fred-test-01",
        request={"api_key_persisted": False, "paid_api_used": False},
        observations=_observations(),
    )


def _write_protocol(output: Path, macro: Path) -> Path:
    manifest_hash = sha256_file(macro / "manifest.json")
    protocol = build_hybrid_context_protocol(
        protocol_id="hybrid-fred-protocol-01",
        created_at=datetime(2026, 8, 7, tzinfo=UTC),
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
            for symbol in ("XAGUSD", "US500", "US30")
        ],
        fred_snapshot={
            "collection_id": "fred-test-01",
            "manifest_sha256": manifest_hash,
            "series_counts": {series: 1 for series in SERIES},
            "first_observation_dates": {series: "2024-06-03" for series in SERIES},
            "last_observation_dates": {series: "2026-06-29" for series in SERIES},
            "availability_bases": ["FRED_REALTIME_DATE_NEXT_DAY"],
            "api_key_persisted": False,
            "paid_api_used": False,
            "observation_values_opened": False,
        },
    )
    return write_hybrid_context_protocol(output_root=output, protocol=protocol)


def _write_quality(output: Path, protocol: dict) -> Path:
    report = {
        "source": "xauusd_hybrid_mt5_context_quality_audit",
        "status": "MT5_QUALITY_GATE_PASSED_FRED_ASOF_AUDIT_REQUIRED",
        "protocol_sha256": protocol["protocol_sha256"],
        "required_common_trading_day_count": 2,
        "raw_market_prices_opened": True,
        "derived_context_bars_built": True,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_hybrid_quality_artifact(
        output_root=output,
        audit_id="mt5-quality-01",
        request={"source": "test"},
        report=report,
        analyses=(),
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
