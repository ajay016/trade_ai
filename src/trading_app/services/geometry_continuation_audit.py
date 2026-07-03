"""Audit fixed barrier geometry and post-target continuation without training."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from contextlib import ExitStack
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator, Mapping

from trading_app.data_storage.diagnostic_reports import write_diagnostic_report
from trading_app.research.geometry_continuation import (
    AUDIT_HORIZONS,
    build_geometry_continuation_report,
    training_volatility_thresholds,
)

DEVELOPMENT_SPLITS = ("TRAIN", "VALIDATION", "TEST")


def run_geometry_continuation_audit(
    *,
    model_dataset: Path,
    path_label_dataset: Path,
    barrier_label_dataset: Path,
    output_root: Path,
    diagnostic_id: str,
) -> Path:
    """Join development rows to path labels and write a no-HOLDOUT audit."""

    target = output_root / diagnostic_id
    if target.exists():
        raise FileExistsError(f"diagnostic report already exists: {target}")
    model_manifest, model_request = _manifest_request(model_dataset)
    path_manifest, path_request = _manifest_request(path_label_dataset)
    barrier_manifest, barrier_request = _manifest_request(barrier_label_dataset)
    _validate_sources(
        model_request=model_request,
        path_request=path_request,
        barrier_request=barrier_request,
        barrier_manifest_path=barrier_label_dataset / "manifest.json",
    )
    model_paths = {
        split: _verified_file(model_dataset, model_manifest["files"][split])
        for split in DEVELOPMENT_SPLITS
    }
    # HOLDOUT is intentionally not resolved, hashed, or opened. Its boundary is
    # metadata declared when the model-ready dataset was built.
    holdout_start = datetime.fromisoformat(model_request["boundaries"]["holdout_start"])
    path_paths = {
        horizon: _verified_file(path_label_dataset, path_manifest["files"][str(horizon)])
        for horizon in AUDIT_HORIZONS
    }
    volatility_thresholds = training_volatility_thresholds(
        _gzip_rows(model_paths["TRAIN"])
    )
    tick_size = float(barrier_request["tick_size"])
    point = float(barrier_request["point"])
    tick_value = float(barrier_request["tick_value_per_lot"])
    slippage_points = float(barrier_request["slippage_points_per_side"])
    commission_per_side = float(barrier_request["commission_per_lot_per_side"])
    candidate_lookbacks = {
        str(candidate["candidate_id"]): int(candidate["lookback_minutes"])
        for candidate in barrier_request["candidates"]
    }
    report = build_geometry_continuation_report(
        _joined_development_paths(
            model_paths=model_paths,
            path_paths=path_paths,
            holdout_start=holdout_start,
        ),
        tick_size=tick_size,
        spread_point_to_ticks=point / tick_size,
        slippage_ticks_per_side=slippage_points * point / tick_size,
        commission_ticks_round_trip=2 * commission_per_side / tick_value,
        volatility_thresholds=volatility_thresholds,
        candidate_lookback_minutes=candidate_lookbacks,
    )
    report.update(
        {
            "diagnostic_id": diagnostic_id,
            "development_splits": list(DEVELOPMENT_SPLITS),
            "holdout_start": holdout_start.isoformat(),
            "audit_horizons_minutes": list(AUDIT_HORIZONS),
        }
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_fixed_barrier_geometry_continuation_audit",
        "diagnostic_id": diagnostic_id,
        "model_dataset": str(model_dataset),
        "model_manifest_sha256": _sha256(model_dataset / "manifest.json"),
        "path_label_dataset": str(path_label_dataset),
        "path_manifest_sha256": _sha256(path_label_dataset / "manifest.json"),
        "barrier_label_dataset": str(barrier_label_dataset),
        "barrier_manifest_sha256": _sha256(barrier_label_dataset / "manifest.json"),
        "development_splits_opened": list(DEVELOPMENT_SPLITS),
        "holdout_file_opened": False,
        "cross_holdout_horizons_included": False,
        "audit_horizons_minutes": list(AUDIT_HORIZONS),
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    return write_diagnostic_report(
        output_root=output_root,
        diagnostic_id=diagnostic_id,
        request=request,
        report=report,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit XAUUSD fixed barriers and post-target continuation without training."
    )
    parser.add_argument("--model-dataset", type=Path, required=True)
    parser.add_argument("--path-labels", type=Path, required=True)
    parser.add_argument("--barrier-labels", type=Path, required=True)
    parser.add_argument("--diagnostic-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/geometry_continuation"),
    )
    args = parser.parse_args(argv)
    try:
        path = run_geometry_continuation_audit(
            model_dataset=args.model_dataset,
            path_label_dataset=args.path_labels,
            barrier_label_dataset=args.barrier_labels,
            output_root=args.output_root,
            diagnostic_id=args.diagnostic_id,
        )
        report = json.loads((path.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, ValueError) as exc:
        print(f"geometry/continuation audit failed safely: {exc}", file=sys.stderr)
        return 2
    print(f"audited development rows={report['row_count']} holdout_opened=False")
    for candidate_id, candidate in report["candidates"].items():
        cost_ratio = candidate["estimated_cost_to_target_ratio"]["p50"]
        long_240 = candidate["continuation_after_target"]["LONG"]["240"]
        short_240 = candidate["continuation_after_target"]["SHORT"]["240"]
        print(
            f"candidate={candidate_id} median_cost_to_target={cost_ratio} "
            f"long_continue_240m={long_240['continued_after_target_rate']} "
            f"short_continue_240m={short_240['continued_after_target_rate']}"
        )
    print(f"wrote geometry/continuation audit {path.parent}")
    return 0


def _joined_development_paths(
    *,
    model_paths: Mapping[str, Path],
    path_paths: Mapping[int, Path],
    holdout_start: datetime,
) -> Iterator[tuple[Mapping[str, object], Mapping[int, Mapping[str, object] | None]]]:
    """Stream a chronological many-candidate-to-one-path join."""

    with ExitStack() as stack:
        path_handles = {
            horizon: stack.enter_context(gzip.open(path, "rt", encoding="utf-8"))
            for horizon, path in path_paths.items()
        }
        path_iterators = {
            horizon: (json.loads(line) for line in handle)
            for horizon, handle in path_handles.items()
        }
        current = {horizon: next(rows, None) for horizon, rows in path_iterators.items()}
        previous_key: tuple[str, str] | None = None
        for split in DEVELOPMENT_SPLITS:
            for row in _gzip_rows(model_paths[split]):
                row = dict(row)
                row["split"] = split
                checkpoint = str(row["checkpoint_time"])
                key = (checkpoint, str(row["candidate_id"]))
                if previous_key is not None and key <= previous_key:
                    raise ValueError("development rows are not strictly chronological")
                previous_key = key
                checkpoint_time = datetime.fromisoformat(checkpoint)
                matches: dict[int, Mapping[str, object] | None] = {}
                for horizon, rows in path_iterators.items():
                    while (
                        current[horizon] is not None
                        and str(current[horizon]["checkpoint_time"]) < checkpoint
                    ):
                        current[horizon] = next(rows, None)
                    safe_horizon = checkpoint_time + timedelta(minutes=horizon) < holdout_start
                    matches[horizon] = (
                        current[horizon]
                        if safe_horizon
                        and current[horizon] is not None
                        and str(current[horizon]["checkpoint_time"]) == checkpoint
                        else None
                    )
                yield row, matches


def _manifest_request(dataset: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest_path = dataset / "manifest.json"
    request_path = dataset / "request.json"
    if not manifest_path.is_file() or not request_path.is_file():
        raise ValueError(f"dataset is missing manifest/request: {dataset}")
    return (
        json.loads(manifest_path.read_text(encoding="utf-8")),
        json.loads(request_path.read_text(encoding="utf-8")),
    )


def _validate_sources(
    *,
    model_request: Mapping[str, Any],
    path_request: Mapping[str, Any],
    barrier_request: Mapping[str, Any],
    barrier_manifest_path: Path,
) -> None:
    if model_request.get("barrier_manifest_sha256") != _sha256(barrier_manifest_path):
        raise ValueError("model-ready dataset does not match barrier-label manifest")
    for field in ("source_dataset", "source_request_sha256", "source_chunk_manifest_sha256"):
        if path_request.get(field) != barrier_request.get(field):
            raise ValueError(f"path/barrier source provenance differs: {field}")
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if path_request.get(field) != barrier_request.get(field):
            raise ValueError(f"path/barrier broker identity differs: {field}")


def _verified_file(dataset: Path, record: Mapping[str, Any]) -> Path:
    path = dataset / str(record["path"])
    if not path.is_file() or _sha256(path) != record["sha256"]:
        raise ValueError(f"dataset file is missing or has a hash mismatch: {path}")
    return path


def _gzip_rows(path: Path) -> Iterator[dict[str, object]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
