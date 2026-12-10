"""Tests for the locked paired hybrid-context ablation rulebook."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.hybrid_ablation_protocols import (
    load_hybrid_ablation_protocol,
    write_hybrid_ablation_protocol,
)
from trading_app.research.features import feature_names
from trading_app.research.hybrid_ablation_protocol import (
    FOLDS,
    build_hybrid_ablation_protocol,
    validate_hybrid_ablation_protocol,
)
from trading_app.research.hybrid_features import hybrid_context_feature_names
from trading_app.services.lock_hybrid_ablation_protocol import (
    _validate_feature_source,
    lock_hybrid_ablation_protocol,
)

NOW = datetime(2026, 8, 7, 12, 0, tzinfo=UTC)


class HybridAblationProtocolTests(TestCase):
    def test_freezes_fair_two_sided_forecast_first_comparison(self) -> None:
        protocol = _protocol()
        arms = protocol["experiment_arms"]

        self.assertEqual(len(arms["control"]["features"]), 50)
        self.assertEqual(len(arms["treatment"]["features"]), 148)
        self.assertEqual(len(arms["treatment"]["added_features"]), 98)
        self.assertNotIn("close_price", arms["control"]["features"])
        self.assertTrue(arms["same_checkpoint_rows_required"])
        self.assertEqual(protocol["target_contract"]["sides"], ["LONG", "SHORT"])
        self.assertEqual(
            protocol["target_contract"]["horizons_minutes"], [15, 60, 240]
        )
        self.assertFalse(
            protocol["target_contract"]["fixed_horizon_forces_trade_exit"]
        )
        self.assertEqual(
            protocol["gates"]["branch_pass"],
            "AT_LEAST_ONE_LONG_AND_ONE_SHORT_SIDE_HORIZON_PACKAGE_PASS",
        )
        self.assertFalse(protocol["development_outcomes_opened"])
        self.assertFalse(protocol["ml_training_performed"])
        self.assertFalse(protocol["orders_enabled"])

    def test_freezes_five_expanding_folds_and_rejects_mutation(self) -> None:
        protocol = _protocol()
        actual = tuple(
            (
                row["fold_id"],
                row["train_end_exclusive"],
                row["validation_end_exclusive"],
            )
            for row in protocol["chronology"]["folds"]
        )
        self.assertEqual(actual, FOLDS)
        protocol["chronology"]["folds"][0]["validation_end_exclusive"] = (
            "2025-07-01T00:00:00+00:00"
        )
        with self.assertRaisesRegex(ValueError, "folds changed|content hash mismatch"):
            validate_hybrid_ablation_protocol(protocol)

    def test_rejects_wrong_source_inventory(self) -> None:
        arguments = _arguments()
        arguments["context_feature_names"] = ("only_one",)
        with self.assertRaisesRegex(ValueError, "98-feature context"):
            build_hybrid_ablation_protocol(**arguments)

    def test_storage_is_immutable_and_detects_tampering(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = write_hybrid_ablation_protocol(
                output_root=root, protocol=_protocol()
            )
            loaded = load_hybrid_ablation_protocol(manifest_path)
            self.assertEqual(
                loaded["status"], "LOCKED_BEFORE_PAIRED_HYBRID_ABLATION"
            )
            with self.assertRaises(FileExistsError):
                write_hybrid_ablation_protocol(output_root=root, protocol=_protocol())
            (manifest_path.parent / "protocol.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "file hash mismatch"):
                load_hybrid_ablation_protocol(manifest_path)


class HybridAblationServiceTests(TestCase):
    def test_locks_from_passed_feature_metadata_without_opening_rows(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            features = root / "features"
            features.mkdir()
            (features / "manifest.json").write_text("{}\n", encoding="utf-8")
            (features / "request.json").write_text(
                json.dumps(_request()) + "\n", encoding="utf-8"
            )
            (features / "quality_report.json").write_text(
                json.dumps(_quality()) + "\n", encoding="utf-8"
            )
            with patch(
                "trading_app.services.lock_hybrid_ablation_protocol."
                "load_paired_hybrid_feature_dataset",
                return_value=_feature_manifest(features),
            ):
                manifest_path = lock_hybrid_ablation_protocol(
                    feature_dataset=features,
                    protocol_id="hybrid-ablation-service-01",
                    output_root=root / "protocols",
                    clock=lambda: NOW,
                )
            protocol = load_hybrid_ablation_protocol(manifest_path)

            self.assertEqual(protocol["feature_source"]["row_count"], 636_670)
            self.assertFalse(protocol["feature_rows_opened_during_lock"])
            self.assertFalse(protocol["development_targets_opened"])
            self.assertFalse(protocol["ml_training_performed"])

    def test_rejects_unsafe_or_unpaired_feature_source(self) -> None:
        manifest = _feature_manifest(Path("features"))
        request = _request()
        quality = _quality()
        manifest["paired_control_treatment_same_checkpoints"] = False
        with self.assertRaisesRegex(ValueError, "identical checkpoints"):
            _validate_feature_source(manifest, request, quality)
        manifest["paired_control_treatment_same_checkpoints"] = True
        request["ml_training_performed"] = True
        with self.assertRaisesRegex(ValueError, "unsafe paired hybrid source flag"):
            _validate_feature_source(manifest, request, quality)


def _protocol():
    return build_hybrid_ablation_protocol(**_arguments())


def _arguments():
    return {
        "protocol_id": "hybrid-ablation-01",
        "created_at": NOW,
        "feature_dataset": "data/features/hybrid-01",
        "feature_manifest_sha256": "a" * 64,
        "feature_request_sha256": "b" * 64,
        "feature_quality_sha256": "c" * 64,
        "source_protocol_sha256": "d" * 64,
        "source_row_count": 636_670,
        "source_trading_date_count": 562,
        "first_checkpoint_time": "2024-09-10T00:00:00+00:00",
        "last_checkpoint_time": "2026-06-29T23:59:00+00:00",
        "control_feature_names": feature_names(),
        "context_feature_names": hybrid_context_feature_names(),
    }


def _feature_manifest(root: Path):
    del root
    return {
        "status": "PAIRED_FEATURE_QUALITY_PASSED_ABLATION_LOCK_ALLOWED",
        "request_sha256": "b" * 64,
        "quality_report_sha256": "c" * 64,
        "row_count": 636_670,
        "trading_date_count": 562,
        "first_checkpoint_time": "2024-09-10T00:00:00+00:00",
        "last_checkpoint_time": "2026-06-29T23:59:00+00:00",
        "control_feature_names": list(feature_names()),
        "hybrid_context_feature_names": list(hybrid_context_feature_names()),
        "paired_control_treatment_same_checkpoints": True,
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


def _request():
    return {
        "protocol_sha256": "d" * 64,
        "same_checkpoints_required": True,
        "treatment": "CONTROL_PLUS_HYBRID_CONTEXT_FEATURE_MAPPING",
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


def _quality():
    return {
        "status": "PAIRED_FEATURE_QUALITY_PASSED_ABLATION_LOCK_ALLOWED",
        "interpretation": {
            "next_action": "LOCK_PAIRED_ABLATION_EVALUATION_PROTOCOL"
        },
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
