"""Build past-only XAUUSD tick microstructure features from verified ticks."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol
from trading_app.data_storage.tick_history import verify_existing_chunk
from trading_app.data_storage.tick_microstructure import (
    write_tick_microstructure_dataset,
)
from trading_app.research.tick_microstructure import (
    TickMinuteAccumulator,
    build_tick_microstructure_row,
    tick_microstructure_feature_names,
)

POINT_SIZE = 0.01


def build_generation2_tick_microstructure(
    *,
    protocol_path: Path,
    generation2_dataset: Path,
    output_root: Path,
    dataset_id: str,
) -> Path:
    """Create development-only microstructure features and open no label file."""

    protocol = load_multifidelity_protocol(protocol_path)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    generation_manifest_path = generation2_dataset / "manifest.json"
    generation_request_path = generation2_dataset / "request.json"
    generation_manifest = _read_json(generation_manifest_path)
    generation_request = _read_json(generation_request_path)
    _validate_generation_source(
        generation_manifest,
        generation_request,
        generation_request_path=generation_request_path,
        protocol_manifest_path=protocol_root / "manifest.json",
    )
    checkpoint_path = generation2_dataset / str(
        generation_manifest["files"]["features"]["path"]
    )
    if _sha256(checkpoint_path) != generation_manifest["files"]["features"]["sha256"]:
        raise ValueError("generation-two checkpoint feature hash mismatch")
    checkpoints = _load_checkpoints(checkpoint_path)
    start = datetime.fromisoformat(str(protocol["chronology"]["tick_label_start"]))
    end = datetime.fromisoformat(
        str(protocol["chronology"]["development_end_exclusive"])
    )
    tick_root = Path(str(protocol["source_inventory"]["ticks"]["path"]))
    minutes, scan = _load_tick_minutes(
        tick_root,
        inventory=protocol["source_inventory"]["ticks"],
        start=start,
        end=end,
    )
    rows: list[dict[str, Any]] = []
    quality_counts: Counter[str] = Counter()
    missing_counts: Counter[str] = Counter()
    month_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for checkpoint, fold_roles in checkpoints:
        row = build_tick_microstructure_row(checkpoint, minutes=minutes)
        row["fold_roles"] = fold_roles
        state = str(row["quality_state"])
        quality_counts[state] += 1
        month_counts[checkpoint.strftime("%Y-%m")][state] += 1
        missing_counts.update(row["missing_feature_reasons"])
        rows.append(row)
    if not rows:
        raise ValueError("no generation-two checkpoints were available")
    feature_names = tick_microstructure_feature_names()
    request = {
        "schema_version": 1,
        "source": "xauusd_generation2_tick_microstructure_features",
        "dataset_id": dataset_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "generation2_dataset": str(generation2_dataset),
        "generation2_manifest_sha256": _sha256(generation_manifest_path),
        "generation2_request_sha256": _sha256(generation_request_path),
        "checkpoint_feature_sha256": generation_manifest["files"]["features"]["sha256"],
        "tick_source": str(tick_root),
        "tick_request_sha256": protocol["source_inventory"]["ticks"]["request_sha256"],
        "development_start": start.isoformat(),
        "development_end_exclusive": end.isoformat(),
        "point_size": POINT_SIZE,
        "windows_minutes": [1, 5, 15, 60],
        "wide_spread_threshold_points": 20,
        "feature_names": list(feature_names),
        "source_files_opened": ["generation2 features", "verified tick chunks"],
        "barrier_labels_opened": False,
        "lifecycle_labels_opened": False,
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_tick_microstructure_quality",
        "dataset_id": dataset_id,
        "source_scan": scan,
        "minute_bucket_count": len(minutes),
        "checkpoint_count": len(rows),
        "quality_counts": dict(sorted(quality_counts.items())),
        "missing_tick_minutes_by_window": dict(sorted(missing_counts.items())),
        "quality_by_month": {
            month: dict(sorted(counts.items()))
            for month, counts in sorted(month_counts.items())
        },
        "feature_count": len(feature_names),
        "chronology_rule": "WINDOW_END_EXCLUSIVE_AT_CHECKPOINT",
        "interpretation": (
            "MICROSTRUCTURE_FEATURE_QUALITY_ONLY_NO_EDGE_OR_MODEL_CONCLUSION"
        ),
        "barrier_labels_opened": False,
        "lifecycle_labels_opened": False,
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_tick_microstructure_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        report=report,
        rows=rows,
        feature_names=feature_names,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--generation2-dataset", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/features/xauusd/tick_microstructure"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = build_generation2_tick_microstructure(
            protocol_path=args.protocol,
            generation2_dataset=args.generation2_dataset,
            output_root=args.output_root,
            dataset_id=args.dataset_id,
        )
        manifest = _read_json(manifest_path)
        quality = _read_json(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"tick microstructure build failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"tick microstructure rows={manifest['features']['row_count']} "
        f"features={len(manifest['feature_names'])} "
        f"quality={quality['quality_counts']}"
    )
    print(
        f"ticks={quality['source_scan']['tick_count']} "
        f"minutes={quality['minute_bucket_count']}"
    )
    print("holdout_opened=False labels_opened=False ml_training=False orders=False")
    print(f"wrote tick microstructure dataset {manifest_path.parent}")
    return 0


def _load_checkpoints(path: Path) -> list[tuple[datetime, Mapping[str, str]]]:
    values: list[tuple[datetime, Mapping[str, str]]] = []
    previous: datetime | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = datetime.fromisoformat(str(row["checkpoint_time"]))
            if checkpoint.tzinfo is None or checkpoint.utcoffset() is None:
                raise ValueError("microstructure checkpoint is not timezone-aware")
            if previous is not None and checkpoint <= previous:
                raise ValueError("microstructure checkpoints are not chronological")
            previous = checkpoint
            values.append((checkpoint, dict(row["fold_roles"])))
    return values


def _load_tick_minutes(
    root: Path,
    *,
    inventory: Mapping[str, Any],
    start: datetime,
    end: datetime,
) -> tuple[dict[datetime, TickMinuteAccumulator], dict[str, Any]]:
    if _sha256(root / "request.json") != inventory["request_sha256"]:
        raise ValueError("microstructure tick request hash mismatch")
    manifests = sorted((root / "chunks").glob("*/manifest.json"))
    manifest_hashes = [_sha256(path) for path in manifests]
    if len(manifests) != int(inventory["chunk_count"]):
        raise ValueError("microstructure tick chunk count differs from protocol")
    if _set_hash(manifest_hashes) != inventory["manifest_set_sha256"]:
        raise ValueError("microstructure tick manifest set differs from protocol")
    minutes: dict[datetime, TickMinuteAccumulator] = {}
    previous: tuple[datetime, float, float] | None = None
    tick_count = 0
    first_event: str | None = None
    last_event: str | None = None
    for manifest_path in manifests:
        verify_existing_chunk(manifest_path)
        manifest = _read_json(manifest_path)
        data_path = manifest_path.parent / str(manifest["file"]["path"])
        with gzip.open(data_path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                event_time = datetime.fromisoformat(str(row["event_time"]))
                if event_time < start or event_time >= end:
                    continue
                bid, ask = float(row["bid"]), float(row["ask"])
                if ask < bid:
                    raise ValueError("microstructure source contains crossed quote")
                if previous is not None and event_time < previous[0]:
                    raise ValueError("microstructure source ticks are out of order")
                minute = event_time.replace(second=0, microsecond=0)
                accumulator = minutes.setdefault(minute, TickMinuteAccumulator(minute))
                accumulator.add(
                    event_time=event_time,
                    bid=bid,
                    ask=ask,
                    point=POINT_SIZE,
                    previous=previous,
                )
                previous = (event_time, bid, ask)
                tick_count += 1
                first_event = event_time.isoformat() if first_event is None else first_event
                last_event = event_time.isoformat()
    if tick_count != int(inventory["tick_count"]):
        raise ValueError("microstructure tick count differs from locked protocol")
    return minutes, {
        "tick_count": tick_count,
        "chunk_count": len(manifests),
        "first_event_time": first_event,
        "last_event_time": last_event,
        "manifest_set_sha256": _set_hash(manifest_hashes),
        "all_chunk_hashes_verified": True,
        "out_of_order_ticks": 0,
    }


def _validate_generation_source(
    manifest: Mapping[str, Any],
    request: Mapping[str, Any],
    *,
    generation_request_path: Path,
    protocol_manifest_path: Path,
) -> None:
    expected = "xauusd_generation2_multifidelity_development_dataset"
    if manifest.get("source") != expected or request.get("source") != expected:
        raise ValueError("unsupported generation-two checkpoint source")
    if manifest.get("request_sha256") != _sha256(generation_request_path):
        raise ValueError("generation-two checkpoint request hash mismatch")
    if request.get("protocol_manifest_sha256") != _sha256(protocol_manifest_path):
        raise ValueError("generation-two checkpoints use a different protocol")
    for source in (manifest, request):
        if source.get("holdout_opened") is not False:
            raise ValueError("checkpoint source opened HOLDOUT")
        if source.get("ml_training_performed") is not False:
            raise ValueError("checkpoint source performed model training")
        if source.get("orders_enabled") is not False:
            raise ValueError("checkpoint source enabled orders")


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON document is not an object: {path}")
    return value


def _set_hash(values: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(values)).encode()).hexdigest()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
