"""Build the locked development-only XAUUSD position-lifecycle dataset."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.lifecycle_protocols import (
    load_position_lifecycle_protocol,
)
from trading_app.data_storage.position_lifecycle import (
    write_position_lifecycle_dataset,
)
from trading_app.research.features import M1FeatureSeries
from trading_app.research.position_lifecycle import (
    FeatureCheckpoint,
    LifecycleBuildStats,
    generate_position_lifecycle_rows,
)
from trading_app.schemas import MarketBar


def build_position_lifecycle_dataset(
    *,
    protocol_path: Path,
    dataset_id: str,
    output_root: Path,
) -> Path:
    """Verify every source, generate development rows, and write immutable output."""

    protocol = load_position_lifecycle_protocol(protocol_path)
    model_dataset = Path(str(protocol["source_model_dataset"]))
    _verify_hash(
        model_dataset / "manifest.json",
        str(protocol["source_model_manifest_sha256"]),
        "model-ready manifest",
    )
    _verify_hash(
        Path(str(protocol["source_geometry_audit"])) / "manifest.json",
        str(protocol["source_geometry_manifest_sha256"]),
        "geometry audit manifest",
    )
    _verify_hash(
        Path(str(protocol["source_geometry_audit"])) / "report.json",
        str(protocol["source_geometry_report_sha256"]),
        "geometry audit report",
    )
    for path_key, hash_key, label in (
        ("source_path_label_dataset", "source_path_manifest_sha256", "path manifest"),
        (
            "source_barrier_label_dataset",
            "source_barrier_manifest_sha256",
            "barrier manifest",
        ),
    ):
        _verify_hash(
            Path(str(protocol[path_key])) / "manifest.json",
            str(protocol[hash_key]),
            label,
        )

    model_request_path = model_dataset / "request.json"
    model_request = _read_json(model_request_path)
    feature_dataset = Path(str(model_request["feature_dataset"]))
    _verify_hash(
        feature_dataset / "manifest.json",
        str(model_request["feature_manifest_sha256"]),
        "feature manifest",
    )
    feature_manifest = _read_json(feature_dataset / "manifest.json")
    feature_request_path = feature_dataset / "request.json"
    feature_request = _read_json(feature_request_path)
    if feature_manifest.get("request_sha256") != _sha256(feature_request_path):
        raise ValueError("feature request hash does not match its manifest")
    source_dataset = Path(str(feature_request["source_dataset"]))
    _verify_hash(
        source_dataset / "request.json",
        str(feature_request["source_request_sha256"]),
        "source M1 request",
    )
    source_manifests = discover_m1_chunk_manifests(source_dataset)
    _verify_source_manifest_set(
        source_manifests,
        feature_request["source_chunk_manifest_sha256"],
    )

    holdout_start = _epoch(str(protocol["holdout_start"]))
    decision_interval = int(protocol["position_state"]["decision_interval_minutes"])
    feature_checkpoints = _load_feature_checkpoints(
        feature_dataset,
        feature_manifest,
        holdout_start=holdout_start,
        decision_interval_minutes=decision_interval,
    )
    tick_size = Decimal(str(protocol["cost_assumptions"]["tick_size"]))
    point = Decimal(str(protocol["cost_assumptions"]["point"]))
    series = M1FeatureSeries.from_bars(
        _development_bars(source_manifests, holdout_start=holdout_start),
        tick_size=tick_size,
        point=point,
    )
    boundaries = {
        key: _epoch(str(model_request["boundaries"][key]))
        for key in ("validation_start", "test_start", "holdout_start")
    }
    if boundaries["holdout_start"] != holdout_start:
        raise ValueError("protocol and model-ready HOLDOUT boundaries differ")
    stats = LifecycleBuildStats()
    request = {
        "source": "xauusd_position_lifecycle_dataset",
        "dataset_id": dataset_id,
        "protocol": str(protocol_path),
        "protocol_sha256": protocol["protocol_sha256"],
        "protocol_manifest_sha256": _sha256(
            (protocol_path if protocol_path.is_dir() else protocol_path.parent)
            / "manifest.json"
        ),
        "source_model_dataset": str(model_dataset),
        "source_model_manifest_sha256": protocol["source_model_manifest_sha256"],
        "source_feature_dataset": str(feature_dataset),
        "source_feature_manifest_sha256": model_request["feature_manifest_sha256"],
        "source_m1_dataset": str(source_dataset),
        "source_m1_request_sha256": feature_request["source_request_sha256"],
        "feature_join_rule": "HASH_BOUND_CHECKPOINT_REFERENCE",
        "row_order": "ENTRY_TIME_THEN_STOP_CANDIDATE_THEN_SIDE_THEN_ELAPSED",
        "development_splits": ["TRAIN", "VALIDATION", "TEST"],
        "holdout_start": protocol["holdout_start"],
        "holdout_file_opened": False,
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    return write_position_lifecycle_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=generate_position_lifecycle_rows(
            series,
            feature_checkpoints=feature_checkpoints,
            protocol=protocol,
            boundaries=boundaries,
            stats=stats,
        ),
        stats=stats,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build locked XAUUSD HOLD/CLOSE lifecycle rows without training."
    )
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/features/xauusd/position_lifecycle"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = build_position_lifecycle_dataset(
            protocol_path=args.protocol,
            dataset_id=args.dataset_id,
            output_root=args.output_root,
        )
        manifest = _read_json(manifest_path)
        quality = _read_json(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"position-lifecycle build failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"lifecycle rows={manifest['row_count']} "
        f"train={manifest['split_counts'].get('TRAIN', 0)} "
        f"validation={manifest['split_counts'].get('VALIDATION', 0)} "
        f"test={manifest['split_counts'].get('TEST', 0)} holdout_opened=False"
    )
    for key, count in quality["label_counts"].items():
        print(f"label {key}={count}")
    print("ml_training=False orders=False")
    print(f"wrote position-lifecycle dataset {manifest_path.parent}")
    return 0


def _load_feature_checkpoints(
    dataset: Path,
    manifest: Mapping[str, Any],
    *,
    holdout_start: int,
    decision_interval_minutes: int,
) -> dict[int, FeatureCheckpoint]:
    record = manifest["files"]["features"]
    path = dataset / str(record["path"])
    _verify_hash(path, str(record["sha256"]), "feature rows")
    selected: dict[int, FeatureCheckpoint] = {}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            timestamp = _epoch(str(row["checkpoint_time"]))
            if timestamp >= holdout_start:
                continue
            if (timestamp // 60) % decision_interval_minutes:
                continue
            features = row.get("features")
            if not isinstance(features, Mapping):
                raise ValueError("feature row has no feature object")
            selected[timestamp] = FeatureCheckpoint(
                timestamp=timestamp,
                quality_state=str(row["quality_state"]),
                close_price=_optional_float(features.get("close_price")),
                average_range_60m=_optional_float(features.get("avg_range_60m")),
            )
    if not selected:
        raise ValueError("no development feature checkpoints were selected")
    return selected


def _development_bars(
    manifests: tuple[Path, ...], *, holdout_start: int
) -> Iterator[MarketBar]:
    for manifest_path in manifests:
        _, rows = load_verified_m1_chunk(manifest_path)
        for row in rows:
            if int(row.start_time.timestamp()) >= holdout_start:
                return
            yield row


def _verify_source_manifest_set(
    manifests: tuple[Path, ...], expected_value: object
) -> None:
    if not isinstance(expected_value, Mapping):
        raise ValueError("feature request has no source chunk hashes")
    expected = {
        str(Path(str(path)).resolve()): str(digest)
        for path, digest in expected_value.items()
    }
    actual_paths = {str(path.resolve()) for path in manifests}
    if actual_paths != set(expected):
        raise ValueError("source M1 chunk manifest set changed")
    for path in manifests:
        _verify_hash(path, expected[str(path.resolve())], "source M1 chunk manifest")


def _verify_hash(path: Path, expected: str, label: str) -> None:
    if not path.is_file() or _sha256(path) != expected:
        raise ValueError(f"{label} is missing or has a hash mismatch: {path}")


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _optional_float(value: object) -> float | None:
    return None if value is None else float(value)


def _epoch(value: str) -> int:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("lifecycle timestamp must be timezone-aware")
    return int(parsed.timestamp())


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
