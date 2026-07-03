"""Chronological, purged splits for point-in-time features and future labels."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum


class DatasetSplit(StrEnum):
    TRAIN = "TRAIN"
    VALIDATION = "VALIDATION"
    TEST = "TEST"
    HOLDOUT = "HOLDOUT"


@dataclass(frozen=True, slots=True)
class ChronologicalSplitConfig:
    """Fractions and purge policy for one chronological research dataset."""

    train_fraction: float = 0.60
    validation_fraction: float = 0.15
    test_fraction: float = 0.15
    holdout_fraction: float = 0.10

    def __post_init__(self) -> None:
        values = (
            self.train_fraction,
            self.validation_fraction,
            self.test_fraction,
            self.holdout_fraction,
        )
        if any(value <= 0 for value in values):
            raise ValueError("all split fractions must be positive")
        if abs(sum(values) - 1.0) > 1e-9:
            raise ValueError("split fractions must sum to 1")


@dataclass(frozen=True, slots=True)
class ChronologicalBoundaries:
    first_checkpoint: datetime
    validation_start: datetime
    test_start: datetime
    holdout_start: datetime
    last_checkpoint: datetime


def calculate_chronological_boundaries(
    first_checkpoint: datetime,
    last_checkpoint: datetime,
    config: ChronologicalSplitConfig,
) -> ChronologicalBoundaries:
    """Calculate stable elapsed-time boundaries without inspecting future labels."""

    if first_checkpoint.tzinfo is None or last_checkpoint.tzinfo is None:
        raise ValueError("checkpoint boundaries must be timezone-aware")
    if first_checkpoint >= last_checkpoint:
        raise ValueError("last checkpoint must be after first checkpoint")
    duration = last_checkpoint - first_checkpoint
    validation_start = first_checkpoint + duration * config.train_fraction
    test_start = validation_start + duration * config.validation_fraction
    holdout_start = test_start + duration * config.test_fraction
    return ChronologicalBoundaries(
        first_checkpoint=first_checkpoint,
        validation_start=validation_start,
        test_start=test_start,
        holdout_start=holdout_start,
        last_checkpoint=last_checkpoint,
    )


def assign_purged_split(
    checkpoint: datetime,
    *,
    max_horizon_minutes: int,
    boundaries: ChronologicalBoundaries,
) -> DatasetSplit | None:
    """Assign a split, or purge a row whose label window crosses a boundary."""

    if checkpoint.tzinfo is None:
        raise ValueError("checkpoint must be timezone-aware")
    if max_horizon_minutes <= 0:
        raise ValueError("max_horizon_minutes must be positive")
    label_window_end = checkpoint + timedelta(minutes=max_horizon_minutes)
    if checkpoint < boundaries.validation_start:
        return (
            DatasetSplit.TRAIN
            if label_window_end < boundaries.validation_start
            else None
        )
    if checkpoint < boundaries.test_start:
        return (
            DatasetSplit.VALIDATION
            if label_window_end < boundaries.test_start
            else None
        )
    if checkpoint < boundaries.holdout_start:
        return (
            DatasetSplit.TEST
            if label_window_end < boundaries.holdout_start
            else None
        )
    return DatasetSplit.HOLDOUT

