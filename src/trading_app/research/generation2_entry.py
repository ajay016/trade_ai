"""Simple multinomial logistic baselines for tick-accurate entry screening."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Mapping

import numpy as np
from numpy.typing import NDArray

ENTRY_ACTIONS = ("LONG", "SHORT", "NO_TRADE")
ACTION_INDEX = {name: index for index, name in enumerate(ENTRY_ACTIONS)}


@dataclass(frozen=True, slots=True)
class EntryMatrix:
    values: NDArray[np.float64]
    targets: NDArray[np.int8]
    long_ticks: NDArray[np.float64]
    short_ticks: NDArray[np.float64]
    months: NDArray[np.str_]


@dataclass(frozen=True, slots=True)
class EntryStandardizer:
    mean: NDArray[np.float64]
    scale: NDArray[np.float64]
    row_count: int
    class_counts: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class EntryModel:
    weights: NDArray[np.float64]
    bias: NDArray[np.float64]

    def predict_proba(self, values: NDArray[np.float64]) -> NDArray[np.float64]:
        logits = values @ self.weights + self.bias
        logits -= np.max(logits, axis=1, keepdims=True)
        exponential = np.exp(logits)
        return exponential / np.sum(exponential, axis=1, keepdims=True)


def fit_entry_standardizer(matrix: EntryMatrix) -> EntryStandardizer:
    """Fit mean and scale on one chronological TRAIN matrix only."""

    if not len(matrix.values):
        raise ValueError("entry TRAIN matrix is empty")
    mean = np.mean(matrix.values, axis=0)
    scale = np.std(matrix.values, axis=0)
    scale[scale < 1e-12] = 1.0
    counts = Counter(ENTRY_ACTIONS[int(value)] for value in matrix.targets)
    if len(counts) < 2:
        raise ValueError("entry TRAIN requires at least two action classes")
    return EntryStandardizer(
        mean=mean,
        scale=scale,
        row_count=len(matrix.values),
        class_counts=dict(sorted(counts.items())),
    )


def train_entry_model(
    matrix: EntryMatrix,
    *,
    standardizer: EntryStandardizer,
    l2_strength: float,
    epochs: int,
    learning_rate: float,
    batch_size: int,
) -> tuple[EntryModel, list[dict[str, float | int]]]:
    """Train deterministic chronological softmax regression with Adam."""

    if l2_strength <= 0 or epochs <= 0 or learning_rate <= 0 or batch_size <= 0:
        raise ValueError("entry training settings must be positive")
    dimension = matrix.values.shape[1]
    weights = np.zeros((dimension, len(ENTRY_ACTIONS)), dtype=np.float64)
    bias = np.zeros(len(ENTRY_ACTIONS), dtype=np.float64)
    first_w = np.zeros_like(weights)
    second_w = np.zeros_like(weights)
    first_b = np.zeros_like(bias)
    second_b = np.zeros_like(bias)
    step = 0
    trace: list[dict[str, float | int]] = []
    for epoch in range(1, epochs + 1):
        loss_sum = 0.0
        for start in range(0, len(matrix.values), batch_size):
            end = start + batch_size
            values = (matrix.values[start:end] - standardizer.mean) / standardizer.scale
            targets = matrix.targets[start:end].astype(np.int64)
            probabilities = EntryModel(weights, bias).predict_proba(values)
            selected = probabilities[np.arange(len(targets)), targets]
            loss_sum += float(-np.sum(np.log(np.clip(selected, 1e-15, 1.0))))
            errors = probabilities
            errors[np.arange(len(targets)), targets] -= 1.0
            gradient_w = values.T @ errors / len(targets) + l2_strength * weights
            gradient_b = np.mean(errors, axis=0)
            step += 1
            first_w = 0.9 * first_w + 0.1 * gradient_w
            second_w = 0.999 * second_w + 0.001 * np.square(gradient_w)
            first_b = 0.9 * first_b + 0.1 * gradient_b
            second_b = 0.999 * second_b + 0.001 * np.square(gradient_b)
            correction_1 = 1.0 - 0.9**step
            correction_2 = 1.0 - 0.999**step
            weights -= learning_rate * (first_w / correction_1) / (
                np.sqrt(second_w / correction_2) + 1e-8
            )
            bias -= learning_rate * (first_b / correction_1) / (
                np.sqrt(second_b / correction_2) + 1e-8
            )
        objective = loss_sum / len(matrix.values) + 0.5 * l2_strength * float(
            np.sum(np.square(weights))
        )
        trace.append({"epoch": epoch, "objective": _round(objective)})
    return EntryModel(weights=weights, bias=bias), trace


def evaluate_entry_model(
    model: EntryModel,
    matrix: EntryMatrix,
    *,
    standardizer: EntryStandardizer,
    trade_probability_threshold: float,
) -> dict[str, object]:
    """Measure classification and executable label utility on later rows."""

    if not 0.0 <= trade_probability_threshold <= 1.0:
        raise ValueError("entry probability threshold must be between zero and one")
    values = (matrix.values - standardizer.mean) / standardizer.scale
    return evaluate_entry_probabilities(
        model.predict_proba(values),
        matrix,
        trade_probability_threshold=trade_probability_threshold,
    )


def evaluate_entry_probabilities(
    probabilities: NDArray[np.float64],
    matrix: EntryMatrix,
    *,
    trade_probability_threshold: float,
) -> dict[str, object]:
    """Apply shared entry metrics to probabilities from any model family."""

    if not 0.0 <= trade_probability_threshold <= 1.0:
        raise ValueError("entry probability threshold must be between zero and one")
    if probabilities.shape != (len(matrix.targets), len(ENTRY_ACTIONS)):
        raise ValueError("entry probability matrix has the wrong shape")
    if not np.all(np.isfinite(probabilities)):
        raise ValueError("entry probabilities contain non-finite values")
    predictions = np.argmax(probabilities, axis=1)
    confidence = probabilities[np.arange(len(predictions)), predictions]
    no_trade = ACTION_INDEX["NO_TRADE"]
    predictions = np.where(
        (predictions != no_trade) & (confidence < trade_probability_threshold),
        no_trade,
        predictions,
    )
    utilities = _utilities(matrix, predictions)
    trade_mask = predictions != no_trade
    confusion = np.zeros((3, 3), dtype=np.int64)
    np.add.at(confusion, (matrix.targets, predictions), 1)
    selected = probabilities[np.arange(len(matrix.targets)), matrix.targets]
    one_hot = np.eye(3)[matrix.targets]
    return {
        "row_count": len(matrix.targets),
        "class_counts": _action_counts(matrix.targets),
        "predicted_action_counts": _action_counts(predictions),
        "accuracy": _round(np.mean(predictions == matrix.targets)),
        "macro_f1": _round(_macro_f1(confusion)),
        "log_loss": _round(-np.mean(np.log(np.clip(selected, 1e-15, 1.0)))),
        "multiclass_brier": _round(np.mean(np.sum(np.square(probabilities - one_hot), axis=1))),
        "trade_probability_threshold": trade_probability_threshold,
        "trade_count": int(np.sum(trade_mask)),
        "trade_coverage": _round(np.mean(trade_mask)),
        "positive_trade_fraction": (
            _round(np.mean(utilities[trade_mask] > 0)) if np.any(trade_mask) else None
        ),
        "utility_ticks_sum": _round(np.sum(utilities)),
        "utility_mean_ticks_per_row": _round(np.mean(utilities)),
        "utility_mean_ticks_per_trade": (
            _round(np.mean(utilities[trade_mask])) if np.any(trade_mask) else None
        ),
        "by_month": _group_metrics(matrix.months, utilities, trade_mask),
        "by_predicted_action": _predicted_action_metrics(predictions, utilities),
        "utility_warning": "OVERLAPPING_CANDIDATE_ROWS_NOT_PORTFOLIO_PNL",
    }


def entry_references(matrix: EntryMatrix) -> dict[str, object]:
    """Return deterministic no-skill and unattainable hindsight references."""

    return {
        "NO_TRADE_mean_ticks_per_row": 0.0,
        "ALWAYS_LONG_mean_ticks_per_row": _round(np.mean(matrix.long_ticks)),
        "ALWAYS_SHORT_mean_ticks_per_row": _round(np.mean(matrix.short_ticks)),
        "HINDSIGHT_ORACLE_mean_ticks_per_row": _round(
            np.mean(
                np.maximum.reduce(
                    (matrix.long_ticks, matrix.short_ticks, np.zeros(len(matrix.targets)))
                )
            )
        ),
        "oracle_warning": "UPPER_BOUND_ONLY_NOT_A_TRADABLE_POLICY",
    }


def _utilities(matrix: EntryMatrix, actions: NDArray[np.int64]) -> NDArray[np.float64]:
    return np.where(
        actions == ACTION_INDEX["LONG"],
        matrix.long_ticks,
        np.where(actions == ACTION_INDEX["SHORT"], matrix.short_ticks, 0.0),
    )


def _action_counts(actions: NDArray[np.integer]) -> dict[str, int]:
    return {
        name: int(np.sum(actions == index))
        for index, name in enumerate(ENTRY_ACTIONS)
    }


def _group_metrics(
    groups: NDArray[np.str_], utilities: NDArray[np.float64], trades: NDArray[np.bool_]
) -> dict[str, object]:
    result: dict[str, object] = {}
    for name in sorted(set(groups.tolist())):
        selected = groups == name
        result[str(name)] = {
            "rows": int(np.sum(selected)),
            "trade_coverage": _round(np.mean(trades[selected])),
            "utility_mean_ticks_per_row": _round(np.mean(utilities[selected])),
        }
    return result


def _predicted_action_metrics(
    predictions: NDArray[np.int64], utilities: NDArray[np.float64]
) -> dict[str, object]:
    result: dict[str, object] = {}
    for index, name in enumerate(ENTRY_ACTIONS):
        selected = predictions == index
        result[name] = {
            "rows": int(np.sum(selected)),
            "utility_mean_ticks": (
                _round(np.mean(utilities[selected])) if np.any(selected) else None
            ),
        }
    return result


def _macro_f1(confusion: NDArray[np.int64]) -> float:
    scores: list[float] = []
    for index in range(3):
        true_positive = float(confusion[index, index])
        false_positive = float(np.sum(confusion[:, index]) - true_positive)
        false_negative = float(np.sum(confusion[index, :]) - true_positive)
        denominator = 2 * true_positive + false_positive + false_negative
        scores.append(0.0 if denominator == 0 else 2 * true_positive / denominator)
    return sum(scores) / len(scores)


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)
