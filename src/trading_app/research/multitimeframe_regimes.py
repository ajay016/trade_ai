"""No-training summaries for predeclared XAUUSD multi-timeframe regimes."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

DEFAULT_NET_THRESHOLDS = (0.0, 50.0, 100.0, 200.0)


@dataclass(slots=True)
class RegimeStats:
    """Accumulate executable-side outcomes without fitting any parameters."""

    thresholds: tuple[float, ...] = DEFAULT_NET_THRESHOLDS
    count: int = 0
    long_sum: float = 0.0
    short_sum: float = 0.0
    oracle_sum: float = 0.0
    trend_sum: float = 0.0
    contrarian_sum: float = 0.0
    directed_count: int = 0
    opportunity_counts: dict[float, int] = field(default_factory=lambda: defaultdict(int))
    trend_threshold_counts: dict[float, int] = field(default_factory=lambda: defaultdict(int))

    def add(self, *, long_net: float, short_net: float, direction: int) -> None:
        self.count += 1
        self.long_sum += long_net
        self.short_sum += short_net
        best = max(long_net, short_net)
        self.oracle_sum += max(0.0, best)
        for threshold in self.thresholds:
            if best >= threshold:
                self.opportunity_counts[threshold] += 1
        if direction:
            self.directed_count += 1
            selected = long_net if direction > 0 else short_net
            opposite = short_net if direction > 0 else long_net
            self.trend_sum += selected
            self.contrarian_sum += opposite
            for threshold in self.thresholds:
                if selected >= threshold:
                    self.trend_threshold_counts[threshold] += 1

    def report(self) -> dict[str, object]:
        if not self.count:
            return {"count": 0}
        return {
            "count": self.count,
            "long_mean_net_ticks": _round(self.long_sum / self.count),
            "short_mean_net_ticks": _round(self.short_sum / self.count),
            # This uses the better future side and is only an opportunity ceiling,
            # never a result a real decision rule could know at entry time.
            "hindsight_oracle_mean_net_ticks": _round(self.oracle_sum / self.count),
            "opportunity_rate_by_minimum_net_ticks": {
                _threshold_name(value): _round(self.opportunity_counts[value] / self.count)
                for value in self.thresholds
            },
            "directed_count": self.directed_count,
            "trend_reference_mean_net_ticks": (
                _round(self.trend_sum / self.directed_count)
                if self.directed_count else None
            ),
            "trend_reference_rate_by_minimum_net_ticks": (
                {
                    _threshold_name(value): _round(
                        self.trend_threshold_counts[value] / self.directed_count
                    )
                    for value in self.thresholds
                }
                if self.directed_count else None
            ),
            "contrarian_reference_mean_net_ticks": (
                _round(self.contrarian_sum / self.directed_count)
                if self.directed_count else None
            ),
        }


def classify_regimes(
    features: Mapping[str, Any],
    *,
    volatility_thresholds: tuple[float, float],
    spread_thresholds: tuple[float, float],
) -> dict[str, str]:
    """Map one past-only context row to fixed, human-readable regime buckets."""

    lower = [int(features[f"{name}_trend_direction"]) for name in ("m15", "m30")]
    higher = [int(features[f"{name}_trend_direction"]) for name in ("h1", "h4", "d1")]
    if all(value == 1 for value in lower + higher):
        trend = "ALL_ALIGNED_LONG"
    elif all(value == -1 for value in lower + higher):
        trend = "ALL_ALIGNED_SHORT"
    elif all(value == 1 for value in higher):
        trend = "HIGHER_ALIGNED_LONG"
    elif all(value == -1 for value in higher):
        trend = "HIGHER_ALIGNED_SHORT"
    else:
        trend = "MIXED"
    return {
        "trend_regime": trend,
        "volatility_regime": _tertile(
            float(features["h1_avg_m1_range_ticks"]), volatility_thresholds
        ),
        "spread_regime": _tertile(float(features["spread_points"]), spread_thresholds),
        "session": _session(features),
    }


def trend_direction(regime: str) -> int:
    if regime.endswith("LONG"):
        return 1
    if regime.endswith("SHORT"):
        return -1
    return 0


def summarize_regime_rows(
    rows: Iterable[tuple[str, int, Mapping[str, Any], Mapping[str, Any]]],
    *,
    volatility_thresholds: tuple[float, float],
    spread_thresholds: tuple[float, float],
    net_thresholds: tuple[float, ...] = DEFAULT_NET_THRESHOLDS,
) -> dict[str, object]:
    """Summarize period/horizon/regime cells from joined context and labels."""

    cells: dict[tuple[str, int, str, str], RegimeStats] = {}
    joined_counts: dict[str, int] = defaultdict(int)
    for period, horizon, features, label in rows:
        regimes = classify_regimes(
            features,
            volatility_thresholds=volatility_thresholds,
            spread_thresholds=spread_thresholds,
        )
        direction = trend_direction(regimes["trend_regime"])
        long_net = float(label["long"]["net_price_ticks"])
        short_net = float(label["short"]["net_price_ticks"])
        joined_counts[period] += 1
        groups = {"overall": "ALL", **regimes}
        for dimension, value in groups.items():
            key = (period, horizon, dimension, value)
            stats = cells.setdefault(key, RegimeStats(net_thresholds))
            stats.add(long_net=long_net, short_net=short_net, direction=direction)

    periods: dict[str, dict[str, Any]] = {}
    for (period, horizon, dimension, value), stats in sorted(cells.items()):
        horizon_report = periods.setdefault(period, {}).setdefault(str(horizon), {})
        horizon_report.setdefault(dimension, {})[value] = stats.report()
    return {
        "joined_label_rows_by_period": dict(sorted(joined_counts.items())),
        "periods": periods,
        "repeatable_positive_trend_cells": _repeatable_cells(periods),
    }


def quantile_pair(values: Iterable[float]) -> tuple[float, float]:
    selected = sorted(float(value) for value in values)
    if not selected:
        raise ValueError("cannot calculate regime thresholds from no rows")
    return selected[(len(selected) - 1) // 3], selected[(2 * (len(selected) - 1)) // 3]


def _repeatable_cells(periods: Mapping[str, Any]) -> list[dict[str, object]]:
    calibration = periods.get("CALIBRATION", {})
    confirmation = periods.get("CONFIRMATION", {})
    repeated = []
    for horizon, calibration_report in calibration.items():
        confirmation_report = confirmation.get(horizon, {})
        for regime, first in calibration_report.get("trend_regime", {}).items():
            second = confirmation_report.get("trend_regime", {}).get(regime)
            if not second or regime == "MIXED":
                continue
            if min(first["directed_count"], second["directed_count"]) < 200:
                continue
            if (
                first["trend_reference_mean_net_ticks"] > 0
                and second["trend_reference_mean_net_ticks"] > 0
            ):
                repeated.append(
                    {
                        "horizon_minutes": int(horizon),
                        "trend_regime": regime,
                        "calibration_mean_net_ticks": first["trend_reference_mean_net_ticks"],
                        "confirmation_mean_net_ticks": second["trend_reference_mean_net_ticks"],
                        "calibration_rows": first["directed_count"],
                        "confirmation_rows": second["directed_count"],
                    }
                )
    return repeated


def _tertile(value: float, thresholds: tuple[float, float]) -> str:
    if value <= thresholds[0]:
        return "LOW"
    if value <= thresholds[1]:
        return "MEDIUM"
    return "HIGH"


def _session(features: Mapping[str, Any]) -> str:
    london = bool(features["session_london"])
    new_york = bool(features["session_new_york"])
    if london and new_york:
        return "LONDON_NEW_YORK_OVERLAP"
    if new_york:
        return "NEW_YORK"
    if london:
        return "LONDON"
    if bool(features["session_asia"]):
        return "ASIA"
    return "OTHER"


def _threshold_name(value: float) -> str:
    return str(int(value)) if value.is_integer() else str(value)


def _round(value: float) -> float:
    return round(value, 12)
