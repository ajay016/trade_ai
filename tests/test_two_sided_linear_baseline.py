"""Tests for independent two-sided linear training and chronological research."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from trading_app.data_storage.two_sided_forecast_datasets import (
    write_two_sided_forecast_dataset,
)
from trading_app.research.two_sided_linear import (
    ForecastMatrix,
    TwoSidedPolicy,
    evaluate_two_sided_policy,
    predict_two_sided,
    train_side_linear_model,
)
from trading_app.services.two_sided_linear_baseline import (
    run_two_sided_linear_baseline,
)


class TwoSidedLinearModelTests(TestCase):
    def test_policy_rejects_negative_utility_gate(self) -> None:
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            TwoSidedPolicy(-1, 0.55, 1, 0)

    def test_learns_long_and_short_as_independent_opposites(self) -> None:
        signal = np.tile(np.asarray([-2.0, -1.0, 1.0, 2.0]), 80)
        values = signal.reshape(-1, 1)
        long_ticks = np.where(signal > 0, 8.0, -4.0)
        short_ticks = np.where(signal < 0, 8.0, -4.0)
        long_model = train_side_linear_model(
            values, long_ticks, ridge_alpha=1.0, logistic_c=1.0
        )
        short_model = train_side_linear_model(
            values, short_ticks, ridge_alpha=1.0, logistic_c=1.0
        )
        predictions = predict_two_sided(long_model, short_model, values)
        self.assertGreater(predictions.long_expected_net[-1], predictions.short_expected_net[-1])
        self.assertGreater(predictions.short_expected_net[0], predictions.long_expected_net[0])
        self.assertGreater(predictions.long_positive_probability[-1], 0.5)
        self.assertGreater(predictions.short_positive_probability[0], 0.5)

    def test_policy_opens_each_side_and_abstains_on_conflict(self) -> None:
        matrix = ForecastMatrix(
            values=np.zeros((3, 1)),
            long_net_ticks=np.asarray([5.0, -3.0, -1.0]),
            short_net_ticks=np.asarray([-3.0, 5.0, -1.0]),
            round_trip_cost_ticks=np.asarray([2.0, 2.0, 2.0]),
            months=np.asarray(["2026-05"] * 3),
        )
        from trading_app.research.two_sided_linear import TwoSidedPredictions

        metrics = evaluate_two_sided_policy(
            matrix,
            TwoSidedPredictions(
                long_expected_net=np.asarray([5.0, -1.0, 4.0]),
                short_expected_net=np.asarray([-1.0, 5.0, 4.0]),
                long_positive_probability=np.asarray([0.8, 0.3, 0.8]),
                short_positive_probability=np.asarray([0.3, 0.8, 0.8]),
            ),
            long_residual_mae_ticks=0,
            short_residual_mae_ticks=0,
            long_training_rows=100,
            short_training_rows=100,
            policy=TwoSidedPolicy(0, 0.55, 1, 0),
        )
        self.assertEqual(
            metrics["predicted_action_counts"],
            {"LONG": 1, "SHORT": 1, "NO_TRADE": 1},
        )
        self.assertEqual(metrics["conflict_count"], 1)
        self.assertEqual(metrics["utility_ticks_sum"], 10.0)


class TwoSidedLinearServiceTests(TestCase):
    def test_selects_on_may_confirms_on_june_and_keeps_prospective_closed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_source_dataset(root)
            manifest_path = run_two_sided_linear_baseline(
                dataset=dataset,
                output_root=root / "models",
                research_id="linear-01",
                minimum_edges=(0.0,),
                probability_thresholds=(0.5,),
                direction_margins=(0.0,),
                uncertainty_fractions=(0.0,),
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(report["selection"]["fold"], "fold_1")
            self.assertEqual(report["confirmation"]["fold"], "fold_2")
            self.assertFalse(report["confirmation"]["policy_reselected"])
            self.assertGreater(report["selection"]["metrics"]["utility_mean_ticks_per_row"], 0)
            self.assertGreater(report["confirmation"]["metrics"]["utility_mean_ticks_per_row"], 0)
            self.assertFalse(manifest["prospective_outcomes_opened"])
            self.assertTrue(manifest["ml_training_performed"])
            self.assertFalse(manifest["pnl_calculated"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_two_sided_linear_baseline(
                    dataset=dataset,
                    output_root=root / "models",
                    research_id="linear-01",
                    minimum_edges=(0.0,),
                    probability_thresholds=(0.5,),
                    direction_margins=(0.0,),
                    uncertainty_fractions=(0.0,),
                )


def _write_source_dataset(root: Path) -> Path:
    context = root / "context"
    context.mkdir()
    context_manifest = {
        "schema_version": 1,
        "source": "xauusd_multitimeframe_context",
        "feature_names": ["signal"],
    }
    context_manifest_path = context / "manifest.json"
    context_manifest_path.write_text(
        json.dumps(context_manifest, indent=2) + "\n", encoding="utf-8"
    )
    context_hash = hashlib.sha256(context_manifest_path.read_bytes()).hexdigest()
    rows = []
    for month, role_1, role_2 in (
        (4, "TRAIN", "TRAIN"),
        (5, "VALIDATION", "TRAIN"),
        (6, "EXCLUDED", "VALIDATION"),
    ):
        start = datetime(2026, month, 10, tzinfo=UTC)
        for index in range(120):
            checkpoint = start + timedelta(minutes=5 * index)
            signal = -1.0 if index % 2 == 0 else 1.0
            long_ticks = 8.0 if signal > 0 else -4.0
            short_ticks = 8.0 if signal < 0 else -4.0
            horizons = {
                str(horizon): {
                    "horizon_close_net_ticks": long_ticks,
                }
                for horizon in (15, 60, 240)
            }
            short_horizons = {
                str(horizon): {
                    "horizon_close_net_ticks": short_ticks,
                }
                for horizon in (15, 60, 240)
            }
            rows.append(
                {
                    "checkpoint_time": checkpoint.isoformat(),
                    "features": {"signal": signal},
                    "estimated_round_trip_cost_ticks": 2.0,
                    "long": {"horizons": horizons},
                    "short": {"horizons": short_horizons},
                    "fold_roles": {
                        str(horizon): {"fold_1": role_1, "fold_2": role_2}
                        for horizon in (15, 60, 240)
                    },
                }
            )
    flags = {
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    manifest_path = write_two_sided_forecast_dataset(
        output_root=root / "datasets",
        dataset_id="source-01",
        request={
            "source": "xauusd_two_sided_tick_forecast_dataset",
            "multitimeframe_context": str(context),
            "multitimeframe_manifest_sha256": context_hash,
            **flags,
        },
        quality_report={"source": "quality", **flags},
        rows=rows,
    )
    return manifest_path.parent
