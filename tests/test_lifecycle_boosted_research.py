"""Tests for the controlled nonlinear lifecycle model and HOLDOUT isolation."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_lifecycle_logistic_research import (
    _write_feature_dataset,
    _write_lifecycle_dataset,
    _write_macro_feature_dataset,
)
from trading_app.services.lifecycle_boosted_research import (
    BoostedTreeConfig,
    run_lifecycle_boosted_research,
)
from trading_app.services.lifecycle_logistic_research import (
    run_lifecycle_logistic_research,
)


class LifecycleBoostedResearchTests(TestCase):
    def test_selects_on_validation_compares_references_and_never_opens_holdout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            features = _write_feature_dataset(root)
            lifecycle = _write_lifecycle_dataset(root, features)
            macro = _write_macro_feature_dataset(root)
            # A corrupt sentinel proves the implementation never needs HOLDOUT.
            (lifecycle / "holdout.jsonl.gz").write_bytes(b"must never be opened")
            price = run_lifecycle_logistic_research(
                lifecycle_dataset=lifecycle,
                output_root=root / "price",
                research_id="price-01",
                l2_strengths=(0.001,),
                confidence_thresholds=(0.5,),
                epochs=1,
                batch_size=16,
            )
            macro_model = run_lifecycle_logistic_research(
                lifecycle_dataset=lifecycle,
                macro_feature_dataset=macro,
                paired_price_only_artifact=price.parent,
                output_root=root / "macro",
                research_id="macro-01",
                l2_strengths=(0.001,),
                confidence_thresholds=(0.5,),
                epochs=1,
                batch_size=16,
            )

            manifest_path = run_lifecycle_boosted_research(
                lifecycle_dataset=lifecycle,
                macro_feature_dataset=macro,
                price_logistic_artifact=price.parent,
                macro_logistic_artifact=macro_model.parent,
                output_root=root / "boosted",
                research_id="boosted-01",
                tree_configs=(
                    BoostedTreeConfig(
                        max_leaf_nodes=3,
                        max_iter=10,
                        min_samples_leaf=5,
                    ),
                ),
                confidence_thresholds=(0.5,),
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )

            self.assertFalse(manifest["holdout_file_opened"])
            self.assertTrue(manifest["ml_training_performed"])
            self.assertFalse(report["holdout"]["file_opened"])
            self.assertFalse(
                report["promotion_gate"]["automatic_promotion_allowed"]
            )
            self.assertEqual(set(report["horizons"]), {"5", "15", "60"})
            self.assertIn("models", manifest["files"])
            with self.assertRaises(FileExistsError):
                run_lifecycle_boosted_research(
                    lifecycle_dataset=lifecycle,
                    macro_feature_dataset=macro,
                    price_logistic_artifact=price.parent,
                    macro_logistic_artifact=macro_model.parent,
                    output_root=root / "boosted",
                    research_id="boosted-01",
                    tree_configs=(BoostedTreeConfig(max_leaf_nodes=3),),
                )
