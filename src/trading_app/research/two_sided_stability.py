"""Development-only feature, regime, and target stability measurements."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class StabilityAuditConfig:
    """Predeclared diagnostic thresholds; none of these select a trading rule."""

    reference_month: str
    distribution_bins: int = 10
    relationship_bins: int = 5
    minimum_bin_rows: int = 30
    moderate_psi: float = 0.10
    severe_psi: float = 0.25
    high_sign_flip_fraction: float = 0.25

    def __post_init__(self) -> None:
        if len(self.reference_month) != 7:
            raise ValueError("reference month must use YYYY-MM")
        if self.distribution_bins < 2 or self.relationship_bins < 2:
            raise ValueError("stability audit requires at least two bins")
        if self.minimum_bin_rows <= 0:
            raise ValueError("minimum bin rows must be positive")
        if not 0 < self.moderate_psi < self.severe_psi:
            raise ValueError("PSI thresholds must be positive and ordered")
        if not 0 <= self.high_sign_flip_fraction <= 1:
            raise ValueError("sign-flip threshold must be between zero and one")


def audit_two_sided_stability(
    *,
    feature_names: Sequence[str],
    values: NDArray[np.float64],
    months: NDArray[np.str_],
    targets: Mapping[tuple[int, str], NDArray[np.float64]],
    horizons: Sequence[int],
    config: StabilityAuditConfig,
) -> dict[str, Any]:
    """Measure drift and conditional relationship changes without fitting a model."""

    _validate_inputs(feature_names, values, months, targets, horizons, config)
    ordered_months = sorted(set(months.tolist()))
    reference_mask = months == config.reference_month
    comparison_months = [month for month in ordered_months if month != config.reference_month]
    feature_details: dict[str, Any] = {}
    distribution_summary = {
        month: {"moderate_features": [], "severe_features": []}
        for month in comparison_months
    }
    relationship_accumulator = {
        month: {"evaluated": 0, "sign_flips": 0, "correlations": []}
        for month in comparison_months
    }

    for feature_index, feature_name in enumerate(feature_names):
        reference = values[reference_mask, feature_index]
        distribution = {
            config.reference_month: _descriptive(reference),
        }
        relationships: dict[str, Any] = {}
        for month in comparison_months:
            comparison = values[months == month, feature_index]
            metrics = _distribution_comparison(
                reference,
                comparison,
                bins=config.distribution_bins,
            )
            distribution[month] = {**_descriptive(comparison), **metrics}
            if metrics["population_stability_index"] >= config.moderate_psi:
                distribution_summary[month]["moderate_features"].append(feature_name)
            if metrics["population_stability_index"] >= config.severe_psi:
                distribution_summary[month]["severe_features"].append(feature_name)

        feature_values = values[:, feature_index]
        for horizon in horizons:
            horizon_result: dict[str, Any] = {}
            for side in ("LONG", "SHORT"):
                target = targets[(horizon, side)]
                reference_profile = _relationship_profile(
                    feature_values[reference_mask],
                    target[reference_mask],
                    reference_values=reference,
                    bins=config.relationship_bins,
                    minimum_bin_rows=config.minimum_bin_rows,
                )
                side_result: dict[str, Any] = {
                    config.reference_month: reference_profile,
                }
                for month in comparison_months:
                    month_mask = months == month
                    profile = _relationship_profile(
                        feature_values[month_mask],
                        target[month_mask],
                        reference_values=reference,
                        bins=config.relationship_bins,
                        minimum_bin_rows=config.minimum_bin_rows,
                    )
                    comparison = _compare_relationships(reference_profile, profile)
                    side_result[month] = {**profile, **comparison}
                    if comparison["evaluable"]:
                        accumulator = relationship_accumulator[month]
                        accumulator["evaluated"] += 1
                        accumulator["sign_flips"] += int(comparison["effect_sign_flipped"])
                        if comparison["bin_mean_correlation"] is not None:
                            accumulator["correlations"].append(
                                comparison["bin_mean_correlation"]
                            )
                horizon_result[side] = side_result
            relationships[str(horizon)] = horizon_result
        feature_details[feature_name] = {
            "distribution": distribution,
            "conditional_outcome_relationships": relationships,
        }

    comparison_summary: dict[str, Any] = {}
    for month in comparison_months:
        distribution = distribution_summary[month]
        relationship = relationship_accumulator[month]
        evaluated = int(relationship["evaluated"])
        flips = int(relationship["sign_flips"])
        correlations = relationship["correlations"]
        comparison_summary[month] = {
            "moderate_distribution_shift_count": len(distribution["moderate_features"]),
            "severe_distribution_shift_count": len(distribution["severe_features"]),
            "moderate_distribution_features": distribution["moderate_features"],
            "severe_distribution_features": distribution["severe_features"],
            "relationship_comparisons_evaluated": evaluated,
            "relationship_sign_flip_count": flips,
            "relationship_sign_flip_fraction": _round(flips / evaluated) if evaluated else None,
            "median_bin_mean_correlation": (
                _round(np.median(correlations)) if correlations else None
            ),
        }

    outcome_by_month = _outcome_summary(months, targets, horizons, ordered_months)
    interpretation = _interpret(
        comparison_summary,
        high_sign_flip_fraction=config.high_sign_flip_fraction,
    )
    return {
        "reference_month": config.reference_month,
        "months": ordered_months,
        "month_row_counts": {
            month: int(np.sum(months == month)) for month in ordered_months
        },
        "outcomes_by_month_and_horizon": outcome_by_month,
        "comparison_summary": comparison_summary,
        "feature_details": feature_details,
        "interpretation": interpretation,
        "method_notes": [
            "PSI_BINS_ARE_FROZEN_FROM_REFERENCE_MONTH_QUANTILES",
            "RELATIONSHIP_BINS_ARE_FROZEN_FROM_REFERENCE_MONTH_QUANTILES",
            "RELATIONSHIP_EFFECT_IS_HIGHEST_BIN_MEAN_MINUS_LOWEST_BIN_MEAN",
            "SIGN_FLIP_IS_DIAGNOSTIC_NOT_A_FEATURE_SELECTION_RULE",
            "OVERLAPPING_HORIZON_LABELS_ARE_NOT_PORTFOLIO_PNL",
        ],
    }


def _distribution_comparison(
    reference: NDArray[np.float64],
    comparison: NDArray[np.float64],
    *,
    bins: int,
) -> dict[str, float]:
    edges = _quantile_edges(reference, bins)
    reference_counts = np.bincount(np.digitize(reference, edges), minlength=len(edges) + 1)
    comparison_counts = np.bincount(
        np.digitize(comparison, edges), minlength=len(edges) + 1
    )
    epsilon = 1e-6
    reference_share = np.maximum(reference_counts / len(reference), epsilon)
    comparison_share = np.maximum(comparison_counts / len(comparison), epsilon)
    psi = np.sum((comparison_share - reference_share) * np.log(comparison_share / reference_share))
    lower, upper = np.quantile(reference, [0.01, 0.99])
    scale = float(np.subtract(*np.quantile(reference, [0.75, 0.25])))
    if scale < 1e-12:
        scale = max(float(np.std(reference)), 1.0)
    return {
        "population_stability_index": _round(psi),
        "normalized_median_shift": _round(
            abs(float(np.median(comparison) - np.median(reference))) / scale
        ),
        "outside_reference_1_99_fraction": _round(
            np.mean((comparison < lower) | (comparison > upper))
        ),
        "outside_reference_min_max_fraction": _round(
            np.mean((comparison < np.min(reference)) | (comparison > np.max(reference)))
        ),
    }


def _relationship_profile(
    values: NDArray[np.float64],
    target: NDArray[np.float64],
    *,
    reference_values: NDArray[np.float64],
    bins: int,
    minimum_bin_rows: int,
) -> dict[str, Any]:
    edges = _quantile_edges(reference_values, bins)
    bucket = np.digitize(values, edges)
    bin_means: dict[str, float] = {}
    bin_rows: dict[str, int] = {}
    for index in range(len(edges) + 1):
        selected = bucket == index
        count = int(np.sum(selected))
        if count >= minimum_bin_rows:
            bin_means[str(index)] = _round(np.mean(target[selected]))
            bin_rows[str(index)] = count
    ordered = sorted(bin_means, key=int)
    effect = (
        _round(bin_means[ordered[-1]] - bin_means[ordered[0]])
        if len(ordered) >= 2
        else None
    )
    return {
        "bin_means": bin_means,
        "bin_rows": bin_rows,
        "high_minus_low_effect_ticks": effect,
        "evaluable": effect is not None,
    }


def _compare_relationships(
    reference: Mapping[str, Any], current: Mapping[str, Any]
) -> dict[str, Any]:
    reference_effect = reference["high_minus_low_effect_ticks"]
    current_effect = current["high_minus_low_effect_ticks"]
    common = sorted(set(reference["bin_means"]) & set(current["bin_means"]), key=int)
    correlation: float | None = None
    if len(common) >= 2:
        left = np.asarray([reference["bin_means"][key] for key in common], dtype=np.float64)
        right = np.asarray([current["bin_means"][key] for key in common], dtype=np.float64)
        if np.std(left) > 1e-12 and np.std(right) > 1e-12:
            correlation = _round(np.corrcoef(left, right)[0, 1])
    evaluable = reference_effect is not None and current_effect is not None
    return {
        "evaluable": evaluable,
        "effect_sign_flipped": bool(
            evaluable and float(reference_effect) * float(current_effect) < 0
        ),
        "bin_mean_correlation": correlation,
    }


def _outcome_summary(
    months: NDArray[np.str_],
    targets: Mapping[tuple[int, str], NDArray[np.float64]],
    horizons: Sequence[int],
    ordered_months: Sequence[str],
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for month in ordered_months:
        selected = months == month
        month_result: dict[str, Any] = {}
        for horizon in horizons:
            long_target = targets[(horizon, "LONG")][selected]
            short_target = targets[(horizon, "SHORT")][selected]
            long_mean = _round(np.mean(long_target))
            short_mean = _round(np.mean(short_target))
            references = {"NO_TRADE": 0.0, "ALWAYS_LONG": long_mean, "ALWAYS_SHORT": short_mean}
            month_result[str(horizon)] = {
                "LONG": {
                    "mean_net_ticks": long_mean,
                    "positive_fraction": _round(np.mean(long_target > 0)),
                },
                "SHORT": {
                    "mean_net_ticks": short_mean,
                    "positive_fraction": _round(np.mean(short_target > 0)),
                },
                "best_constant_reference": max(references, key=references.get),
                "best_constant_mean_ticks_per_row": max(references.values()),
            }
        result[month] = month_result
    return result


def _interpret(
    comparison_summary: Mapping[str, Mapping[str, Any]],
    *,
    high_sign_flip_fraction: float,
) -> dict[str, Any]:
    severe = any(
        int(value["severe_distribution_shift_count"]) > 0
        for value in comparison_summary.values()
    )
    relationship = any(
        value["relationship_sign_flip_fraction"] is not None
        and float(value["relationship_sign_flip_fraction"]) >= high_sign_flip_fraction
        for value in comparison_summary.values()
    )
    if severe and relationship:
        status = "DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED"
        next_action = "AUDIT_ADDITIONAL_POINT_IN_TIME_INFORMATION_AND_TARGET_FORMULATION"
    elif relationship:
        status = "RELATIONSHIP_INSTABILITY_DETECTED"
        next_action = "CHANGE_TARGET_OR_DECISION_FORMULATION_BEFORE_NEW_MODEL"
    elif severe:
        status = "FEATURE_DISTRIBUTION_SHIFT_DETECTED"
        next_action = "ADD_POINT_IN_TIME_REGIME_INFORMATION_BEFORE_NEW_MODEL"
    else:
        status = "NO_LARGE_INSTABILITY_DETECTED_BY_DECLARED_TESTS"
        next_action = "REVIEW_INFORMATION_COVERAGE_BEFORE_NEW_MODEL"
    return {
        "status": status,
        "next_action": next_action,
        "model_promotion_allowed": False,
        "candidate_selected": False,
    }


def _descriptive(values: NDArray[np.float64]) -> dict[str, float | int]:
    return {
        "rows": len(values),
        "mean": _round(np.mean(values)),
        "median": _round(np.median(values)),
        "standard_deviation": _round(np.std(values)),
        "p01": _round(np.quantile(values, 0.01)),
        "p99": _round(np.quantile(values, 0.99)),
    }


def _quantile_edges(values: NDArray[np.float64], bins: int) -> NDArray[np.float64]:
    return np.unique(np.quantile(values, np.linspace(0, 1, bins + 1)[1:-1]))


def _validate_inputs(
    feature_names: Sequence[str],
    values: NDArray[np.float64],
    months: NDArray[np.str_],
    targets: Mapping[tuple[int, str], NDArray[np.float64]],
    horizons: Sequence[int],
    config: StabilityAuditConfig,
) -> None:
    if values.ndim != 2 or values.shape[1] != len(feature_names):
        raise ValueError("stability feature matrix shape does not match names")
    if not len(values) or months.shape != (len(values),) or not np.all(np.isfinite(values)):
        raise ValueError("stability rows are empty, misaligned, or non-finite")
    if config.reference_month not in set(months.tolist()):
        raise ValueError("reference month is absent from stability rows")
    if len(set(months.tolist())) < 2:
        raise ValueError("stability audit requires at least two months")
    for horizon in horizons:
        for side in ("LONG", "SHORT"):
            target = targets.get((horizon, side))
            if target is None or target.shape != (len(values),) or not np.all(np.isfinite(target)):
                raise ValueError(f"stability target is missing or invalid: {horizon} {side}")


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)
