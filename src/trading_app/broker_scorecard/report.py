"""Small deterministic summaries for broker spread observations."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import ceil, floor
from typing import Iterable

from trading_app.schemas import BrokerScorecardRow


@dataclass(frozen=True, slots=True)
class SpreadSummary:
    count: int
    median_points: Decimal
    p90_points: Decimal
    p99_points: Decimal
    maximum_points: Decimal


def summarize_spreads(rows: Iterable[BrokerScorecardRow]) -> SpreadSummary:
    values = sorted(row.spread.spread_points for row in rows)
    if not values:
        raise ValueError("at least one scorecard row is required")
    return SpreadSummary(
        count=len(values),
        median_points=_quantile(values, Decimal("0.50")),
        p90_points=_quantile(values, Decimal("0.90")),
        p99_points=_quantile(values, Decimal("0.99")),
        maximum_points=values[-1],
    )


def _quantile(values: list[Decimal], probability: Decimal) -> Decimal:
    if len(values) == 1:
        return values[0]
    position = probability * Decimal(len(values) - 1)
    lower = floor(position)
    upper = ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - Decimal(lower)
    return values[lower] + (values[upper] - values[lower]) * weight
