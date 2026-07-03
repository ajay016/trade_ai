"""Past-only macro context features for chronological XAUUSD checkpoints."""

from __future__ import annotations

import bisect
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Iterable, Iterator, Mapping, Sequence

from trading_app.macro_data.schemas import APPROVED_FRED_SERIES, MacroObservation

SERIES_IDS = ("DTWEXBGS", "DGS2", "DGS10", "DFII10")
LAGS = (1, 5)
MACRO_FEATURE_NAMES = tuple(
    name
    for series_id in SERIES_IDS
    for name in (
        f"{series_id.lower()}_level",
        f"{series_id.lower()}_change_1_release",
        f"{series_id.lower()}_change_5_releases",
        f"{series_id.lower()}_age_days",
    )
) + ("treasury_10y_2y_slope", "treasury_10y_nominal_real_spread")


@dataclass(slots=True)
class MacroFeatureStats:
    counts: Counter[str] = field(default_factory=Counter)
    age_sum_days: Counter[str] = field(default_factory=Counter)
    age_max_days: dict[str, float] = field(default_factory=dict)


@dataclass(slots=True)
class _SeriesState:
    events: list[MacroObservation]
    event_index: int = 0
    dates: list[date] = field(default_factory=list)
    version_by_date: dict[date, MacroObservation] = field(default_factory=dict)

    def advance(self, checkpoint: datetime) -> None:
        while (
            self.event_index < len(self.events)
            and self.events[self.event_index].available_at.astimezone(UTC) <= checkpoint
        ):
            event = self.events[self.event_index]
            current = self.version_by_date.get(event.observation_date)
            if current is None:
                bisect.insort(self.dates, event.observation_date)
            if current is None or event.available_at >= current.available_at:
                self.version_by_date[event.observation_date] = event
            self.event_index += 1

    def latest_history(
        self, checkpoint: datetime, *, required_count: int
    ) -> list[MacroObservation] | None:
        end = bisect.bisect_right(self.dates, checkpoint.date())
        if end < required_count:
            return None
        selected_dates = self.dates[end - required_count : end]
        return [self.version_by_date[value] for value in selected_dates]


def generate_macro_feature_rows(
    *,
    observations: Iterable[MacroObservation],
    checkpoints_by_split: Mapping[str, Sequence[datetime]],
    stats: MacroFeatureStats,
) -> Iterator[dict[str, object]]:
    """Yield one complete, leakage-safe macro row per unique checkpoint."""

    states = _build_states(observations)
    checkpoints: list[tuple[datetime, str]] = []
    for split, values in checkpoints_by_split.items():
        for checkpoint in values:
            if checkpoint.tzinfo is None:
                raise ValueError("macro feature checkpoint must be timezone-aware")
            checkpoints.append((checkpoint.astimezone(UTC), split))
    checkpoints.sort()
    previous: datetime | None = None
    for checkpoint, split in checkpoints:
        if previous is not None and checkpoint == previous:
            raise ValueError("macro feature checkpoint appears in multiple splits")
        previous = checkpoint
        stats.counts["checkpoints_considered"] += 1
        histories: dict[str, list[MacroObservation]] = {}
        missing = False
        for series_id in SERIES_IDS:
            state = states[series_id]
            state.advance(checkpoint)
            history = state.latest_history(checkpoint, required_count=max(LAGS) + 1)
            if history is None:
                stats.counts[f"insufficient_history:{series_id}"] += 1
                missing = True
                continue
            histories[series_id] = history
        if missing:
            stats.counts["rows_skipped_insufficient_history"] += 1
            continue
        features: dict[str, float] = {}
        provenance: dict[str, object] = {}
        for series_id in SERIES_IDS:
            history = histories[series_id]
            current = history[-1]
            age_days = (
                checkpoint - current.available_at.astimezone(UTC)
            ).total_seconds() / 86_400
            if age_days < 0:
                raise ValueError("macro feature selected a future observation")
            prefix = series_id.lower()
            features[f"{prefix}_level"] = current.value
            features[f"{prefix}_change_1_release"] = current.value - history[-2].value
            features[f"{prefix}_change_5_releases"] = current.value - history[-6].value
            features[f"{prefix}_age_days"] = age_days
            provenance[series_id] = {
                "observation_date": current.observation_date.isoformat(),
                "available_at": current.available_at.astimezone(UTC).isoformat(),
                "revision_identity": current.revision_identity,
            }
            stats.age_sum_days[series_id] += age_days
            stats.age_max_days[series_id] = max(
                stats.age_max_days.get(series_id, 0.0), age_days
            )
        features["treasury_10y_2y_slope"] = (
            features["dgs10_level"] - features["dgs2_level"]
        )
        features["treasury_10y_nominal_real_spread"] = (
            features["dgs10_level"] - features["dfii10_level"]
        )
        if tuple(features) != MACRO_FEATURE_NAMES:
            raise ValueError("macro feature schema order changed unexpectedly")
        stats.counts["rows_written"] += 1
        stats.counts[f"rows_written:{split}"] += 1
        yield {
            "schema_version": 1,
            "checkpoint_time": checkpoint.isoformat(),
            "split": split,
            "features": features,
            "source_observations": provenance,
        }


def _build_states(observations: Iterable[MacroObservation]) -> dict[str, _SeriesState]:
    grouped = {series_id: [] for series_id in SERIES_IDS}
    for observation in observations:
        if observation.series_id not in APPROVED_FRED_SERIES:
            raise ValueError(f"macro observation series is not approved: {observation.series_id}")
        if observation.series_id in grouped:
            grouped[observation.series_id].append(observation)
    missing = [series_id for series_id, values in grouped.items() if not values]
    if missing:
        raise ValueError(f"macro feature source is missing series: {missing}")
    return {
        series_id: _SeriesState(
            events=sorted(
                values,
                key=lambda item: (
                    item.available_at,
                    item.observation_date,
                    item.revision_identity,
                ),
            )
        )
        for series_id, values in grouped.items()
    }
