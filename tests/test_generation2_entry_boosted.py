"""Tests for the fixed paired generation-two boosted entry model."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.services.generation2_entry_baseline import (
    run_generation2_entry_baseline,
)
from trading_app.services.generation2_entry_boosted import (
    EntryBoostedConfig,
    run_generation2_entry_boosted,
)
from tests.test_generation2_entry_baseline import CANDIDATES, _write_entry_dataset


class Generation2EntryBoostedTests(TestCase):
    def test_pairs_fixed_tree_with_logistic_and_never_opens_holdout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_entry_dataset(root)
            logistic = run_generation2_entry_baseline(
                dataset=dataset,
                output_root=root / "logistic",
                research_id="logistic-01",
                epochs=2,
                batch_size=16,
            ).parent

            manifest_path = run_generation2_entry_boosted(
                dataset=dataset,
                logistic_artifact=logistic,
                output_root=root / "boosted",
                research_id="boosted-01",
                config=EntryBoostedConfig(
                    max_leaf_nodes=3,
                    max_iter=10,
                    min_samples_leaf=5,
                ),
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            self.assertEqual(report["candidate_ids"], list(CANDIDATES))
            for fold in ("fold_1", "fold_2"):
                for candidate in CANDIDATES:
                    result = report["folds"][fold][candidate]
                    self.assertIn("tree_minus_logistic_ticks_per_row", result)
                    self.assertIn("NO_TRADE_mean_ticks_per_row", result["references"])
            self.assertFalse(report["holdout"]["opened"])
            self.assertTrue(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            self.assertEqual(
                report["fixed_tree_configuration"]["max_leaf_nodes"], 3
            )
            with self.assertRaises(FileExistsError):
                run_generation2_entry_boosted(
                    dataset=dataset,
                    logistic_artifact=logistic,
                    output_root=root / "boosted",
                    research_id="boosted-01",
                    config=EntryBoostedConfig(max_leaf_nodes=3),
                )
