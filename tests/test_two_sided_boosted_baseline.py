"""Tests for the bounded nonlinear two-sided comparison."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from test_two_sided_linear_baseline import _write_source_dataset
from trading_app.research.two_sided_boosted import (
    BoostedConfig,
    predict_two_sided_boosted,
    train_boosted_side_model,
)
from trading_app.services.two_sided_boosted_baseline import (
    run_two_sided_boosted_baseline,
)
from trading_app.services.two_sided_linear_baseline import (
    run_two_sided_linear_baseline,
)


class TwoSidedBoostedModelTests(TestCase):
    def test_config_rejects_unbounded_or_invalid_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be positive"):
            BoostedConfig(max_iter=0)

    def test_learns_independent_nonlinear_side_forecasts(self) -> None:
        values = np.linspace(-3, 3, 600, dtype=np.float64).reshape(-1, 1)
        outer = np.abs(values[:, 0]) > 1.5
        long_ticks = np.where(outer, 12.0, -6.0)
        short_ticks = np.where(outer, -6.0, 12.0)
        config = BoostedConfig(max_iter=40, max_leaf_nodes=7, min_samples_leaf=10)
        long_model = train_boosted_side_model(values, long_ticks, config=config)
        short_model = train_boosted_side_model(values, short_ticks, config=config)
        predictions = predict_two_sided_boosted(long_model, short_model, values)
        self.assertGreater(predictions.long_expected_net[0], 0)
        self.assertLess(predictions.short_expected_net[0], 0)
        self.assertGreater(predictions.short_expected_net[len(values) // 2], 0)
        self.assertGreater(predictions.long_positive_probability[0], 0.5)
        self.assertGreater(
            predictions.short_positive_probability[len(values) // 2], 0.5
        )


class TwoSidedBoostedServiceTests(TestCase):
    def test_compares_to_linear_without_reselection_or_prospective_access(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_source_dataset(root)
            linear_manifest = run_two_sided_linear_baseline(
                dataset=dataset,
                output_root=root / "linear",
                research_id="linear-01",
                minimum_edges=(0.0,),
                probability_thresholds=(0.5,),
                direction_margins=(0.0,),
                uncertainty_fractions=(0.0,),
            )
            manifest_path = run_two_sided_boosted_baseline(
                dataset=dataset,
                linear_artifact=linear_manifest.parent,
                output_root=root / "boosted",
                research_id="boosted-01",
                config=BoostedConfig(
                    max_iter=20,
                    max_leaf_nodes=3,
                    min_samples_leaf=5,
                ),
                minimum_edges=(0.0,),
                probability_thresholds=(0.5,),
                direction_margins=(0.0,),
                uncertainty_fractions=(0.0,),
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(report["selection"]["fold"], "fold_1")
            self.assertEqual(report["confirmation"]["fold"], "fold_2")
            self.assertFalse(report["confirmation"]["policy_reselected"])
            self.assertFalse(report["model_hyperparameter_search_performed"])
            self.assertEqual(report["linear_reference"]["research_id"], "linear-01")
            self.assertGreater(
                report["confirmation"]["metrics"]["utility_mean_ticks_per_row"], 0
            )
            self.assertFalse(manifest["prospective_outcomes_opened"])
            self.assertTrue(manifest["ml_training_performed"])
            self.assertFalse(manifest["pnl_calculated"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_two_sided_boosted_baseline(
                    dataset=dataset,
                    linear_artifact=linear_manifest.parent,
                    output_root=root / "boosted",
                    research_id="boosted-01",
                    config=BoostedConfig(
                        max_iter=5,
                        max_leaf_nodes=3,
                        min_samples_leaf=5,
                    ),
                    minimum_edges=(0.0,),
                    probability_thresholds=(0.5,),
                    direction_margins=(0.0,),
                    uncertainty_fractions=(0.0,),
                )
