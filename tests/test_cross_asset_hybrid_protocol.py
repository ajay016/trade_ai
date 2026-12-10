import json
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.cross_asset_availability import (
    write_cross_asset_availability,
)
from trading_app.data_storage.cross_asset_contract_inventories import (
    write_contract_inventory,
)
from trading_app.data_storage.cross_asset_hybrid_protocols import (
    load_hybrid_context_protocol,
    write_hybrid_context_protocol,
)
from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.macro_data.schemas import AvailabilityBasis, MacroObservation
from trading_app.research.cross_asset_hybrid_protocol import (
    build_hybrid_context_protocol,
    validate_hybrid_context_protocol,
)
from trading_app.services.lock_cross_asset_hybrid_protocol import (
    lock_cross_asset_hybrid_protocol,
)

NOW = datetime(2026, 8, 6, 12, 0, tzinfo=UTC)


class CrossAssetHybridProtocolTests(TestCase):
    def test_builds_hybrid_sources_and_closes_rejected_futures(self) -> None:
        protocol = _build_protocol()

        required = {
            (row["provider"], row["series_or_symbol"])
            for row in protocol["sources"]["required"]
        }
        self.assertEqual(
            required,
            {
                ("FRED_ALFRED", "DTWEXBGS"),
                ("FRED_ALFRED", "DGS10"),
                ("ICMARKETS_MT5", "XAGUSD"),
                ("ICMARKETS_MT5", "US500"),
            },
        )
        self.assertEqual(
            protocol["superseded_futures_route"]["decision"],
            "DO_NOT_COLLECT_FOR_HISTORICAL_CONTEXT",
        )
        self.assertEqual(
            protocol["frequency_contract"]["fred_role"],
            "SLOW_REGIME_CONTEXT_NOT_INTRADAY_TRIGGER",
        )
        self.assertFalse(protocol["ml_training_performed"])
        self.assertFalse(protocol["orders_enabled"])

    def test_rejects_mutation_and_non_rejected_futures_evidence(self) -> None:
        with self.assertRaisesRegex(ValueError, "rejected broker futures"):
            build_hybrid_context_protocol(
                protocol_id="hybrid-bad-01",
                created_at=NOW,
                contract_inventory={
                    **_inventory_evidence(),
                    "status": "CONTRACT_CHAIN_METADATA_READY_FOR_HISTORY_PROBE",
                },
                mt5_availability=_availability_evidence(),
                mt5_candidates=_candidates(),
                fred_snapshot=_fred_evidence(),
            )
        protocol = _build_protocol()
        protocol["frequency_contract"]["fred_role"] = "INTRADAY_TRIGGER"
        with self.assertRaisesRegex(ValueError, "content hash mismatch"):
            validate_hybrid_context_protocol(protocol)

    def test_service_binds_hashes_and_storage_detects_tampering(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            inventory = _write_inventory(root / "inventory")
            availability = _write_availability(root / "availability")
            fred = _write_fred(root / "fred")
            manifest = lock_cross_asset_hybrid_protocol(
                protocol_id="hybrid-service-01",
                inventory_path=inventory.parent,
                availability_path=availability.parent,
                fred_snapshot_path=fred.parent,
                output_root=root / "protocols",
                clock=lambda: NOW,
            )
            protocol = load_hybrid_context_protocol(manifest)
            (manifest.parent / "protocol.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_hybrid_context_protocol(manifest)

        self.assertEqual(
            protocol["evidence"]["fred_snapshot"]["observation_count"], 8
        )
        self.assertFalse(protocol["source_price_values_opened"])
        self.assertFalse(protocol["macro_observation_values_opened"])
        self.assertFalse(protocol["mt5_connected"])


def _build_protocol():
    return build_hybrid_context_protocol(
        protocol_id="hybrid-protocol-01",
        created_at=NOW,
        contract_inventory=_inventory_evidence(),
        mt5_availability=_availability_evidence(),
        mt5_candidates=_candidates(),
        fred_snapshot=_fred_evidence(),
    )


def _inventory_evidence():
    return {
        "inventory_id": "inventory-01",
        "status": "HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED",
        "missing_locked_symbols": [],
        "actual_bar_history_verified": False,
        "manifest_sha256": "a" * 64,
        "report_sha256": "b" * 64,
    }


def _availability_evidence():
    return {
        "probe_id": "availability-01",
        "status": "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED",
        "manifest_sha256": "c" * 64,
        "report_sha256": "d" * 64,
        "candidates_sha256": "e" * 64,
    }


def _candidates():
    return [
        {
            "broker_symbol": symbol,
            "history_availability": [
                {"timeframe": "M1", "state": "AVAILABLE", "bar_count": 100}
            ],
        }
        for symbol in ("XAGUSD", "US500", "US30")
    ]


def _fred_evidence():
    return {
        "collection_id": "fred-01",
        "series_counts": {series: 2 for series in ("DTWEXBGS", "DGS2", "DGS10", "DFII10")},
        "first_observation_dates": {
            series: "2024-06-03" for series in ("DTWEXBGS", "DGS2", "DGS10", "DFII10")
        },
        "last_observation_dates": {
            series: "2026-06-29" for series in ("DTWEXBGS", "DGS2", "DGS10", "DFII10")
        },
        "availability_bases": ["FRED_REALTIME_DATE_NEXT_DAY"],
        "api_key_persisted": False,
        "paid_api_used": False,
        "observation_values_opened": False,
    }


def _write_inventory(root: Path) -> Path:
    payload = {
        "schema_version": 1,
        "source": "mt5_cross_asset_contract_inventory",
        "inventory_id": "inventory-01",
        **_inventory_flags(),
    }
    report = {
        **payload,
        "status": "HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED",
        "missing_locked_symbols": [],
        "actual_bar_history_verified": False,
    }
    return write_contract_inventory(
        output_root=root,
        inventory_id="inventory-01",
        request=payload,
        contracts=[],
        report=report,
    )


def _write_availability(root: Path) -> Path:
    payload = {
        "schema_version": 1,
        "source": "mt5_cross_asset_availability",
        "probe_id": "availability-01",
        **_availability_flags(),
    }
    report = {
        **payload,
        "status": "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED",
    }
    return write_cross_asset_availability(
        output_root=root,
        probe_id="availability-01",
        request=payload,
        candidates=_candidates(),
        report=report,
    )


def _write_fred(root: Path) -> Path:
    observations = []
    for series in ("DTWEXBGS", "DGS2", "DGS10", "DFII10"):
        for value_date in (date(2024, 6, 3), date(2026, 6, 29)):
            observations.append(
                MacroObservation(
                    series_id=series,
                    observation_date=value_date,
                    value=1.0,
                    retrieved_at=datetime(2026, 7, 2, tzinfo=UTC),
                    available_at=datetime.combine(
                        value_date, datetime.min.time(), tzinfo=UTC
                    ),
                    availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
                    revision_identity=f"{series}-{value_date}",
                    source_url="https://example.invalid/no-key",
                )
            )
    return write_macro_snapshot(
        output_root=root,
        collection_id="fred-01",
        request={
            "source": "official_fred_alfred_api_v1",
            "api_key_persisted": False,
            "paid_api_used": False,
        },
        observations=observations,
    )


def _inventory_flags():
    return {
        "mt5_connected": True,
        "symbol_catalog_opened": True,
        "bar_history_opened": False,
        "price_values_persisted": False,
        "source_target_values_opened": False,
        "source_outcome_tables_opened": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }


def _availability_flags():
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
