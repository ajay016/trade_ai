"""Calibration-aware ranking and magnitude models for forecast-first research."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Any, Mapping

import numpy as np
from numpy.typing import NDArray

# These research fits are intentionally single-process. Keeping the worker
# count deterministic avoids unnecessary Windows child-process discovery.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

from sklearn.ensemble import (  # noqa: E402
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402


@dataclass(frozen=True, slots=True)
class CalibratedBinaryModel:
    """One frozen ranker plus a later-TRAIN sigmoid probability calibrator."""

    ranker: HistGradientBoostingClassifier
    calibrator: LogisticRegression
    weighting_variant: str

    def predict_probability(
        self, values: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        raw = np.asarray(self.ranker.predict_proba(values)[:, 1], dtype=np.float64)
        logits = _log_odds(raw).reshape(-1, 1)
        return np.asarray(
            self.calibrator.predict_proba(logits)[:, 1], dtype=np.float64
        )


@dataclass(frozen=True, slots=True)
class CalibratedRegressionModel:
    """One magnitude regressor with later-TRAIN bias and residual uncertainty."""

    regressor: HistGradientBoostingRegressor
    bias_correction: float
    residual_q80: float
    train_median_reference: float

    def predict(self, values: NDArray[np.float64]) -> NDArray[np.float64]:
        return np.asarray(self.regressor.predict(values), dtype=np.float64) + (
            self.bias_correction
        )


def fit_calibrated_binary_candidates(
    *,
    fit_values: NDArray[np.float64],
    fit_target: NDArray[np.int8],
    calibration_values: NDArray[np.float64],
    calibration_target: NDArray[np.int8],
    validation_values: NDArray[np.float64],
    validation_target: NDArray[np.int8],
    full_train_target: NDArray[np.int8],
    ranker_config: Mapping[str, Any],
    gates: Mapping[str, Any],
) -> tuple[dict[str, Any], CalibratedBinaryModel]:
    """Fit both frozen weighting variants and select only on later TRAIN."""

    _require_binary_partition(fit_values, fit_target, "rank-fit")
    _require_binary_partition(calibration_values, calibration_target, "calibration")
    _require_binary_partition(validation_values, validation_target, "validation")
    train_prior = float(np.mean(full_train_target))
    candidates: dict[str, Any] = {}
    models: dict[str, CalibratedBinaryModel] = {}
    for variant in ("UNWEIGHTED", "BOUNDED_BALANCED_MAX_2X"):
        ranker = HistGradientBoostingClassifier(
            loss="log_loss",
            learning_rate=float(ranker_config["learning_rate"]),
            max_iter=int(ranker_config["max_iter"]),
            max_leaf_nodes=int(ranker_config["max_leaf_nodes"]),
            min_samples_leaf=int(ranker_config["min_samples_leaf"]),
            l2_regularization=float(ranker_config["l2_regularization"]),
            early_stopping=bool(ranker_config["early_stopping"]),
            random_state=int(ranker_config["random_seed"]),
        )
        weights = (
            None
            if variant == "UNWEIGHTED"
            else _bounded_balanced_weights(fit_target, maximum=2.0)
        )
        ranker.fit(fit_values, fit_target, sample_weight=weights)
        raw_calibration = np.asarray(
            ranker.predict_proba(calibration_values)[:, 1], dtype=np.float64
        )
        calibrator = LogisticRegression(
            C=1_000_000.0,
            solver="lbfgs",
            max_iter=500,
            random_state=int(ranker_config["random_seed"]),
        )
        calibrator.fit(_log_odds(raw_calibration).reshape(-1, 1), calibration_target)
        model = CalibratedBinaryModel(ranker, calibrator, variant)
        calibration_probability = model.predict_probability(calibration_values)
        validation_probability = model.predict_probability(validation_values)
        candidates[variant] = {
            "calibration_selection_metrics": _binary_metrics(
                calibration_target,
                calibration_probability,
                reference_prior=train_prior,
            ),
            "validation_metrics": _binary_metrics(
                validation_target,
                validation_probability,
                reference_prior=train_prior,
            ),
        }
        models[variant] = model

    # VALIDATION is not consulted here. The unweighted model wins exact ties,
    # preventing a hidden preference for the more complex weighting treatment.
    selected_variant = min(
        ("UNWEIGHTED", "BOUNDED_BALANCED_MAX_2X"),
        key=lambda name: (
            float(
                candidates[name]["calibration_selection_metrics"]["brier"]
            ),
            name != "UNWEIGHTED",
        ),
    )
    selected_metrics = candidates[selected_variant]["validation_metrics"]
    checks = _binary_gate(selected_metrics, gates)
    return {
        "selected_weighting_variant": selected_variant,
        "variant_selected_using": "LATER_TRAIN_CALIBRATED_BRIER_ONLY",
        "validation_used_for_variant_selection": False,
        "train_prior": _round(train_prior),
        "candidate_reports": candidates,
        "validation_checks": checks,
        "status": "PASS" if all(checks.values()) else "REJECT",
    }, models[selected_variant]


def fit_calibrated_regression(
    *,
    fit_values: NDArray[np.float64],
    fit_target: NDArray[np.float64],
    calibration_values: NDArray[np.float64],
    calibration_target: NDArray[np.float64],
    validation_values: NDArray[np.float64],
    validation_target: NDArray[np.float64],
    full_train_target: NDArray[np.float64],
    model_config: Mapping[str, Any],
    gates: Mapping[str, Any],
) -> tuple[dict[str, Any], CalibratedRegressionModel]:
    """Fit one path magnitude model and calibrate bias/uncertainty later in TRAIN."""

    _require_regression_partition(fit_values, fit_target, "regression rank-fit")
    _require_regression_partition(
        calibration_values, calibration_target, "regression calibration"
    )
    _require_regression_partition(
        validation_values, validation_target, "regression validation"
    )
    regressor = HistGradientBoostingRegressor(
        loss="squared_error",
        learning_rate=float(model_config["learning_rate"]),
        max_iter=int(model_config["max_iter"]),
        max_leaf_nodes=int(model_config["max_leaf_nodes"]),
        min_samples_leaf=int(model_config["min_samples_leaf"]),
        l2_regularization=float(model_config["l2_regularization"]),
        early_stopping=bool(model_config["early_stopping"]),
        random_state=int(model_config["random_seed"]),
    )
    regressor.fit(fit_values, fit_target)
    calibration_prediction = np.asarray(
        regressor.predict(calibration_values), dtype=np.float64
    )
    bias = float(np.median(calibration_target - calibration_prediction))
    calibrated_residual = np.abs(
        calibration_target - (calibration_prediction + bias)
    )
    residual_q80 = float(np.quantile(calibrated_residual, 0.80))
    train_median = float(np.median(full_train_target))
    model = CalibratedRegressionModel(
        regressor=regressor,
        bias_correction=bias,
        residual_q80=residual_q80,
        train_median_reference=train_median,
    )
    validation_prediction = model.predict(validation_values)
    metrics = _regression_metrics(
        validation_target,
        validation_prediction,
        baseline=train_median,
        residual_q80=residual_q80,
    )
    checks = _regression_gate(metrics, gates)
    return {
        "bias_correction": _round(bias),
        "calibrated_absolute_residual_q80": _round(residual_q80),
        "train_median_reference": _round(train_median),
        "validation_metrics": metrics,
        "validation_checks": checks,
        "status": "PASS" if all(checks.values()) else "REJECT",
    }, model


def _binary_metrics(
    target: NDArray[np.int8],
    probability: NDArray[np.float64],
    *,
    reference_prior: float,
) -> dict[str, float | int]:
    clipped = np.clip(probability, 1e-6, 1 - 1e-6)
    prior = float(np.clip(reference_prior, 1e-6, 1 - 1e-6))
    brier = float(np.mean(np.square(clipped - target)))
    prior_brier = float(np.mean(np.square(prior - target)))
    loss = float(
        -np.mean(target * np.log(clipped) + (1 - target) * np.log(1 - clipped))
    )
    prior_loss = float(
        -np.mean(target * math.log(prior) + (1 - target) * math.log(1 - prior))
    )
    count = max(1, int(math.ceil(len(target) * 0.10)))
    ranked = np.argsort(clipped, kind="stable")[-count:]
    prevalence = float(np.mean(target))
    lift = float(np.mean(target[ranked]) / prevalence) if prevalence > 0 else 0.0
    return {
        "rows": len(target),
        "positive_rows": int(np.sum(target)),
        "negative_rows": int(len(target) - np.sum(target)),
        "prevalence": _round(prevalence),
        "roc_auc": _round(float(roc_auc_score(target, clipped))),
        "top_decile_lift": _round(lift),
        "brier": _round(brier),
        "prior_brier": _round(prior_brier),
        "brier_ratio_to_train_prior": _round(brier / prior_brier),
        "log_loss": _round(loss),
        "prior_log_loss": _round(prior_loss),
        "log_loss_ratio_to_train_prior": _round(loss / prior_loss),
        "expected_calibration_error": _round(
            _expected_calibration_error(target, clipped)
        ),
    }


def _regression_metrics(
    target: NDArray[np.float64],
    prediction: NDArray[np.float64],
    *,
    baseline: float,
    residual_q80: float,
) -> dict[str, float | int]:
    error = target - prediction
    baseline_mae = float(np.mean(np.abs(target - baseline)))
    model_mae = float(np.mean(np.abs(error)))
    coverage = float(np.mean(np.abs(error) <= residual_q80))
    return {
        "rows": len(target),
        "mae_normalized": _round(model_mae),
        "train_median_reference_mae_normalized": _round(baseline_mae),
        "mae_ratio_to_train_median": _round(model_mae / baseline_mae),
        "rmse_normalized": _round(float(np.sqrt(np.mean(np.square(error))))),
        "calibrated_80pct_residual_interval_coverage": _round(coverage),
    }


def _binary_gate(
    metrics: Mapping[str, Any], gates: Mapping[str, Any]
) -> dict[str, bool]:
    minimum_class = int(gates["minimum_positive_and_negative_rows"])
    return {
        "minimum_validation_rows": int(metrics["rows"])
        >= int(gates["minimum_validation_rows"]),
        "minimum_class_support": min(
            int(metrics["positive_rows"]), int(metrics["negative_rows"])
        )
        >= minimum_class,
        "roc_auc": float(metrics["roc_auc"]) >= float(gates["minimum_roc_auc"]),
        "top_decile_lift": float(metrics["top_decile_lift"])
        >= float(gates["minimum_top_decile_lift"]),
        "brier_ratio": float(metrics["brier_ratio_to_train_prior"])
        <= float(gates["maximum_brier_ratio_to_train_prior"]),
        "log_loss_ratio": float(metrics["log_loss_ratio_to_train_prior"])
        <= float(gates["maximum_log_loss_ratio_to_train_prior"]),
        "calibration": float(metrics["expected_calibration_error"])
        <= float(gates["maximum_expected_calibration_error"]),
    }


def _regression_gate(
    metrics: Mapping[str, Any], gates: Mapping[str, Any]
) -> dict[str, bool]:
    coverage = float(metrics["calibrated_80pct_residual_interval_coverage"])
    return {
        "mae_ratio": float(metrics["mae_ratio_to_train_median"])
        <= float(gates["maximum_mae_ratio_to_train_median"]),
        "residual_interval_coverage": (
            float(gates["minimum_residual_interval_coverage"])
            <= coverage
            <= float(gates["maximum_residual_interval_coverage"])
        ),
    }


def _bounded_balanced_weights(
    target: NDArray[np.int8], *, maximum: float
) -> NDArray[np.float64]:
    counts = np.bincount(target, minlength=2).astype(np.float64)
    if np.any(counts <= 0):
        raise ValueError("bounded class weighting requires both classes")
    per_class = np.minimum(len(target) / (2.0 * counts), maximum)
    weights = per_class[target]
    return weights / np.mean(weights)


def _expected_calibration_error(
    target: NDArray[np.int8],
    probability: NDArray[np.float64],
    bins: int = 10,
) -> float:
    result = 0.0
    edges = np.linspace(0.0, 1.0, bins + 1)
    for index in range(bins):
        upper_inclusive = index == bins - 1
        selected = (probability >= edges[index]) & (
            (probability <= edges[index + 1])
            if upper_inclusive
            else (probability < edges[index + 1])
        )
        if np.any(selected):
            result += float(np.mean(selected)) * abs(
                float(np.mean(target[selected])) - float(np.mean(probability[selected]))
            )
    return result


def _log_odds(probability: NDArray[np.float64]) -> NDArray[np.float64]:
    clipped = np.clip(probability, 1e-6, 1 - 1e-6)
    return np.log(clipped / (1.0 - clipped))


def _require_binary_partition(
    values: NDArray[np.float64], target: NDArray[np.int8], label: str
) -> None:
    if (
        values.ndim != 2
        or target.shape != (len(values),)
        or not len(values)
        # Histogram gradient boosting supports NaN natively. The hybrid
        # protocol relies on that behavior so stale context stays missing
        # instead of being forward-filled or imputed with future knowledge.
        or np.any(np.isinf(values))
        or set(np.unique(target).tolist()) != {0, 1}
    ):
        raise ValueError(f"{label} binary partition is invalid")


def _require_regression_partition(
    values: NDArray[np.float64], target: NDArray[np.float64], label: str
) -> None:
    if (
        values.ndim != 2
        or target.shape != (len(values),)
        or not len(values)
        or np.any(np.isinf(values))
        or not np.all(np.isfinite(target))
    ):
        raise ValueError(f"{label} regression partition is invalid")


def _round(value: float) -> float:
    return round(float(value), 12)
