"""Tests for shared M1 path targets and their pre-training quality artifact."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.hybrid_ablation_targets import (
    iter_verified_hybrid_ablation_targets,
    load_hybrid_ablation_target_dataset,
    write_hybrid_ablation_target_dataset,
)
from trading_app.research.hybrid_ablation_targets import (
    HybridTargetStats,
    generate_hybrid_ablation_target_rows,
)
from trading_app.schemas import CanonicalSymbol, MarketBar


class HybridAblationTargetTests(TestCase):
    def test_builds_independent_long_and_short_targets_from_same_path(self) -> None:
        checkpoint = datetime(2025, 3, 3, 12, 0, tzinfo=UTC)
        stats = HybridTargetStats()
        rows = list(
            generate_hybrid_ablation_target_rows(
                feature_rows=[_feature(checkpoint)],
                bars=_bars(checkpoint, 240, direction=1),
                protocol=_protocol(),
                tick_size=0.01,
                point=0.01,
                stats=stats,
            )
        )

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["shared_by_control_and_treatment"])
        target = rows[0]["horizons"]["60"]
        self.assertEqual(target["quality_state"], "OK")
        self.assertTrue(target["long"]["positive_endpoint"])
        self.assertFalse(target["short"]["positive_endpoint"])
        self.assertGreater(target["long"]["mfe_ticks"], 0)
        self.assertGreater(target["short"]["mae_ticks"], 0)
        self.assertEqual(stats.counts["selected_checkpoints"], 1)
        self.assertEqual(stats.horizon_status["240:OK"], 1)

    def test_censors_missing_minutes_and_broker_day_crossing(self) -> None:
        checkpoint = datetime(2025, 3, 3, 20, 0, tzinfo=UTC)
        missing = list(_bars(checkpoint, 240, direction=1))
        del missing[10]
        row = next(
            generate_hybrid_ablation_target_rows(
                feature_rows=[_feature(checkpoint)],
                bars=missing,
                protocol=_protocol(),
                tick_size=0.01,
                point=0.01,
                stats=HybridTargetStats(),
            )
        )

        self.assertEqual(
            row["horizons"]["15"]["censor_reason"], "M1_PATH_MINUTE_MISSING"
        )
        self.assertEqual(
            row["horizons"]["240"]["censor_reason"],
            "SCHEDULED_BROKER_DAY_CROSSING",
        )

    def test_purges_paths_that_cross_train_validation_boundary(self) -> None:
        checkpoint = datetime(2025, 2, 28, 23, 55, tzinfo=UTC)
        row = next(
            generate_hybrid_ablation_target_rows(
                feature_rows=[_feature(checkpoint)],
                bars=_bars(checkpoint, 240, direction=1),
                protocol=_protocol(),
                tick_size=0.01,
                point=0.01,
                stats=HybridTargetStats(),
            )
        )

        self.assertEqual(row["horizons"]["15"]["fold_roles"]["fold_1"], "EXCLUDED")


class HybridAblationTargetStorageTests(TestCase):
    def test_writes_hash_bound_pretraining_artifact_and_detects_tampering(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            stats = HybridTargetStats()
            stats.counts["selected_checkpoints"] = 1
            stats.counts["target_rows_written"] = 1
            stats.trading_dates.add("2025-03-03")
            for horizon in (15, 60, 240):
                stats.horizon_status[f"{horizon}:OK"] = 1
            manifest_path = write_hybrid_ablation_target_dataset(
                output_root=root,
                dataset_id="hybrid-targets-01",
                request={"orders_enabled": False},
                rows=[
                    {
                        "checkpoint_time": "2025-03-03T12:00:00+00:00",
                        "shared_by_control_and_treatment": True,
                        "horizons": {},
                    }
                ],
                protocol=_protocol(),
                stats=stats,
            )
            manifest = load_hybrid_ablation_target_dataset(manifest_path)

            self.assertEqual(manifest["row_count"], 1)
            self.assertTrue(manifest["development_targets_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertEqual(len(list(iter_verified_hybrid_ablation_targets(manifest_path))), 1)
            (manifest_path.parent / "quality_report.json").write_text(
                "{}\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "quality hash mismatch"):
                load_hybrid_ablation_target_dataset(manifest_path)


def _feature(checkpoint: datetime) -> dict:
    return {
        "checkpoint_time": checkpoint.isoformat(),
        "base_quality_state": "OK",
        "control_features": {
            "close_price": 100.0,
            "avg_range_15m": 0.001,
            "avg_range_60m": 0.001,
            "avg_range_240m": 0.001,
            "session_asia": 0,
            "session_london": 1,
            "session_new_york": 0,
        },
    }


def _bars(checkpoint: datetime, count: int, *, direction: int):
    for offset in range(count):
        open_price = Decimal("100") + Decimal(direction * offset) * Decimal("0.01")
        close = open_price + Decimal(direction) * Decimal("0.005")
        yield MarketBar(
            canonical_symbol=CanonicalSymbol.XAUUSD,
            broker_symbol="XAUUSD",
            timeframe="M1",
            start_time=checkpoint + timedelta(minutes=offset),
            retrieved_at=datetime(2026, 8, 7, tzinfo=UTC),
            open=open_price,
            high=max(open_price, close) + Decimal("0.05"),
            low=min(open_price, close) - Decimal("0.05"),
            close=close,
            tick_volume=100,
            spread_points=2,
            real_volume=Decimal("0"),
        )


def _protocol() -> dict:
    folds = []
    ends = (
        ("fold_1", "2025-03-01T00:00:00+00:00", "2025-06-01T00:00:00+00:00"),
        ("fold_2", "2025-06-01T00:00:00+00:00", "2025-09-01T00:00:00+00:00"),
        ("fold_3", "2025-09-01T00:00:00+00:00", "2025-12-01T00:00:00+00:00"),
        ("fold_4", "2025-12-01T00:00:00+00:00", "2026-03-01T00:00:00+00:00"),
        ("fold_5", "2026-03-01T00:00:00+00:00", "2026-06-30T00:00:00+00:00"),
    )
    for fold_id, train_end, validation_end in ends:
        folds.append(
            {
                "fold_id": fold_id,
                "train_start": "2024-09-10T00:00:00+00:00",
                "train_end_exclusive": train_end,
                "validation_start": train_end,
                "validation_end_exclusive": validation_end,
            }
        )
    return {
        "target_contract": {
            "horizons_minutes": [15, 60, 240],
            "costs": {
                "slippage_ticks_per_side": 1.0,
                "commission_per_lot_per_side": 0.0,
            },
        },
        "chronology": {"folds": folds},
        "gates": {
            "binary_fold_absolute": {
                "minimum_validation_rows": 500,
                "minimum_positive_and_negative_rows": 100,
            }
        },
    }
