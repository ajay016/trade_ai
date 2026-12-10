"""Tests for the paired M1-only versus M1-plus-microstructure experiment."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.microstructure_model_dataset import (
    write_microstructure_model_dataset,
)
from trading_app.services.microstructure_expected_utility import (
    ExpectedUtilityConfig,
    run_microstructure_expected_utility,
)


class MicrostructureExpectedUtilityTests(TestCase):
    def test_microstructure_run_is_paired_immutable_and_holds_out_nothing(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _paired_dataset(root)
            manifest_path = run_microstructure_expected_utility(
                dataset=dataset,
                output_root=root / "models",
                research_id="micro-utility-01",
                config=ExpectedUtilityConfig(
                    max_leaf_nodes=3,
                    max_iter=25,
                    min_samples_leaf=2,
                ),
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            self.assertEqual(report["candidate_ids"], ["candidate-60m"])
            for fold in ("fold_1", "fold_2"):
                result = report["folds"][fold]["candidate-60m"]
                self.assertEqual(result["train_rows"], result["validation_rows"])
                self.assertIn("micro_minus_m1_ticks_per_row", result)
                self.assertGreater(
                    result["m1_plus_microstructure"]["utility_mean_ticks_per_row"],
                    result["m1_only"]["utility_mean_ticks_per_row"],
                )
                self.assertIn("ALWAYS_LONG_mean_ticks_per_row", result["references"])
            self.assertTrue(report["development_barrier_labels_opened"])
            self.assertFalse(report["holdout"]["opened"])
            self.assertTrue(report["ml_training_performed"])
            self.assertFalse(report["orders_enabled"])
            self.assertTrue(manifest["development_barrier_labels_opened"])
            self.assertFalse(manifest["holdout_opened"])
            self.assertTrue(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_microstructure_expected_utility(
                    dataset=dataset,
                    output_root=root / "models",
                    research_id="micro-utility-01",
                    config=ExpectedUtilityConfig(min_samples_leaf=2),
                )


def _paired_dataset(root: Path) -> Path:
    rows = []
    for index in range(80):
        signal = 1.0 if index % 2 == 0 else -1.0
        rows.append(
            {
                "checkpoint_time": f"2026-04-06T{index // 60:02d}:{index % 60:02d}:00+00:00",
                "candidate_id": "candidate-60m",
                "max_horizon_minutes": 60,
                "stop_distance_ticks": 10,
                "target_distance_ticks": 20,
                "fold_roles": {
                    "fold_1": "TRAIN" if index < 40 else "VALIDATION",
                    "fold_2": "VALIDATION" if index < 40 else "TRAIN",
                },
                # M1 is intentionally uninformative; the microstructure signal
                # carries the side information. This makes the paired test prove
                # that the two feature families are actually evaluated separately.
                "m1_features": {"m1_noise": 0.0},
                "microstructure_features": {"tick_side_pressure": signal},
                "outcomes": {
                    "long_net_ticks": 5.0 if signal > 0 else -3.0,
                    "short_net_ticks": -3.0 if signal > 0 else 5.0,
                    "best_action": "GOOD_LONG" if signal > 0 else "GOOD_SHORT",
                },
            }
        )
    request = {
        "schema_version": 1,
        "source": "xauusd_generation2_microstructure_model_dataset",
        "dataset_id": "paired-source-01",
        "candidate_ids": ["candidate-60m"],
        "development_barrier_labels_opened": True,
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_microstructure_model_dataset_quality",
        "comparison_rule": "PAIRED_IDENTICAL_ROWS_FOR_M1_ONLY_AND_M1_PLUS_MICROSTRUCTURE",
        "join_counts": {"rows_joined": len(rows)},
        "rows_by_candidate": {"candidate-60m": len(rows)},
        "development_barrier_labels_opened": True,
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    manifest_path = write_microstructure_model_dataset(
        output_root=root / "paired",
        dataset_id="paired-source-01",
        request=request,
        report=report,
        rows=rows,
        m1_feature_names=("m1_noise",),
        microstructure_feature_names=("tick_side_pressure",),
    )
    return manifest_path.parent
