"""Fit and gate one frozen dynamic logistic model group."""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    balanced_accuracy_score,
    f1_score,
    log_loss,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler


@dataclass(frozen=True, slots=True)
class ModelGroupRows:
    """Numeric rows for one task/side/horizon-or-probe model group."""

    values: NDArray[np.float32]
    targets: NDArray[np.int8]
    fold_roles: NDArray[np.int8]
    entry_ids: tuple[str, ...]
    feature_names: tuple[str, ...]
    class_names: tuple[str, ...]


def fit_and_score_group(
    rows: ModelGroupRows,
    *,
    task: str,
    protocol: Mapping[str, Any],
    progress: Callable[[str], None] | None = None,
) -> tuple[dict[str, Any], dict[str, NDArray[np.float64]]]:
    """Fit every frozen C on TRAIN and gate it on both VALIDATION folds."""

    folds = tuple(str(value) for value in protocol["chronology"]["folds"])
    if rows.fold_roles.shape != (len(rows.targets), len(folds)):
        raise ValueError("model group fold-role matrix has the wrong shape")
    if len(rows.entry_ids) != len(rows.targets):
        raise ValueError("model group entry IDs do not align with targets")
    algorithm = protocol["algorithm"]
    notify = progress or (lambda _message: None)
    candidates: dict[str, Any] = {}
    arrays: dict[str, NDArray[np.float64]] = {}

    for c_value in (float(value) for value in algorithm["regularization_c_grid"]):
        candidate_key = _candidate_key(c_value)
        fold_results: dict[str, Any] = {}
        for fold_index, fold in enumerate(folds):
            train_mask = rows.fold_roles[:, fold_index] == 1
            validation_mask = rows.fold_roles[:, fold_index] == 2
            if not np.any(train_mask) or not np.any(validation_mask):
                raise ValueError(f"model group has an empty {fold} split")
            x_train = rows.values[train_mask]
            y_train = rows.targets[train_mask].astype(np.int64, copy=False)
            x_validation = rows.values[validation_mask]
            y_validation = rows.targets[validation_mask].astype(np.int64, copy=False)
            if set(np.unique(y_train)) != set(range(len(rows.class_names))):
                raise ValueError(f"model group TRAIN is missing a class in {fold}")

            # Scaling is fitted on TRAIN only. Clipping limits extreme historical
            # values without leaking validation distribution into preprocessing.
            scaler = StandardScaler()
            train_scaled = scaler.fit_transform(x_train).astype(np.float32, copy=False)
            validation_scaled = scaler.transform(x_validation).astype(
                np.float32, copy=False
            )
            clip_low, clip_high = protocol["preprocessing"][
                "standardized_value_clip"
            ]
            np.clip(train_scaled, clip_low, clip_high, out=train_scaled)
            np.clip(validation_scaled, clip_low, clip_high, out=validation_scaled)
            sample_weight = _training_weights(
                y_train,
                tuple(entry for entry, keep in zip(rows.entry_ids, train_mask) if keep),
                repeated_entries=task == "CONTINUATION_PATH",
                class_count=len(rows.class_names),
                maximum_class_weight=float(
                    protocol["imbalance_and_repeated_rows"][
                        "maximum_class_weight_before_mean_normalization"
                    ]
                ),
            )
            model = LogisticRegression(
                C=c_value,
                penalty="l2",
                solver=str(algorithm["solver"]),
                max_iter=int(algorithm["maximum_iterations"]),
                tol=float(algorithm["tolerance"]),
                random_state=int(algorithm["random_seed"]),
                fit_intercept=True,
                n_jobs=1,
            )
            notify(f"start C={c_value:g} fold={fold} rows={len(y_train)}")
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", ConvergenceWarning)
                model.fit(train_scaled, y_train, sample_weight=sample_weight)
            converged = not any(
                issubclass(item.category, ConvergenceWarning) for item in caught
            )
            notify(
                f"done C={c_value:g} fold={fold} "
                f"iterations={','.join(str(int(value)) for value in model.n_iter_)} "
                f"converged={converged}"
            )
            probabilities = _ordered_probabilities(
                model.predict_proba(validation_scaled),
                model.classes_,
                len(rows.class_names),
            )
            prior = np.bincount(y_train, minlength=len(rows.class_names)).astype(
                np.float64
            )
            prior /= np.sum(prior)
            metrics = (
                _hard_stop_metrics(y_validation, probabilities[:, 1], prior[1])
                if task == "ENTRY_HARD_STOP"
                else _multiclass_metrics(y_validation, probabilities, prior)
            )
            gate = (
                _hard_stop_gate(
                    metrics,
                    protocol["rejection_gates"]["hard_stop_each_fold"],
                    converged=converged,
                )
                if task == "ENTRY_HARD_STOP"
                else _multiclass_gate(
                    metrics,
                    protocol["rejection_gates"]["multiclass_each_fold"],
                    converged=converged,
                )
            )
            fold_results[fold] = {
                "train_rows": int(np.sum(train_mask)),
                "validation_rows": int(np.sum(validation_mask)),
                "train_class_counts": _class_counts(y_train, rows.class_names),
                "validation_class_counts": _class_counts(
                    y_validation, rows.class_names
                ),
                "sample_weight_min": _round(float(np.min(sample_weight))),
                "sample_weight_max": _round(float(np.max(sample_weight))),
                "iterations": [int(value) for value in model.n_iter_],
                "converged": converged,
                "metrics": metrics,
                "gate": gate,
            }
            prefix = f"{candidate_key}__{fold}"
            arrays[f"{prefix}__coef"] = np.asarray(model.coef_, dtype=np.float64)
            arrays[f"{prefix}__intercept"] = np.asarray(
                model.intercept_, dtype=np.float64
            )
            arrays[f"{prefix}__classes"] = np.asarray(
                model.classes_, dtype=np.float64
            )
            arrays[f"{prefix}__feature_mean"] = np.asarray(
                scaler.mean_, dtype=np.float64
            )
            arrays[f"{prefix}__feature_scale"] = np.asarray(
                scaler.scale_, dtype=np.float64
            )
        candidate_passed = all(
            value["gate"]["passed"] for value in fold_results.values()
        )
        candidates[candidate_key] = {
            "regularization_c": c_value,
            "folds": fold_results,
            "passed_both_validation_folds": candidate_passed,
        }

    passing = [
        value for value in candidates.values() if value["passed_both_validation_folds"]
    ]
    # When more than one frozen regularization value passes, prefer the smaller
    # C because it is the more strongly regularized/simpler specification.
    selected = (
        min(passing, key=lambda value: value["regularization_c"])
        if passing
        else None
    )
    return (
        {
            "task": task,
            "row_count": len(rows.targets),
            "feature_count": rows.values.shape[1],
            "feature_names": list(rows.feature_names),
            "classes": list(rows.class_names),
            "candidates": candidates,
            "status": "PASS" if selected is not None else "REJECT",
            "selected_regularization_c": (
                selected["regularization_c"] if selected is not None else None
            ),
        },
        arrays,
    )


def branch_score(
    group_reports: Sequence[Mapping[str, Any]],
) -> tuple[float, float]:
    """Return the protocol's worst-fold Brier improvement and path lift rank."""

    fold_brier: dict[str, list[float]] = {}
    fold_lift: dict[str, list[float]] = {}
    for group in group_reports:
        selected_c = group.get("selected_regularization_c")
        if selected_c is None:
            raise ValueError("cannot rank a branch containing a rejected group")
        candidate = group["candidates"][_candidate_key(float(selected_c))]
        for fold, result in candidate["folds"].items():
            metrics = result["metrics"]
            fold_brier.setdefault(fold, []).append(
                float(metrics["relative_brier_improvement"])
            )
            if "favorable_top_decile_lift" in metrics:
                fold_lift.setdefault(fold, []).append(
                    float(metrics["favorable_top_decile_lift"])
                )
    worst_brier = min(sum(values) / len(values) for values in fold_brier.values())
    worst_lift = min(sum(values) / len(values) for values in fold_lift.values())
    return _round(worst_brier), _round(worst_lift)


def _training_weights(
    targets: NDArray[np.int64],
    entry_ids: Sequence[str],
    *,
    repeated_entries: bool,
    class_count: int,
    maximum_class_weight: float,
) -> NDArray[np.float64]:
    base = np.ones(len(targets), dtype=np.float64)
    if repeated_entries:
        counts: dict[str, int] = {}
        for entry_id in entry_ids:
            counts[entry_id] = counts.get(entry_id, 0) + 1
        base = np.asarray([1.0 / counts[value] for value in entry_ids])
    totals = np.bincount(targets, weights=base, minlength=class_count)
    if np.any(totals <= 0):
        raise ValueError("cannot calculate class weights with an empty class")
    raw = np.sum(base) / (class_count * totals)
    capped = np.minimum(raw, maximum_class_weight)
    multiplier_mean = float(np.sum(base * capped[targets]) / np.sum(base))
    return base * capped[targets] / multiplier_mean


def _multiclass_metrics(
    targets: NDArray[np.int64],
    probabilities: NDArray[np.float64],
    prior: NDArray[np.float64],
) -> dict[str, Any]:
    predictions = np.argmax(probabilities, axis=1)
    prior_probabilities = np.repeat(prior[None, :], len(targets), axis=0)
    prior_predictions = np.full(len(targets), int(np.argmax(prior)), dtype=np.int64)
    brier = _multiclass_brier(targets, probabilities)
    prior_brier = _multiclass_brier(targets, prior_probabilities)
    top_count = max(1, math.ceil(len(targets) * 0.10))
    top_indices = np.argsort(-probabilities[:, 0], kind="stable")[:top_count]
    favorable_rate = float(np.mean(targets == 0))
    top_rate = float(np.mean(targets[top_indices] == 0))
    lift = top_rate / favorable_rate if favorable_rate > 0 else 0.0
    return {
        "row_count": len(targets),
        "class_counts": {
            str(index): int(value)
            for index, value in enumerate(
                np.bincount(targets, minlength=probabilities.shape[1])
            )
        },
        "macro_f1": _round(
            f1_score(targets, predictions, average="macro", zero_division=0)
        ),
        "prior_argmax_macro_f1": _round(
            f1_score(targets, prior_predictions, average="macro", zero_division=0)
        ),
        "balanced_accuracy": _round(balanced_accuracy_score(targets, predictions)),
        "log_loss": _round(log_loss(targets, probabilities, labels=[0, 1, 2])),
        "prior_log_loss": _round(
            log_loss(targets, prior_probabilities, labels=[0, 1, 2])
        ),
        "multiclass_brier": _round(brier),
        "prior_multiclass_brier": _round(prior_brier),
        "relative_brier_improvement": _round(1.0 - brier / prior_brier),
        "expected_calibration_error": _round(
            _top_label_calibration_error(targets, probabilities)
        ),
        "favorable_rate": _round(favorable_rate),
        "favorable_top_decile_rate": _round(top_rate),
        "favorable_top_decile_lift": _round(lift),
    }


def _hard_stop_metrics(
    targets: NDArray[np.int64], probabilities: NDArray[np.float64], prior: float
) -> dict[str, Any]:
    prior_values = np.full(len(targets), prior, dtype=np.float64)
    brier = float(np.mean(np.square(probabilities - targets)))
    prior_brier = float(np.mean(np.square(prior_values - targets)))
    counts = np.bincount(targets, minlength=2)
    auc = (
        _round(roc_auc_score(targets, probabilities))
        if np.all(counts > 0)
        else None
    )
    return {
        "row_count": len(targets),
        "negative_rows": int(counts[0]),
        "positive_rows": int(counts[1]),
        "roc_auc": auc,
        "brier": _round(brier),
        "prior_brier": _round(prior_brier),
        "relative_brier_improvement": _round(1.0 - brier / prior_brier),
        "expected_calibration_error": _round(
            _binary_calibration_error(targets, probabilities)
        ),
        "observed_stop_rate": _round(float(np.mean(targets))),
        "mean_predicted_stop_probability": _round(float(np.mean(probabilities))),
    }


def _multiclass_gate(
    metrics: Mapping[str, Any],
    gate: Mapping[str, Any],
    *,
    converged: bool,
) -> dict[str, Any]:
    numeric_values = [
        metrics["macro_f1"],
        metrics["balanced_accuracy"],
        metrics["log_loss"],
        metrics["multiclass_brier"],
        metrics["expected_calibration_error"],
        metrics["favorable_top_decile_lift"],
    ]
    checks = {
        "converged": converged,
        "minimum_rows": int(metrics["row_count"])
        >= int(gate["minimum_validation_rows"]),
        "minimum_rows_per_class": min(metrics["class_counts"].values())
        >= int(gate["minimum_validation_rows_per_class"]),
        "finite_metrics": all(math.isfinite(float(value)) for value in numeric_values),
        "macro_f1_gain": float(metrics["macro_f1"])
        - float(metrics["prior_argmax_macro_f1"])
        >= float(gate["minimum_macro_f1_gain_over_prior_argmax"]),
        "balanced_accuracy": float(metrics["balanced_accuracy"])
        >= float(gate["minimum_balanced_accuracy"]),
        "log_loss_ratio": float(metrics["log_loss"])
        / float(metrics["prior_log_loss"])
        <= float(gate["maximum_log_loss_ratio_to_prior"]),
        "brier_ratio": float(metrics["multiclass_brier"])
        / float(metrics["prior_multiclass_brier"])
        <= float(gate["maximum_brier_ratio_to_prior"]),
        "calibration": float(metrics["expected_calibration_error"])
        <= float(gate["maximum_expected_calibration_error"]),
        "favorable_lift": float(metrics["favorable_top_decile_lift"])
        >= float(gate["minimum_favorable_top_decile_lift"]),
    }
    return {"passed": all(checks.values()), "checks": checks}


def _hard_stop_gate(
    metrics: Mapping[str, Any],
    gate: Mapping[str, Any],
    *,
    converged: bool,
) -> dict[str, Any]:
    auc = metrics["roc_auc"]
    numeric_values = [
        value
        for value in (
            auc,
            metrics["brier"],
            metrics["expected_calibration_error"],
        )
        if value is not None
    ]
    prior_brier = float(metrics["prior_brier"])
    checks = {
        "converged": converged,
        "minimum_rows": int(metrics["row_count"])
        >= int(gate["minimum_validation_rows"]),
        "minimum_positive_and_negative_rows": min(
            int(metrics["negative_rows"]), int(metrics["positive_rows"])
        )
        >= int(gate["minimum_positive_and_negative_rows"]),
        "finite_metrics": auc is not None
        and prior_brier > 0
        and all(math.isfinite(float(value)) for value in numeric_values),
        "roc_auc": auc is not None
        and float(auc) >= float(gate["minimum_roc_auc"]),
        "brier_ratio": prior_brier > 0
        and float(metrics["brier"]) / prior_brier
        <= float(gate["maximum_brier_ratio_to_prior"]),
        "calibration": float(metrics["expected_calibration_error"])
        <= float(gate["maximum_expected_calibration_error"]),
    }
    return {"passed": all(checks.values()), "checks": checks}


def _ordered_probabilities(
    values: NDArray[np.float64], classes: NDArray[np.int64], class_count: int
) -> NDArray[np.float64]:
    ordered = np.zeros((len(values), class_count), dtype=np.float64)
    for source_index, class_index in enumerate(classes):
        ordered[:, int(class_index)] = values[:, source_index]
    # SAGA may return float32 probabilities whose rounded row sum differs from
    # one by a few machine units. Normalize in float64 before calibration/loss.
    ordered /= np.sum(ordered, axis=1, keepdims=True)
    return ordered


def _multiclass_brier(
    targets: NDArray[np.int64], probabilities: NDArray[np.float64]
) -> float:
    expected = np.eye(probabilities.shape[1], dtype=np.float64)[targets]
    return float(np.mean(np.sum(np.square(probabilities - expected), axis=1)))


def _top_label_calibration_error(
    targets: NDArray[np.int64], probabilities: NDArray[np.float64]
) -> float:
    predictions = np.argmax(probabilities, axis=1)
    confidence = probabilities[np.arange(len(targets)), predictions]
    correct = (predictions == targets).astype(np.float64)
    return _binned_calibration_error(correct, confidence)


def _binary_calibration_error(
    targets: NDArray[np.int64], probabilities: NDArray[np.float64]
) -> float:
    return _binned_calibration_error(targets.astype(np.float64), probabilities)


def _binned_calibration_error(
    outcomes: NDArray[np.float64], probabilities: NDArray[np.float64]
) -> float:
    result = 0.0
    for index in range(10):
        low = index / 10
        high = (index + 1) / 10
        mask = (probabilities >= low) & (
            (probabilities < high) if index < 9 else (probabilities <= high)
        )
        if np.any(mask):
            result += float(np.mean(mask)) * abs(
                float(np.mean(outcomes[mask])) - float(np.mean(probabilities[mask]))
            )
    return result


def _class_counts(
    targets: NDArray[np.int64], class_names: Sequence[str]
) -> dict[str, int]:
    counts = np.bincount(targets, minlength=len(class_names))
    return {name: int(counts[index]) for index, name in enumerate(class_names)}


def _candidate_key(value: float) -> str:
    return f"c_{value:g}".replace(".", "p")


def _round(value: float) -> float:
    return round(float(value), 12)
