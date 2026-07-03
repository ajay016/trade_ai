"""Tests for point-in-time macro checkpoint feature construction."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.data_storage.position_lifecycle import write_position_lifecycle_dataset
from trading_app.macro_data.schemas import AvailabilityBasis, MacroObservation
from trading_app.research.macro_features import (
    MACRO_FEATURE_NAMES,
    MacroFeatureStats,
    SERIES_IDS,
    generate_macro_feature_rows,
)
from trading_app.research.position_lifecycle import LifecycleBuildStats
from trading_app.services.macro_asof_audit import run_macro_asof_audit
from trading_app.services.macro_feature_dataset import build_macro_feature_dataset


class MacroFeatureRowTests(TestCase):
    def test_uses_only_versions_available_at_each_checkpoint(self) -> None:
        observations = _observations(include_revision=True)
        stats = MacroFeatureStats()
        rows = list(
            generate_macro_feature_rows(
                observations=observations,
                checkpoints_by_split={
                    "TRAIN": [datetime(2026, 1, 8, tzinfo=UTC)],
                    "VALIDATION": [datetime(2026, 1, 10, tzinfo=UTC)],
                    "TEST": [datetime(2026, 1, 11, tzinfo=UTC)],
                },
                stats=stats,
            )
        )

        self.assertEqual(len(rows), 3)
        self.assertEqual(tuple(rows[0]["features"]), MACRO_FEATURE_NAMES)
        self.assertEqual(rows[0]["features"]["dtwexbgs_level"], 105.0)
        self.assertEqual(rows[1]["features"]["dtwexbgs_level"], 150.0)
        self.assertEqual(rows[0]["features"]["dgs10_change_5_releases"], 5.0)
        self.assertEqual(rows[0]["features"]["treasury_10y_2y_slope"], 1.0)
        self.assertEqual(stats.counts["rows_written"], 3)


class MacroFeatureDatasetServiceTests(TestCase):
    def test_builds_hash_bound_splits_without_holdout_or_training(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            macro_manifest = write_macro_snapshot(
                output_root=root / "macro",
                collection_id="macro-source-01",
                request={
                    "source": "test",
                    "holdout_file_opened": False,
                    "ml_training_performed": False,
                    "orders_enabled": False,
                },
                observations=_observations(include_revision=True),
            )
            lifecycle = _write_lifecycle(root)
            audit = run_macro_asof_audit(
                macro_snapshot=macro_manifest.parent,
                lifecycle_dataset=lifecycle,
                output_root=root / "audits",
                audit_id="macro-audit-01",
            )

            manifest_path = build_macro_feature_dataset(
                macro_snapshot=macro_manifest.parent,
                lifecycle_dataset=lifecycle,
                asof_audit=audit,
                output_root=root / "features",
                dataset_id="macro-features-01",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            quality = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(encoding="utf-8")
            )
            with gzip.open(manifest_path.parent / "train.jsonl.gz", "rt", encoding="utf-8") as handle:
                train_row = json.loads(next(handle))

            self.assertEqual(manifest["split_counts"], {"TEST": 1, "TRAIN": 1, "VALIDATION": 1})
            self.assertEqual(len(manifest["feature_names"]), 18)
            self.assertEqual(train_row["split"], "TRAIN")
            self.assertFalse(manifest["holdout_file_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertEqual(quality["build_counts"]["rows_written"], 3)
            with self.assertRaises(FileExistsError):
                build_macro_feature_dataset(
                    macro_snapshot=macro_manifest.parent,
                    lifecycle_dataset=lifecycle,
                    asof_audit=audit,
                    output_root=root / "features",
                    dataset_id="macro-features-01",
                )


def _observations(*, include_revision: bool) -> list[MacroObservation]:
    bases = {"DTWEXBGS": 100.0, "DGS2": 2.0, "DGS10": 3.0, "DFII10": 1.0}
    retrieved = datetime(2026, 1, 12, tzinfo=UTC)
    observations = []
    for series_id in SERIES_IDS:
        for index in range(6):
            observation_date = date(2026, 1, 1) + timedelta(days=index)
            available_at = datetime(2026, 1, 2, tzinfo=UTC) + timedelta(days=index)
            observations.append(
                MacroObservation(
                    series_id=series_id,
                    observation_date=observation_date,
                    value=bases[series_id] + index,
                    retrieved_at=retrieved,
                    available_at=available_at,
                    availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
                    revision_identity=f"{series_id}-{index}-initial",
                    source_url="https://example.invalid",
                    vintage_date=available_at.date() - timedelta(days=1),
                )
            )
    if include_revision:
        observations.append(
            MacroObservation(
                series_id="DTWEXBGS",
                observation_date=date(2026, 1, 6),
                value=150.0,
                retrieved_at=retrieved,
                available_at=datetime(2026, 1, 9, tzinfo=UTC),
                availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
                revision_identity="DTWEXBGS-5-revised",
                source_url="https://example.invalid",
                vintage_date=date(2026, 1, 8),
            )
        )
    return observations


def _write_lifecycle(root: Path) -> Path:
    checkpoints = {
        "TRAIN": datetime(2026, 1, 8, tzinfo=UTC),
        "VALIDATION": datetime(2026, 1, 10, tzinfo=UTC),
        "TEST": datetime(2026, 1, 11, tzinfo=UTC),
    }
    rows = [
        {
            "split": split,
            "state_checkpoint_time": checkpoint.isoformat(),
            "side": "LONG",
            "stop_candidate_id": "stop-a",
        }
        for split, checkpoint in checkpoints.items()
    ]
    manifest = write_position_lifecycle_dataset(
        output_root=root / "lifecycle",
        dataset_id="lifecycle-01",
        request={
            "source": "test",
            "holdout_file_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        },
        rows=rows,
        stats=LifecycleBuildStats(),
    )
    return manifest.parent
