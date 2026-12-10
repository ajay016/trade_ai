"""Tests for normalized dynamic entry/continuation model-ready rows."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.dynamic_model_contracts import (
    load_dynamic_model_contract,
    write_dynamic_model_contract,
)
from trading_app.data_storage.dynamic_model_datasets import (
    write_dynamic_model_dataset,
)
from trading_app.research.dynamic_model_rows import (
    build_continuation_model_example,
    build_entry_model_example,
    build_model_feature_snapshot,
)


class DynamicModelRowTests(TestCase):
    def test_separates_past_features_known_geometry_and_future_targets(self) -> None:
        checkpoint = "2026-04-10T09:00:00+00:00"
        feature = build_model_feature_snapshot(
            {
                "feature_checkpoint_time": checkpoint,
                "entry_eligible": True,
                "features": {"h1_return": 0.01},
            },
            {
                "checkpoint_time": checkpoint,
                "latest_allowed_tick_time_exclusive": checkpoint,
                "features": {"tick_count_1m": 20},
            },
            context_feature_names=("h1_return",),
            microstructure_feature_names=("tick_count_1m",),
        )
        entry = build_entry_model_example(_entry_source(checkpoint))
        self.assertEqual(feature["context_features"], {"h1_return": 0.01})
        self.assertIn("hard_stop_distance_ticks", entry["known_geometry"])
        self.assertNotIn("normalized_mfe", entry["known_geometry"])
        self.assertEqual(
            entry["future_targets"]["opportunity_class"],
            "FAVORABLE_FIRST_OR_ONLY",
        )

    def test_continuation_keeps_current_state_out_of_future_target(self) -> None:
        row = build_continuation_model_example(_continuation_source())
        self.assertIn(
            "immediate_executable_close_net_ticks", row["known_position_state"]
        )
        self.assertNotIn(
            "remaining_favorable_from_now_ticks", row["known_position_state"]
        )
        self.assertEqual(
            row["future_targets"]["remaining_path_class"], "NO_PROBE_REACHED"
        )
        source = _continuation_source()
        source["target"]["recommended_action"] = "HOLD"
        with self.assertRaisesRegex(ValueError, "hindsight action"):
            build_continuation_model_example(source)


class DynamicModelStorageTests(TestCase):
    def test_writes_normalized_immutable_tables_without_training(self) -> None:
        flags = _flags()
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest_path = write_dynamic_model_dataset(
                output_root=root,
                dataset_id="model-ready-01",
                request={"source": "test", **flags},
                feature_rows=[_stored_feature()],
                entry_rows=[_stored_entry()],
                continuation_rows=[_stored_continuation()],
                report_factory=lambda records: {
                    "source": "test",
                    "counts": {key: value["row_count"] for key, value in records.items()},
                    **flags,
                },
                context_feature_names=("h1_return",),
                microstructure_feature_names=("tick_count_1m",),
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["files"]["continuation_examples"]["row_count"], 1)
            self.assertFalse(manifest["ml_training_performed"])
            with gzip.open(
                manifest_path.parent / "entry_examples.jsonl.gz", "rt", encoding="utf-8"
            ) as handle:
                self.assertEqual(json.loads(handle.readline())["record_type"], "ENTRY_MODEL_EXAMPLE")
            with self.assertRaises(FileExistsError):
                write_dynamic_model_dataset(
                    output_root=root,
                    dataset_id="model-ready-01",
                    request={"source": "test", **flags},
                    feature_rows=[_stored_feature()],
                    entry_rows=[_stored_entry()],
                    continuation_rows=[_stored_continuation()],
                    report_factory=lambda _records: {"source": "test", **flags},
                    context_feature_names=("h1_return",),
                    microstructure_feature_names=("tick_count_1m",),
                )


class DynamicModelContractStorageTests(TestCase):
    def test_round_trips_hash_bound_contract_and_rejects_overwrite(self) -> None:
        contract = _contract()
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_dynamic_model_contract(output_root=root, contract=contract)
            loaded = load_dynamic_model_contract(manifest.parent)
            self.assertEqual(loaded["contract_id"], "model-contract-01")
            self.assertTrue(loaded["all_risk_variants_retained"])
            with self.assertRaises(FileExistsError):
                write_dynamic_model_contract(output_root=root, contract=contract)


def _entry_source(checkpoint: str) -> dict:
    return {
        "entry_id": f"{checkpoint}|LONG|probe",
        "entry_time": checkpoint,
        "feature_checkpoint_time": checkpoint,
        "side": "LONG",
        "risk_boundary_probe_id": "probe",
        "risk_scale_field": "h1_range_ticks",
        "maximum_horizon_minutes": 60,
        "fold_roles": {"fold_1": "TRAIN"},
        "target": {
            "entry_fill_ticks": 100,
            "estimated_round_trip_cost_ticks": 3,
            "pre_entry_volatility_ticks": 20,
            "hard_stop_distance_ticks": 20,
            "favorable_probe_distance_ticks": 20,
            "adverse_probe_distance_ticks": 20,
            "mfe_ticks": 25,
            "mae_ticks": -5,
            "normalized_mfe": 1.25,
            "normalized_mae": -0.25,
            "time_to_mfe_minutes": 20,
            "time_to_mae_minutes": 4,
            "first_favorable_probe_minutes": 18,
            "first_adverse_probe_minutes": None,
            "probe_order": "FAVORABLE_ONLY",
            "path_end_minutes": 60,
            "path_end_reason": "MAXIMUM_HORIZON",
            "hard_stop_touched": False,
            "fixed_horizon_close_net_ticks": 10,
        },
    }


def _continuation_source() -> dict:
    checkpoint = "2026-04-10T09:05:00+00:00"
    return {
        "entry_id": "entry-1",
        "entry_time": "2026-04-10T09:00:00+00:00",
        "checkpoint_time": checkpoint,
        "feature_checkpoint_time": checkpoint,
        "side": "SHORT",
        "risk_boundary_probe_id": "probe",
        "risk_scale_field": "h1_range_ticks",
        "maximum_horizon_minutes": 60,
        "fold_roles": {"fold_1": "TRAIN"},
        "target": {
            "checkpoint_minutes": 5,
            "immediate_executable_close_net_ticks": 2,
            "hard_stop_headroom_ticks": 22,
            "remaining_max_net_ticks": 15,
            "remaining_min_net_ticks": -8,
            "remaining_favorable_from_now_ticks": 13,
            "remaining_adverse_from_now_ticks": 10,
            "normalized_remaining_favorable": 0.65,
            "normalized_remaining_adverse": 0.5,
            "time_to_remaining_max_minutes": 10,
            "time_to_remaining_min_minutes": 20,
            "first_remaining_favorable_probe_minutes": None,
            "first_remaining_adverse_probe_minutes": None,
            "remaining_probe_order": "NEITHER",
            "path_censor_reason": "MAXIMUM_HORIZON",
            "recommended_action": None,
            "best_exit_minute_label": None,
        },
    }


def _stored_feature() -> dict:
    return {
        "record_type": "MODEL_FEATURE_SNAPSHOT",
        "feature_checkpoint_time": "2026-04-10T09:00:00+00:00",
        "context_features": {"h1_return": 0.1},
        "microstructure_features": {"tick_count_1m": 10},
    }


def _stored_entry() -> dict:
    return {
        "record_type": "ENTRY_MODEL_EXAMPLE",
        "entry_time": "2026-04-10T09:00:00+00:00",
        "future_targets": {"opportunity_class": "NO_PROBE_REACHED"},
    }


def _stored_continuation() -> dict:
    return {
        "record_type": "CONTINUATION_MODEL_EXAMPLE",
        "checkpoint_time": "2026-04-10T09:05:00+00:00",
        "future_targets": {"remaining_path_class": "NO_PROBE_REACHED"},
    }


def _contract() -> dict:
    value = {
        "source": "xauusd_dynamic_model_dataset_contract",
        "contract_id": "model-contract-01",
        "context_feature_names": ["h1_return"],
        "microstructure_feature_names": ["tick_count_1m"],
        "all_risk_variants_retained": True,
        "tasks": {
            "ENTRY_PATH": {"sides": ["LONG", "SHORT"]},
            "CONTINUATION_PATH": {
                "sides": ["LONG", "SHORT"],
                "recommended_action_target": False,
            },
        },
        **_flags(),
    }
    value["contract_sha256"] = hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return value


def _flags() -> dict[str, bool]:
    return {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
