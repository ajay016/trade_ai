"""Tests for chronological, purged, model-ready dataset construction."""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.barrier_labels import write_barrier_label_dataset
from trading_app.data_storage.features import write_feature_dataset
from trading_app.research.dataset_folds import (
    ChronologicalSplitConfig,
    DatasetSplit,
    assign_purged_split,
    calculate_chronological_boundaries,
)
from trading_app.services.model_dataset import build_model_dataset

START = datetime(2024, 1, 1, tzinfo=UTC)


class ChronologicalFoldTests(TestCase):
    def test_future_label_window_crossing_boundary_is_purged(self) -> None:
        boundaries = calculate_chronological_boundaries(
            START,
            START + timedelta(days=100),
            ChronologicalSplitConfig(),
        )

        safe = assign_purged_split(
            boundaries.validation_start - timedelta(hours=5),
            max_horizon_minutes=240,
            boundaries=boundaries,
        )
        crossing = assign_purged_split(
            boundaries.validation_start - timedelta(hours=3),
            max_horizon_minutes=240,
            boundaries=boundaries,
        )

        self.assertEqual(safe, DatasetSplit.TRAIN)
        self.assertIsNone(crossing)


class ModelDatasetServiceTests(TestCase):
    def test_joins_filters_and_writes_four_immutable_splits(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            features = _write_features(root)
            labels = _write_labels(root)

            manifest_path = build_model_dataset(
                feature_dataset=features,
                barrier_dataset=labels,
                output_root=root / "model-ready",
                dataset_id="model-data-01",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )

            self.assertGreater(manifest["split_counts"]["TRAIN"], 0)
            self.assertGreater(manifest["split_counts"]["VALIDATION"], 0)
            self.assertGreater(manifest["split_counts"]["TEST"], 0)
            self.assertGreater(manifest["split_counts"]["HOLDOUT"], 0)
            self.assertEqual(manifest["quality_filter_counts"]["degraded_features"], 2)
            self.assertEqual(manifest["quality_filter_counts"]["invalid_labels"], 1)
            self.assertEqual(manifest["quality_filter_counts"]["ambiguous_labels"], 1)
            self.assertFalse(request["orders_enabled"])
            self.assertFalse(request["ml_training_performed"])
            self.assertIn("UNTOUCHED", request["holdout_policy"])
            holdout = _read_split(manifest_path.parent, manifest, "HOLDOUT")
            self.assertTrue(all(row["split"] == "HOLDOUT" for row in holdout))
            with self.assertRaises(FileExistsError):
                build_model_dataset(
                    feature_dataset=features,
                    barrier_dataset=labels,
                    output_root=root / "model-ready",
                    dataset_id="model-data-01",
                )

    def test_rejects_feature_and_label_provenance_mismatch(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            features = _write_features(root)
            labels = _write_labels(root, source_dataset="different-source")

            with self.assertRaisesRegex(ValueError, "provenance differ"):
                build_model_dataset(
                    feature_dataset=features,
                    barrier_dataset=labels,
                    output_root=root / "model-ready",
                    dataset_id="bad-provenance",
                )


def _write_features(root: Path) -> Path:
    target = root / "features"
    rows = []
    for day in range(21):
        checkpoint = START + timedelta(days=day)
        rows.append(
            {
                "checkpoint_time": checkpoint.isoformat(),
                "quality_state": "DEGRADED" if day == 2 else "OK",
                "missing_feature_reasons": ({"test": 1} if day == 2 else {}),
                "features": {"close_price": 2300 + day, "return_5m": day / 100},
            }
        )
    write_feature_dataset(
        output_root=target,
        dataset_id="features-01",
        request=_request("features-01", "shared-source"),
        rows=rows,
        feature_names=("close_price", "return_5m"),
    )
    return target / "features-01"


def _write_labels(root: Path, *, source_dataset: str = "shared-source") -> Path:
    target = root / "labels"
    rows = []
    for day in range(21):
        for candidate in ("candidate-a", "candidate-b"):
            censor = "ENTRY_MISSING" if day == 3 and candidate == "candidate-a" else "COMPLETE"
            action = "AMBIGUOUS" if day == 4 and candidate == "candidate-a" else "GOOD_LONG"
            rows.append(
                {
                    "checkpoint_time": (START + timedelta(days=day)).isoformat(),
                    "candidate_id": candidate,
                    "max_horizon_minutes": 60 if candidate == "candidate-a" else 240,
                    "censor_reason": censor,
                    "best_action": "DATA_INVALID" if censor != "COMPLETE" else action,
                    "stop_distance_ticks": 10,
                    "target_distance_ticks": 15,
                    "long": {"outcome": "TARGET_FIRST"},
                    "short": {"outcome": "STOP_FIRST"},
                }
            )
    write_barrier_label_dataset(
        output_root=target,
        dataset_id="labels-01",
        request=_request("labels-01", source_dataset),
        rows=rows,
    )
    return target / "labels-01"


def _request(dataset_id: str, source_dataset: str) -> dict[str, object]:
    return {
        "dataset_id": dataset_id,
        "source_dataset": source_dataset,
        "source_request_sha256": "request-hash",
        "source_chunk_manifest_sha256": {"chunk": "chunk-hash"},
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
    }


def _read_split(
    dataset: Path,
    manifest: dict[str, object],
    split: str,
) -> list[dict[str, object]]:
    file_record = manifest["files"][split]  # type: ignore[index]
    with gzip.open(dataset / file_record["path"], "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]

