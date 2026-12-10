"""Tests for the locked paired control-versus-hybrid model evaluation."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from trading_app.data_storage.hybrid_ablation_model_artifacts import (
    binding_hash,
    load_hybrid_ablation_model_artifact,
    load_or_write_work_unit,
    write_hybrid_ablation_model_artifact,
)
from trading_app.research.calibrated_path_forecast import (
    fit_calibrated_binary_candidates,
)
from trading_app.research.hybrid_ablation_models import (
    paired_binary_checks,
    paired_regression_checks,
    summarize_branch,
    summarize_side_horizon,
)
from trading_app.services.hybrid_ablation_model_research import (
    _nested_masks,
    load_paired_ablation_data,
)


class HybridAblationModelGateTests(TestCase):
    def test_requires_absolute_treatment_quality_and_paired_improvement(self) -> None:
        control = _binary_report(auc=0.56, brier=0.24, loss=0.68, status="PASS")
        treatment = _binary_report(auc=0.58, brier=0.23, loss=0.66, status="PASS")
        result = paired_binary_checks(
            control_report=control,
            treatment_report=treatment,
            gates={
                "minimum_roc_auc_delta": 0.01,
                "maximum_brier_ratio_to_control": 0.99,
                "maximum_log_loss_ratio_to_control": 0.99,
            },
        )
        self.assertEqual(result["status"], "PASS")
        treatment["status"] = "REJECT"
        self.assertEqual(
            paired_binary_checks(
                control_report=control,
                treatment_report=treatment,
                gates={
                    "minimum_roc_auc_delta": 0.01,
                    "maximum_brier_ratio_to_control": 0.99,
                    "maximum_log_loss_ratio_to_control": 0.99,
                },
            )["status"],
            "REJECT",
        )

    def test_regression_package_and_branch_rules_are_fail_closed(self) -> None:
        regression = paired_regression_checks(
            control_report=_regression_report(0.50, "PASS"),
            treatment_report=_regression_report(0.48, "PASS"),
            gates={"maximum_mae_ratio_to_control": 0.99},
        )
        self.assertEqual(regression["status"], "PASS")
        folds = {f"fold_{index}": {"status": "PASS"} for index in range(1, 6)}
        summary = summarize_side_horizon(fold_reports=folds, minimum_passing_folds=4)
        self.assertEqual(summary["status"], "PASS")
        folds["fold_5"] = {"status": "REJECT"}
        self.assertEqual(
            summarize_side_horizon(fold_reports=folds, minimum_passing_folds=4)[
                "status"
            ],
            "REJECT",
        )
        branch = summarize_branch(
            {
                "long_15m": {
                    "side": "LONG",
                    "package_summary": {"status": "PASS"},
                },
                "short_15m": {
                    "side": "SHORT",
                    "package_summary": {"status": "REJECT"},
                },
            }
        )
        self.assertEqual(branch["status"], "REJECT")

    def test_histogram_boosting_accepts_locked_nan_missingness(self) -> None:
        rng = np.random.default_rng(1729)
        values = rng.normal(size=(400, 3))
        values[::7, 1] = np.nan
        target = (values[:, 0] > 0).astype(np.int8)
        report, model = fit_calibrated_binary_candidates(
            fit_values=values[:220],
            fit_target=target[:220],
            calibration_values=values[220:310],
            calibration_target=target[220:310],
            validation_values=values[310:],
            validation_target=target[310:],
            full_train_target=target[:310],
            ranker_config={
                "max_iter": 15,
                "learning_rate": 0.05,
                "max_leaf_nodes": 7,
                "min_samples_leaf": 10,
                "l2_regularization": 1.0,
                "random_seed": 1729,
                "early_stopping": False,
            },
            gates={
                "minimum_validation_rows": 50,
                "minimum_positive_and_negative_rows": 10,
                "minimum_roc_auc": 0.50,
                "minimum_top_decile_lift": 1.0,
                "maximum_brier_ratio_to_train_prior": 2.0,
                "maximum_log_loss_ratio_to_train_prior": 2.0,
                "maximum_expected_calibration_error": 1.0,
            },
        )
        self.assertIn(report["selected_weighting_variant"], {
            "UNWEIGHTED", "BOUNDED_BALANCED_MAX_2X"
        })
        self.assertTrue(np.all(np.isfinite(model.predict_probability(values[310:]))))


class HybridAblationDataTests(TestCase):
    def test_joins_exact_checkpoints_preserves_nan_and_censors_roles(self) -> None:
        start = datetime(2025, 3, 3, 12, 0, tzinfo=UTC)
        features = [_feature(start, None), _feature(start + timedelta(minutes=5), 2.0)]
        targets = [_target(start, complete=True), _target(start + timedelta(minutes=5), complete=False)]
        data = load_paired_ablation_data(
            feature_rows=iter(features),
            target_rows=iter(targets),
            expected_rows=2,
            protocol=_protocol(),
        )

        self.assertEqual(data.values.shape, (2, 2))
        self.assertTrue(np.isnan(data.values[0, 1]))
        self.assertEqual(data.roles[("fold_1", 15)].tolist(), [2, 0])
        self.assertEqual(data.binary_targets[("LONG", 15, "POSITIVE_ENDPOINT")][0], 1)
        self.assertTrue(np.isnan(data.regression_targets[("SHORT", 15, "MAE")][1]))

    def test_nested_split_purges_horizon_at_calibration_boundary(self) -> None:
        timestamps = np.arange(100, 140, dtype=np.int64)
        roles = np.full(40, 1, dtype=np.int8)
        roles[30:] = 2
        fit, calibration, validation, split = _nested_masks(
            timestamps,
            roles,
            horizon_minutes=3,
            fit_fraction=0.75,
        )
        self.assertGreater(split["rows"]["purged_at_nested_boundary"], 0)
        self.assertEqual(int(np.sum(validation)), 10)
        self.assertFalse(np.any(fit & calibration))


class HybridAblationArtifactTests(TestCase):
    def test_resumes_hash_bound_units_and_writes_sealed_final_report(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            binding = binding_hash({"protocol": "abc"})
            self.assertIsNone(
                load_or_write_work_unit(
                    work_root=root / "work",
                    unit_id="control-fold-1",
                    binding_sha256=binding,
                    report=None,
                )
            )
            load_or_write_work_unit(
                work_root=root / "work",
                unit_id="control-fold-1",
                binding_sha256=binding,
                report={"status": "PASS"},
            )
            self.assertEqual(
                load_or_write_work_unit(
                    work_root=root / "work",
                    unit_id="control-fold-1",
                    binding_sha256=binding,
                    report=None,
                )["status"],
                "PASS",
            )
            flags = _flags()
            manifest_path = write_hybrid_ablation_model_artifact(
                output_root=root / "models",
                research_id="hybrid-model-01",
                request={"source": "test", **flags},
                report={"status": "REJECT", **flags},
            )
            manifest, report = load_hybrid_ablation_model_artifact(manifest_path)
            self.assertFalse(manifest["development_models_persisted"])
            self.assertFalse(report["orders_enabled"])
            (manifest_path.parent / "report.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "report hash mismatch"):
                load_hybrid_ablation_model_artifact(manifest_path)


def _binary_report(*, auc: float, brier: float, loss: float, status: str) -> dict:
    metrics = {"roc_auc": auc, "brier": brier, "log_loss": loss}
    return {
        "selected_weighting_variant": "UNWEIGHTED",
        "candidate_reports": {
            "UNWEIGHTED": {"validation_metrics": metrics},
        },
        "status": status,
    }


def _regression_report(mae: float, status: str) -> dict:
    return {"validation_metrics": {"mae_normalized": mae}, "status": status}


def _protocol() -> dict:
    return {
        "experiment_arms": {
            "control": {"features": ["signal"]},
            "treatment": {
                "features": ["signal", "context"],
                "added_features": ["context"],
            },
        },
        "chronology": {"folds": [{"fold_id": "fold_1"}]},
        "target_contract": {
            "sides": ["LONG", "SHORT"],
            "horizons_minutes": [15],
            "binary": {
                "POSITIVE_ENDPOINT": "x",
                "MEANINGFUL_FAVORABLE_PATH": "y",
            },
            "regression": {"ENDPOINT_NET": "x", "MFE": "y", "MAE": "z"},
        },
    }


def _feature(checkpoint: datetime, context: float | None) -> dict:
    return {
        "checkpoint_time": checkpoint.isoformat(),
        "base_quality_state": "OK",
        "control_features": {"signal": 1.0},
        "hybrid_context_features": {"context": context},
    }


def _target(checkpoint: datetime, *, complete: bool) -> dict:
    horizon = {
        "quality_state": "OK" if complete else "CENSORED",
        "fold_roles": {"fold_1": "VALIDATION"},
    }
    if complete:
        horizon.update(
            {
                "long": _side(True),
                "short": _side(False),
            }
        )
    return {
        "checkpoint_time": checkpoint.isoformat(),
        "horizons": {"15": horizon},
    }


def _side(positive: bool) -> dict:
    return {
        "positive_endpoint": positive,
        "meaningful_favorable_path": positive,
        "endpoint_net_normalized": 1.0 if positive else -1.0,
        "mfe_normalized": 2.0 if positive else 0.2,
        "mae_normalized": 0.2 if positive else 2.0,
    }


def _flags() -> dict:
    return {
        "development_outcomes_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        "model_selected": False,
        "pnl_calculated": False,
        "trade_plan_created": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
