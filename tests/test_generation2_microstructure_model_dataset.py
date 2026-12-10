"""Tests for the paired M1, microstructure, and entry-outcome dataset."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.tick_microstructure import (
    write_tick_microstructure_dataset,
)
from trading_app.services.generation2_microstructure_model_dataset import (
    build_generation2_microstructure_model_dataset,
)


class Generation2MicrostructureModelDatasetTests(TestCase):
    def test_joins_only_complete_quality_ok_rows_without_training(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            generation = _generation_dataset(root)
            micro = _micro_dataset(root, generation)
            manifest_path = build_generation2_microstructure_model_dataset(
                generation2_dataset=generation,
                microstructure_dataset=micro,
                output_root=root / "model-ready",
                dataset_id="paired-01",
            )
            manifest = _read(manifest_path)
            report = _read(manifest_path.parent / "quality_report.json")
            with gzip.open(
                manifest_path.parent / "rows.jsonl.gz", "rt", encoding="utf-8"
            ) as handle:
                rows = [json.loads(line) for line in handle]

            self.assertEqual(manifest["rows"]["row_count"], 1)
            self.assertEqual(manifest["total_feature_count"], 2)
            self.assertEqual(rows[0]["m1_features"], {"m1_return": 0.1})
            self.assertEqual(rows[0]["microstructure_features"], {"tick_rate": 5.0})
            self.assertEqual(rows[0]["outcomes"]["best_action"], "GOOD_LONG")
            self.assertEqual(report["join_counts"]["rows_joined"], 1)
            self.assertEqual(
                report["join_counts"]["skipped_missing_quality_ok_microstructure"], 1
            )
            self.assertTrue(manifest["development_barrier_labels_opened"])
            self.assertFalse(manifest["holdout_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                build_generation2_microstructure_model_dataset(
                    generation2_dataset=generation,
                    microstructure_dataset=micro,
                    output_root=root / "model-ready",
                    dataset_id="paired-01",
                )

    def test_rejects_microstructure_bound_to_a_different_generation(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            generation = _generation_dataset(root)
            micro = _micro_dataset(root, generation, generation_hash="wrong")
            with self.assertRaisesRegex(ValueError, "different generation-two manifest"):
                build_generation2_microstructure_model_dataset(
                    generation2_dataset=generation,
                    microstructure_dataset=micro,
                    output_root=root / "model-ready",
                    dataset_id="paired-01",
                )


def _generation_dataset(root: Path) -> Path:
    dataset = root / "generation"
    dataset.mkdir()
    checkpoints = ("2026-04-06T01:00:00+00:00", "2026-04-06T01:05:00+00:00")
    feature_rows = [
        {
            "checkpoint_time": checkpoint,
            "quality_state": "OK",
            "features": {"m1_return": 0.1 + index},
            "fold_roles": {"fold_1": "TRAIN", "fold_2": "TRAIN"},
        }
        for index, checkpoint in enumerate(checkpoints)
    ]
    barrier_rows = [
        {
            "checkpoint_time": checkpoint,
            "feature_checkpoint_time": checkpoint,
            "candidate_id": "candidate-60m",
            "max_horizon_minutes": 60,
            "stop_distance_ticks": 10,
            "target_distance_ticks": 20,
            "best_action": "GOOD_LONG",
            "long": {"net_ticks": 5},
            "short": {"net_ticks": -3},
            "fold_roles": {"fold_1": "TRAIN", "fold_2": "TRAIN"},
        }
        for checkpoint in checkpoints
    ]
    features = dataset / "features.jsonl.gz"
    barriers = dataset / "barrier_labels.jsonl.gz"
    _write_gzip(features, feature_rows)
    _write_gzip(barriers, barrier_rows)
    request = {
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "protocol_manifest_sha256": "protocol-hash",
        "feature_names": ["m1_return"],
        "barrier_candidates": [{"candidate_id": "candidate-60m"}],
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request_path = dataset / "request.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    report_path = dataset / "quality_report.json"
    report_path.write_text(json.dumps({"quality": "OK"}), encoding="utf-8")
    manifest = {
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "request_sha256": _sha256(request_path),
        "quality_report_sha256": _sha256(report_path),
        "files": {
            "features": {"path": features.name, "sha256": _sha256(features)},
            "barrier_labels": {"path": barriers.name, "sha256": _sha256(barriers)},
        },
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    (dataset / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return dataset


def _micro_dataset(
    root: Path, generation: Path, *, generation_hash: str | None = None
) -> Path:
    rows = [
        {
            "checkpoint_time": "2026-04-06T01:00:00+00:00",
            "latest_allowed_tick_time_exclusive": "2026-04-06T01:00:00+00:00",
            "quality_state": "OK",
            "features": {"tick_rate": 5},
            "fold_roles": {"fold_1": "TRAIN", "fold_2": "TRAIN"},
        },
        {
            "checkpoint_time": "2026-04-06T01:05:00+00:00",
            "latest_allowed_tick_time_exclusive": "2026-04-06T01:05:00+00:00",
            "quality_state": "DEGRADED",
            "features": {"tick_rate": None},
            "fold_roles": {"fold_1": "TRAIN", "fold_2": "TRAIN"},
        },
    ]
    request = {
        "source": "xauusd_generation2_tick_microstructure_features",
        "generation2_manifest_sha256": generation_hash or _sha256(generation / "manifest.json"),
        "generation2_request_sha256": _sha256(generation / "request.json"),
        "protocol_manifest_sha256": "protocol-hash",
        "feature_names": ["tick_rate"],
        "barrier_labels_opened": False,
        "lifecycle_labels_opened": False,
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    manifest_path = write_tick_microstructure_dataset(
        output_root=root / "micro",
        dataset_id="micro-01",
        request=request,
        report={"quality_counts": {"OK": 1, "DEGRADED": 1}},
        rows=rows,
        feature_names=("tick_rate",),
    )
    return manifest_path.parent


def _write_gzip(path: Path, rows: list[dict[str, object]]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def _read(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
