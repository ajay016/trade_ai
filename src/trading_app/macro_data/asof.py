"""Leakage-safe point-in-time lookup for macro observations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Iterable

from trading_app.macro_data.schemas import MacroObservation


@dataclass(frozen=True, slots=True)
class AsOfResult:
    checkpoint: datetime
    values: dict[str, MacroObservation]


def resolve_as_of(
    observations: Iterable[MacroObservation], checkpoint: datetime
) -> AsOfResult:
    """Return only values proven available by ``checkpoint``.

    The observation date check prevents a future-dated value from being used.
    The availability check is the stronger point-in-time guard: a historical
    value fetched today cannot appear in a checkpoint from yesterday.
    """

    if checkpoint.tzinfo is None:
        raise ValueError("as-of checkpoint must be timezone-aware")
    checkpoint = checkpoint.astimezone(UTC)
    selected: dict[str, MacroObservation] = {}
    for observation in observations:
        if observation.observation_date > checkpoint.date():
            continue
        if observation.available_at.astimezone(UTC) > checkpoint:
            continue
        current = selected.get(observation.series_id)
        if current is None or (
            observation.observation_date,
            observation.available_at.astimezone(UTC),
        ) > (
            current.observation_date,
            current.available_at.astimezone(UTC),
        ):
            selected[observation.series_id] = observation
    return AsOfResult(checkpoint=checkpoint, values=selected)
