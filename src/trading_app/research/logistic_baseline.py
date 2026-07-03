"""Deterministic regularized multinomial logistic baseline for barrier actions."""

from __future__ import annotations

import gzip
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

ACTION_CLASSES = ("GOOD_LONG", "GOOD_SHORT", "NO_EDGE")
ACTION_TO_INDEX = {name: index for index, name in enumerate(ACTION_CLASSES)}


@dataclass(frozen=True, slots=True)
class Standardizer:
    mean: NDArray[np.float64]
    scale: NDArray[np.float64]
    row_count: int
    source_row_count: int
    excluded_unsafe_utility_rows: int
    class_counts: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class LogisticTrainingConfig:
    l2_strength: float
    epochs: int = 5
    learning_rate: float = 0.01
    batch_size: int = 4096

    def __post_init__(self) -> None:
        if self.l2_strength <= 0:
            raise ValueError("l2_strength must be positive")
        if self.epochs <= 0 or self.batch_size <= 0 or self.learning_rate <= 0:
            raise ValueError("epochs, batch_size, and learning_rate must be positive")


@dataclass(frozen=True, slots=True)
class LogisticModel:
    weights: NDArray[np.float64]
    bias: NDArray[np.float64]

    def predict_proba(self, values: NDArray[np.float64]) -> NDArray[np.float64]:
        # Subtracting the largest logit prevents exp() overflow without changing
        # the softmax probabilities.
        logits = values @ self.weights + self.bias
        logits -= np.max(logits, axis=1, keepdims=True)
        exponential = np.exp(logits)
        return exponential / np.sum(exponential, axis=1, keepdims=True)


def fit_standardizer(
    path: Path,
    *,
    feature_names: Sequence[str],
    batch_size: int,
) -> Standardizer:
    """Fit numeric mean/scale using TRAIN rows only."""

    count = 0
    sums = np.zeros(len(feature_names), dtype=np.float64)
    squared_sums = np.zeros(len(feature_names), dtype=np.float64)
    classes: Counter[str] = Counter()
    quality_counts: Counter[str] = Counter()
    # Stream compressed TRAIN rows so the two-year dataset is never loaded into
    # memory at once. No validation/test statistics enter these calculations.
    for rows in _row_batches(path, batch_size, quality_counts=quality_counts):
        matrix = _numeric_matrix(rows, feature_names)
        count += matrix.shape[0]
        sums += np.sum(matrix, axis=0)
        squared_sums += np.sum(np.square(matrix), axis=0)
        classes.update(str(row["target_action"]) for row in rows)
    if count == 0:
        raise ValueError("training split is empty")
    mean = sums / count
    variance = np.maximum(squared_sums / count - np.square(mean), 0.0)
    scale = np.sqrt(variance)
    # A constant TRAIN feature has zero variance. Leaving its divisor at one
    # keeps its standardized value zero and avoids division by zero.
    scale[scale < 1e-12] = 1.0
    return Standardizer(
        mean=mean,
        scale=scale,
        row_count=count,
        source_row_count=sum(quality_counts.values()),
        excluded_unsafe_utility_rows=quality_counts["UNSAFE_SIDE_UTILITY"],
        class_counts=dict(sorted(classes.items())),
    )


def train_logistic_model(
    path: Path,
    *,
    feature_names: Sequence[str],
    candidate_ids: Sequence[str],
    standardizer: Standardizer,
    config: LogisticTrainingConfig,
) -> tuple[LogisticModel, list[dict[str, float | int]]]:
    """Fit a three-class L2-regularized softmax model with deterministic Adam."""

    dimension = len(feature_names) + len(candidate_ids)
    weights = np.zeros((dimension, len(ACTION_CLASSES)), dtype=np.float64)
    bias = np.zeros(len(ACTION_CLASSES), dtype=np.float64)
    first_moment_w = np.zeros_like(weights)
    second_moment_w = np.zeros_like(weights)
    first_moment_b = np.zeros_like(bias)
    second_moment_b = np.zeros_like(bias)
    step = 0
    trace: list[dict[str, float | int]] = []
    # Each epoch is one deterministic chronological pass over eligible TRAIN
    # rows. We intentionally do not shuffle future rows into earlier periods.
    for epoch in range(1, config.epochs + 1):
        loss_sum = 0.0
        row_count = 0
        for values, targets, _ in iter_model_batches(
            path,
            feature_names=feature_names,
            candidate_ids=candidate_ids,
            standardizer=standardizer,
            batch_size=config.batch_size,
        ):
            step += 1
            probabilities = LogisticModel(weights, bias).predict_proba(values)
            selected = probabilities[np.arange(len(targets)), targets]
            loss_sum += float(-np.sum(np.log(np.clip(selected, 1e-15, 1.0))))
            row_count += len(targets)
            errors = probabilities
            errors[np.arange(len(targets)), targets] -= 1.0
            gradient_w = values.T @ errors / len(targets)
            # L2 regularization discourages large weights that fit historical
            # noise. Bias terms are not regularized.
            gradient_w += config.l2_strength * weights
            gradient_b = np.mean(errors, axis=0)
            # Adam maintains moving averages of the gradient and squared
            # gradient so differently scaled directions receive stable updates.
            first_moment_w = 0.9 * first_moment_w + 0.1 * gradient_w
            second_moment_w = 0.999 * second_moment_w + 0.001 * np.square(gradient_w)
            first_moment_b = 0.9 * first_moment_b + 0.1 * gradient_b
            second_moment_b = 0.999 * second_moment_b + 0.001 * np.square(gradient_b)
            correction_1 = 1.0 - 0.9**step
            correction_2 = 1.0 - 0.999**step
            weights -= config.learning_rate * (first_moment_w / correction_1) / (
                np.sqrt(second_moment_w / correction_2) + 1e-8
            )
            bias -= config.learning_rate * (first_moment_b / correction_1) / (
                np.sqrt(second_moment_b / correction_2) + 1e-8
            )
        if row_count != standardizer.row_count:
            raise ValueError("training split row count changed between passes")
        objective = loss_sum / row_count + 0.5 * config.l2_strength * float(
            np.sum(np.square(weights))
        )
        trace.append({"epoch": epoch, "objective": round(objective, 12)})
    return LogisticModel(weights=weights, bias=bias), trace


def evaluate_model(
    model: LogisticModel,
    path: Path,
    *,
    feature_names: Sequence[str],
    candidate_ids: Sequence[str],
    standardizer: Standardizer,
    batch_size: int,
    trade_probability_threshold: float,
) -> dict[str, object]:
    """Evaluate classification and label-utility screening metrics."""

    if not 0 <= trade_probability_threshold <= 1:
        raise ValueError("trade probability threshold must be between zero and one")
    confusion = np.zeros((len(ACTION_CLASSES), len(ACTION_CLASSES)), dtype=np.int64)
    class_counts: Counter[str] = Counter()
    action_counts: Counter[str] = Counter()
    row_count = 0
    log_loss_sum = 0.0
    brier_sum = 0.0
    utility_sum = 0.0
    trade_utility_sum = 0.0
    trade_count = 0
    positive_trades = 0
    negative_trades = 0
    zero_trades = 0
    cumulative_utility = 0.0
    peak_utility = 0.0
    maximum_drawdown = 0.0
    quality_counts: Counter[str] = Counter()
    for values, targets, rows in iter_model_batches(
        path,
        feature_names=feature_names,
        candidate_ids=candidate_ids,
        standardizer=standardizer,
        batch_size=batch_size,
        quality_counts=quality_counts,
    ):
        probabilities = model.predict_proba(values)
        predictions = np.argmax(probabilities, axis=1)
        confidence = probabilities[np.arange(len(predictions)), predictions]
        no_edge_index = ACTION_TO_INDEX["NO_EDGE"]
        # A low-confidence LONG/SHORT recommendation becomes NO_EDGE. An
        # existing NO_EDGE prediction remains NO_EDGE regardless of confidence.
        predictions = np.where(
            (predictions != no_edge_index) & (confidence < trade_probability_threshold),
            no_edge_index,
            predictions,
        )
        confusion += _confusion(targets, predictions)
        selected = probabilities[np.arange(len(targets)), targets]
        log_loss_sum += float(-np.sum(np.log(np.clip(selected, 1e-15, 1.0))))
        one_hot = np.eye(len(ACTION_CLASSES), dtype=np.float64)[targets]
        brier_sum += float(np.sum(np.square(probabilities - one_hot)))
        for target, prediction, row in zip(targets, predictions, rows, strict=True):
            target_name = ACTION_CLASSES[int(target)]
            action = ACTION_CLASSES[int(prediction)]
            class_counts[target_name] += 1
            action_counts[action] += 1
            utility = _selected_utility(row, action)
            # This cumulative curve is diagnostic only: rows and candidate
            # geometries overlap, so it is not a realizable portfolio curve.
            utility_sum += utility
            cumulative_utility += utility
            peak_utility = max(peak_utility, cumulative_utility)
            maximum_drawdown = max(maximum_drawdown, peak_utility - cumulative_utility)
            if action != "NO_EDGE":
                trade_count += 1
                trade_utility_sum += utility
                if utility > 0:
                    positive_trades += 1
                elif utility < 0:
                    negative_trades += 1
                else:
                    zero_trades += 1
        row_count += len(targets)
    if row_count == 0:
        raise ValueError("evaluation split is empty")
    accuracy = float(np.trace(confusion) / row_count)
    return {
        "row_count": row_count,
        "source_row_count": sum(quality_counts.values()),
        "excluded_unsafe_utility_rows": quality_counts["UNSAFE_SIDE_UTILITY"],
        "class_counts": dict(sorted(class_counts.items())),
        "predicted_action_counts": dict(sorted(action_counts.items())),
        "accuracy": _rounded(accuracy),
        "macro_f1": _rounded(_macro_f1(confusion)),
        "log_loss": _rounded(log_loss_sum / row_count),
        "multiclass_brier": _rounded(brier_sum / row_count),
        "confusion_matrix": {
            actual: {
                predicted: int(confusion[actual_index, predicted_index])
                for predicted_index, predicted in enumerate(ACTION_CLASSES)
            }
            for actual_index, actual in enumerate(ACTION_CLASSES)
        },
        "trade_probability_threshold": trade_probability_threshold,
        "trade_count": trade_count,
        "trade_coverage": _rounded(trade_count / row_count),
        "positive_trade_labels": positive_trades,
        "negative_trade_labels": negative_trades,
        "zero_trade_labels": zero_trades,
        "label_utility_net_ticks_sum": _rounded(utility_sum),
        "label_utility_mean_ticks_per_row": _rounded(utility_sum / row_count),
        "label_utility_mean_ticks_per_trade": (
            _rounded(trade_utility_sum / trade_count) if trade_count else None
        ),
        "sequential_label_utility_max_drawdown_ticks": _rounded(maximum_drawdown),
        "utility_warning": (
            "OVERLAPPING_LABEL_SCREENING_ONLY_NOT_PORTFOLIO_PNL_OR_EXECUTION_BACKTEST"
        ),
    }


def evaluate_constant_action(path: Path, action: str) -> dict[str, object]:
    """Evaluate a no-skill constant action without reading model features."""

    if action not in ACTION_TO_INDEX:
        raise ValueError(f"unsupported constant action: {action}")
    rows = 0
    correct = 0
    utility = 0.0
    trades = 0
    source_rows = 0
    excluded = 0
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            source_rows += 1
            if _eligibility_reason(row) is not None:
                excluded += 1
                continue
            rows += 1
            correct += int(row["target_action"] == action)
            utility += _selected_utility(row, action)
            trades += int(action != "NO_EDGE")
    if rows == 0:
        raise ValueError("evaluation split is empty")
    return {
        "action": action,
        "row_count": rows,
        "source_row_count": source_rows,
        "excluded_unsafe_utility_rows": excluded,
        "accuracy": _rounded(correct / rows),
        "trade_count": trades,
        "trade_coverage": _rounded(trades / rows),
        "label_utility_net_ticks_sum": _rounded(utility),
        "label_utility_mean_ticks_per_row": _rounded(utility / rows),
        "utility_warning": "OVERLAPPING_LABEL_SCREENING_ONLY_NOT_PORTFOLIO_PNL",
    }


def iter_model_batches(
    path: Path,
    *,
    feature_names: Sequence[str],
    candidate_ids: Sequence[str],
    standardizer: Standardizer,
    batch_size: int,
    quality_counts: Counter[str] | None = None,
) -> Iterator[tuple[NDArray[np.float64], NDArray[np.int64], list[dict[str, object]]]]:
    candidate_index = {name: index for index, name in enumerate(candidate_ids)}
    for rows in _row_batches(path, batch_size, quality_counts=quality_counts):
        numeric = _numeric_matrix(rows, feature_names)
        numeric = (numeric - standardizer.mean) / standardizer.scale
        # Candidate geometry is categorical, so append one indicator column per
        # candidate instead of pretending its ID is a numeric magnitude.
        candidates = np.zeros((len(rows), len(candidate_ids)), dtype=np.float64)
        targets = np.empty(len(rows), dtype=np.int64)
        for index, row in enumerate(rows):
            try:
                candidates[index, candidate_index[str(row["candidate_id"])]] = 1.0
                targets[index] = ACTION_TO_INDEX[str(row["target_action"])]
            except KeyError as exc:
                raise ValueError(f"unknown candidate/action in model row: {exc}") from exc
        yield np.concatenate((numeric, candidates), axis=1), targets, rows


def _row_batches(
    path: Path,
    batch_size: int,
    *,
    quality_counts: Counter[str] | None = None,
) -> Iterator[list[dict[str, object]]]:
    batch: list[dict[str, object]] = []
    counts = quality_counts if quality_counts is not None else Counter()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            reason = _eligibility_reason(row)
            if reason is not None:
                # Exclusion is safer than guessing an outcome when one side
                # touched stop and target inside the same M1 candle.
                counts[reason] += 1
                continue
            counts["ELIGIBLE"] += 1
            batch.append(row)
            if len(batch) == batch_size:
                yield batch
                batch = []
    if batch:
        yield batch


def _eligibility_reason(row: Mapping[str, object]) -> str | None:
    """Require known utility for every action the classifier may predict."""

    if str(row.get("target_action")) not in ACTION_TO_INDEX:
        return "UNSAFE_SIDE_UTILITY"
    for side in ("long", "short"):
        outcome = row.get(side)
        if not isinstance(outcome, Mapping):
            return "UNSAFE_SIDE_UTILITY"
        value = outcome.get("net_price_ticks")
        if value is None:
            return "UNSAFE_SIDE_UTILITY"
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            return "UNSAFE_SIDE_UTILITY"
        if not np.isfinite(parsed):
            return "UNSAFE_SIDE_UTILITY"
    return None


def _numeric_matrix(
    rows: Sequence[dict[str, object]],
    feature_names: Sequence[str],
) -> NDArray[np.float64]:
    matrix = np.empty((len(rows), len(feature_names)), dtype=np.float64)
    for row_index, row in enumerate(rows):
        features = row.get("features")
        if not isinstance(features, dict):
            raise ValueError("model row features must be an object")
        for column_index, name in enumerate(feature_names):
            value = features.get(name)
            if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"model feature is missing or non-numeric: {name}")
            matrix[row_index, column_index] = float(value)
    if not np.all(np.isfinite(matrix)):
        raise ValueError("model features contain non-finite values")
    return matrix


def _selected_utility(row: Mapping[str, object], action: str) -> float:
    if action == "NO_EDGE":
        return 0.0
    side = "long" if action == "GOOD_LONG" else "short"
    outcome = row.get(side)
    if not isinstance(outcome, Mapping):
        raise ValueError(f"model row is missing {side} outcome")
    value = outcome.get("net_price_ticks")
    if value is None:
        raise ValueError(f"model row is missing {side} net_price_ticks")
    return float(value)


def _confusion(
    actual: NDArray[np.int64],
    predicted: NDArray[np.int64],
) -> NDArray[np.int64]:
    result = np.zeros((len(ACTION_CLASSES), len(ACTION_CLASSES)), dtype=np.int64)
    np.add.at(result, (actual, predicted), 1)
    return result


def _macro_f1(confusion: NDArray[np.int64]) -> float:
    scores = []
    for index in range(len(ACTION_CLASSES)):
        true_positive = float(confusion[index, index])
        false_positive = float(np.sum(confusion[:, index]) - true_positive)
        false_negative = float(np.sum(confusion[index, :]) - true_positive)
        denominator = 2 * true_positive + false_positive + false_negative
        scores.append(0.0 if denominator == 0 else 2 * true_positive / denominator)
    return sum(scores) / len(scores)


def _rounded(value: float) -> float:
    return round(float(value), 12)
