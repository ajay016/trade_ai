"""Fixed-barrier geometry and post-target continuation measurements."""

from __future__ import annotations

from array import array
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Iterable, Mapping

import numpy as np

AUDIT_HORIZONS = (60, 240, 1440)


@dataclass(slots=True)
class NumericSummary:
    """Compact exact values used to report stable diagnostic quantiles."""

    values: array = field(default_factory=lambda: array("d"))

    def add(self, value: float | int) -> None:
        parsed = float(value)
        if np.isfinite(parsed):
            self.values.append(parsed)

    def report(self) -> dict[str, float | int | None]:
        if not self.values:
            return {"count": 0, "p10": None, "p50": None, "p90": None, "p99": None}
        values = np.frombuffer(self.values, dtype=np.float64)
        quantiles = np.quantile(values, (0.10, 0.50, 0.90, 0.99))
        return {
            "count": len(values),
            "p10": _rounded(quantiles[0]),
            "p50": _rounded(quantiles[1]),
            "p90": _rounded(quantiles[2]),
            "p99": _rounded(quantiles[3]),
        }


@dataclass(slots=True)
class PathAggregate:
    count: int = 0
    positive_net_count: int = 0
    net_sum: float = 0.0
    mfe_sum: float = 0.0
    mae_sum: float = 0.0

    def add(self, side: Mapping[str, object]) -> None:
        net = float(side["net_price_ticks"])
        self.count += 1
        self.positive_net_count += int(net > 0)
        self.net_sum += net
        self.mfe_sum += float(side["mfe_ticks"])
        self.mae_sum += float(side["mae_ticks"])

    def report(self) -> dict[str, float | int | None]:
        if not self.count:
            return {
                "count": 0,
                "positive_net_rate": None,
                "mean_net_ticks": None,
                "mean_mfe_ticks": None,
                "mean_mae_ticks": None,
            }
        return {
            "count": self.count,
            "positive_net_rate": _rounded(self.positive_net_count / self.count),
            "mean_net_ticks": _rounded(self.net_sum / self.count),
            "mean_mfe_ticks": _rounded(self.mfe_sum / self.count),
            "mean_mae_ticks": _rounded(self.mae_sum / self.count),
        }


@dataclass(slots=True)
class ContinuationAggregate:
    target_first_count: int = 0
    path_available_count: int = 0
    continued_count: int = 0
    extra_ticks: NumericSummary = field(default_factory=NumericSummary)
    extra_target_ratios: NumericSummary = field(default_factory=NumericSummary)
    known_pre_target_mae_count: int = 0
    pre_target_mae_stop_ratios: NumericSummary = field(default_factory=NumericSummary)

    def report(self) -> dict[str, object]:
        return {
            "target_first_count": self.target_first_count,
            "path_available_count": self.path_available_count,
            "continued_after_target_count": self.continued_count,
            "continued_after_target_rate": (
                _rounded(self.continued_count / self.path_available_count)
                if self.path_available_count
                else None
            ),
            "additional_mfe_ticks": self.extra_ticks.report(),
            "additional_mfe_to_target_ratio": self.extra_target_ratios.report(),
            "known_global_mae_before_or_at_target_count": self.known_pre_target_mae_count,
            "pre_target_mae_to_stop_ratio": self.pre_target_mae_stop_ratios.report(),
        }


@dataclass(slots=True)
class CandidateAggregate:
    row_count: int = 0
    split_counts: Counter[str] = field(default_factory=Counter)
    stop_ticks: NumericSummary = field(default_factory=NumericSummary)
    target_ticks: NumericSummary = field(default_factory=NumericSummary)
    total_cost_ticks: NumericSummary = field(default_factory=NumericSummary)
    target_cost_ratios: NumericSummary = field(default_factory=NumericSummary)
    stop_current_m1_range_ratios: NumericSummary = field(default_factory=NumericSummary)
    stop_average_range_ratios: NumericSummary = field(default_factory=NumericSummary)
    outcomes: dict[str, Counter[str]] = field(
        default_factory=lambda: {"LONG": Counter(), "SHORT": Counter()}
    )
    event_minutes: dict[str, NumericSummary] = field(
        default_factory=lambda: {"LONG": NumericSummary(), "SHORT": NumericSummary()}
    )
    continuation: dict[str, dict[int, ContinuationAggregate]] = field(
        default_factory=lambda: {
            side: {horizon: ContinuationAggregate() for horizon in AUDIT_HORIZONS}
            for side in ("LONG", "SHORT")
        }
    )


def training_volatility_thresholds(rows: Iterable[Mapping[str, object]]) -> tuple[float, float]:
    """Define LOW/MEDIUM/HIGH bins from TRAIN-only 60-minute range values."""

    values = array("d")
    for row in rows:
        features = _features(row)
        value = features.get("avg_range_60m")
        if isinstance(value, (int, float)) and np.isfinite(float(value)):
            values.append(float(value))
    if not values:
        raise ValueError("TRAIN has no finite avg_range_60m values")
    numeric = np.frombuffer(values, dtype=np.float64)
    low, high = np.quantile(numeric, (1 / 3, 2 / 3))
    return float(low), float(high)


def build_geometry_continuation_report(
    joined_rows: Iterable[
        tuple[Mapping[str, object], Mapping[int, Mapping[str, object] | None]]
    ],
    *,
    tick_size: float,
    spread_point_to_ticks: float,
    slippage_ticks_per_side: float,
    commission_ticks_round_trip: float,
    volatility_thresholds: tuple[float, float],
    candidate_lookback_minutes: Mapping[str, int],
) -> dict[str, object]:
    """Measure fixed geometry, costs, path behavior, and target continuation."""

    candidates: dict[str, CandidateAggregate] = defaultdict(CandidateAggregate)
    path_groups: dict[tuple[str, int, str, str, str], PathAggregate] = defaultdict(
        PathAggregate
    )
    total_rows = 0
    path_match_counts: Counter[str] = Counter()
    for row, paths in joined_rows:
        total_rows += 1
        candidate_id = str(row["candidate_id"])
        split = str(row["split"])
        candidate = candidates[candidate_id]
        candidate.row_count += 1
        candidate.split_counts[split] += 1
        stop_ticks = float(row["stop_distance_ticks"])
        target_ticks = float(row["target_distance_ticks"])
        features = _features(row)
        spread_ticks = float(features["spread_points"]) * spread_point_to_ticks
        total_cost = spread_ticks + 2 * slippage_ticks_per_side + commission_ticks_round_trip
        candidate.stop_ticks.add(stop_ticks)
        candidate.target_ticks.add(target_ticks)
        candidate.total_cost_ticks.add(total_cost)
        if target_ticks > 0:
            candidate.target_cost_ratios.add(total_cost / target_ticks)
        current_range_ticks = (
            float(features["high_low_range_1m"])
            * float(features["close_price"])
            / tick_size
        )
        if current_range_ticks > 0:
            candidate.stop_current_m1_range_ratios.add(stop_ticks / current_range_ticks)
        if candidate_id not in candidate_lookback_minutes:
            raise ValueError(f"candidate has no declared lookback: {candidate_id}")
        range_feature = f"avg_range_{candidate_lookback_minutes[candidate_id]}m"
        average_range_ticks = (
            float(features[range_feature]) * float(features["close_price"]) / tick_size
        )
        if average_range_ticks > 0:
            candidate.stop_average_range_ratios.add(stop_ticks / average_range_ticks)

        session = _session(features)
        volatility = _volatility_group(float(features["avg_range_60m"]), volatility_thresholds)
        for side_key, side_name in (("long", "LONG"), ("short", "SHORT")):
            barrier_side = _side(row, side_key)
            outcome = str(barrier_side["outcome"])
            candidate.outcomes[side_name][outcome] += 1
            event_minutes = barrier_side.get("event_time_minutes")
            if event_minutes is not None:
                candidate.event_minutes[side_name].add(float(event_minutes))
            for horizon, path in paths.items():
                continuation = candidate.continuation[side_name][horizon]
                if outcome == "TARGET_FIRST":
                    continuation.target_first_count += 1
                if path is None or path.get("censor_reason") != "COMPLETE":
                    path_match_counts[f"{horizon}:UNAVAILABLE"] += 1
                    continue
                path_side = _side(path, side_key)
                path_match_counts[f"{horizon}:COMPLETE"] += 1
                path_groups[
                    (candidate_id, horizon, session, volatility, side_name)
                ].add(path_side)
                if outcome != "TARGET_FIRST":
                    continue
                continuation.path_available_count += 1
                target_time = float(event_minutes) if event_minutes is not None else float("inf")
                mfe = float(path_side["mfe_ticks"])
                mfe_time = float(path_side["mfe_time_minutes"])
                extra = max(0.0, mfe - target_ticks)
                if mfe_time > target_time and extra > 0:
                    continuation.continued_count += 1
                    continuation.extra_ticks.add(extra)
                    continuation.extra_target_ratios.add(extra / target_ticks)
                mae_time = float(path_side["mae_time_minutes"])
                if mae_time <= target_time:
                    continuation.known_pre_target_mae_count += 1
                    continuation.pre_target_mae_stop_ratios.add(
                        float(path_side["mae_ticks"]) / stop_ticks
                    )

    return {
        "schema_version": 1,
        "source": "xauusd_fixed_barrier_geometry_continuation_audit",
        "row_count": total_rows,
        "volatility_bins": {
            "source": "TRAIN_ONLY_AVG_RANGE_60M_TERCILES",
            "low_upper": volatility_thresholds[0],
            "medium_upper": volatility_thresholds[1],
        },
        "path_match_counts": dict(sorted(path_match_counts.items())),
        "candidates": {
            candidate_id: _candidate_report(candidate)
            for candidate_id, candidate in sorted(candidates.items())
        },
        "path_structure": {
            f"{candidate_id}:{horizon}m:{session}:{volatility}:{side}": aggregate.report()
            for (candidate_id, horizon, session, volatility, side), aggregate in sorted(
                path_groups.items()
            )
        },
        "interpretation_limits": [
            "M1_BAR_PATH_APPROXIMATION_NOT_TICK_EXECUTION",
            "CONTINUATION_REQUIRES_MFE_TIME_AFTER_BARRIER_EVENT",
            "GLOBAL_MAE_BEFORE_TARGET_IS_A_CONSERVATIVE_SUBSET_OF_PRE_TARGET_MAE",
            "OVERLAPPING_CHECKPOINTS_ARE_NOT_A_PORTFOLIO_BACKTEST",
            "NO_HOLDOUT_ROWS_OR_CROSS_HOLDOUT_HORIZONS",
        ],
        "orders_enabled": False,
        "ml_training_performed": False,
        "holdout_file_opened": False,
    }


def _candidate_report(candidate: CandidateAggregate) -> dict[str, object]:
    return {
        "row_count": candidate.row_count,
        "split_counts": dict(sorted(candidate.split_counts.items())),
        "stop_distance_ticks": candidate.stop_ticks.report(),
        "target_distance_ticks": candidate.target_ticks.report(),
        "estimated_round_trip_cost_ticks": candidate.total_cost_ticks.report(),
        "estimated_cost_to_target_ratio": candidate.target_cost_ratios.report(),
        "stop_to_current_m1_range_ratio": candidate.stop_current_m1_range_ratios.report(),
        "stop_to_candidate_average_range_ratio": candidate.stop_average_range_ratios.report(),
        "outcome_counts": {
            side: dict(sorted(counts.items())) for side, counts in candidate.outcomes.items()
        },
        "event_time_minutes": {
            side: values.report() for side, values in candidate.event_minutes.items()
        },
        "continuation_after_target": {
            side: {
                str(horizon): values.report()
                for horizon, values in candidate.continuation[side].items()
            }
            for side in ("LONG", "SHORT")
        },
    }


def _features(row: Mapping[str, object]) -> Mapping[str, object]:
    value = row.get("features")
    if not isinstance(value, Mapping):
        raise ValueError("audit row has no feature object")
    return value


def _side(row: Mapping[str, object], side: str) -> Mapping[str, object]:
    value = row.get(side)
    if not isinstance(value, Mapping):
        raise ValueError(f"audit row has no {side} outcome")
    return value


def _session(features: Mapping[str, object]) -> str:
    active = []
    if int(features.get("session_asia", 0)):
        active.append("ASIA")
    if int(features.get("session_london", 0)):
        active.append("LONDON")
    if int(features.get("session_new_york", 0)):
        active.append("NEW_YORK")
    return "+".join(active) if active else "OTHER"


def _volatility_group(value: float, thresholds: tuple[float, float]) -> str:
    if value <= thresholds[0]:
        return "LOW"
    if value <= thresholds[1]:
        return "MEDIUM"
    return "HIGH"


def _rounded(value: float | np.floating) -> float:
    return round(float(value), 12)
