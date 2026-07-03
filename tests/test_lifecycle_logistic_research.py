"""Tests for lifecycle HOLD/CLOSE logistic research and HOLDOUT isolation."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.position_lifecycle import write_position_lifecycle_dataset
from trading_app.data_storage.macro_features import write_macro_feature_dataset
from trading_app.research.macro_features import MACRO_FEATURE_NAMES, MacroFeatureStats
from trading_app.research.position_lifecycle import LifecycleBuildStats
from trading_app.services.lifecycle_logistic_research import (
    HORIZONS,
    MARKET_FEATURES,
    run_lifecycle_logistic_research,
)

START = datetime(2025, 1, 1, tzinfo=UTC)


class LifecycleLogisticResearchTests(TestCase):
    def test_trains_three_horizons_and_never_opens_holdout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            features = _write_feature_dataset(root)
            lifecycle = _write_lifecycle_dataset(root, features)
            # No HOLDOUT lifecycle file is needed or opened by this research.
            (lifecycle / "holdout.jsonl.gz").write_bytes(b"deliberately invalid")

            manifest_path = run_lifecycle_logistic_research(
                lifecycle_dataset=lifecycle,
                output_root=root / "models",
                research_id="lifecycle-logistic-01",
                l2_strengths=(0.001,),
                confidence_thresholds=(0.5, 0.6),
                epochs=2,
                batch_size=16,
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            self.assertEqual(set(report["horizons"]), {"5", "15", "60"})
            self.assertFalse(report["holdout"]["file_opened"])
            self.assertFalse(manifest["holdout_file_opened"])
            self.assertTrue(manifest["ml_training_performed"])
            for horizon in HORIZONS:
                selected = report["horizons"][str(horizon)]["selected"]
                self.assertIn("incremental_utility_mean_ticks_per_noncensored_row", selected["test"])
                self.assertIn("by_side", selected["test"])
            with self.assertRaises(FileExistsError):
                run_lifecycle_logistic_research(
                    lifecycle_dataset=lifecycle,
                    output_root=root / "models",
                    research_id="lifecycle-logistic-01",
                    l2_strengths=(0.001,),
                    confidence_thresholds=(0.5,),
                    epochs=1,
                )

    def test_paired_macro_model_changes_only_the_feature_context(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            features = _write_feature_dataset(root)
            lifecycle = _write_lifecycle_dataset(root, features)
            macro = _write_macro_feature_dataset(root)
            price_manifest = run_lifecycle_logistic_research(
                lifecycle_dataset=lifecycle,
                output_root=root / "price-models",
                research_id="price-only-01",
                l2_strengths=(0.001,),
                confidence_thresholds=(0.5,),
                epochs=2,
                batch_size=16,
            )

            macro_manifest = run_lifecycle_logistic_research(
                lifecycle_dataset=lifecycle,
                macro_feature_dataset=macro,
                paired_price_only_artifact=price_manifest.parent,
                output_root=root / "macro-models",
                research_id="price-macro-01",
                l2_strengths=(0.001,),
                confidence_thresholds=(0.5,),
                epochs=2,
                batch_size=16,
            )
            report = json.loads(
                (macro_manifest.parent / "report.json").read_text(encoding="utf-8")
            )

            self.assertEqual(report["feature_context"], "PRICE_PLUS_POINT_IN_TIME_FRED_MACRO")
            self.assertEqual(report["feature_count"], len(report["feature_names"]))
            self.assertEqual(
                len(report["feature_names"]),
                len(json.loads((price_manifest.parent / "report.json").read_text())["feature_names"])
                + len(MACRO_FEATURE_NAMES),
            )
            self.assertTrue(
                report["paired_price_only_comparison"][
                    "same_labels_splits_algorithm_and_search_grid"
                ]
            )
            self.assertFalse(report["holdout"]["file_opened"])
            with self.assertRaisesRegex(ValueError, "training setting differs"):
                run_lifecycle_logistic_research(
                    lifecycle_dataset=lifecycle,
                    macro_feature_dataset=macro,
                    paired_price_only_artifact=price_manifest.parent,
                    output_root=root / "macro-models",
                    research_id="mismatched-settings-01",
                    l2_strengths=(0.01,),
                    confidence_thresholds=(0.5,),
                    epochs=2,
                    batch_size=16,
                )


def _write_feature_dataset(root: Path) -> Path:
    dataset = root / "features"
    dataset.mkdir()
    path = dataset / "features.jsonl.gz"
    rows = []
    for index in range(180):
        checkpoint = START + timedelta(minutes=index * 5)
        signal = 1.0 if index % 2 else -1.0
        values = {name: 0.1 for name in MARKET_FEATURES}
        values["return_5m"] = signal
        values["return_15m"] = signal
        values["return_60m"] = signal
        rows.append(
            {
                "checkpoint_time": checkpoint.isoformat(),
                "quality_state": "OK",
                "features": values,
            }
        )
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    (dataset / "manifest.json").write_text(
        json.dumps(
            {
                "source": "xauusd_m1_checkpoint_features",
                "feature_names": list(MARKET_FEATURES),
                "files": {
                    "features": {"path": path.name, "sha256": _sha256(path)}
                },
            }
        ),
        encoding="utf-8",
    )
    return dataset


def _write_lifecycle_dataset(root: Path, features: Path) -> Path:
    stats = LifecycleBuildStats()
    rows = []
    index = 0
    for split in ("TRAIN", "VALIDATION", "TEST"):
        for local in range(40):
            checkpoint = START + timedelta(minutes=index * 5)
            hold = local % 2 == 1
            action = "HOLD_BETTER" if hold else "CLOSE_BETTER"
            comparison = 10.0 if hold else -10.0
            labels = {
                str(horizon): {
                    "action": action,
                    "horizon_minutes": horizon,
                    "close_now_net_ticks": 0.0,
                    "hold_net_ticks": comparison,
                    "comparison_ticks": comparison,
                    "hold_exit_reason": "FIXED_HORIZON_CLOSE",
                    "censor_reason": None,
                }
                for horizon in HORIZONS
            }
            rows.append(
                {
                    "split": split,
                    "state_checkpoint_time": checkpoint.isoformat(),
                    "entry_feature_checkpoint_time": checkpoint.isoformat(),
                    "state_feature_checkpoint_time": checkpoint.isoformat(),
                    "side": "LONG" if local % 4 < 2 else "SHORT",
                    "stop_candidate_id": "stop-a" if local % 3 else "stop-b",
                    "elapsed_minutes": 5 + local,
                    "stop_distance_ticks": 10,
                    "unrealized_net_ticks": comparison / 2,
                    "progress_since_entry_ticks": comparison / 2,
                    "observed_mfe_ticks": max(comparison, 0),
                    "observed_mae_ticks": max(-comparison, 0),
                    "distance_to_protective_stop_ticks": 5,
                    "labels": labels,
                }
            )
            index += 1
    output = root / "lifecycle"
    manifest_path = write_position_lifecycle_dataset(
        output_root=output,
        dataset_id="lifecycle-source-01",
        request={
            "source": "xauusd_position_lifecycle_dataset",
            "source_feature_dataset": str(features),
            "source_feature_manifest_sha256": _sha256(features / "manifest.json"),
            "holdout_start": (START + timedelta(days=2)).isoformat(),
            "holdout_file_opened": False,
            "orders_enabled": False,
            "ml_training_performed": False,
        },
        rows=rows,
        stats=stats,
    )
    return manifest_path.parent


def _write_macro_feature_dataset(root: Path) -> Path:
    rows = []
    index = 0
    for split in ("TRAIN", "VALIDATION", "TEST"):
        for local in range(40):
            checkpoint = START + timedelta(minutes=index * 5)
            values = {name: 0.1 for name in MACRO_FEATURE_NAMES}
            values["dgs10_change_1_release"] = 1.0 if local % 2 else -1.0
            rows.append(
                {
                    "checkpoint_time": checkpoint.isoformat(),
                    "split": split,
                    "features": values,
                    "source_observations": {},
                }
            )
            index += 1
    stats = MacroFeatureStats()
    stats.counts["rows_written"] = len(rows)
    for split in ("TRAIN", "VALIDATION", "TEST"):
        stats.counts[f"rows_written:{split}"] = 40
    manifest = write_macro_feature_dataset(
        output_root=root / "macro-features",
        dataset_id="macro-features-01",
        request={
            "source": "test",
            "holdout_file_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        },
        rows=rows,
        feature_names=MACRO_FEATURE_NAMES,
        stats=stats,
    )
    return manifest.parent


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
