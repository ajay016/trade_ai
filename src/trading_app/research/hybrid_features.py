"""Leakage-safe paired control/treatment features for the XAUUSD hybrid branch."""

from __future__ import annotations

import bisect
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Iterable, Iterator, Mapping, Sequence

from trading_app.macro_data.schemas import MacroObservation

MARKET_SYMBOLS = ("XAGUSD", "US500", "US30")
MARKET_TIMEFRAMES_MINUTES = {"M5": 5, "M15": 15, "H1": 60}
MARKET_MAX_AGE_MINUTES = {"M5": 15, "M15": 45, "H1": 180}
MACRO_SERIES = ("DGS10", "DGS2", "DFII10", "DTWEXBGS")
MACRO_MAX_AGE_DAYS = 8


@dataclass(frozen=True, slots=True)
class ContextBar:
    """The small portion of a context bar needed for feature construction."""

    symbol: str
    timeframe: str
    start_time: datetime
    open: float
    high: float
    low: float
    close: float
    tick_volume: int
    spread_points: int

    @property
    def completed_at(self) -> datetime:
        minutes = MARKET_TIMEFRAMES_MINUTES[self.timeframe]
        return _aware_utc(self.start_time, "context bar start") + timedelta(
            minutes=minutes
        )


@dataclass(slots=True)
class HybridFeatureStats:
    counts: Counter[str] = field(default_factory=Counter)
    maximum_market_age_minutes: dict[str, float] = field(default_factory=dict)
    maximum_macro_age_days: dict[str, float] = field(default_factory=dict)
    trading_dates: set[date] = field(default_factory=set)


class CompletedBarAsOf:
    """Advance through bars once and expose only the latest completed bar."""

    def __init__(self, bars: Iterable[ContextBar]) -> None:
        self._iterator = iter(bars)
        self._next = next(self._iterator, None)
        self._latest: ContextBar | None = None
        self._previous_start: datetime | None = None

    def latest(self, checkpoint: datetime) -> ContextBar | None:
        checkpoint = _aware_utc(checkpoint, "market checkpoint")
        while self._next is not None and self._next.completed_at <= checkpoint:
            candidate = self._next
            start = _aware_utc(candidate.start_time, "context bar start")
            if self._previous_start is not None and start <= self._previous_start:
                raise ValueError("context bars are not strictly chronological")
            self._previous_start = start
            self._latest = candidate
            self._next = next(self._iterator, None)
        return self._latest


@dataclass(slots=True)
class _MacroSeriesState:
    events: list[MacroObservation]
    event_index: int = 0
    observation_dates: list[date] = field(default_factory=list)
    version_by_date: dict[date, MacroObservation] = field(default_factory=dict)

    def history(self, checkpoint: datetime, count: int = 6) -> list[MacroObservation]:
        # Revisions enter state only when their real availability timestamp passes.
        while (
            self.event_index < len(self.events)
            and self.events[self.event_index].available_at.astimezone(UTC) <= checkpoint
        ):
            event = self.events[self.event_index]
            current = self.version_by_date.get(event.observation_date)
            if current is None:
                bisect.insort(self.observation_dates, event.observation_date)
            if current is None or event.available_at >= current.available_at:
                self.version_by_date[event.observation_date] = event
            self.event_index += 1
        end = bisect.bisect_right(self.observation_dates, checkpoint.date())
        selected = self.observation_dates[max(0, end - count) : end]
        return [self.version_by_date[value] for value in selected]


def build_market_series(
    rows: Mapping[tuple[str, str], Iterable[ContextBar]],
) -> dict[tuple[str, str], CompletedBarAsOf]:
    expected = {
        (symbol, timeframe)
        for symbol in MARKET_SYMBOLS
        for timeframe in MARKET_TIMEFRAMES_MINUTES
    }
    if set(rows) != expected:
        raise ValueError("hybrid context bar inputs do not match the frozen schema")
    return {key: CompletedBarAsOf(values) for key, values in rows.items()}


def build_macro_states(
    observations: Iterable[MacroObservation],
) -> dict[str, _MacroSeriesState]:
    grouped = {series_id: [] for series_id in MACRO_SERIES}
    for observation in observations:
        if observation.series_id in grouped:
            grouped[observation.series_id].append(observation)
    missing = [series_id for series_id, values in grouped.items() if not values]
    if missing:
        raise ValueError(f"macro snapshot is missing hybrid series: {missing}")
    return {
        series_id: _MacroSeriesState(
            sorted(
                values,
                key=lambda item: (
                    item.available_at.astimezone(UTC),
                    item.observation_date,
                    item.revision_identity,
                ),
            )
        )
        for series_id, values in grouped.items()
    }


def generate_paired_hybrid_rows(
    *,
    base_rows: Iterable[Mapping[str, Any]],
    market_series: Mapping[tuple[str, str], CompletedBarAsOf],
    macro_states: Mapping[str, _MacroSeriesState],
    development_start: datetime,
    development_end_exclusive: datetime,
    stats: HybridFeatureStats,
) -> Iterator[dict[str, Any]]:
    """Yield one paired row per eligible XAUUSD checkpoint, without outcomes."""

    start = _aware_utc(development_start, "development start")
    end = _aware_utc(development_end_exclusive, "development end")
    if start >= end:
        raise ValueError("hybrid development interval is empty")
    previous_checkpoint: datetime | None = None
    for base in base_rows:
        stats.counts["base_rows_considered"] += 1
        checkpoint = _aware_utc(
            datetime.fromisoformat(str(base["checkpoint_time"])), "base checkpoint"
        )
        if checkpoint < start or checkpoint >= end:
            stats.counts["base_rows_outside_protocol_interval"] += 1
            continue
        if previous_checkpoint is not None and checkpoint <= previous_checkpoint:
            raise ValueError("base feature checkpoints are not strictly chronological")
        previous_checkpoint = checkpoint
        base_features = base.get("features")
        if not isinstance(base_features, Mapping):
            raise ValueError("base feature row is missing its feature mapping")

        context: dict[str, float | int | None] = {}
        provenance: dict[str, Any] = {"market": {}, "macro": {}}
        for symbol in MARKET_SYMBOLS:
            for timeframe in MARKET_TIMEFRAMES_MINUTES:
                bar = market_series[(symbol, timeframe)].latest(checkpoint)
                _add_market_features(
                    context=context,
                    provenance=provenance["market"],
                    symbol=symbol,
                    timeframe=timeframe,
                    checkpoint=checkpoint,
                    bar=bar,
                    stats=stats,
                )
        selected_macro: dict[str, MacroObservation | None] = {}
        for series_id in MACRO_SERIES:
            history = macro_states[series_id].history(checkpoint)
            selected_macro[series_id] = _add_macro_features(
                context=context,
                provenance=provenance["macro"],
                series_id=series_id,
                checkpoint=checkpoint,
                history=history,
                stats=stats,
            )
        _add_macro_cross_features(context, selected_macro, checkpoint)

        stats.counts["rows_written"] += 1
        stats.counts[f"base_quality:{base.get('quality_state', 'UNKNOWN')}"] += 1
        stats.trading_dates.add(checkpoint.date())
        yield {
            "schema_version": 1,
            "source": "xauusd_paired_hybrid_features",
            "checkpoint_time": checkpoint.isoformat(),
            "base_quality_state": base.get("quality_state"),
            "base_missing_feature_reasons": dict(
                base.get("missing_feature_reasons") or {}
            ),
            # Store the control once. Treatment later concatenates this exact
            # mapping with hybrid_context_features, preventing row drift.
            "control_features": dict(base_features),
            "hybrid_context_features": context,
            "context_provenance": provenance,
        }


def hybrid_context_feature_names() -> tuple[str, ...]:
    names: list[str] = []
    for symbol in MARKET_SYMBOLS:
        for timeframe in MARKET_TIMEFRAMES_MINUTES:
            prefix = f"{symbol.lower()}_{timeframe.lower()}"
            names.extend(
                (
                    f"{prefix}_available",
                    f"{prefix}_stale",
                    f"{prefix}_age_minutes",
                    f"{prefix}_return",
                    f"{prefix}_range_fraction",
                    f"{prefix}_body_fraction",
                    f"{prefix}_tick_volume",
                    f"{prefix}_spread_points",
                )
            )
    for series_id in MACRO_SERIES:
        prefix = series_id.lower()
        names.extend(
            (
                f"{prefix}_available",
                f"{prefix}_stale",
                f"{prefix}_age_days",
                f"{prefix}_level",
                f"{prefix}_change_1_release",
                f"{prefix}_change_5_releases",
            )
        )
    names.extend(("treasury_10y_2y_slope", "treasury_10y_real_yield_gap"))
    return tuple(names)


def _add_market_features(
    *,
    context: dict[str, float | int | None],
    provenance: dict[str, Any],
    symbol: str,
    timeframe: str,
    checkpoint: datetime,
    bar: ContextBar | None,
    stats: HybridFeatureStats,
) -> None:
    prefix = f"{symbol.lower()}_{timeframe.lower()}"
    key = f"{symbol}:{timeframe}"
    if bar is None:
        _set_market_missing(context, prefix, available=0, stale=0, age=None)
        stats.counts[f"market_missing:{key}"] += 1
        provenance[key] = None
        return
    age = (checkpoint - bar.completed_at).total_seconds() / 60
    if age < 0:
        raise ValueError("hybrid feature selected an incomplete future market bar")
    stale = age > MARKET_MAX_AGE_MINUTES[timeframe]
    stats.maximum_market_age_minutes[key] = max(
        stats.maximum_market_age_minutes.get(key, 0.0), age
    )
    if stale:
        _set_market_missing(context, prefix, available=1, stale=1, age=age)
        stats.counts[f"market_stale:{key}"] += 1
    else:
        if bar.open <= 0 or bar.close <= 0:
            raise ValueError("hybrid context market prices must be positive")
        context.update(
            {
                f"{prefix}_available": 1,
                f"{prefix}_stale": 0,
                f"{prefix}_age_minutes": age,
                f"{prefix}_return": (bar.close / bar.open) - 1.0,
                f"{prefix}_range_fraction": (bar.high - bar.low) / bar.close,
                f"{prefix}_body_fraction": (bar.close - bar.open) / bar.open,
                f"{prefix}_tick_volume": bar.tick_volume,
                f"{prefix}_spread_points": bar.spread_points,
            }
        )
        stats.counts[f"market_fresh:{key}"] += 1
    provenance[key] = {
        "bar_start_time": bar.start_time.astimezone(UTC).isoformat(),
        "bar_completed_at": bar.completed_at.isoformat(),
    }


def _set_market_missing(
    context: dict[str, float | int | None],
    prefix: str,
    *,
    available: int,
    stale: int,
    age: float | None,
) -> None:
    context.update(
        {
            f"{prefix}_available": available,
            f"{prefix}_stale": stale,
            f"{prefix}_age_minutes": age,
            f"{prefix}_return": None,
            f"{prefix}_range_fraction": None,
            f"{prefix}_body_fraction": None,
            f"{prefix}_tick_volume": None,
            f"{prefix}_spread_points": None,
        }
    )


def _add_macro_features(
    *,
    context: dict[str, float | int | None],
    provenance: dict[str, Any],
    series_id: str,
    checkpoint: datetime,
    history: Sequence[MacroObservation],
    stats: HybridFeatureStats,
) -> MacroObservation | None:
    prefix = series_id.lower()
    if not history:
        _set_macro_missing(context, prefix, available=0, stale=0, age=None)
        stats.counts[f"macro_missing:{series_id}"] += 1
        provenance[series_id] = None
        return None
    current = history[-1]
    available_at = current.available_at.astimezone(UTC)
    # Freshness describes the age of the economic observation, not the age of
    # its latest revision. Otherwise a revision published today could make an
    # old weekly value look like fresh daily context.
    age = float((checkpoint.date() - current.observation_date).days)
    if age < 0:
        raise ValueError("hybrid feature selected a future macro observation")
    stale = age > MACRO_MAX_AGE_DAYS
    stats.maximum_macro_age_days[series_id] = max(
        stats.maximum_macro_age_days.get(series_id, 0.0), age
    )
    if stale:
        # This is especially important for weekly DTWEXBGS: age metadata is
        # retained, but an old numeric level cannot masquerade as current data.
        _set_macro_missing(context, prefix, available=1, stale=1, age=age)
        stats.counts[f"macro_stale:{series_id}"] += 1
        selected: MacroObservation | None = None
    else:
        context.update(
            {
                f"{prefix}_available": 1,
                f"{prefix}_stale": 0,
                f"{prefix}_age_days": age,
                f"{prefix}_level": current.value,
                f"{prefix}_change_1_release": (
                    current.value - history[-2].value if len(history) >= 2 else None
                ),
                f"{prefix}_change_5_releases": (
                    current.value - history[-6].value if len(history) >= 6 else None
                ),
            }
        )
        stats.counts[f"macro_fresh:{series_id}"] += 1
        selected = current
    provenance[series_id] = {
        "observation_date": current.observation_date.isoformat(),
        "available_at": available_at.isoformat(),
        "revision_identity": current.revision_identity,
    }
    return selected


def _set_macro_missing(
    context: dict[str, float | int | None],
    prefix: str,
    *,
    available: int,
    stale: int,
    age: float | None,
) -> None:
    context.update(
        {
            f"{prefix}_available": available,
            f"{prefix}_stale": stale,
            f"{prefix}_age_days": age,
            f"{prefix}_level": None,
            f"{prefix}_change_1_release": None,
            f"{prefix}_change_5_releases": None,
        }
    )


def _add_macro_cross_features(
    context: dict[str, float | int | None],
    selected: Mapping[str, MacroObservation | None],
    checkpoint: datetime,
) -> None:
    del checkpoint
    dgs10 = selected["DGS10"]
    dgs2 = selected["DGS2"]
    dfii10 = selected["DFII10"]
    context["treasury_10y_2y_slope"] = (
        dgs10.value - dgs2.value if dgs10 is not None and dgs2 is not None else None
    )
    context["treasury_10y_real_yield_gap"] = (
        dgs10.value - dfii10.value
        if dgs10 is not None and dfii10 is not None
        else None
    )


def _aware_utc(value: datetime, label: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware")
    return value.astimezone(UTC)
