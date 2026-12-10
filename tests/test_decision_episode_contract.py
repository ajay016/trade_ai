"""Tests for the XAUUSD entry and position-supervision dataset contract."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.decision_episode_contracts import (
    load_decision_episode_contract,
    write_decision_episode_contract,
)
from trading_app.research.decision_episode_contract import (
    ENTRY_HORIZONS_MINUTES,
    STOP_GEOMETRIES,
    build_decision_episode_contract,
    validate_decision_episode_contract,
)
from trading_app.services.lock_decision_episode_contract import (
    _validate_reset,
    lock_decision_episode_contract,
)

NOW = datetime(2026, 8, 10, 12, 0, tzinfo=UTC)


class DecisionEpisodeContractTests(TestCase):
    def test_locks_executable_two_sided_entry_and_supervision_rows(self) -> None:
        contract = _contract()

        self.assertEqual(contract["flat_decision_rows"]["checkpoint"], "EACH_COMPLETED_UTC_ALIGNED_M5_BAR")
        self.assertEqual(contract["executable_price_rules"]["long_entry"], "ASK")
        self.assertEqual(contract["executable_price_rules"]["short_entry"], "BID")
        self.assertEqual(tuple(contract["candidate_geometry"]["stop_geometry_ids"]), STOP_GEOMETRIES)
        self.assertEqual(tuple(contract["entry_path_labels"]["horizons_minutes"]), ENTRY_HORIZONS_MINUTES)
        self.assertTrue(
            contract["open_position_supervision_rows"][
                "recommended_hold_reduce_or_exit_action_is_not_a_hindsight_label"
            ]
        )
        self.assertFalse(contract["implementation_boundary"]["dataset_rows_authorized"])
        self.assertFalse(contract["ml_training_performed"])
        self.assertFalse(contract["orders_enabled"])

    def test_standard_cost_and_nonforced_exit_are_frozen(self) -> None:
        contract = _contract()

        self.assertEqual(contract["broker_contract"]["commission_per_lot_per_side"], 0.0)
        self.assertTrue(contract["candidate_geometry"]["target_zones_are_diagnostics_not_forced_exits"])
        self.assertTrue(contract["entry_path_labels"]["fixed_horizon_is_a_path_probe_not_forced_exit"])
        self.assertEqual(
            contract["chronology"]["historical_role"],
            "DEVELOPMENT_ONLY_BECAUSE_PREVIOUS_RESEARCH_INSPECTED_IT",
        )

    def test_mutation_or_premature_training_fails_closed(self) -> None:
        contract = _contract()
        contract["implementation_boundary"]["model_training_authorized"] = True
        with self.assertRaisesRegex(ValueError, "prematurely authorized|content hash"):
            validate_decision_episode_contract(contract)

    def test_storage_is_immutable_and_detects_tampering(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = write_decision_episode_contract(
                output_root=root,
                contract=_contract(),
            )
            loaded = load_decision_episode_contract(manifest_path)
            self.assertEqual(loaded["status"], "DECISION_EPISODE_CONTRACT_LOCKED_NO_ROWS_OPENED")
            with self.assertRaises(FileExistsError):
                write_decision_episode_contract(output_root=root, contract=_contract())
            (manifest_path.parent / "contract.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "file hash mismatch"):
                load_decision_episode_contract(manifest_path)


class DecisionEpisodeContractServiceTests(TestCase):
    def test_binds_reset_without_opening_rows_targets_or_models(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            reset_root = root / "reset"
            reset_root.mkdir()
            (reset_root / "manifest.json").write_text("{}\n", encoding="utf-8")
            (reset_root / "protocol.json").write_text("{}\n", encoding="utf-8")
            with patch(
                "trading_app.services.lock_decision_episode_contract."
                "load_end_to_end_decision_protocol",
                return_value=_reset(),
            ):
                manifest_path = lock_decision_episode_contract(
                    reset_protocol=reset_root,
                    contract_id="decision-episode-service-01",
                    output_root=root / "contracts",
                    clock=lambda: NOW,
                )
            contract = load_decision_episode_contract(manifest_path)

            self.assertEqual(
                contract["implementation_boundary"]["next_action"],
                "AUDIT_DECISION_EPISODE_SOURCE_CAPACITY_WITHOUT_TARGETS",
            )
            self.assertFalse(contract["source_market_rows_opened"])
            self.assertFalse(contract["target_values_opened"])
            self.assertFalse(contract["ml_training_performed"])

    def test_rejects_reset_that_does_not_authorize_contract(self) -> None:
        reset = _reset()
        reset["implementation_boundary"]["next_action"] = "TRAIN_NOW"
        with self.assertRaisesRegex(ValueError, "next action"):
            _validate_reset(reset)


def _contract() -> dict:
    return build_decision_episode_contract(
        contract_id="decision-episode-01",
        created_at=NOW,
        reset_protocol="data/research_protocols/xauusd/end_to_end_decision/reset-01",
        reset_manifest_sha256="a" * 64,
        reset_protocol_file_sha256="b" * 64,
        reset_protocol_sha256="c" * 64,
    )


def _reset() -> dict:
    return {
        "status": "LOCKED_RESET_BEFORE_DECISION_EPISODE_DATASET",
        "protocol_sha256": "c" * 64,
        "implementation_boundary": {
            "this_artifact_authorizes": "DECISION_EPISODE_DATASET_CONTRACT_ONLY",
            "next_action": "BUILD_DECISION_EPISODE_DATASET_CONTRACT_WITHOUT_TRAINING",
        },
        "source_market_rows_opened": False,
        "new_target_values_opened": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "mt5_connected": False,
        "orders_enabled": False,
    }
