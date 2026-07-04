"""Tests for generation-two tick-accurate entry screening."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.services.generation2_entry_baseline import (
    run_generation2_entry_baseline,
)
from trading_app.services.generation2_lifecycle_baseline import MARKET_FEATURES

CANDIDATES = ("candidate_60m", "candidate_240m")


class Generation2EntryBaselineTests(TestCase):
    def test_trains_each_fold_candidate_and_keeps_holdout_closed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_entry_dataset(root)

            manifest_path = run_generation2_entry_baseline(
                dataset=dataset,
                output_root=root / "models",
                research_id="entry-01",
                epochs=2,
                batch_size=16,
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            self.assertEqual(report["candidate_ids"], list(CANDIDATES))
            for fold in ("fold_1", "fold_2"):
                self.assertEqual(set(report["folds"][fold]), set(CANDIDATES))
                for candidate in CANDIDATES:
                    result = report["folds"][fold][candidate]
                    self.assertGreater(result["train_rows"], 0)
                    self.assertGreater(result["validation_rows"], 0)
                    self.assertIn("NO_TRADE_mean_ticks_per_row", result["references"])
            self.assertFalse(report["holdout"]["opened"])
            self.assertTrue(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_generation2_entry_baseline(
                    dataset=dataset,
                    output_root=root / "models",
                    research_id="entry-01",
                    epochs=1,
                )


def _write_entry_dataset(root: Path) -> Path:
    dataset = root / "generation2"
    dataset.mkdir()
    features_path = dataset / "features.jsonl.gz"
    barriers_path = dataset / "barrier_labels.jsonl.gz"
    feature_rows: list[dict[str, object]] = []
    barrier_rows: list[dict[str, object]] = []
    months = (
        datetime(2026, 4, 6, tzinfo=UTC),
        datetime(2026, 5, 4, tzinfo=UTC),
        datetime(2026, 6, 8, tzinfo=UTC),
    )
    for month_index, start in enumerate(months):
        for index in range(30):
            checkpoint = start + timedelta(minutes=index * 5)
            action_index = index % 3
            values = {name: 0.1 for name in MARKET_FEATURES}
            values["return_5m"] = float(action_index - 1)
            values["return_15m"] = float(action_index - 1)
            feature_rows.append(
                {
                    "checkpoint_time": checkpoint.isoformat(),
                    "quality_state": "OK",
                    "features": values,
                }
            )
            roles = {
                "fold_1": (
                    "TRAIN" if month_index == 0 else (
                        "VALIDATION" if month_index == 1 else "EXCLUDED"
                    )
                ),
                "fold_2": "TRAIN" if month_index < 2 else "VALIDATION",
            }
            for candidate in CANDIDATES:
                long_ticks, short_ticks, best = (
                    (20.0, -10.0, "GOOD_LONG")
                    if action_index == 0
                    else (-10.0, 20.0, "GOOD_SHORT")
                    if action_index == 1
                    else (-10.0, -12.0, "NO_EDGE")
                )
                barrier_rows.append(
                    {
                        "checkpoint_time": checkpoint.isoformat(),
                        "feature_checkpoint_time": checkpoint.isoformat(),
                        "candidate_id": candidate,
                        "best_action": best,
                        "long": {"net_ticks": long_ticks},
                        "short": {"net_ticks": short_ticks},
                        "fold_roles": roles,
                    }
                )
    _write_gzip(features_path, feature_rows)
    _write_gzip(barriers_path, barrier_rows)
    request = {
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "feature_names": list(MARKET_FEATURES),
        "barrier_candidates": [
            {"candidate_id": candidate} for candidate in CANDIDATES
        ],
        "holdout_opened": False,
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    request_path = dataset / "request.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    manifest = {
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "request_sha256": _sha256(request_path),
        "files": {
            "features": {"path": features_path.name, "sha256": _sha256(features_path)},
            "barrier_labels": {
                "path": barriers_path.name,
                "sha256": _sha256(barriers_path),
            },
        },
        "holdout_opened": False,
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    (dataset / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return dataset


def _write_gzip(path: Path, rows: list[dict[str, object]]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
