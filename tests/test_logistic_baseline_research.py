"""Tests for the first regularized logistic research baseline."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from trading_app.data_storage.model_dataset import write_model_dataset
from trading_app.services.logistic_baseline_research import (
    run_logistic_baseline_research,
)

START = datetime(2024, 1, 1, tzinfo=UTC)


class LogisticBaselineResearchTests(TestCase):
    def test_trains_selects_tests_once_and_never_opens_holdout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_model_ready_dataset(root)
            manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
            holdout_path = dataset / manifest["files"]["HOLDOUT"]["path"]
            holdout_path.write_bytes(b"deliberately unreadable as gzip")

            artifact_manifest = run_logistic_baseline_research(
                model_dataset=dataset,
                output_root=root / "models",
                research_id="logistic-test-01",
                l2_strengths=(0.001,),
                trade_probability_thresholds=(0.0, 0.55),
                epochs=12,
                learning_rate=0.03,
                batch_size=16,
            )
            artifact = artifact_manifest.parent
            request = json.loads((artifact / "request.json").read_text(encoding="utf-8"))
            report = json.loads((artifact / "report.json").read_text(encoding="utf-8"))
            saved_manifest = json.loads(artifact_manifest.read_text(encoding="utf-8"))
            with np.load(artifact / "model.npz") as model:
                feature_mean = model["feature_mean"]

            self.assertFalse(request["holdout_file_opened"])
            self.assertFalse(report["holdout"]["file_opened"])
            self.assertFalse(report["holdout"]["evaluated"])
            self.assertFalse(report["orders_enabled"])
            self.assertTrue(report["ml_training_performed"])
            self.assertEqual(report["training_source_rows"], 90)
            self.assertEqual(report["training_excluded_unsafe_utility_rows"], 1)
            self.assertEqual(len(report["candidate_search_attempts"]), 2)
            self.assertEqual(
                report["selected"]["test"]["excluded_unsafe_utility_rows"],
                1,
            )
            self.assertGreater(report["selected"]["test"]["macro_f1"], 0.70)
            self.assertEqual(saved_manifest["holdout_file_opened"], False)
            self.assertAlmostEqual(float(feature_mean[1]), 0.0, places=10)
            with self.assertRaises(FileExistsError):
                run_logistic_baseline_research(
                    model_dataset=dataset,
                    output_root=root / "models",
                    research_id="logistic-test-01",
                    l2_strengths=(0.001,),
                    trade_probability_thresholds=(0.0,),
                    epochs=1,
                    batch_size=16,
                )


def _write_model_ready_dataset(root: Path) -> Path:
    output_root = root / "model-ready"
    rows = []
    offset = 0
    for split, count in (("TRAIN", 90), ("VALIDATION", 45), ("TEST", 45), ("HOLDOUT", 15)):
        for index in range(count):
            value = ((index % 15) - 7) / 7
            target = (
                "GOOD_LONG"
                if value > 0.35
                else "GOOD_SHORT" if value < -0.35 else "NO_EDGE"
            )
            rows.append(
                {
                    "schema_version": 1,
                    "checkpoint_time": (START + timedelta(minutes=offset)).isoformat(),
                    "split": split,
                    "candidate_id": "candidate-a",
                    "max_horizon_minutes": 60,
                    "features": {
                        "signal": value,
                        "train_centered": 0.0 if split == "TRAIN" else 1000.0,
                    },
                    "target_action": target,
                    "stop_distance_ticks": 1,
                    "target_distance_ticks": 2,
                    "long": {
                        "outcome": "TARGET_FIRST" if target == "GOOD_LONG" else "STOP_FIRST",
                        "net_price_ticks": "2" if target == "GOOD_LONG" else "-1",
                    },
                    "short": {
                        "outcome": "TARGET_FIRST" if target == "GOOD_SHORT" else "STOP_FIRST",
                        "net_price_ticks": (
                            None
                            if index == 14
                            else "2" if target == "GOOD_SHORT" else "-1"
                        ),
                    },
                }
            )
            offset += 1
    write_model_dataset(
        output_root=output_root,
        dataset_id="model-ready-01",
        request={
            "source": "xauusd_model_ready_barrier_dataset",
            "orders_enabled": False,
            "ml_training_performed": False,
        },
        rows=rows,
        feature_names=("signal", "train_centered"),
        quality_filter_counts={},
    )
    return output_root / "model-ready-01"
