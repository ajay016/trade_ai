"""Tests for the corrected end-to-end XAUUSD decision research lock."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.end_to_end_decision_protocols import (
    load_end_to_end_decision_protocol,
    write_end_to_end_decision_protocol,
)
from trading_app.research.end_to_end_decision_protocol import (
    ACTIONS,
    PATH_HORIZONS_MINUTES,
    build_end_to_end_decision_protocol,
    validate_end_to_end_decision_protocol,
)
from trading_app.services.lock_end_to_end_decision_protocol import (
    _validate_rejected_result,
    lock_end_to_end_decision_protocol,
)

NOW = datetime(2026, 8, 9, 12, 0, tzinfo=UTC)


class EndToEndDecisionProtocolTests(TestCase):
    def test_locks_complete_two_sided_dynamic_decision_problem(self) -> None:
        protocol = _protocol()

        self.assertEqual(tuple(protocol["decision_problem"]["actions"]), ACTIONS)
        self.assertEqual(
            tuple(protocol["forecast_contract"]["path_horizons_minutes"]),
            PATH_HORIZONS_MINUTES,
        )
        self.assertEqual(
            protocol["decision_clock"]["flat_regular_scan"],
            "EACH_COMPLETED_M5_CHECKPOINT",
        )
        self.assertEqual(
            protocol["decision_clock"]["open_position_supervision"],
            "EACH_COMPLETED_M1_CHECKPOINT",
        )
        self.assertFalse(
            protocol["information_contract"][
                "higher_timeframe_alignment_is_a_hard_entry_rule"
            ]
        )
        self.assertTrue(protocol["position_lifecycle"]["reforecast_while_open"])
        self.assertFalse(
            protocol["candidate_geometry"]["target_zone_is_mandatory_forced_exit"]
        )
        self.assertFalse(
            protocol["implementation_boundary"]["new_model_training_authorized"]
        )
        self.assertFalse(protocol["orders_enabled"])

    def test_mutation_or_post_result_rescue_fails_closed(self) -> None:
        protocol = _protocol()
        protocol["closed_branch"]["may_be_retuned_after_observed_failure"] = True
        with self.assertRaisesRegex(ValueError, "post-result rescue|content hash"):
            validate_end_to_end_decision_protocol(protocol)

    def test_storage_is_immutable_and_detects_tampering(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = write_end_to_end_decision_protocol(
                output_root=root,
                protocol=_protocol(),
            )
            loaded = load_end_to_end_decision_protocol(manifest_path)
            self.assertEqual(
                loaded["status"], "LOCKED_RESET_BEFORE_DECISION_EPISODE_DATASET"
            )
            with self.assertRaises(FileExistsError):
                write_end_to_end_decision_protocol(
                    output_root=root,
                    protocol=_protocol(),
                )
            (manifest_path.parent / "protocol.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "file hash mismatch"):
                load_end_to_end_decision_protocol(manifest_path)


class EndToEndDecisionServiceTests(TestCase):
    def test_binds_rejected_result_and_blueprint_without_training(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            rejected = root / "rejected"
            rejected.mkdir()
            (rejected / "manifest.json").write_text("{}\n", encoding="utf-8")
            (rejected / "report.json").write_text("{}\n", encoding="utf-8")
            blueprint = root / "blueprint.tex"
            blueprint.write_text("authoritative design\n", encoding="utf-8")
            with patch(
                "trading_app.services.lock_end_to_end_decision_protocol."
                "load_hybrid_ablation_model_artifact",
                return_value=(_manifest(), _report()),
            ):
                manifest_path = lock_end_to_end_decision_protocol(
                    rejected_artifact=rejected,
                    blueprint=blueprint,
                    protocol_id="end-to-end-reset-service-01",
                    output_root=root / "protocols",
                    clock=lambda: NOW,
                )
            protocol = load_end_to_end_decision_protocol(manifest_path)

            self.assertEqual(protocol["closed_branch"]["status"], _report()["status"])
            self.assertEqual(
                protocol["implementation_boundary"]["next_action"],
                "BUILD_DECISION_EPISODE_DATASET_CONTRACT_WITHOUT_TRAINING",
            )
            self.assertFalse(protocol["ml_training_performed"])
            self.assertFalse(protocol["pnl_calculated"])

    def test_rejects_unclosed_or_unsafe_prior_result(self) -> None:
        report = _report()
        report["branch_summary"]["status"] = "PASS"
        with self.assertRaisesRegex(ValueError, "not rejected"):
            _validate_rejected_result(_manifest(), report)
        manifest = _manifest()
        manifest["test_opened"] = True
        with self.assertRaisesRegex(ValueError, "unsafe rejected"):
            _validate_rejected_result(manifest, _report())


def _protocol() -> dict:
    return build_end_to_end_decision_protocol(
        protocol_id="end-to-end-reset-01",
        created_at=NOW,
        blueprint_path="docs/trading_system_blueprint.tex",
        blueprint_sha256="a" * 64,
        rejected_artifact="data/models/xauusd/hybrid_ablation/rejected-01",
        rejected_manifest_sha256="b" * 64,
        rejected_report_sha256="c" * 64,
        rejected_status="HYBRID_CONTEXT_ABLATION_REJECTED_ON_DEVELOPMENT",
    )


def _manifest() -> dict:
    return {
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "model_selected": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }


def _report() -> dict:
    return {
        "status": "HYBRID_CONTEXT_ABLATION_REJECTED_ON_DEVELOPMENT",
        "branch_summary": {
            "status": "REJECT",
            "passed_long_packages": [],
            "passed_short_packages": [],
        },
    }
