"""Tests for the immutable weekly rolling branch closeout."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.rolling_walk_forward_closeouts import (
    load_rolling_walk_forward_closeout,
    write_rolling_walk_forward_closeout,
)
from trading_app.research.rolling_walk_forward_closeout import (
    build_rolling_walk_forward_closeout,
)
from trading_app.services.close_rolling_walk_forward_branch import (
    close_rolling_walk_forward_branch,
)

SEALED = {
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}
CLOSEOUT_FLAGS = {"source_feature_values_opened": False, **SEALED}


class RollingWalkForwardCloseoutTests(TestCase):
    def test_builder_records_exact_failure_and_forbids_rescue_training(self) -> None:
        report = _build()

        self.assertEqual(report["decision"]["status"], "WEEKLY_ROLLING_BRANCH_CLOSED")
        self.assertEqual(report["verified_failure"]["gate_failure_count"], 2)
        self.assertEqual(
            report["verified_failure"]["required_per_fold_horizon"],
            {"FIT": 2000, "CALIBRATION": 500, "VALIDATION": 500},
        )
        self.assertFalse(report["decision"]["target_join_allowed"])
        self.assertFalse(report["decision"]["model_training_allowed"])
        self.assertFalse(report["decision"]["threshold_relaxation_allowed"])
        self.assertTrue(report["future_research_boundary"]["new_branch_required"])
        self.assertFalse(report["orders_enabled"])

    def test_builder_rejects_passed_or_unrelated_metadata(self) -> None:
        protocol, protocol_manifest, request, report, metadata_manifest = _inputs()
        report["metadata_gate_passed"] = True
        with self.assertRaisesRegex(ValueError, "passed its gate"):
            _build(
                protocol=protocol,
                protocol_manifest=protocol_manifest,
                request=request,
                report=report,
                metadata_manifest=metadata_manifest,
            )

        report["metadata_gate_passed"] = False
        request["protocol_manifest_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "does not reference this protocol"):
            _build(
                protocol=protocol,
                protocol_manifest=protocol_manifest,
                request=request,
                report=report,
                metadata_manifest=metadata_manifest,
            )

    def test_builder_rejects_opened_target_or_training_path(self) -> None:
        protocol, protocol_manifest, request, report, metadata_manifest = _inputs()
        report["source_target_values_opened"] = True
        with self.assertRaisesRegex(ValueError, "source_target_values_opened"):
            _build(
                protocol=protocol,
                protocol_manifest=protocol_manifest,
                request=request,
                report=report,
                metadata_manifest=metadata_manifest,
            )

        report["source_target_values_opened"] = False
        protocol["ml_training_performed"] = True
        with self.assertRaisesRegex(ValueError, "ml_training_performed"):
            _build(
                protocol=protocol,
                protocol_manifest=protocol_manifest,
                request=request,
                report=report,
                metadata_manifest=metadata_manifest,
            )

    def test_storage_is_immutable_hash_verified_and_closed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            report = _build()
            request = {
                "schema_version": 1,
                "source": "xauusd_weekly_rolling_branch_closeout",
                "closeout_id": "closeout-01",
                **CLOSEOUT_FLAGS,
            }
            manifest = write_rolling_walk_forward_closeout(
                output_root=root,
                closeout_id="closeout-01",
                request=request,
                report=report,
            )
            loaded = load_rolling_walk_forward_closeout(manifest)
            self.assertEqual(loaded["closeout_id"], "closeout-01")
            self.assertFalse(loaded["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                write_rolling_walk_forward_closeout(
                    output_root=root,
                    closeout_id="closeout-01",
                    request=request,
                    report=report,
                )
            (manifest.parent / "report.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_rolling_walk_forward_closeout(manifest)

    def test_service_binds_exact_protocol_and_metadata_hashes(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol_root = root / "protocol"
            metadata_root = root / "metadata"
            protocol_root.mkdir()
            metadata_root.mkdir()
            protocol, protocol_manifest, request, report, metadata_manifest = _inputs()
            _write(protocol_root / "manifest.json", protocol_manifest)
            _write(metadata_root / "manifest.json", metadata_manifest)
            _write(metadata_root / "request.json", request)
            _write(metadata_root / "report.json", report)
            protocol_hash = _sha256(protocol_root / "manifest.json")
            request["protocol_manifest_sha256"] = protocol_hash
            _write(metadata_root / "request.json", request)

            with (
                patch(
                    "trading_app.services.close_rolling_walk_forward_branch.load_rolling_walk_forward_adaptation_protocol",
                    return_value=protocol,
                ),
                patch(
                    "trading_app.services.close_rolling_walk_forward_branch.load_rolling_walk_forward_metadata",
                    return_value=metadata_manifest,
                ),
            ):
                manifest = close_rolling_walk_forward_branch(
                    closeout_id="service-closeout-01",
                    protocol_path=protocol_root,
                    metadata_path=metadata_root,
                    output_root=root / "output",
                )
            saved = json.loads((manifest.parent / "report.json").read_text())
            self.assertEqual(
                saved["branch"]["protocol_manifest_sha256"], protocol_hash
            )
            self.assertEqual(
                saved["branch"]["metadata_report_sha256"],
                _sha256(metadata_root / "report.json"),
            )
            self.assertFalse(saved["source_feature_values_opened"])
            self.assertFalse(saved["orders_enabled"])


def _build(
    *,
    protocol: dict[str, object] | None = None,
    protocol_manifest: dict[str, object] | None = None,
    request: dict[str, object] | None = None,
    report: dict[str, object] | None = None,
    metadata_manifest: dict[str, object] | None = None,
) -> dict[str, object]:
    defaults = _inputs()
    protocol = protocol or defaults[0]
    protocol_manifest = protocol_manifest or defaults[1]
    request = request or defaults[2]
    report = report or defaults[3]
    metadata_manifest = metadata_manifest or defaults[4]
    return build_rolling_walk_forward_closeout(
        closeout_id="closeout-01",
        protocol=protocol,
        protocol_manifest=protocol_manifest,
        protocol_manifest_sha256="protocol-manifest-hash",
        metadata_request=request,
        metadata_report=report,
        metadata_manifest=metadata_manifest,
        metadata_manifest_sha256="metadata-manifest-hash",
        metadata_report_sha256="metadata-report-hash",
    )


def _inputs() -> tuple[
    dict[str, object],
    dict[str, object],
    dict[str, object],
    dict[str, object],
    dict[str, object],
]:
    protocol = {
        "schema_version": 1,
        "source": "xauusd_rolling_walk_forward_adaptation_protocol",
        "protocol_id": "weekly-protocol-01",
        "protocol_sha256": "protocol-content-hash",
        "required_next_artifact": (
            "WEEKLY_ROLLING_METADATA_FEASIBILITY_NO_TARGETS_NO_TRAINING"
        ),
        "information_and_support": {"broker_scope": "ICMARKETS_STANDARD_DEMO"},
        "gates": {
            "metadata_before_target_join": {
                "minimum_eligible_fit_rows_per_fold_horizon": 2000,
                "minimum_eligible_calibration_rows_per_fold_horizon": 500,
                "minimum_eligible_validation_rows_per_fold_horizon": 500,
                "all_seven_folds_and_both_horizons_must_pass": True,
                "failure_action": "CLOSE_WEEKLY_ROLLING_BRANCH_BEFORE_TARGET_JOIN",
            }
        },
        "source_feature_values_opened": False,
        **SEALED,
    }
    protocol_manifest = {
        "source": "xauusd_rolling_walk_forward_adaptation_protocol",
        "protocol_id": "weekly-protocol-01",
        "source_feature_values_opened": False,
        **SEALED,
    }
    request = {
        "source": "xauusd_weekly_rolling_metadata_feasibility",
        "dataset_id": "weekly-metadata-01",
        "protocol_manifest_sha256": "protocol-manifest-hash",
        "protocol_sha256": "protocol-content-hash",
        "source_feature_values_opened": True,
        "source_event_coverage_opened": True,
        **SEALED,
    }
    report = {
        "source": "xauusd_weekly_rolling_metadata_feasibility_report",
        "dataset_id": "weekly-metadata-01",
        "metadata_gate_passed": False,
        "metadata_gate_failures": [
            {"fold_horizon": "fold1|60m", "role": "CALIBRATION"},
            {"fold_horizon": "fold1|60m", "role": "VALIDATION"},
        ],
        "eligible_by_role": {"FIT": 3000, "CALIBRATION": 40, "VALIDATION": 5},
        "interpretation": {
            "status": "WEEKLY_ROLLING_METADATA_GATE_FAILED_BRANCH_CLOSED",
            "next_action": "CLOSE_WEEKLY_ROLLING_BRANCH_BEFORE_TARGET_JOIN",
        },
        "source_feature_values_opened": True,
        "source_event_coverage_opened": True,
        **SEALED,
    }
    metadata_manifest = {
        "source": "xauusd_weekly_rolling_metadata_feasibility",
        "dataset_id": "weekly-metadata-01",
        "source_feature_values_opened": True,
        "source_event_coverage_opened": True,
        **SEALED,
    }
    return protocol, protocol_manifest, request, report, metadata_manifest


def _write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
