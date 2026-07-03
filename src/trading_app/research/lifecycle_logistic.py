"""Simple regularized logistic baselines for lifecycle HOLD/CLOSE decisions."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class LifecycleMatrix:
    values: NDArray[np.float64]
    labels: NDArray[np.int8]
    comparison_ticks: NDArray[np.float64]
    sides: NDArray[np.str_]
    stop_candidates: NDArray[np.str_]
    months: NDArray[np.str_]


@dataclass(frozen=True, slots=True)
class BinaryStandardizer:
    mean: NDArray[np.float64]
    scale: NDArray[np.float64]
    clear_row_count: int
    class_counts: dict[str, int]


@dataclass(frozen=True, slots=True)
class BinaryLifecycleModel:
    weights: NDArray[np.float64]
    bias: float

    def predict_hold_probability(self, values: NDArray[np.float64]) -> NDArray[np.float64]:
        logits = np.clip(values @ self.weights + self.bias, -40.0, 40.0)
        return 1.0 / (1.0 + np.exp(-logits))


@dataclass(frozen=True, slots=True)
class LifecycleTrainingConfig:
    l2_strength: float
    epochs: int = 5
    learning_rate: float = 0.01
    batch_size: int = 4096

    def __post_init__(self) -> None:
        if self.l2_strength <= 0:
            raise ValueError("L2 strength must be positive")
        if self.epochs <= 0 or self.learning_rate <= 0 or self.batch_size <= 0:
            raise ValueError("epochs, learning rate, and batch size must be positive")


def fit_binary_standardizer(matrix: LifecycleMatrix) -> BinaryStandardizer:
    """Fit preprocessing on clear TRAIN labels only."""

    clear = (matrix.labels == 0) | (matrix.labels == 1)
    values = matrix.values[clear]
    targets = matrix.labels[clear]
    if not len(values):
        raise ValueError("lifecycle TRAIN has no clear HOLD/CLOSE labels")
    mean = np.mean(values, axis=0)
    scale = np.std(values, axis=0)
    scale[scale < 1e-12] = 1.0
    counts = Counter("HOLD_BETTER" if value == 1 else "CLOSE_BETTER" for value in targets)
    if len(counts) != 2:
        raise ValueError("lifecycle TRAIN must contain both HOLD and CLOSE")
    return BinaryStandardizer(
        mean=mean,
        scale=scale,
        clear_row_count=len(values),
        class_counts=dict(sorted(counts.items())),
    )


def train_binary_lifecycle_model(
    matrix: LifecycleMatrix,
    *,
    standardizer: BinaryStandardizer,
    config: LifecycleTrainingConfig,
) -> tuple[BinaryLifecycleModel, list[dict[str, float | int]]]:
    """Train deterministic chronological mini-batch logistic regression."""

    clear_indices = np.flatnonzero((matrix.labels == 0) | (matrix.labels == 1))
    weights = np.zeros(matrix.values.shape[1], dtype=np.float64)
    bias = 0.0
    first_w = np.zeros_like(weights)
    second_w = np.zeros_like(weights)
    first_b = 0.0
    second_b = 0.0
    step = 0
    trace: list[dict[str, float | int]] = []
    for epoch in range(1, config.epochs + 1):
        loss_sum = 0.0
        for start in range(0, len(clear_indices), config.batch_size):
            indices = clear_indices[start : start + config.batch_size]
            values = (matrix.values[indices] - standardizer.mean) / standardizer.scale
            targets = matrix.labels[indices].astype(np.float64)
            model = BinaryLifecycleModel(weights, bias)
            probabilities = model.predict_hold_probability(values)
            loss_sum += float(
                -np.sum(
                    targets * np.log(np.clip(probabilities, 1e-15, 1.0))
                    + (1.0 - targets)
                    * np.log(np.clip(1.0 - probabilities, 1e-15, 1.0))
                )
            )
            errors = probabilities - targets
            gradient_w = values.T @ errors / len(indices) + config.l2_strength * weights
            gradient_b = float(np.mean(errors))
            step += 1
            first_w = 0.9 * first_w + 0.1 * gradient_w
            second_w = 0.999 * second_w + 0.001 * np.square(gradient_w)
            first_b = 0.9 * first_b + 0.1 * gradient_b
            second_b = 0.999 * second_b + 0.001 * gradient_b**2
            correction_1 = 1.0 - 0.9**step
            correction_2 = 1.0 - 0.999**step
            weights -= config.learning_rate * (first_w / correction_1) / (
                np.sqrt(second_w / correction_2) + 1e-8
            )
            bias -= config.learning_rate * (first_b / correction_1) / (
                np.sqrt(second_b / correction_2) + 1e-8
            )
        objective = loss_sum / len(clear_indices) + 0.5 * config.l2_strength * float(
            np.sum(np.square(weights))
        )
        trace.append({"epoch": epoch, "objective": _round(objective)})
    return BinaryLifecycleModel(weights=weights, bias=bias), trace


def evaluate_lifecycle_model(
    model: BinaryLifecycleModel,
    matrix: LifecycleMatrix,
    *,
    standardizer: BinaryStandardizer,
    confidence_threshold: float,
) -> dict[str, object]:
    """Measure classification, abstention, calibration, and incremental utility."""

    values = (matrix.values - standardizer.mean) / standardizer.scale
    probabilities = model.predict_hold_probability(values)
    return evaluate_lifecycle_probabilities(
        probabilities,
        matrix,
        confidence_threshold=confidence_threshold,
    )


def evaluate_lifecycle_probabilities(
    probabilities: NDArray[np.float64],
    matrix: LifecycleMatrix,
    *,
    confidence_threshold: float,
) -> dict[str, object]:
    """Apply the shared HOLD/CLOSE policy metrics to any probabilistic model."""

    if confidence_threshold < 0.5 or confidence_threshold > 1:
        raise ValueError("confidence threshold must be between 0.5 and 1")
    if probabilities.shape != (len(matrix.labels),) or not np.all(
        np.isfinite(probabilities)
    ):
        raise ValueError("HOLD probabilities must be finite and match lifecycle rows")
    noncensored = matrix.labels >= 0
    clear = (matrix.labels == 0) | (matrix.labels == 1)
    predictions = np.full(len(probabilities), 2, dtype=np.int8)
    predictions[probabilities >= confidence_threshold] = 1
    predictions[probabilities <= 1.0 - confidence_threshold] = 0
    predictions[~noncensored] = -1
    decided = noncensored & (predictions != 2)
    clear_decided = clear & decided
    hold_decisions = predictions == 1
    incremental = np.where(hold_decisions, matrix.comparison_ticks, 0.0)
    incremental[~noncensored] = 0.0
    clear_probabilities = probabilities[clear]
    clear_targets = matrix.labels[clear].astype(np.float64)
    confusion = np.zeros((2, 3), dtype=np.int64)
    for actual, predicted in zip(matrix.labels[clear], predictions[clear], strict=True):
        confusion[int(actual), int(predicted)] += 1
    label_counts = Counter(
        {"CENSORED": int(np.sum(matrix.labels == -1)),
         "CLOSE_BETTER": int(np.sum(matrix.labels == 0)),
         "HOLD_BETTER": int(np.sum(matrix.labels == 1)),
         "INDIFFERENT": int(np.sum(matrix.labels == 2))}
    )
    action_counts = Counter(
        "HOLD" if value == 1 else "CLOSE" if value == 0 else "ABSTAIN"
        for value in predictions[noncensored]
    )
    return {
        "row_count": len(matrix.labels),
        "noncensored_row_count": int(np.sum(noncensored)),
        "clear_row_count": int(np.sum(clear)),
        "label_counts": dict(sorted(label_counts.items())),
        "predicted_action_counts": dict(sorted(action_counts.items())),
        "decision_coverage": _round(np.sum(decided) / max(1, np.sum(noncensored))),
        "clear_decided_accuracy": (
            _round(np.mean(predictions[clear_decided] == matrix.labels[clear_decided]))
            if np.any(clear_decided)
            else None
        ),
        "clear_macro_f1_with_abstention": _round(_macro_f1(confusion)),
        "clear_log_loss": _round(
            -np.mean(
                clear_targets * np.log(np.clip(clear_probabilities, 1e-15, 1.0))
                + (1.0 - clear_targets)
                * np.log(np.clip(1.0 - clear_probabilities, 1e-15, 1.0))
            )
        ),
        "clear_brier": _round(np.mean(np.square(clear_probabilities - clear_targets))),
        "incremental_utility_ticks_sum": _round(np.sum(incremental)),
        "incremental_utility_mean_ticks_per_noncensored_row": _round(
            np.sum(incremental) / max(1, np.sum(noncensored))
        ),
        "incremental_utility_mean_ticks_per_decision": (
            _round(np.sum(incremental) / np.sum(decided)) if np.any(decided) else None
        ),
        "confusion_clear_actual_by_prediction": {
            "CLOSE_BETTER": {
                "CLOSE": int(confusion[0, 0]),
                "HOLD": int(confusion[0, 1]),
                "ABSTAIN": int(confusion[0, 2]),
            },
            "HOLD_BETTER": {
                "CLOSE": int(confusion[1, 0]),
                "HOLD": int(confusion[1, 1]),
                "ABSTAIN": int(confusion[1, 2]),
            },
        },
        "by_side": _group_metrics(
            matrix.sides, noncensored=noncensored, decided=decided, incremental=incremental
        ),
        "by_stop_candidate": _group_metrics(
            matrix.stop_candidates,
            noncensored=noncensored,
            decided=decided,
            incremental=incremental,
        ),
        "by_month": _group_metrics(
            matrix.months, noncensored=noncensored, decided=decided, incremental=incremental
        ),
        "utility_baseline": "ALWAYS_CLOSE_EQUALS_ZERO_INCREMENTAL_TICKS",
        "abstention_policy": "ABSTAIN_IS_SCORED_AS_CLOSE_FOR_UTILITY",
        "utility_warning": "OVERLAPPING_POSITION_STATES_ARE_NOT_PORTFOLIO_PNL",
    }


def lifecycle_references(matrix: LifecycleMatrix) -> dict[str, object]:
    """No-skill utility references and unattainable hindsight upper bound."""

    noncensored = matrix.labels >= 0
    comparisons = matrix.comparison_ticks[noncensored]
    return {
        "row_count": int(np.sum(noncensored)),
        "ALWAYS_CLOSE_mean_ticks_per_row": 0.0,
        "ALWAYS_HOLD_mean_ticks_per_row": _round(np.mean(comparisons)),
        "HINDSIGHT_ORACLE_mean_ticks_per_row": _round(
            np.mean(np.maximum(comparisons, 0.0))
        ),
        "oracle_warning": "UPPER_BOUND_ONLY_NOT_A_TRAINING_TARGET_OR_TRADABLE_POLICY",
    }


def _macro_f1(confusion: NDArray[np.int64]) -> float:
    scores = []
    for index in range(2):
        true_positive = float(confusion[index, index])
        false_positive = float(np.sum(confusion[:, index]) - true_positive)
        false_negative = float(np.sum(confusion[index, :]) - true_positive)
        denominator = 2 * true_positive + false_positive + false_negative
        scores.append(0.0 if denominator == 0 else 2 * true_positive / denominator)
    return sum(scores) / 2


def _group_metrics(
    groups: NDArray[np.str_],
    *,
    noncensored: NDArray[np.bool_],
    decided: NDArray[np.bool_],
    incremental: NDArray[np.float64],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for name in sorted(set(groups[noncensored].tolist())):
        selected = noncensored & (groups == name)
        rows = int(np.sum(selected))
        result[str(name)] = {
            "rows": rows,
            "decision_coverage": _round(np.sum(selected & decided) / rows),
            "incremental_utility_mean_ticks_per_row": _round(
                np.sum(incremental[selected]) / rows
            ),
        }
    return result


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)
