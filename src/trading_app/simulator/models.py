"""Typed inputs and auditable outputs for offline tick replay."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class TradeSide(StrEnum):
    LONG = "LONG"
    SHORT = "SHORT"


class SimulationStatus(StrEnum):
    COMPLETED = "COMPLETED"
    NO_FILL = "NO_FILL"
    CENSORED = "CENSORED"


class ExitReason(StrEnum):
    TARGET = "TARGET"
    STOP = "STOP"
    END_OF_DATA = "END_OF_DATA"
    DATA_GAP = "DATA_GAP"
    NO_QUOTE_AFTER_LATENCY = "NO_QUOTE_AFTER_LATENCY"


@dataclass(frozen=True, slots=True)
class TradePlan:
    """Offline candidate geometry; this object carries no execution authority."""

    simulation_id: str
    source_run_id: str
    signal_time: datetime
    side: TradeSide
    volume: Decimal
    stop_distance: Decimal
    target_distance: Decimal
    latency_ms: int = 0

    def __post_init__(self) -> None:
        if not self.simulation_id.strip() or not self.source_run_id.strip():
            raise ValueError("simulation_id and source_run_id must not be empty")
        if self.signal_time.tzinfo is None or self.signal_time.utcoffset() is None:
            raise ValueError("signal_time must be timezone-aware")
        if self.volume <= 0:
            raise ValueError("volume must be positive")
        if self.stop_distance <= 0 or self.target_distance <= 0:
            raise ValueError("stop_distance and target_distance must be positive")
        if self.latency_ms < 0:
            raise ValueError("latency_ms must be non-negative")


@dataclass(frozen=True, slots=True)
class SimulationCosts:
    """Explicit deterministic cost and data-quality assumptions."""

    slippage_points: Decimal = Decimal("0")
    commission_per_lot_per_side: Decimal = Decimal("0")
    max_quote_gap_seconds: Decimal = Decimal("5")

    def __post_init__(self) -> None:
        if self.slippage_points < 0 or self.commission_per_lot_per_side < 0:
            raise ValueError("slippage and commission must be non-negative")
        if self.max_quote_gap_seconds <= 0:
            raise ValueError("max_quote_gap_seconds must be positive")


@dataclass(frozen=True, slots=True)
class SimulationResult:
    simulation_id: str
    source_run_id: str
    status: SimulationStatus
    exit_reason: ExitReason
    side: TradeSide
    signal_time: datetime
    volume: Decimal
    ticks_processed: int
    entry_time: datetime | None = None
    exit_time: datetime | None = None
    entry_price: Decimal | None = None
    exit_price: Decimal | None = None
    stop_price: Decimal | None = None
    target_price: Decimal | None = None
    entry_spread_price: Decimal | None = None
    actual_entry_latency_ms: int | None = None
    gross_pnl: Decimal | None = None
    commission: Decimal | None = None
    net_pnl: Decimal | None = None
    mfe_price: Decimal | None = None
    mae_price: Decimal | None = None
    observed_gap_seconds: Decimal | None = None

    @property
    def completed(self) -> bool:
        return self.status == SimulationStatus.COMPLETED
