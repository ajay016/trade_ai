"""Leakage-safe deterministic baseline plan generation from completed M1 bars."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from enum import StrEnum

from trading_app.schemas import MarketBar
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import TradePlan, TradeSide


class BaselineName(StrEnum):
    NO_TRADE = "NO_TRADE"
    TREND = "TREND"
    MEAN_REVERSION = "MEAN_REVERSION"
    BREAKOUT = "BREAKOUT"


@dataclass(frozen=True, slots=True)
class BaselineConfig:
    lookback_bars: int
    decision_interval_minutes: int
    volume: Decimal
    stop_distance: Decimal
    target_distance: Decimal
    latency_ms: int

    def __post_init__(self) -> None:
        if self.lookback_bars < 2:
            raise ValueError("lookback_bars must be at least 2")
        if self.decision_interval_minutes <= 0:
            raise ValueError("decision_interval_minutes must be positive")
        if self.volume <= 0 or self.stop_distance <= 0 or self.target_distance <= 0:
            raise ValueError("volume and stop/target distances must be positive")
        if self.latency_ms < 0:
            raise ValueError("latency_ms must be non-negative")


def generate_baseline_plans(
    dataset: ReplayDataset,
    baseline: BaselineName,
    config: BaselineConfig,
) -> list[TradePlan]:
    """Generate plans using only bars completed by each signal timestamp."""

    if baseline == BaselineName.NO_TRADE:
        return []
    bars = dataset.bars
    if not bars:
        raise ValueError("baseline generation requires M1 bars")
    if any(bar.timeframe != "M1" for bar in bars):
        raise ValueError("baseline generation currently supports M1 bars only")

    plans: list[TradePlan] = []
    for index in range(config.lookback_bars, len(bars)):
        current = bars[index]
        prior = bars[index - config.lookback_bars : index]
        if not _is_contiguous((*prior, current)):
            continue
        signal_time = current.start_time + timedelta(minutes=1)
        if dataset.requested_end is not None and signal_time >= dataset.requested_end:
            continue
        if signal_time.minute % config.decision_interval_minutes != 0:
            continue
        side = _baseline_side(baseline, current, prior)
        if side is None:
            continue
        plans.append(
            TradePlan(
                simulation_id=_plan_id(baseline, signal_time, side),
                source_run_id=dataset.source_run_id,
                signal_time=signal_time,
                side=side,
                volume=config.volume,
                stop_distance=config.stop_distance,
                target_distance=config.target_distance,
                latency_ms=config.latency_ms,
            )
        )
    return plans


def _baseline_side(
    baseline: BaselineName,
    current: MarketBar,
    prior: tuple[MarketBar, ...],
) -> TradeSide | None:
    if baseline == BaselineName.TREND:
        average_close = sum((bar.close for bar in prior), Decimal("0")) / Decimal(len(prior))
        if current.close > average_close:
            return TradeSide.LONG
        if current.close < average_close:
            return TradeSide.SHORT
        return None

    prior_high = max(bar.high for bar in prior)
    prior_low = min(bar.low for bar in prior)
    if current.close > prior_high:
        return (
            TradeSide.SHORT
            if baseline == BaselineName.MEAN_REVERSION
            else TradeSide.LONG
        )
    if current.close < prior_low:
        return (
            TradeSide.LONG
            if baseline == BaselineName.MEAN_REVERSION
            else TradeSide.SHORT
        )
    return None


def _is_contiguous(bars: tuple[MarketBar, ...]) -> bool:
    one_minute = timedelta(minutes=1)
    return all(
        current.start_time - previous.start_time == one_minute
        for previous, current in zip(bars, bars[1:])
    )


def _plan_id(baseline: BaselineName, signal_time, side: TradeSide) -> str:
    timestamp = signal_time.strftime("%Y%m%dT%H%M%SZ")
    return f"{baseline.value.lower()}-{timestamp}-{side.value.lower()}"
