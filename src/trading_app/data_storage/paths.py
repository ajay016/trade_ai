"""Filesystem layout without performing implicit writes."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class StoragePaths:
    root: Path

    @property
    def raw(self) -> Path:
        return self.root / "raw"

    @property
    def normalized(self) -> Path:
        return self.root / "normalized"

    @property
    def scorecards(self) -> Path:
        return self.root / "scorecards"

    def create(self) -> None:
        for path in (self.raw, self.normalized, self.scorecards):
            path.mkdir(parents=True, exist_ok=True)
