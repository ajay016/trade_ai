"""Join features and labels into leakage-controlled chronological datasets."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator, Mapping

from trading_app.data_storage.model_dataset import write_model_dataset
from trading_app.research.dataset_folds import (
    ChronologicalBoundaries,
    ChronologicalSplitConfig,
    assign_purged_split,
    calculate_chronological_boundaries,
)


def build_model_dataset(
    *,
    feature_dataset: Path,
    barrier_dataset: Path,
    output_root: Path,
    dataset_id: str,
    split_config: ChronologicalSplitConfig = ChronologicalSplitConfig(),
) -> Path:
    """Verify, join, quality-filter, purge, and split feature/label rows."""

    feature_manifest, feature_request, feature_path = _load_artifact(
        feature_dataset, file_key="features"
    )
    barrier_manifest, barrier_request, barrier_path = _load_artifact(
        barrier_dataset, file_key="barrier_labels"
    )
    _validate_provenance(feature_request, barrier_request)
    first = _parse_time(feature_manifest["first_checkpoint_time"])
    last = _parse_time(feature_manifest["last_checkpoint_time"])
    boundaries = calculate_chronological_boundaries(first, last, split_config)
    counters: dict[str, int] = {
        "feature_rows": 0,
        "label_rows": 0,
        "joined_rows": 0,
        "degraded_features": 0,
        "invalid_labels": 0,
        "ambiguous_labels": 0,
        "purged_boundary_rows": 0,
        "written_rows": 0,
    }
    request = {
        "source": "xauusd_model_ready_barrier_dataset",
        "dataset_id": dataset_id,
        "feature_dataset": feature_dataset,
        "feature_manifest_sha256": _sha256(feature_dataset / "manifest.json"),
        "barrier_dataset": barrier_dataset,
        "barrier_manifest_sha256": _sha256(barrier_dataset / "manifest.json"),
        "split_method": "CHRONOLOGICAL_ELAPSED_TIME",
        "split_fractions": {
            "train": split_config.train_fraction,
            "validation": split_config.validation_fraction,
            "test": split_config.test_fraction,
            "holdout": split_config.holdout_fraction,
        },
        "boundaries": {
            "first_checkpoint": boundaries.first_checkpoint.isoformat(),
            "validation_start": boundaries.validation_start.isoformat(),
            "test_start": boundaries.test_start.isoformat(),
            "holdout_start": boundaries.holdout_start.isoformat(),
            "last_checkpoint": boundaries.last_checkpoint.isoformat(),
        },
        "purge_rule": "REMOVE_ROW_IF_MAXIMUM_FUTURE_LABEL_WINDOW_REACHES_NEXT_SPLIT",
        "quality_rule": "FEATURE_OK_AND_LABEL_COMPLETE_AND_NOT_AMBIGUOUS",
        "holdout_policy": "FINAL_CHRONOLOGICAL_BLOCK_UNTOUCHED_DURING_MODEL_SELECTION",
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    rows = _joined_rows(
        feature_path,
        barrier_path,
        boundaries=boundaries,
        counters=counters,
    )
    manifest_path = write_model_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=rows,
        feature_names=feature_manifest["feature_names"],
        quality_filter_counts=counters,
    )
    return manifest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build purged chronological XAUUSD model-ready data without training."
    )
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--output-root", type=Path, default=Path("data/features/xauusd/model_ready"))
    args = parser.parse_args(argv)
    try:
        path = build_model_dataset(
            feature_dataset=args.features,
            barrier_dataset=args.labels,
            output_root=args.output_root,
            dataset_id=args.dataset_id,
        )
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, ValueError) as exc:
        print(f"model-dataset build failed safely: {exc}", file=sys.stderr)
        return 2
    print("split       rows")
    print("----------  ----")
    for split in ("TRAIN", "VALIDATION", "TEST", "HOLDOUT"):
        print(f"{split:<10}  {manifest['split_counts'].get(split, 0)}")
    print(f"wrote model-ready dataset {path.parent}")
    return 0


def _joined_rows(
    feature_path: Path,
    barrier_path: Path,
    *,
    boundaries: ChronologicalBoundaries,
    counters: dict[str, int],
) -> Iterator[dict[str, Any]]:
    features = _jsonl_gzip(feature_path)
    labels = _jsonl_gzip(barrier_path)
    feature = next(features, None)
    previous_label_key: tuple[str, str] | None = None
    for label in labels:
        counters["label_rows"] += 1
        label_time = str(label["checkpoint_time"])
        key = (label_time, str(label["candidate_id"]))
        if previous_label_key is not None and key <= previous_label_key:
            raise ValueError("barrier labels are not strictly ordered by checkpoint/candidate")
        previous_label_key = key
        while feature is not None and str(feature["checkpoint_time"]) < label_time:
            counters["feature_rows"] += 1
            feature = next(features, None)
        if feature is None or str(feature["checkpoint_time"]) != label_time:
            raise ValueError(f"feature/label checkpoint mismatch at {label_time}")
        counters["joined_rows"] += 1
        if feature["quality_state"] != "OK":
            counters["degraded_features"] += 1
            continue
        if label["censor_reason"] != "COMPLETE":
            counters["invalid_labels"] += 1
            continue
        if label["best_action"] == "AMBIGUOUS":
            counters["ambiguous_labels"] += 1
            continue
        checkpoint = _parse_time(label_time)
        split = assign_purged_split(
            checkpoint,
            max_horizon_minutes=int(label["max_horizon_minutes"]),
            boundaries=boundaries,
        )
        if split is None:
            counters["purged_boundary_rows"] += 1
            continue
        counters["written_rows"] += 1
        yield {
            "schema_version": 1,
            "checkpoint_time": label_time,
            "split": split.value,
            "candidate_id": label["candidate_id"],
            "max_horizon_minutes": label["max_horizon_minutes"],
            "features": feature["features"],
            "target_action": label["best_action"],
            "stop_distance_ticks": label["stop_distance_ticks"],
            "target_distance_ticks": label["target_distance_ticks"],
            "long": label["long"],
            "short": label["short"],
        }
    if feature is None:
        return
    counters["feature_rows"] += 1
    for _ in features:
        counters["feature_rows"] += 1


def _load_artifact(dataset: Path, *, file_key: str) -> tuple[dict[str, Any], dict[str, Any], Path]:
    manifest_path = dataset / "manifest.json"
    request_path = dataset / "request.json"
    if not manifest_path.is_file() or not request_path.is_file():
        raise ValueError(f"dataset is missing manifest/request: {dataset}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    request = json.loads(request_path.read_text(encoding="utf-8"))
    file_record = manifest["files"][file_key]
    data_path = dataset / file_record["path"]
    if _sha256(data_path) != file_record["sha256"]:
        raise ValueError(f"dataset file hash mismatch: {data_path}")
    return manifest, request, data_path


def _validate_provenance(feature_request: Mapping[str, Any], label_request: Mapping[str, Any]) -> None:
    for field in ("source_dataset", "source_request_sha256", "source_chunk_manifest_sha256"):
        if feature_request.get(field) != label_request.get(field):
            raise ValueError(f"feature and label provenance differ: {field}")
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if feature_request.get(field) != label_request.get(field):
            raise ValueError(f"feature and label broker identity differs: {field}")


def _jsonl_gzip(path: Path) -> Iterator[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("checkpoint timestamp must be timezone-aware")
    return parsed


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
