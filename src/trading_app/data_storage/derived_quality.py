"""Dataset-level integrity and completeness audit for derived intraday bars."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from trading_app.data_storage.derived_bars import verify_existing_derived_chunk
from trading_app.research.bar_resampling import SUPPORTED_TIMEFRAMES


@dataclass(frozen=True, slots=True)
class TimeframeQuality:
    timeframe: str
    timeframe_minutes: int
    chunk_count: int
    bar_count: int
    incomplete_bucket_count: int
    ignored_m1_bar_references: int
    first_bar_time: datetime | None
    last_bar_time: datetime | None
    duplicate_start_count: int
    out_of_order_count: int
    misaligned_start_count: int
    source_count_mismatch_count: int
    manifest_count_mismatch_count: int
    complete_bucket_ratio: Decimal | None
    quality_state: str


@dataclass(frozen=True, slots=True)
class DerivedDatasetQuality:
    derivation_id: str
    source_dataset_root: Path
    source_chunk_count: int
    derived_chunk_count: int
    missing_derived_chunk_count: int
    timeframes: tuple[TimeframeQuality, ...]
    quality_state: str
    report_path: Path | None = None


def audit_derived_bar_dataset(derivation_root: Path) -> DerivedDatasetQuality:
    """Verify provenance, hashes, rows, chronology, alignment, and completeness."""

    request_path = derivation_root / "request.json"
    try:
        request = json.loads(request_path.read_text(encoding="utf-8"))
        source_root = Path(str(request["source_dataset_root"]))
        source_request = source_root / "request.json"
        if _sha256(source_request) != request["source_request_sha256"]:
            raise ValueError("source dataset request hash mismatch")
        requested_timeframes = tuple(str(value) for value in request["timeframes"])
        derivation_id = str(request["derivation_id"])
    except (KeyError, OSError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid derivation request {request_path}: {exc}") from exc

    source_manifests = tuple(sorted((source_root / "chunks").glob("*/manifest.json")))
    derived_manifests = tuple(
        sorted((derivation_root / "chunks").glob("*/manifest.json"))
    )
    source_ids = {path.parent.name for path in source_manifests}
    derived_ids = {path.parent.name for path in derived_manifests}
    missing_count = len(source_ids - derived_ids)

    accumulators = {
        timeframe: _TimeframeAccumulator(timeframe)
        for timeframe in requested_timeframes
    }
    for manifest_path in derived_manifests:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        source_manifest_path = Path(str(payload["source_chunk_manifest"]))
        verify_existing_derived_chunk(
            manifest_path,
            source_manifest_path=source_manifest_path,
        )
        summaries = {str(row["timeframe"]): row for row in payload["results"]}
        for timeframe in requested_timeframes:
            accumulator = accumulators[timeframe]
            accumulator.chunk_count += 1
            summary = summaries[timeframe]
            expected_count = int(summary["complete_bucket_count"])
            accumulator.incomplete_bucket_count += int(
                summary["incomplete_bucket_count"]
            )
            accumulator.ignored_m1_bar_references += int(
                summary["ignored_source_bar_count"]
            )
            file_value = payload["files"][timeframe]
            path = manifest_path.parent / str(file_value["path"])
            actual_count = _audit_rows(path, accumulator)
            if actual_count != expected_count:
                accumulator.manifest_count_mismatch_count += 1

    qualities = tuple(
        accumulators[timeframe].finish()
        for timeframe in requested_timeframes
    )
    blocked = (
        missing_count > 0
        or source_ids != derived_ids
        or any(row.quality_state != "OK" for row in qualities)
    )
    return DerivedDatasetQuality(
        derivation_id=derivation_id,
        source_dataset_root=source_root,
        source_chunk_count=len(source_manifests),
        derived_chunk_count=len(derived_manifests),
        missing_derived_chunk_count=missing_count,
        timeframes=qualities,
        quality_state="BLOCKED" if blocked else "OK",
    )


def write_derived_quality_report(
    derivation_root: Path,
    report: DerivedDatasetQuality,
) -> Path:
    """Write or refresh the deterministic quality report atomically."""

    path = derivation_root / "quality_report.json"
    payload = {
        "schema_version": 1,
        "derivation_id": report.derivation_id,
        "source_dataset_root": str(report.source_dataset_root),
        "source_chunk_count": report.source_chunk_count,
        "derived_chunk_count": report.derived_chunk_count,
        "missing_derived_chunk_count": report.missing_derived_chunk_count,
        "quality_state": report.quality_state,
        "timeframes": [asdict(row) for row in report.timeframes],
    }
    temporary = path.with_suffix(".json.partial")
    temporary.write_text(
        json.dumps(_json_safe(payload), indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)
    return path


class _TimeframeAccumulator:
    def __init__(self, timeframe: str) -> None:
        self.timeframe = timeframe
        self.minutes = SUPPORTED_TIMEFRAMES[timeframe]
        self.chunk_count = 0
        self.bar_count = 0
        self.incomplete_bucket_count = 0
        self.ignored_m1_bar_references = 0
        self.first_bar_time: datetime | None = None
        self.last_bar_time: datetime | None = None
        self.previous_start: datetime | None = None
        self.seen: set[datetime] = set()
        self.duplicate_start_count = 0
        self.out_of_order_count = 0
        self.misaligned_start_count = 0
        self.source_count_mismatch_count = 0
        self.manifest_count_mismatch_count = 0

    def add(self, value: dict[str, Any]) -> None:
        start = datetime.fromisoformat(str(value["start_time"]))
        if self.previous_start is not None and start <= self.previous_start:
            self.out_of_order_count += 1
        self.previous_start = start
        if start in self.seen:
            self.duplicate_start_count += 1
        self.seen.add(start)
        minute_number = int(start.timestamp()) // 60
        if minute_number % self.minutes:
            self.misaligned_start_count += 1
        if (
            int(value["source_bar_count"]) != self.minutes
            or int(value["expected_source_bar_count"]) != self.minutes
            or value.get("complete") is not True
        ):
            self.source_count_mismatch_count += 1
        if str(value["timeframe"]) != self.timeframe:
            self.source_count_mismatch_count += 1
        self.bar_count += 1
        self.first_bar_time = min(self.first_bar_time or start, start)
        self.last_bar_time = max(self.last_bar_time or start, start)

    def finish(self) -> TimeframeQuality:
        total_buckets = self.bar_count + self.incomplete_bucket_count
        ratio = (
            Decimal(self.bar_count) / Decimal(total_buckets)
            if total_buckets
            else None
        )
        blocked = any(
            (
                self.duplicate_start_count,
                self.out_of_order_count,
                self.misaligned_start_count,
                self.source_count_mismatch_count,
                self.manifest_count_mismatch_count,
            )
        )
        return TimeframeQuality(
            timeframe=self.timeframe,
            timeframe_minutes=self.minutes,
            chunk_count=self.chunk_count,
            bar_count=self.bar_count,
            incomplete_bucket_count=self.incomplete_bucket_count,
            ignored_m1_bar_references=self.ignored_m1_bar_references,
            first_bar_time=self.first_bar_time,
            last_bar_time=self.last_bar_time,
            duplicate_start_count=self.duplicate_start_count,
            out_of_order_count=self.out_of_order_count,
            misaligned_start_count=self.misaligned_start_count,
            source_count_mismatch_count=self.source_count_mismatch_count,
            manifest_count_mismatch_count=self.manifest_count_mismatch_count,
            complete_bucket_ratio=ratio,
            quality_state="BLOCKED" if blocked else "OK",
        )


def _audit_rows(path: Path, accumulator: _TimeframeAccumulator) -> int:
    count = 0
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                accumulator.add(json.loads(raw))
                count += 1
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ValueError(f"invalid derived row {path}:{line_number}: {exc}") from exc
    return count


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value
