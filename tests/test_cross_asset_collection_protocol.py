import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.cross_asset_availability import (
    write_cross_asset_availability,
)
from trading_app.data_storage.cross_asset_collection_protocols import (
    load_cross_asset_collection_protocol,
    write_cross_asset_collection_protocol,
)
from trading_app.research.cross_asset_collection_protocol import (
    AUXILIARY_SYMBOLS,
    REQUIRED_SYMBOLS,
    build_cross_asset_collection_protocol,
    validate_cross_asset_collection_protocol,
)
from trading_app.services.lock_cross_asset_collection_protocol import (
    lock_cross_asset_collection_protocol,
)

NOW = datetime(2026, 8, 3, 8, 0, tzinfo=UTC)


class CrossAssetCollectionProtocolTests(TestCase):
    def test_locks_required_and_auxiliary_context_without_trading_authority(self) -> None:
        protocol = _protocol()

        required = {
            row["category"]: row["broker_symbol"]
            for row in protocol["sources"]["required"]
        }
        auxiliary = {
            row["category"]: row["broker_symbol"]
            for row in protocol["sources"]["auxiliary"]
        }
        self.assertEqual(required, REQUIRED_SYMBOLS)
        self.assertEqual(auxiliary, AUXILIARY_SYMBOLS)
        self.assertEqual(protocol["raw_collection"]["canonical_native_timeframe"], "M1")
        self.assertEqual(protocol["raw_collection"]["derive_from_m1"], ["M5", "M15", "H1"])
        self.assertFalse(protocol["sources"]["silent_substitution_allowed"])
        self.assertFalse(protocol["ml_training_performed"])
        self.assertFalse(protocol["orders_enabled"])

    def test_futures_roll_and_asof_rules_are_fail_closed(self) -> None:
        protocol = _protocol()

        self.assertFalse(protocol["futures_roll"]["price_level_splicing_allowed"])
        self.assertTrue(protocol["futures_roll"]["outcome_information_may_not_choose_roll"])
        self.assertFalse(protocol["alignment"]["future_bar_access_allowed"])
        self.assertEqual(
            protocol["quality_gate"]["failure_action"],
            "STOP_BEFORE_FEATURE_JOIN_OR_MODEL_TRAINING",
        )

    def test_rejects_incomplete_availability_and_mutated_selection(self) -> None:
        inventory = _inventory()
        inventory["probe_failures"] = [{"error": "missing"}]
        with self.assertRaisesRegex(ValueError, "probe failures"):
            build_cross_asset_collection_protocol(
                protocol_id="bad-availability-01",
                created_at=NOW,
                availability_inventory=inventory,
                candidates=_candidates(),
            )

        changed = deepcopy(_protocol())
        changed["sources"]["required"][0]["broker_symbol"] = "DXYZ.NYSE-24"
        changed["protocol_sha256"] = _content_hash(changed)
        with self.assertRaisesRegex(ValueError, "source selection changed"):
            validate_cross_asset_collection_protocol(changed)

    def test_storage_is_immutable_and_detects_tampering(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = write_cross_asset_collection_protocol(
                output_root=root, protocol=_protocol()
            )
            loaded = load_cross_asset_collection_protocol(manifest)
            self.assertEqual(loaded["protocol_id"], "cross-asset-protocol-01")
            with self.assertRaises(FileExistsError):
                write_cross_asset_collection_protocol(
                    output_root=root, protocol=_protocol()
                )
            protocol_path = manifest.parent / "protocol.json"
            protocol_path.write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "file hash mismatch"):
                load_cross_asset_collection_protocol(manifest)

    def test_service_binds_exact_availability_hashes_without_mt5(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "availability"
            output = root / "protocols"
            payload = {
                "schema_version": 1,
                "source": "mt5_cross_asset_availability",
                "probe_id": "availability-01",
                **_availability_flags(),
            }
            report = {
                **payload,
                "status": "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED",
                "catalog_symbol_count": 100,
                "available_categories": list(REQUIRED_SYMBOLS),
                "probe_failures": [],
            }
            availability_manifest = write_cross_asset_availability(
                output_root=source,
                probe_id="availability-01",
                request=payload,
                candidates=_candidates(),
                report=report,
            )
            candidate_hash = _sha256(
                availability_manifest.parent / "candidates.jsonl"
            )

            manifest = lock_cross_asset_collection_protocol(
                protocol_id="service-protocol-01",
                availability_path=availability_manifest.parent,
                output_root=output,
                clock=lambda: NOW,
            )
            protocol = load_cross_asset_collection_protocol(manifest)

        self.assertEqual(
            protocol["availability_lineage"]["probe_id"], "availability-01"
        )
        self.assertEqual(
            protocol["availability_lineage"]["candidates_sha256"],
            candidate_hash,
        )
        self.assertFalse(protocol["source_price_values_opened"])
        self.assertFalse(protocol["mt5_connected"])


def _protocol() -> dict[str, object]:
    return build_cross_asset_collection_protocol(
        protocol_id="cross-asset-protocol-01",
        created_at=NOW,
        availability_inventory=_inventory(),
        candidates=_candidates(),
    )


def _inventory() -> dict[str, object]:
    return {
        "probe_id": "availability-01",
        "status": "CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED",
        "available_categories": list(REQUIRED_SYMBOLS),
        "probe_failures": [],
    }


def _candidates() -> list[dict[str, object]]:
    semantics = {
        "DXY_U6": "DIRECT_DOLLAR_INDEX_FUTURE_OR_CFD",
        "UST10Y_U6": "TREASURY_PRICE_PROXY_MOVES_INVERSELY_TO_YIELD",
        "UST30Y_U6": "TREASURY_PRICE_PROXY_MOVES_INVERSELY_TO_YIELD",
        "XAGUSD": "DIRECT_SILVER_PRICE",
        "US500": "DIRECT_EQUITY_INDEX_OR_VOLATILITY_PRICE",
        "US30": "DIRECT_EQUITY_INDEX_OR_VOLATILITY_PRICE",
    }
    categories = {
        **{symbol: category for category, symbol in REQUIRED_SYMBOLS.items()},
        **{symbol: category for category, symbol in AUXILIARY_SYMBOLS.items()},
    }
    rows = []
    for symbol, semantic in semantics.items():
        rows.append(
            {
                "broker_symbol": symbol,
                "category": categories[symbol],
                "proxy_semantics": semantic,
                "description": symbol,
                "path": f"Market\\{symbol}",
                "point": "0.01",
                "history_availability": [
                    {
                        "timeframe": timeframe,
                        "state": "AVAILABLE",
                        "bar_count": 100,
                        "cap_reached": True,
                    }
                    for timeframe in ("M1", "M5", "M15", "H1")
                ],
            }
        )
    return rows


def _availability_flags() -> dict[str, bool]:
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


def _content_hash(protocol: dict[str, object]) -> str:
    value = dict(protocol)
    value.pop("protocol_sha256", None)
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
