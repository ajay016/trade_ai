"""Tests for the generation-two chronological lifecycle baseline."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.macro_data.schemas import AvailabilityBasis, MacroObservation
from trading_app.research.macro_features import SERIES_IDS
from trading_app.services.generation2_lifecycle_baseline import (
    HORIZONS,
    MARKET_FEATURES,
    run_generation2_lifecycle_baseline,
)


class Generation2LifecycleBaselineTests(TestCase):
    def test_trains_both_folds_without_opening_holdout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_dataset(root)
            # A broken prospective file proves this development command does not need it.
            (dataset / "prospective_holdout.jsonl.gz").write_bytes(b"not gzip")

            manifest_path = run_generation2_lifecycle_baseline(
                dataset=dataset,
                output_root=root / "models",
                research_id="generation2-baseline-01",
                epochs=2,
                batch_size=16,
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            self.assertEqual(set(report["folds"]), {"fold_1", "fold_2"})
            for fold in ("fold_1", "fold_2"):
                self.assertEqual(set(report["folds"][fold]), {"5", "15", "60"})
                for horizon in HORIZONS:
                    result = report["folds"][fold][str(horizon)]
                    self.assertGreater(result["train_rows"], 0)
                    self.assertGreater(result["validation_rows"], 0)
                    self.assertIn("ALWAYS_HOLD_mean_ticks_per_row", result["references"])
            self.assertFalse(report["holdout"]["opened"])
            self.assertFalse(manifest["holdout_opened"])
            self.assertTrue(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])

            with self.assertRaises(FileExistsError):
                run_generation2_lifecycle_baseline(
                    dataset=dataset,
                    output_root=root / "models",
                    research_id="generation2-baseline-01",
                    epochs=1,
                )

    def test_macro_run_is_strictly_paired_to_price_only(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_dataset(root)
            price_manifest = run_generation2_lifecycle_baseline(
                dataset=dataset,
                output_root=root / "price-models",
                research_id="price-only-01",
                epochs=2,
                batch_size=16,
            )
            macro_manifest = write_macro_snapshot(
                output_root=root / "macro",
                collection_id="macro-01",
                request={
                    "source": "test",
                    "holdout_file_opened": False,
                    "ml_training_performed": False,
                    "orders_enabled": False,
                },
                observations=_macro_observations(),
            )

            paired_manifest = run_generation2_lifecycle_baseline(
                dataset=dataset,
                macro_snapshot=macro_manifest.parent,
                paired_price_only_artifact=price_manifest.parent,
                output_root=root / "macro-models",
                research_id="macro-paired-01",
                epochs=2,
                batch_size=16,
            )
            report = json.loads(
                (paired_manifest.parent / "report.json").read_text(encoding="utf-8")
            )

            self.assertEqual(
                report["feature_context"],
                "PRICE_PLUS_POINT_IN_TIME_FRED_MACRO_M1_AND_TICK_POSITION_STATE",
            )
            self.assertEqual(report["macro_feature_build"]["row_count"], 72)
            self.assertTrue(
                report["paired_price_only_comparison"][
                    "same_dataset_folds_algorithm_and_settings"
                ]
            )
            self.assertFalse(report["holdout"]["opened"])
            self.assertFalse(
                json.loads(paired_manifest.read_text(encoding="utf-8"))["orders_enabled"]
            )

            with self.assertRaisesRegex(ValueError, "training setting differs"):
                run_generation2_lifecycle_baseline(
                    dataset=dataset,
                    macro_snapshot=macro_manifest.parent,
                    paired_price_only_artifact=price_manifest.parent,
                    output_root=root / "macro-models",
                    research_id="macro-mismatched-01",
                    epochs=3,
                    batch_size=16,
                )


def _write_dataset(root: Path) -> Path:
    dataset = root / "generation2"
    dataset.mkdir()
    feature_path = dataset / "features.jsonl.gz"
    lifecycle_path = dataset / "lifecycle_labels.jsonl.gz"
    feature_rows: list[dict[str, object]] = []
    lifecycle_rows: list[dict[str, object]] = []
    months = (
        datetime(2026, 4, 6, tzinfo=UTC),
        datetime(2026, 5, 4, tzinfo=UTC),
        datetime(2026, 6, 8, tzinfo=UTC),
    )
    for month_index, start in enumerate(months):
        for index in range(24):
            entry = start + timedelta(hours=index)
            state = entry + timedelta(minutes=5)
            hold_better = index % 2 == 1
            signal = 1.0 if hold_better else -1.0
            for checkpoint in (entry, state):
                values = {feature: 0.1 for feature in MARKET_FEATURES}
                values["return_5m"] = signal
                values["return_15m"] = signal
                values["return_60m"] = signal
                feature_rows.append(
                    {
                        "checkpoint_time": checkpoint.isoformat(),
                        "quality_state": "OK",
                        "features": values,
                    }
                )
            roles = {
                "fold_1": "TRAIN" if month_index == 0 else (
                    "VALIDATION" if month_index == 1 else "EXCLUDED"
                ),
                "fold_2": "TRAIN" if month_index < 2 else "VALIDATION",
            }
            comparison = 10.0 if hold_better else -10.0
            action = "HOLD_BETTER" if hold_better else "CLOSE_BETTER"
            lifecycle_rows.append(
                {
                    "position_id": f"{entry.isoformat()}|{index}",
                    "entry_fill_ticks": 300000.0,
                    "protective_stop_ticks": 299900.0,
                    "entry_feature_checkpoint_time": entry.isoformat(),
                    "state_feature_checkpoint_time": state.isoformat(),
                    "state_checkpoint_time": state.isoformat(),
                    "side": "LONG" if index % 4 < 2 else "SHORT",
                    "stop_candidate_id": (
                        "avg_range_60m_x1.5" if index % 3 else "avg_range_60m_x2"
                    ),
                    "elapsed_minutes": 5,
                    "unrealized_net_ticks": signal,
                    "observed_mfe_ticks": max(signal, 0.0),
                    "observed_mae_ticks": max(-signal, 0.0),
                    "distance_to_protective_stop_ticks": 100.0 + signal,
                    "labels": {
                        str(horizon): {
                            "action": action,
                            "comparison_ticks": comparison,
                            "fold_roles": roles,
                        }
                        for horizon in HORIZONS
                    },
                }
            )
    _write_gzip(feature_path, feature_rows)
    _write_gzip(lifecycle_path, lifecycle_rows)
    request = {
        "source": "xauusd_generation2_multifidelity_development_dataset",
        "feature_names": list(MARKET_FEATURES),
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
            "features": {"path": feature_path.name, "sha256": _sha256(feature_path)},
            "lifecycle_labels": {
                "path": lifecycle_path.name,
                "sha256": _sha256(lifecycle_path),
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


def _macro_observations() -> list[MacroObservation]:
    bases = {"DTWEXBGS": 100.0, "DGS2": 2.0, "DGS10": 3.0, "DFII10": 1.0}
    observations: list[MacroObservation] = []
    retrieved = datetime(2026, 4, 1, tzinfo=UTC)
    for series_id in SERIES_IDS:
        for index in range(6):
            observed = date(2026, 1, 1) + timedelta(days=index)
            available = datetime(2026, 1, 2, tzinfo=UTC) + timedelta(days=index)
            observations.append(
                MacroObservation(
                    series_id=series_id,
                    observation_date=observed,
                    value=bases[series_id] + index,
                    retrieved_at=retrieved,
                    available_at=available,
                    availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
                    revision_identity=f"{series_id}-{index}",
                    source_url="https://example.invalid",
                    vintage_date=available.date() - timedelta(days=1),
                )
            )
    return observations


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
