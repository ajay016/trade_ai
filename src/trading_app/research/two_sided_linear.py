"""Simple independent LONG/SHORT models and deterministic policy evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from sklearn.linear_model import LogisticRegression, Ridge


@dataclass(frozen=True, slots=True)
class ForecastMatrix:
    values: NDArray[np.float64]
    long_net_ticks: NDArray[np.float64]
    short_net_ticks: NDArray[np.float64]
    round_trip_cost_ticks: NDArray[np.float64]
    months: NDArray[np.str_]


@dataclass(frozen=True, slots=True)
class SideLinearModel:
    """Serializable regression plus positive-after-cost probability model."""

    mean: NDArray[np.float64]
    scale: NDArray[np.float64]
    net_weights: NDArray[np.float64]
    net_bias: float
    probability_weights: NDArray[np.float64]
    probability_bias: float
    residual_mae_ticks: float
    training_rows: int

    def predict(self, values: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        standardized = (values - self.mean) / self.scale
        expected_net = standardized @ self.net_weights + self.net_bias
        logits = np.clip(
            standardized @ self.probability_weights + self.probability_bias,
            -40.0,
            40.0,
        )
        probability = 1.0 / (1.0 + np.exp(-logits))
        return expected_net, probability


@dataclass(frozen=True, slots=True)
class TwoSidedPredictions:
    long_expected_net: NDArray[np.float64]
    short_expected_net: NDArray[np.float64]
    long_positive_probability: NDArray[np.float64]
    short_positive_probability: NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class TwoSidedPolicy:
    minimum_expected_net_ticks: float
    minimum_positive_probability: float
    minimum_direction_margin_ticks: float
    uncertainty_mae_fraction: float
    minimum_evidence_rows: int = 50

    def __post_init__(self) -> None:
        values = (
            self.minimum_expected_net_ticks,
            self.minimum_positive_probability,
            self.minimum_direction_margin_ticks,
            self.uncertainty_mae_fraction,
        )
        if not all(np.isfinite(value) for value in values):
            raise ValueError("two-sided policy values must be finite")
        if self.minimum_positive_probability < 0.5 or self.minimum_positive_probability > 1:
            raise ValueError("positive probability threshold must be between 0.5 and 1")
        if (
            self.minimum_expected_net_ticks < 0
            or self.minimum_direction_margin_ticks < 0
            or self.uncertainty_mae_fraction < 0
        ):
            raise ValueError("utility, direction, and uncertainty gates cannot be negative")
        if self.minimum_evidence_rows <= 0:
            raise ValueError("minimum evidence rows must be positive")


def train_side_linear_model(
    values: NDArray[np.float64],
    target_net_ticks: NDArray[np.float64],
    *,
    ridge_alpha: float,
    logistic_c: float,
) -> SideLinearModel:
    """Fit preprocessing and both targets on one chronological TRAIN split."""

    if values.ndim != 2 or target_net_ticks.shape != (len(values),):
        raise ValueError("side model training shapes do not match")
    if not len(values) or not np.all(np.isfinite(values)) or not np.all(np.isfinite(target_net_ticks)):
        raise ValueError("side model training data is empty or non-finite")
    if ridge_alpha <= 0 or logistic_c <= 0:
        raise ValueError("side model regularization values must be positive")
    mean = np.mean(values, axis=0)
    scale = np.std(values, axis=0)
    scale[scale < 1e-12] = 1.0
    standardized = (values - mean) / scale
    ridge = Ridge(alpha=ridge_alpha, fit_intercept=True)
    ridge.fit(standardized, target_net_ticks)
    positive = (target_net_ticks > 0).astype(np.int8)
    if len(np.unique(positive)) != 2:
        raise ValueError("side probability model requires positive and non-positive examples")
    logistic = LogisticRegression(
        C=logistic_c,
        solver="lbfgs",
        max_iter=500,
        random_state=0,
    )
    logistic.fit(standardized, positive)
    fitted = np.asarray(ridge.predict(standardized), dtype=np.float64)
    return SideLinearModel(
        mean=mean,
        scale=scale,
        net_weights=np.asarray(ridge.coef_, dtype=np.float64),
        net_bias=float(ridge.intercept_),
        probability_weights=np.asarray(logistic.coef_[0], dtype=np.float64),
        probability_bias=float(logistic.intercept_[0]),
        residual_mae_ticks=float(np.mean(np.abs(target_net_ticks - fitted))),
        training_rows=len(values),
    )


def predict_two_sided(
    long_model: SideLinearModel,
    short_model: SideLinearModel,
    values: NDArray[np.float64],
) -> TwoSidedPredictions:
    long_net, long_probability = long_model.predict(values)
    short_net, short_probability = short_model.predict(values)
    return TwoSidedPredictions(
        long_expected_net=long_net,
        short_expected_net=short_net,
        long_positive_probability=long_probability,
        short_positive_probability=short_probability,
    )


def evaluate_two_sided_policy(
    matrix: ForecastMatrix,
    predictions: TwoSidedPredictions,
    *,
    long_residual_mae_ticks: float,
    short_residual_mae_ticks: float,
    long_training_rows: int,
    short_training_rows: int,
    policy: TwoSidedPolicy,
) -> dict[str, Any]:
    """Apply independent side gates, arbitrate, then score realized label utility."""

    _validate_prediction_shapes(matrix, predictions)
    long_score = predictions.long_expected_net - (
        policy.uncertainty_mae_fraction * long_residual_mae_ticks
    )
    short_score = predictions.short_expected_net - (
        policy.uncertainty_mae_fraction * short_residual_mae_ticks
    )
    evidence_ok = min(long_training_rows, short_training_rows) >= policy.minimum_evidence_rows
    long_eligible = (
        (long_score >= policy.minimum_expected_net_ticks)
        & (predictions.long_positive_probability >= policy.minimum_positive_probability)
        & evidence_ok
    )
    short_eligible = (
        (short_score >= policy.minimum_expected_net_ticks)
        & (predictions.short_positive_probability >= policy.minimum_positive_probability)
        & evidence_ok
    )
    both = long_eligible & short_eligible
    clear_long = (long_eligible & ~short_eligible) | (
        both
        & (long_score > short_score)
        & (long_score - short_score >= policy.minimum_direction_margin_ticks)
    )
    clear_short = (short_eligible & ~long_eligible) | (
        both
        & (short_score > long_score)
        & (short_score - long_score >= policy.minimum_direction_margin_ticks)
    )
    conflict = both & ~clear_long & ~clear_short
    actions = np.full(len(matrix.values), "NO_TRADE", dtype="<U8")
    actions[clear_long] = "LONG"
    actions[clear_short] = "SHORT"
    utilities = np.where(
        actions == "LONG",
        matrix.long_net_ticks,
        np.where(actions == "SHORT", matrix.short_net_ticks, 0.0),
    )
    trades = actions != "NO_TRADE"
    return {
        "row_count": len(matrix.values),
        "trade_count": int(np.sum(trades)),
        "trade_coverage": _round(np.mean(trades)),
        "predicted_action_counts": {
            action: int(np.sum(actions == action))
            for action in ("LONG", "SHORT", "NO_TRADE")
        },
        "conflict_count": int(np.sum(conflict)),
        "positive_trade_fraction": (
            _round(np.mean(utilities[trades] > 0)) if np.any(trades) else None
        ),
        "utility_ticks_sum": _round(np.sum(utilities)),
        "utility_mean_ticks_per_row": _round(np.mean(utilities)),
        "utility_mean_ticks_per_trade": (
            _round(np.mean(utilities[trades])) if np.any(trades) else None
        ),
        "sequential_label_utility_max_drawdown_ticks": _round(
            _maximum_drawdown(utilities)
        ),
        "prediction_mae_ticks": {
            "LONG": _round(np.mean(np.abs(predictions.long_expected_net - matrix.long_net_ticks))),
            "SHORT": _round(np.mean(np.abs(predictions.short_expected_net - matrix.short_net_ticks))),
        },
        "prediction_brier": {
            "LONG": _round(
                np.mean(
                    np.square(
                        predictions.long_positive_probability
                        - (matrix.long_net_ticks > 0).astype(np.float64)
                    )
                )
            ),
            "SHORT": _round(
                np.mean(
                    np.square(
                        predictions.short_positive_probability
                        - (matrix.short_net_ticks > 0).astype(np.float64)
                    )
                )
            ),
        },
        "cost_stress_mean_ticks_per_row": {
            str(extra): _round(np.mean(utilities - np.where(trades, extra, 0.0)))
            for extra in (0, 5, 10)
        },
        "by_month": _group_metrics(matrix.months, utilities, trades),
        "utility_warning": "OVERLAPPING_CHECKPOINT_LABELS_ARE_NOT_PORTFOLIO_PNL",
    }


def constant_references(matrix: ForecastMatrix) -> dict[str, float | str]:
    return {
        "NO_TRADE_mean_ticks_per_row": 0.0,
        "ALWAYS_LONG_mean_ticks_per_row": _round(np.mean(matrix.long_net_ticks)),
        "ALWAYS_SHORT_mean_ticks_per_row": _round(np.mean(matrix.short_net_ticks)),
        "HINDSIGHT_ORACLE_mean_ticks_per_row": _round(
            np.mean(
                np.maximum.reduce(
                    (
                        matrix.long_net_ticks,
                        matrix.short_net_ticks,
                        np.zeros(len(matrix.values)),
                    )
                )
            )
        ),
        "oracle_warning": "UPPER_BOUND_ONLY_NOT_A_TRADABLE_POLICY",
    }


def _validate_prediction_shapes(
    matrix: ForecastMatrix, predictions: TwoSidedPredictions
) -> None:
    expected = (len(matrix.values),)
    for value in (
        predictions.long_expected_net,
        predictions.short_expected_net,
        predictions.long_positive_probability,
        predictions.short_positive_probability,
    ):
        if value.shape != expected or not np.all(np.isfinite(value)):
            raise ValueError("two-sided predictions are non-finite or have the wrong shape")


def _maximum_drawdown(utilities: NDArray[np.float64]) -> float:
    equity = np.cumsum(utilities)
    if not len(equity):
        return 0.0
    peaks = np.maximum.accumulate(np.concatenate((np.zeros(1), equity)))[:-1]
    return float(np.max(peaks - equity))


def _group_metrics(
    groups: NDArray[np.str_], utilities: NDArray[np.float64], trades: NDArray[np.bool_]
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name in sorted(set(groups.tolist())):
        selected = groups == name
        selected_trades = trades[selected]
        selected_utility = utilities[selected]
        result[str(name)] = {
            "rows": int(np.sum(selected)),
            "trade_count": int(np.sum(selected_trades)),
            "trade_coverage": _round(np.mean(selected_trades)),
            "utility_mean_ticks_per_row": _round(np.mean(selected_utility)),
        }
    return result


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)
