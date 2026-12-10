"""Typed point-in-time records shared by the initial project modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Mapping


class CanonicalSymbol(StrEnum):
    XAUUSD = "XAUUSD"
    BTCUSD = "BTCUSD"
    ETHUSD = "ETHUSD"


class DataQualityState(StrEnum):
    OK = "OK"
    DEGRADED = "DEGRADED"
    BLOCKED = "BLOCKED"


class DecisionAction(StrEnum):
    NO_TRADE = "NO_TRADE"
    WAIT = "WAIT"
    LONG = "LONG"
    SHORT = "SHORT"
    HOLD = "HOLD"
    REDUCE = "REDUCE"
    EXIT = "EXIT"


class SourceTimestampStatus(StrEnum):
    OK = "OK"
    MISSING = "MISSING"
    FUTURE_ADJUSTED = "FUTURE_ADJUSTED"


class AvailabilityState(StrEnum):
    """Read-only broker-history availability state."""

    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class MT5DemoIdentity:
    """Non-secret identity fields for the connected MT5 demo terminal."""

    observed_at: datetime
    server: str | None
    company: str | None
    currency: str | None
    trade_mode: int | None

    def __post_init__(self) -> None:
        _require_aware(self.observed_at, "observed_at")


@dataclass(frozen=True, slots=True)
class BrokerSymbolMetadata:
    """Safe symbol-catalog fields; no quotes or account identifiers."""

    observed_at: datetime
    broker_symbol: str
    path: str | None
    description: str | None
    currency_base: str | None
    currency_profit: str | None
    digits: int
    point: Decimal
    trade_mode: int | None
    visible: bool
    selected: bool
    custom: bool
    start_time: datetime | None = None
    expiration_time: datetime | None = None

    def __post_init__(self) -> None:
        _require_aware(self.observed_at, "observed_at")
        if not self.broker_symbol.strip():
            raise ValueError("broker_symbol must not be empty")
        if self.digits < 0 or self.point < 0:
            raise ValueError("symbol digits and point must be non-negative")
        for name in ("start_time", "expiration_time"):
            value = getattr(self, name)
            if value is not None:
                _require_aware(value, name)
        if (
            self.start_time is not None
            and self.expiration_time is not None
            and self.start_time > self.expiration_time
        ):
            raise ValueError("symbol start_time must not follow expiration_time")


@dataclass(frozen=True, slots=True)
class BarHistoryAvailability:
    """Count and boundary metadata from a capped MT5 bar-history probe."""

    observed_at: datetime
    broker_symbol: str
    timeframe: str
    state: AvailabilityState
    bar_count: int
    first_bar_time: datetime | None
    last_bar_time: datetime | None
    requested_max_bars: int
    cap_reached: bool

    def __post_init__(self) -> None:
        _require_aware(self.observed_at, "observed_at")
        if not self.broker_symbol.strip() or not self.timeframe.strip():
            raise ValueError("availability symbol and timeframe must not be empty")
        if self.bar_count < 0 or self.requested_max_bars <= 0:
            raise ValueError("availability bar counts are invalid")
        for name in ("first_bar_time", "last_bar_time"):
            value = getattr(self, name)
            if value is not None:
                _require_aware(value, name)
        if self.state == AvailabilityState.AVAILABLE:
            if self.bar_count == 0 or self.first_bar_time is None or self.last_bar_time is None:
                raise ValueError("available history requires count and boundaries")
        elif self.bar_count or self.first_bar_time is not None or self.last_bar_time is not None:
            raise ValueError("unavailable history cannot contain bars")
        if self.cap_reached and self.bar_count < self.requested_max_bars:
            raise ValueError("history cap cannot be reached below the requested count")


@dataclass(frozen=True, slots=True)
class SymbolSpecification:
    """Broker-observed contract and trading rules at a point in time."""

    canonical_symbol: CanonicalSymbol
    broker_symbol: str
    observed_at: datetime
    digits: int
    point: Decimal
    tick_size: Decimal
    tick_value: Decimal
    contract_size: Decimal
    volume_min: Decimal
    volume_max: Decimal
    volume_step: Decimal
    stops_level_points: int
    freeze_level_points: int
    trade_enabled: bool
    filling_modes: tuple[str, ...] = ()
    currency_base: str | None = None
    currency_profit: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self) -> None:
        _require_aware(self.observed_at, "observed_at")
        if not self.broker_symbol.strip():
            raise ValueError("broker_symbol must not be empty")
        if self.digits < 0:
            raise ValueError("digits must be non-negative")
        for name in (
            "point",
            "tick_size",
            "contract_size",
            "volume_min",
            "volume_max",
            "volume_step",
        ):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if self.tick_value < 0:
            raise ValueError("tick_value must be non-negative")
        if self.volume_min > self.volume_max:
            raise ValueError("volume_min must not exceed volume_max")
        if self.stops_level_points < 0 or self.freeze_level_points < 0:
            raise ValueError("stop and freeze levels must be non-negative")


@dataclass(frozen=True, slots=True)
class MarketTick:
    """Executable broker quote with event and local arrival timestamps."""

    canonical_symbol: CanonicalSymbol
    broker_symbol: str
    event_time: datetime
    received_at: datetime
    bid: Decimal
    ask: Decimal
    last: Decimal | None = None
    volume: Decimal | None = None
    flags: int = 0
    sequence_or_hash: str | None = None
    source_event_time: datetime | None = None
    source_timestamp_status: SourceTimestampStatus = SourceTimestampStatus.MISSING
    source_time_raw: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self) -> None:
        _require_aware(self.event_time, "event_time")
        _require_aware(self.received_at, "received_at")
        if self.source_event_time is not None:
            _require_aware(self.source_event_time, "source_event_time")
        if not self.broker_symbol.strip():
            raise ValueError("broker_symbol must not be empty")
        if self.bid <= 0 or self.ask <= 0:
            raise ValueError("bid and ask must be positive")
        if self.ask < self.bid:
            raise ValueError("ask must be greater than or equal to bid")
        if self.last is not None and self.last <= 0:
            raise ValueError("last must be positive when supplied")
        if self.volume is not None and self.volume < 0:
            raise ValueError("volume must be non-negative when supplied")

    @property
    def spread(self) -> Decimal:
        return self.ask - self.bid

    @property
    def source_time_offset_ms(self) -> int | None:
        """Local receive time minus source timestamp in milliseconds."""

        if self.source_event_time is None:
            return None
        return int((self.received_at - self.source_event_time).total_seconds() * 1000)


@dataclass(frozen=True, slots=True)
class HistoricalMarketTick:
    """Broker tick returned by an MT5 historical range request.

    ``retrieved_at`` is when Python downloaded the row, not when the broker first
    delivered it live. Historical rows therefore cannot measure live feed latency.
    """

    canonical_symbol: CanonicalSymbol
    broker_symbol: str
    event_time: datetime
    retrieved_at: datetime
    bid: Decimal
    ask: Decimal
    last: Decimal | None = None
    volume: Decimal | None = None
    volume_real: Decimal | None = None
    flags: int = 0
    source_time_raw: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self) -> None:
        _require_aware(self.event_time, "event_time")
        _require_aware(self.retrieved_at, "retrieved_at")
        if not self.broker_symbol.strip():
            raise ValueError("broker_symbol must not be empty")
        if self.bid <= 0 or self.ask <= 0:
            raise ValueError("bid and ask must be positive")
        if self.ask < self.bid:
            raise ValueError("ask must be greater than or equal to bid")
        for name in ("last", "volume", "volume_real"):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"{name} must be non-negative when supplied")

    @property
    def spread(self) -> Decimal:
        return self.ask - self.bid


@dataclass(frozen=True, slots=True)
class MarketBar:
    """One broker OHLC bar returned by an MT5 historical range request."""

    canonical_symbol: CanonicalSymbol
    broker_symbol: str
    timeframe: str
    start_time: datetime
    retrieved_at: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    tick_volume: int
    spread_points: int
    real_volume: Decimal
    source_time_raw: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self) -> None:
        _require_aware(self.start_time, "start_time")
        _require_aware(self.retrieved_at, "retrieved_at")
        if not self.broker_symbol.strip() or not self.timeframe.strip():
            raise ValueError("broker_symbol and timeframe must not be empty")
        if min(self.open, self.high, self.low, self.close) <= 0:
            raise ValueError("OHLC prices must be positive")
        if self.high < max(self.open, self.close) or self.low > min(self.open, self.close):
            raise ValueError("bar high/low do not contain open and close")
        if self.high < self.low:
            raise ValueError("bar high must not be below bar low")
        if self.tick_volume < 0 or self.spread_points < 0 or self.real_volume < 0:
            raise ValueError("bar volume and spread fields must be non-negative")


@dataclass(frozen=True, slots=True)
class SpreadObservation:
    canonical_symbol: CanonicalSymbol
    broker_symbol: str
    event_time: datetime
    received_at: datetime
    bid: Decimal
    ask: Decimal
    spread_price: Decimal
    spread_points: Decimal
    tick_age_ms: int

    @classmethod
    def from_tick(cls, tick: MarketTick, specification: SymbolSpecification) -> SpreadObservation:
        if tick.broker_symbol != specification.broker_symbol:
            raise ValueError("tick and specification broker symbols do not match")
        age_ms = max(0, int((tick.received_at - tick.event_time).total_seconds() * 1000))
        return cls(
            canonical_symbol=tick.canonical_symbol,
            broker_symbol=tick.broker_symbol,
            event_time=tick.event_time,
            received_at=tick.received_at,
            bid=tick.bid,
            ask=tick.ask,
            spread_price=tick.spread,
            spread_points=tick.spread / specification.point,
            tick_age_ms=age_ms,
        )


@dataclass(frozen=True, slots=True)
class BrokerScorecardRow:
    """One point-in-time broker measurement suitable for later persistence."""

    broker_name: str
    account_type: str
    broker_server: str
    collected_at: datetime
    specification: SymbolSpecification
    spread: SpreadObservation
    quality_state: DataQualityState = DataQualityState.OK
    notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_aware(self.collected_at, "collected_at")
        if not self.broker_name.strip() or not self.broker_server.strip():
            raise ValueError("broker_name and broker_server must not be empty")
        if self.account_type.lower() != "demo":
            raise ValueError("initial scorecards are demo-only")
        if self.specification.broker_symbol != self.spread.broker_symbol:
            raise ValueError("scorecard specification and spread symbols do not match")


@dataclass(frozen=True, slots=True)
class DecisionLog:
    """Auditable decision shell; it carries no execution authority."""

    decision_id: str
    decision_time: datetime
    canonical_symbol: CanonicalSymbol
    action: DecisionAction
    quality_state: DataQualityState
    model_bundle_version: str
    feature_snapshot_id: str
    reason_codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_aware(self.decision_time, "decision_time")
        for name in ("decision_id", "model_bundle_version", "feature_snapshot_id"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must not be empty")


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
