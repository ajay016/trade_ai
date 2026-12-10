"""Past-only tick microstructure features for five-minute XAUUSD checkpoints."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Mapping, Sequence

WINDOWS = (1, 5, 15, 60)
WIDE_SPREAD_POINTS = 20.0
_BASE_FEATURES = (
    "tick_count",
    "tick_intensity_per_minute",
    "active_minute_fraction",
    "quote_change_fraction",
    "bid_direction_imbalance",
    "ask_direction_imbalance",
    "mid_net_return",
    "mid_abs_return_sum",
    "mid_realized_volatility",
    "mean_spread_points",
    "spread_std_points",
    "max_spread_points",
    "wide_spread_fraction",
    "max_gap_seconds",
    "consecutive_duplicate_fraction",
)


def tick_microstructure_feature_names() -> tuple[str, ...]:
    return tuple(f"{name}_{window}m" for window in WINDOWS for name in _BASE_FEATURES)


@dataclass(slots=True)
class TickMinuteAccumulator:
    minute: datetime
    tick_count: int = 0
    comparable_changes: int = 0
    quote_changes: int = 0
    bid_up: int = 0
    bid_down: int = 0
    ask_up: int = 0
    ask_down: int = 0
    consecutive_duplicates: int = 0
    first_mid: float | None = None
    last_mid: float | None = None
    mid_abs_change_sum: float = 0.0
    mid_squared_change_sum: float = 0.0
    spread_sum_points: float = 0.0
    spread_squared_sum_points: float = 0.0
    max_spread_points: float = 0.0
    wide_spread_count: int = 0
    max_gap_seconds: float = 0.0

    def add(
        self,
        *,
        event_time: datetime,
        bid: float,
        ask: float,
        point: float,
        previous: tuple[datetime, float, float] | None,
    ) -> None:
        mid = (bid + ask) / 2.0
        spread = (ask - bid) / point
        self.tick_count += 1
        self.first_mid = mid if self.first_mid is None else self.first_mid
        self.last_mid = mid
        self.spread_sum_points += spread
        self.spread_squared_sum_points += spread * spread
        self.max_spread_points = max(self.max_spread_points, spread)
        self.wide_spread_count += int(spread > WIDE_SPREAD_POINTS)
        if previous is None:
            return
        previous_time, previous_bid, previous_ask = previous
        gap = (event_time - previous_time).total_seconds()
        if gap >= 0:
            self.max_gap_seconds = max(self.max_gap_seconds, gap)
        # A long closure is not a normal quote transition. Recording the gap but
        # excluding its price jump avoids calling a weekend reopen one tick move.
        if gap < 0 or gap > 60:
            return
        self.comparable_changes += 1
        self.consecutive_duplicates += int(
            event_time == previous_time and bid == previous_bid and ask == previous_ask
        )
        changed = bid != previous_bid or ask != previous_ask
        self.quote_changes += int(changed)
        self.bid_up += int(bid > previous_bid)
        self.bid_down += int(bid < previous_bid)
        self.ask_up += int(ask > previous_ask)
        self.ask_down += int(ask < previous_ask)
        previous_mid = (previous_bid + previous_ask) / 2.0
        change = mid - previous_mid
        self.mid_abs_change_sum += abs(change)
        self.mid_squared_change_sum += change * change


def build_tick_microstructure_row(
    checkpoint: datetime,
    *,
    minutes: Mapping[datetime, TickMinuteAccumulator],
) -> dict[str, Any]:
    """Build one row from strictly earlier complete UTC minute buckets."""

    features: dict[str, float | int | None] = {}
    missing_reasons: dict[str, int] = {}
    for window in WINDOWS:
        keys = [checkpoint - timedelta(minutes=offset) for offset in range(window, 0, -1)]
        selected = [minutes[key] for key in keys if key in minutes]
        missing = window - len(selected)
        if missing:
            missing_reasons[f"missing_tick_minutes_{window}m"] = missing
        values = _window_features(selected, expected_minutes=window)
        for name, value in zip(_BASE_FEATURES, values, strict=True):
            features[f"{name}_{window}m"] = value
    return {
        "schema_version": 1,
        "source": "xauusd_tick_microstructure_features",
        "checkpoint_time": checkpoint.isoformat(),
        "latest_allowed_tick_time_exclusive": checkpoint.isoformat(),
        "quality_state": "OK" if not missing_reasons else "DEGRADED",
        "missing_feature_reasons": missing_reasons,
        "features": features,
    }


def _window_features(
    selected: Sequence[TickMinuteAccumulator], *, expected_minutes: int
) -> tuple[float | int | None, ...]:
    if not selected:
        return (None,) * len(_BASE_FEATURES)
    tick_count = sum(value.tick_count for value in selected)
    comparable = sum(value.comparable_changes for value in selected)
    quote_changes = sum(value.quote_changes for value in selected)
    bid_up = sum(value.bid_up for value in selected)
    bid_down = sum(value.bid_down for value in selected)
    ask_up = sum(value.ask_up for value in selected)
    ask_down = sum(value.ask_down for value in selected)
    duplicates = sum(value.consecutive_duplicates for value in selected)
    first_mid = selected[0].first_mid
    last_mid = selected[-1].last_mid
    assert first_mid is not None and last_mid is not None
    spread_sum = sum(value.spread_sum_points for value in selected)
    spread_squared = sum(value.spread_squared_sum_points for value in selected)
    mean_spread = spread_sum / tick_count
    spread_variance = max(spread_squared / tick_count - mean_spread**2, 0.0)
    bid_moves = bid_up + bid_down
    ask_moves = ask_up + ask_down
    return (
        tick_count,
        tick_count / expected_minutes,
        len(selected) / expected_minutes,
        quote_changes / comparable if comparable else 0.0,
        (bid_up - bid_down) / bid_moves if bid_moves else 0.0,
        (ask_up - ask_down) / ask_moves if ask_moves else 0.0,
        last_mid / first_mid - 1.0,
        sum(value.mid_abs_change_sum for value in selected) / first_mid,
        math.sqrt(sum(value.mid_squared_change_sum for value in selected)) / first_mid,
        mean_spread,
        math.sqrt(spread_variance),
        max(value.max_spread_points for value in selected),
        sum(value.wide_spread_count for value in selected) / tick_count,
        max(value.max_gap_seconds for value in selected),
        duplicates / comparable if comparable else 0.0,
    )
