"""Join full executable paths to checkpoint-exclusive tick microstructure."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from trading_app.data_storage.calibrated_path_forecast_datasets import (
    write_calibrated_path_forecast_dataset,
)


def build_calibrated_path_forecast_dataset(
    *,
    forecast_dataset: Path,
    microstructure_dataset: Path,
    dataset_id: str,
    output_root: Path = Path(
        "data/features/xauusd/calibrated_path_forecast_v2"
    ),
) -> Path:
    """Build paired rows while changing only the point-in-time information set."""

    forecast_manifest, forecast_request, forecast_quality = _verified_forecast(
        forecast_dataset
    )
    micro_manifest, micro_request, micro_quality = _verified_microstructure(
        microstructure_dataset
    )
    if (
        forecast_request["protocol_manifest_sha256"]
        != micro_request["protocol_manifest_sha256"]
    ):
        raise ValueError("forecast and microstructure use different protocols")
    if forecast_request["tick_request_sha256"] != micro_request["tick_request_sha256"]:
        raise ValueError("forecast and microstructure use different tick sources")
    context_root = Path(str(forecast_request["multitimeframe_context"]))
    context_manifest_path = context_root / "manifest.json"
    if _sha256(context_manifest_path) != forecast_request[
        "multitimeframe_manifest_sha256"
    ]:
        raise ValueError("forecast context manifest changed")
    context_manifest = _read_json(context_manifest_path)
    context_names = tuple(str(value) for value in context_manifest["feature_names"])
    micro_names = tuple(str(value) for value in micro_manifest["feature_names"])
    if set(context_names) & set(micro_names):
        raise ValueError("context and microstructure feature names overlap")

    micro_path = microstructure_dataset / str(micro_manifest["features"]["path"])
    micro_rows, micro_counts = _load_microstructure(
        micro_path, feature_names=micro_names
    )
    forecast_path = forecast_dataset / str(
        forecast_manifest["files"]["forecast_rows"]["path"]
    )
    counts: Counter[str] = Counter()
    months: Counter[str] = Counter()

    def joined_rows() -> Iterable[Mapping[str, Any]]:
        previous: str | None = None
        for source in _gzip_rows(forecast_path):
            checkpoint = str(source["checkpoint_time"])
            if previous is not None and checkpoint <= previous:
                raise ValueError("forecast source rows are not uniquely chronological")
            previous = checkpoint
            counts["forecast_rows_read"] += 1
            micro = micro_rows.get(checkpoint)
            if micro is None:
                counts["skipped_missing_or_degraded_microstructure"] += 1
                continue
            raw_context = _mapping(source.get("features"), "context features")
            context = {
                name: _finite(raw_context.get(name), f"context:{name}")
                for name in context_names
            }
            combined = {**context, **micro}
            row = dict(source)
            row.update(
                {
                    "schema_version": 2,
                    "source": "xauusd_calibrated_path_forecast_v2_row",
                    "features": combined,
                    "context_feature_count": len(context_names),
                    "microstructure_feature_count": len(micro_names),
                    "microstructure_source_checkpoint_time": checkpoint,
                    "microstructure_latest_allowed_tick_time_exclusive": checkpoint,
                }
            )
            counts["joined_rows_written"] += 1
            months[checkpoint[:7]] += 1
            yield row

    flags = {
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_calibrated_path_forecast_v2_dataset",
        "dataset_id": dataset_id,
        "forecast_dataset": str(forecast_dataset),
        "forecast_manifest_sha256": _sha256(forecast_dataset / "manifest.json"),
        "forecast_request_sha256": forecast_manifest["request_sha256"],
        "forecast_quality_report_sha256": forecast_manifest[
            "quality_report_sha256"
        ],
        "forecast_rows_sha256": forecast_manifest["files"]["forecast_rows"][
            "sha256"
        ],
        "microstructure_dataset": str(microstructure_dataset),
        "microstructure_manifest_sha256": _sha256(
            microstructure_dataset / "manifest.json"
        ),
        "microstructure_request_sha256": micro_manifest["request_sha256"],
        "microstructure_quality_report_sha256": micro_manifest[
            "quality_report_sha256"
        ],
        "microstructure_rows_sha256": micro_manifest["features"]["sha256"],
        "protocol_manifest_sha256": forecast_request["protocol_manifest_sha256"],
        "tick_request_sha256": forecast_request["tick_request_sha256"],
        "join_key": "checkpoint_time",
        "microstructure_quality_required": "OK",
        "microstructure_chronology_required": (
            "latest_allowed_tick_time_exclusive == checkpoint_time"
        ),
        "target_fields_changed": False,
        "fold_roles_changed": False,
        "forecast_rows_opened": True,
        **flags,
    }
    # Materialize the bounded 10k-row development join before writing metadata
    # so quality counts describe exactly the rows persisted in the artifact.
    paired_rows = list(joined_rows())
    report = {
        "schema_version": 1,
        "source": "xauusd_calibrated_path_forecast_v2_quality",
        "dataset_id": dataset_id,
        "source_forecast_rows": int(
            forecast_manifest["files"]["forecast_rows"]["row_count"]
        ),
        "source_microstructure_rows": int(micro_manifest["features"]["row_count"]),
        "source_microstructure_quality": micro_quality["quality_counts"],
        "microstructure_loading": dict(sorted(micro_counts.items())),
        "build_counts": counts,
        "joined_rows_by_month": months,
        "context_feature_count": len(context_names),
        "microstructure_feature_count": len(micro_names),
        "combined_feature_count": len(context_names) + len(micro_names),
        "interpretation": {
            "status": "PAIRED_FORECAST_INFORMATION_SETS_READY",
            "what_is_proven": (
                "FULL_PATH_TARGETS_JOINED_TO_STRICTLY_EARLIER_QUALITY_OK_TICKS"
            ),
            "what_is_not_proven": "NO_PREDICTABILITY_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_action": (
                "RUN_PAIRED_CONTEXT_ONLY_AND_CONTEXT_PLUS_MICROSTRUCTURE_FORECASTS"
            ),
        },
        **flags,
    }
    return write_calibrated_path_forecast_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        quality_report=report,
        rows=paired_rows,
        context_feature_names=context_names,
        microstructure_feature_names=micro_names,
    )


def _verified_forecast(
    root: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    manifest = _read_json(root / "manifest.json")
    request = _read_json(root / "request.json")
    quality = _read_json(root / "quality_report.json")
    if manifest.get("source") != "xauusd_two_sided_tick_forecast_dataset":
        raise ValueError("unsupported full-path forecast source")
    _verify_common(root, manifest, request, quality)
    record = manifest["files"]["forecast_rows"]
    if _sha256(root / str(record["path"])) != record["sha256"]:
        raise ValueError("full-path forecast rows hash mismatch")
    return manifest, request, quality


def _verified_microstructure(
    root: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    manifest = _read_json(root / "manifest.json")
    request = _read_json(root / "request.json")
    quality = _read_json(root / "quality_report.json")
    if manifest.get("source") != "xauusd_tick_microstructure_features":
        raise ValueError("unsupported tick-microstructure source")
    _verify_common(root, manifest, request, quality)
    record = manifest["features"]
    if _sha256(root / str(record["path"])) != record["sha256"]:
        raise ValueError("tick-microstructure rows hash mismatch")
    if request.get("barrier_labels_opened") is not False:
        raise ValueError("microstructure source opened barrier labels")
    if request.get("lifecycle_labels_opened") is not False:
        raise ValueError("microstructure source opened lifecycle labels")
    return manifest, request, quality


def _verify_common(
    root: Path,
    manifest: Mapping[str, Any],
    request: Mapping[str, Any],
    quality: Mapping[str, Any],
) -> None:
    if manifest.get("request_sha256") != _sha256(root / "request.json"):
        raise ValueError("source request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(
        root / "quality_report.json"
    ):
        raise ValueError("source quality report hash mismatch")
    for payload in (manifest, request, quality):
        for key in ("holdout_opened", "ml_training_performed", "orders_enabled"):
            if payload.get(key) is not False:
                raise ValueError(f"unsafe source flag: {key}")
        if "prospective_outcomes_opened" in payload and payload.get(
            "prospective_outcomes_opened"
        ) is not False:
            raise ValueError("source opened prospective outcomes")


def _load_microstructure(
    path: Path, *, feature_names: Sequence[str]
) -> tuple[dict[str, dict[str, float]], Counter[str]]:
    values: dict[str, dict[str, float]] = {}
    counts: Counter[str] = Counter()
    previous: str | None = None
    for row in _gzip_rows(path):
        checkpoint = str(row["checkpoint_time"])
        if previous is not None and checkpoint <= previous:
            raise ValueError("microstructure rows are not uniquely chronological")
        previous = checkpoint
        state = str(row.get("quality_state"))
        counts[f"quality:{state}"] += 1
        if state != "OK":
            continue
        if row.get("latest_allowed_tick_time_exclusive") != checkpoint:
            raise ValueError("microstructure row violates checkpoint chronology")
        raw = _mapping(row.get("features"), "microstructure features")
        values[checkpoint] = {
            name: _finite(raw.get(name), f"microstructure:{name}")
            for name in feature_names
        }
        counts["indexed_quality_ok"] += 1
    if not values:
        raise ValueError("no quality-OK microstructure rows were loaded")
    return values, counts


def _mapping(value: object, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} is not a mapping")
    return value


def _finite(value: object, label: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} is not numeric") from exc
    if not math.isfinite(parsed):
        raise ValueError(f"{label} is not finite")
    return parsed


def _gzip_rows(path: Path) -> Iterable[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON document is not an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forecast-dataset", type=Path, required=True)
    parser.add_argument("--microstructure-dataset", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = build_calibrated_path_forecast_dataset(
            forecast_dataset=args.forecast_dataset,
            microstructure_dataset=args.microstructure_dataset,
            dataset_id=args.dataset_id,
        )
        manifest = _read_json(manifest_path)
        report = _read_json(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"calibrated path dataset failed safely: {exc}", file=sys.stderr)
        return 2
    counts = report["build_counts"]
    print(
        f"paired forecast rows={manifest['files']['forecast_rows']['row_count']} "
        f"context_features={len(manifest['context_feature_names'])} "
        f"microstructure_features={len(manifest['microstructure_feature_names'])}"
    )
    print(
        f"source_rows={counts['forecast_rows_read']} "
        f"skipped_microstructure="
        f"{counts.get('skipped_missing_or_degraded_microstructure', 0)}"
    )
    print("training=False test=False holdout=False prospective=False orders=False")
    print(f"wrote calibrated path dataset {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
