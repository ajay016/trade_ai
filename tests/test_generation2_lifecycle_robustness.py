"""Tests for frozen generation-two position/day robustness auditing."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.services.generation2_lifecycle_baseline import (
    run_generation2_lifecycle_baseline,
)
from trading_app.services.generation2_lifecycle_robustness import (
    run_generation2_lifecycle_robustness,
)
from tests.test_generation2_lifecycle_baseline import (
    _macro_observations,
    _write_dataset,
)


class Generation2LifecycleRobustnessTests(TestCase):
    def test_scores_one_frozen_decision_per_validation_position(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_dataset(root)
            macro_snapshot = write_macro_snapshot(
                output_root=root / "macro",
                collection_id="macro-01",
                request={
                    "source": "test",
                    "holdout_file_opened": False,
                    "ml_training_performed": False,
                    "orders_enabled": False,
                },
                observations=_macro_observations(),
            ).parent
            price = run_generation2_lifecycle_baseline(
                dataset=dataset,
                output_root=root / "price-models",
                research_id="price-01",
                epochs=2,
                batch_size=16,
            ).parent
            macro = run_generation2_lifecycle_baseline(
                dataset=dataset,
                macro_snapshot=macro_snapshot,
                paired_price_only_artifact=price,
                output_root=root / "macro-models",
                research_id="macro-model-01",
                epochs=2,
                batch_size=16,
            ).parent

            manifest_path = run_generation2_lifecycle_robustness(
                dataset=dataset,
                price_only_artifact=price,
                macro_artifact=macro,
                macro_snapshot=macro_snapshot,
                output_root=root / "audits",
                audit_id="robustness-01",
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            self.assertEqual(report["paired_position_count"], 48)
            self.assertEqual(report["selection"]["positions_scored"], 48)
            self.assertEqual(set(report["price_plus_macro"]["by_month"]), {"2026-05", "2026-06"})
            self.assertEqual(
                report["price_plus_macro"]["without_partial_july"]["position_count"],
                48,
            )
            self.assertFalse(report["holdout_opened"])
            self.assertFalse(report["ml_training_performed"])
            self.assertEqual(
                manifest["source"],
                "xauusd_generation2_lifecycle_60m_robustness_audit",
            )
            with self.assertRaises(FileExistsError):
                run_generation2_lifecycle_robustness(
                    dataset=dataset,
                    price_only_artifact=price,
                    macro_artifact=macro,
                    macro_snapshot=macro_snapshot,
                    output_root=root / "audits",
                    audit_id="robustness-01",
                )
