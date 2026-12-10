"""Diagnostics for scale and path sensitivity of two-sided forecast targets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class TargetSeries:
    close_net_ticks: NDArray[np.float64]
    best_exit_net_ticks: NDArray[np.float64]
    mfe_ticks: NDArray[np.float64]
    mae_ticks: NDArray[np.float64]
    round_trip_cost_ticks: NDArray[np.float64]
    volatility_scale_ticks: NDArray[np.float64]
    stop_distance_ticks: Mapping[float, NDArray[np.float64]]
    stop_touched: Mapping[float, NDArray[np.bool_]]


@dataclass(frozen=True, slots=True)
class TargetAuditConfig:
    """Frozen diagnostic boundaries; these do not select a trading target."""

    complete_months: tuple[str, ...]
    partial_months: tuple[str, ...] = ()
    meaningful_mfe_cost_multiple: float = 2.0
    normalization_improvement_ratio: float = 0.80
    high_giveback_fraction: float = 0.25
    high_stopped_winner_fraction: float = 0.20

    def __post_init__(self) -> None:
        if len(self.complete_months) < 2 or len(set(self.complete_months)) != len(
            self.complete_months
        ):
            raise ValueError("target audit requires unique complete months")
        if set(self.complete_months) & set(self.partial_months):
            raise ValueError("complete and partial target-audit months overlap")
        if self.meaningful_mfe_cost_multiple <= 0:
            raise ValueError("meaningful MFE cost multiple must be positive")
        if not 0 < self.normalization_improvement_ratio < 1:
            raise ValueError("normalization improvement ratio must be between zero and one")
        for value in (self.high_giveback_fraction, self.high_stopped_winner_fraction):
            if not 0 <= value <= 1:
                raise ValueError("target-audit fractions must be between zero and one")


def audit_target_formulations(
    *,
    months: NDArray[np.str_],
    series: Mapping[tuple[int, str], TargetSeries],
    horizons: Sequence[int],
    stop_multipliers: Sequence[float],
    config: TargetAuditConfig,
) -> dict[str, Any]:
    """Compare absolute close labels with normalized and path-aware diagnostics."""

    _validate_inputs(months, series, horizons, stop_multipliers, config)
    all_months = list(config.complete_months) + list(config.partial_months)
    by_target: dict[str, Any] = {}
    stability: dict[str, Any] = {}
    aggregate = {
        "pair_count": 0,
        "normalization_helped_count": 0,
        "high_giveback_count": 0,
        "high_stopped_winner_count": 0,
    }
    for horizon in horizons:
        horizon_result: dict[str, Any] = {}
        horizon_stability: dict[str, Any] = {}
        for side in ("LONG", "SHORT"):
            target = series[(horizon, side)]
            normalized_close = target.close_net_ticks / target.volatility_scale_ticks
            normalized_mfe = target.mfe_ticks / target.volatility_scale_ticks
            normalized_mae = target.mae_ticks / target.volatility_scale_ticks
            month_result: dict[str, Any] = {}
            for month in all_months:
                selected = months == month
                month_result[month] = _month_metrics(
                    target,
                    normalized_close=normalized_close,
                    normalized_mfe=normalized_mfe,
                    normalized_mae=normalized_mae,
                    selected=selected,
                    stop_multipliers=stop_multipliers,
                    meaningful_mfe_cost_multiple=config.meaningful_mfe_cost_multiple,
                )
            stability_result = _stability_metrics(
                months,
                target.close_net_ticks,
                normalized_close,
                complete_months=config.complete_months,
                improvement_ratio=config.normalization_improvement_ratio,
            )
            pooled = _month_metrics(
                target,
                normalized_close=normalized_close,
                normalized_mfe=normalized_mfe,
                normalized_mae=normalized_mae,
                selected=np.isin(months, config.complete_months),
                stop_multipliers=stop_multipliers,
                meaningful_mfe_cost_multiple=config.meaningful_mfe_cost_multiple,
            )
            stopped_winner_high = any(
                value["positive_close_after_touch_fraction"] is not None
                and float(value["positive_close_after_touch_fraction"])
                >= config.high_stopped_winner_fraction
                for value in pooled["protective_stop_paths"].values()
            )
            giveback_high = (
                pooled["meaningful_opportunity"]["gave_back_to_nonpositive_close_fraction"]
                is not None
                and float(
                    pooled["meaningful_opportunity"][
                        "gave_back_to_nonpositive_close_fraction"
                    ]
                )
                >= config.high_giveback_fraction
            )
            stability_result["high_giveback_detected"] = giveback_high
            stability_result["high_stopped_winner_fraction_detected"] = stopped_winner_high
            horizon_result[side] = {"complete_months_pooled": pooled, "by_month": month_result}
            horizon_stability[side] = stability_result
            aggregate["pair_count"] += 1
            aggregate["normalization_helped_count"] += int(
                stability_result["normalization_materially_reduced_month_dispersion"]
            )
            aggregate["high_giveback_count"] += int(giveback_high)
            aggregate["high_stopped_winner_count"] += int(stopped_winner_high)
        by_target[str(horizon)] = horizon_result
        stability[str(horizon)] = horizon_stability

    pair_count = aggregate["pair_count"]
    aggregate.update(
        {
            "normalization_helped_fraction": _round(
                aggregate["normalization_helped_count"] / pair_count
            ),
            "high_giveback_fraction_of_pairs": _round(
                aggregate["high_giveback_count"] / pair_count
            ),
            "high_stopped_winner_fraction_of_pairs": _round(
                aggregate["high_stopped_winner_count"] / pair_count
            ),
        }
    )
    interpretation = _interpret(aggregate)
    return {
        "complete_months_used_for_stability": list(config.complete_months),
        "partial_months_reported_but_excluded_from_stability": list(
            config.partial_months
        ),
        "by_horizon_side_and_month": by_target,
        "stability_by_horizon_and_side": stability,
        "aggregate_diagnostics": aggregate,
        "interpretation": interpretation,
        "method_notes": [
            "VOLATILITY_SCALE_USES_ONLY_A_COMPLETED_PRE_ENTRY_TIMEFRAME_RANGE",
            "SCALE_FLOOR_IS_MAX_OF_RANGE_ROUND_TRIP_COST_AND_ONE_TICK",
            "MEANINGFUL_MFE_REQUIRES_DECLARED_MULTIPLE_OF_ROUND_TRIP_COST",
            "MFE_AND_BEST_EXIT_ARE_HINDSIGHT_PATH_DIAGNOSTICS_NOT_EXECUTION_RULES",
            "PARTIAL_MONTHS_DO_NOT_AFFECT_STABILITY_CONCLUSION",
            "OVERLAPPING_HORIZON_LABELS_ARE_NOT_PORTFOLIO_PNL",
        ],
    }


def _month_metrics(
    target: TargetSeries,
    *,
    normalized_close: NDArray[np.float64],
    normalized_mfe: NDArray[np.float64],
    normalized_mae: NDArray[np.float64],
    selected: NDArray[np.bool_],
    stop_multipliers: Sequence[float],
    meaningful_mfe_cost_multiple: float,
) -> dict[str, Any]:
    close = target.close_net_ticks[selected]
    best_exit = target.best_exit_net_ticks[selected]
    mfe = target.mfe_ticks[selected]
    mae = target.mae_ticks[selected]
    cost = target.round_trip_cost_ticks[selected]
    meaningful = mfe >= meaningful_mfe_cost_multiple * cost
    gave_back = meaningful & (close <= 0)
    capture = np.divide(
        close,
        best_exit,
        out=np.full_like(close, np.nan),
        where=mfe > 0,
    )
    stop_metrics: dict[str, Any] = {}
    for multiplier in stop_multipliers:
        touched = target.stop_touched[multiplier][selected]
        touched_count = int(np.sum(touched))
        stop_metrics[str(multiplier)] = {
            "median_distance_ticks": _round(
                np.median(target.stop_distance_ticks[multiplier][selected])
            ),
            "touch_fraction": _round(np.mean(touched)),
            "positive_close_after_touch_fraction": (
                _round(np.mean(close[touched] > 0)) if touched_count else None
            ),
            "touch_count": touched_count,
        }
    finite_capture = capture[np.isfinite(capture)]
    return {
        "rows": int(np.sum(selected)),
        "raw_close_net_ticks": _distribution(close),
        "best_exit_net_ticks": _distribution(best_exit),
        "normalized_close_net": _distribution(normalized_close[selected]),
        "mfe_ticks": _distribution(mfe),
        "mae_ticks": _distribution(mae),
        "normalized_mfe": _distribution(normalized_mfe[selected]),
        "normalized_mae": _distribution(normalized_mae[selected]),
        "positive_close_fraction": _round(np.mean(close > 0)),
        "mfe_to_mae_sum_ratio": (
            _round(np.sum(mfe) / np.sum(mae)) if np.sum(mae) > 0 else None
        ),
        "close_to_best_exit_capture": {
            "evaluable_rows": len(finite_capture),
            "median_fraction": (
                _round(np.median(finite_capture)) if len(finite_capture) else None
            ),
            "negative_fraction": (
                _round(np.mean(finite_capture < 0)) if len(finite_capture) else None
            ),
        },
        "meaningful_opportunity": {
            "rows": int(np.sum(meaningful)),
            "fraction": _round(np.mean(meaningful)),
            "gave_back_to_nonpositive_close_fraction": (
                _round(np.sum(gave_back) / np.sum(meaningful))
                if np.sum(meaningful)
                else None
            ),
        },
        "protective_stop_paths": stop_metrics,
    }


def _stability_metrics(
    months: NDArray[np.str_],
    raw: NDArray[np.float64],
    normalized: NDArray[np.float64],
    *,
    complete_months: Sequence[str],
    improvement_ratio: float,
) -> dict[str, Any]:
    complete = np.isin(months, complete_months)
    raw_means = [float(np.mean(raw[months == month])) for month in complete_months]
    normalized_means = [
        float(np.mean(normalized[months == month])) for month in complete_months
    ]
    raw_dispersion = _effect_dispersion(raw[complete], raw_means)
    normalized_dispersion = _effect_dispersion(normalized[complete], normalized_means)
    ratio = (
        normalized_dispersion / raw_dispersion
        if raw_dispersion > 1e-12
        else float("inf")
    )
    return {
        "raw_month_means": {
            month: _round(value) for month, value in zip(complete_months, raw_means)
        },
        "normalized_month_means": {
            month: _round(value)
            for month, value in zip(complete_months, normalized_means)
        },
        "raw_month_effect_dispersion": _round(raw_dispersion),
        "normalized_month_effect_dispersion": _round(normalized_dispersion),
        "normalized_to_raw_dispersion_ratio": (
            _round(ratio) if np.isfinite(ratio) else None
        ),
        "normalization_materially_reduced_month_dispersion": bool(
            np.isfinite(ratio) and ratio <= improvement_ratio
        ),
        "raw_mean_sign_switches": _sign_switches(raw_means),
        "normalized_mean_sign_switches": _sign_switches(normalized_means),
    }


def _effect_dispersion(values: NDArray[np.float64], month_means: Sequence[float]) -> float:
    scale = float(np.std(values))
    return float(np.std(month_means) / scale) if scale > 1e-12 else 0.0


def _sign_switches(values: Sequence[float]) -> int:
    signs = [int(np.sign(value)) for value in values]
    return sum(left != 0 and right != 0 and left != right for left, right in zip(signs, signs[1:]))


def _interpret(aggregate: Mapping[str, Any]) -> dict[str, Any]:
    pair_count = int(aggregate["pair_count"])
    majority = pair_count // 2 + 1
    normalization = int(aggregate["normalization_helped_count"]) >= majority
    giveback = int(aggregate["high_giveback_count"]) >= majority
    if normalization and giveback:
        status = "SCALE_AND_FIXED_CLOSE_PATH_SENSITIVITY_DETECTED"
        next_action = "DESIGN_NORMALIZED_OPPORTUNITY_AND_LIFECYCLE_TARGET_CONTRACT"
    elif giveback:
        status = "FIXED_HORIZON_CLOSE_LOSES_PATH_INFORMATION"
        next_action = "DESIGN_SEPARATE_ENTRY_OPPORTUNITY_AND_CONTINUATION_TARGETS"
    elif normalization:
        status = "ABSOLUTE_TICK_TARGET_IS_SCALE_SENSITIVE"
        next_action = "DESIGN_VOLATILITY_NORMALIZED_OPPORTUNITY_TARGET"
    else:
        status = "NO_CLEAR_TARGET_REPLACEMENT_FROM_DECLARED_AUDIT"
        next_action = "AUDIT_ADDITIONAL_POINT_IN_TIME_INFORMATION"
    return {
        "status": status,
        "next_action": next_action,
        "target_approved": False,
        "candidate_selected": False,
        "model_training_allowed_from_this_audit": False,
    }


def _distribution(values: NDArray[np.float64]) -> dict[str, float]:
    return {
        "mean": _round(np.mean(values)),
        "median": _round(np.median(values)),
        "standard_deviation": _round(np.std(values)),
        "p10": _round(np.quantile(values, 0.10)),
        "p90": _round(np.quantile(values, 0.90)),
    }


def _validate_inputs(
    months: NDArray[np.str_],
    series: Mapping[tuple[int, str], TargetSeries],
    horizons: Sequence[int],
    stop_multipliers: Sequence[float],
    config: TargetAuditConfig,
) -> None:
    if not len(months):
        raise ValueError("target audit has no rows")
    if not set(config.complete_months).issubset(set(months.tolist())):
        raise ValueError("target audit is missing a complete month")
    expected = (len(months),)
    for horizon in horizons:
        for side in ("LONG", "SHORT"):
            target = series.get((horizon, side))
            if target is None:
                raise ValueError(f"target series is missing: {horizon} {side}")
            arrays = (
                target.close_net_ticks,
                target.best_exit_net_ticks,
                target.mfe_ticks,
                target.mae_ticks,
                target.round_trip_cost_ticks,
                target.volatility_scale_ticks,
            )
            if any(value.shape != expected or not np.all(np.isfinite(value)) for value in arrays):
                raise ValueError(f"target series is invalid: {horizon} {side}")
            if np.any(target.volatility_scale_ticks <= 0):
                raise ValueError("target volatility scale must be positive")
            for multiplier in stop_multipliers:
                if (
                    multiplier not in target.stop_touched
                    or multiplier not in target.stop_distance_ticks
                ):
                    raise ValueError("target stop multiplier is missing")


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)
