"""Tests for repeated, executable-side position-lifecycle research rows."""

from __future__ import annotations

import gzip
import json
from array import array
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.position_lifecycle import (
    write_position_lifecycle_dataset,
)
from trading_app.research.features import M1FeatureSeries
from trading_app.research.position_lifecycle import (
    FeatureCheckpoint,
    LifecycleBuildStats,
    generate_position_lifecycle_rows,
)

BASE = datetime(2025, 1, 1, tzinfo=UTC)
BASE_EPOCH = int(BASE.timestamp())


class PositionLifecycleRowTests(TestCase):
    def test_long_holds_rising_path_and_short_closes_before_stop(self) -> None:
        stats = LifecycleBuildStats()
        rows = list(
            generate_position_lifecycle_rows(
                _series(),
                feature_checkpoints=_features(),
                protocol=_protocol(),
                boundaries=_boundaries(),
                stats=stats,
            )
        )
        long_state = next(
            row for row in rows if row["side"] == "LONG" and row["elapsed_minutes"] == 5
        )
        short_state = next(
            row for row in rows if row["side"] == "SHORT" and row["elapsed_minutes"] == 5
        )

        self.assertEqual(long_state["labels"]["5"]["action"], "HOLD_BETTER")
        self.assertEqual(short_state["labels"]["5"]["action"], "CLOSE_BETTER")
        self.assertEqual(
            short_state["labels"]["5"]["hold_exit_reason"], "PROTECTIVE_STOP"
        )
        self.assertGreater(long_state["observed_mfe_ticks"], 0)
        self.assertFalse(long_state["orders_enabled"])
        self.assertFalse(long_state["ml_training_performed"])

    def test_label_crossing_split_is_censored_and_position_does_not_cross(self) -> None:
        stats = LifecycleBuildStats()
        boundaries = _boundaries()
        boundaries["validation_start"] = BASE_EPOCH + 8 * 60
        rows = list(
            generate_position_lifecycle_rows(
                _series(),
                feature_checkpoints=_features(),
                protocol=_protocol(sides=("LONG",)),
                boundaries=boundaries,
                stats=stats,
            )
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["elapsed_minutes"], 5)
        self.assertEqual(rows[0]["labels"]["5"]["action"], "CENSORED")
        self.assertEqual(
            rows[0]["labels"]["5"]["censor_reason"], "CROSSES_SPLIT_BOUNDARY"
        )

    def test_writes_hash_verified_quality_and_split_files_once(self) -> None:
        with TemporaryDirectory() as name:
            stats = LifecycleBuildStats()
            rows = generate_position_lifecycle_rows(
                _series(),
                feature_checkpoints=_features(),
                protocol=_protocol(),
                boundaries=_boundaries(),
                stats=stats,
            )
            manifest_path = write_position_lifecycle_dataset(
                output_root=Path(name),
                dataset_id="lifecycle-test-01",
                request={
                    "source": "test",
                    "orders_enabled": False,
                    "ml_training_performed": False,
                    "holdout_file_opened": False,
                },
                rows=rows,
                stats=stats,
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            quality = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(encoding="utf-8")
            )
            train_path = manifest_path.parent / manifest["files"]["TRAIN"]["path"]
            with gzip.open(train_path, "rt", encoding="utf-8") as handle:
                saved = [json.loads(line) for line in handle]

            self.assertEqual(manifest["row_count"], len(saved))
            self.assertEqual(manifest["split_counts"], {"TRAIN": len(saved)})
            self.assertTrue(quality["label_counts"])
            self.assertFalse(manifest["holdout_file_opened"])
            with self.assertRaises(FileExistsError):
                write_position_lifecycle_dataset(
                    output_root=Path(name),
                    dataset_id="lifecycle-test-01",
                    request={},
                    rows=(),
                    stats=LifecycleBuildStats(),
                )


def _series() -> M1FeatureSeries:
    offsets = list(range(-1, 21))
    opens = [99 if offset == -1 else 100 + offset for offset in offsets]
    closes = [100 if offset == -1 else 101 + offset for offset in offsets]
    return M1FeatureSeries(
        canonical_symbol="XAUUSD",
        broker_symbol="XAUUSD",
        tick_size=Decimal("1"),
        point=Decimal("1"),
        times=array("q", [BASE_EPOCH + offset * 60 for offset in offsets]),
        opens=array("q", opens),
        highs=array("q", [value + 1 for value in closes]),
        lows=array("q", [value - 1 for value in opens]),
        closes=array("q", closes),
        spread_points=array("q", [0] * len(offsets)),
        tick_volumes=array("q", [100] * len(offsets)),
    )


def _features() -> dict[int, FeatureCheckpoint]:
    return {
        BASE_EPOCH + minute * 60: FeatureCheckpoint(
            timestamp=BASE_EPOCH + minute * 60,
            quality_state="OK",
            close_price=100.0 + minute,
            average_range_60m=0.05,
        )
        for minute in (0, 5, 10, 15)
    }


def _protocol(*, sides: tuple[str, ...] = ("LONG", "SHORT")) -> dict[str, object]:
    return {
        "holdout_start": (BASE + timedelta(days=3)).isoformat(),
        "entry_cohort": {
            "interval_minutes": 60,
            "sides": list(sides),
        },
        "position_state": {
            "decision_interval_minutes": 5,
            "maximum_holding_minutes": 20,
            "protective_stop_candidates": [
                {
                    "candidate_id": "avg_range_60m_x2",
                    "range_multiplier": 2.0,
                }
            ],
        },
        "label_specification": {
            "utility_horizons_minutes": [5],
            "indifference_margin_ticks": 1,
        },
        "cost_assumptions": {
            "point": "1",
            "tick_size": "1",
            "tick_value_per_lot": "1",
            "slippage_points_per_side": "0",
            "commission_per_lot_per_side": "0",
        },
    }


def _boundaries() -> dict[str, int]:
    return {
        "validation_start": BASE_EPOCH + 24 * 60 * 60,
        "test_start": BASE_EPOCH + 48 * 60 * 60,
        "holdout_start": BASE_EPOCH + 72 * 60 * 60,
    }
