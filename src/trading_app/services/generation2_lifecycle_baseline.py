"""Train the first price-only lifecycle baseline on generation-two tick labels."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from trading_app.data_storage.generation2_model_artifacts import (
    write_generation2_lifecycle_artifact,
)
from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.research.lifecycle_logistic import (
    BinaryLifecycleModel,
    BinaryStandardizer,
    LifecycleMatrix,
    LifecycleTrainingConfig,
    evaluate_lifecycle_model,
    fit_binary_standardizer,
    lifecycle_references,
    train_binary_lifecycle_model,
)
from trading_app.research.macro_features import (
    MACRO_FEATURE_NAMES,
    MacroFeatureStats,
    generate_macro_feature_rows,
)

HORIZONS = (5, 15, 60)
FOLDS = ("fold_1", "fold_2")
# Fixed before validation is inspected. This first baseline measures whether a
# simple linear price/state relationship survives time; it is not a parameter hunt.
DEFAULT_L2_STRENGTH = 0.001
DEFAULT_CONFIDENCE_THRESHOLD = 0.55
MARKET_FEATURES = (
    "candle_body_return_1m", "high_low_range_1m", "upper_wick_ratio_1m",
    "lower_wick_ratio_1m", "spread_points", "tick_volume", "session_asia",
    "session_london", "session_new_york", "return_5m", "sma_distance_5m",
    "range_position_5m", "distance_from_high_5m", "distance_from_low_5m",
    "avg_range_5m", "realized_abs_return_5m", "avg_spread_points_5m",
    "avg_tick_volume_5m", "return_15m", "sma_distance_15m",
    "range_position_15m", "distance_from_high_15m", "distance_from_low_15m",
    "avg_range_15m", "realized_abs_return_15m", "avg_spread_points_15m",
    "avg_tick_volume_15m", "return_60m", "sma_distance_60m",
    "range_position_60m", "distance_from_high_60m", "distance_from_low_60m",
    "avg_range_60m", "realized_abs_return_60m", "avg_spread_points_60m",
    "avg_tick_volume_60m", "return_240m", "sma_distance_240m",
    "range_position_240m", "distance_from_high_240m", "distance_from_low_240m",
    "avg_range_240m", "realized_abs_return_240m", "avg_spread_points_240m",
    "avg_tick_volume_240m",
)
STOP_CANDIDATES = ("avg_range_60m_x1.5", "avg_range_60m_x2")


@dataclass(frozen=True, slots=True)
class _FeatureIndex:
    values_by_time: Mapping[str, np.ndarray]


def run_generation2_lifecycle_baseline(
    *,
    dataset: Path,
    output_root: Path,
    research_id: str,
    l2_strength: float = DEFAULT_L2_STRENGTH,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    epochs: int = 8,
    learning_rate: float = 0.01,
    batch_size: int = 4096,
    macro_snapshot: Path | None = None,
    paired_price_only_artifact: Path | None = None,
) -> Path:
    """Train fixed logistic models on each fold's TRAIN and score later VALIDATION."""

    if confidence_threshold < 0.5 or confidence_threshold > 1:
        raise ValueError("confidence threshold must be between 0.5 and 1")
    manifest_path = dataset / "manifest.json"
    request_path = dataset / "request.json"
    manifest = _read_json(manifest_path)
    request = _read_json(request_path)
    _validate_source(manifest, request, request_path)
    if (macro_snapshot is None) != (paired_price_only_artifact is None):
        raise ValueError("macro snapshot and paired price-only artifact are required together")
    feature_path = _verified_file(dataset, manifest, "features")
    lifecycle_path = _verified_file(dataset, manifest, "lifecycle_labels")
    features = _load_features(feature_path)
    macro_features: Mapping[str, np.ndarray] | None = None
    macro_metadata: dict[str, Any] | None = None
    if macro_snapshot is not None:
        macro_features, macro_metadata = _load_macro_features(
            macro_snapshot, lifecycle_path=lifecycle_path
        )
    matrices, load_counts = _load_matrices(
        lifecycle_path,
        features,
        extra_features_by_time=macro_features,
    )
    feature_names = _model_feature_names(
        extra_feature_names=(
            tuple(f"macro:{name}" for name in MACRO_FEATURE_NAMES)
            if macro_features is not None
            else ()
        )
    )

    models: dict[str, BinaryLifecycleModel] = {}
    standardizers: dict[str, BinaryStandardizer] = {}
    results: dict[str, object] = {}
    for fold in FOLDS:
        fold_results: dict[str, object] = {}
        for horizon in HORIZONS:
            train = matrices[(fold, horizon, "TRAIN")]
            validation = matrices[(fold, horizon, "VALIDATION")]
            standardizer = fit_binary_standardizer(train)
            model, trace = train_binary_lifecycle_model(
                train,
                standardizer=standardizer,
                config=LifecycleTrainingConfig(
                    l2_strength=l2_strength,
                    epochs=epochs,
                    learning_rate=learning_rate,
                    batch_size=batch_size,
                ),
            )
            metrics = evaluate_lifecycle_model(
                model,
                validation,
                standardizer=standardizer,
                confidence_threshold=confidence_threshold,
            )
            key = f"{fold}_h{horizon}"
            models[key] = model
            standardizers[key] = standardizer
            fold_results[str(horizon)] = {
                "train_rows": int(len(train.labels)),
                "validation_rows": int(len(validation.labels)),
                "train_clear_class_counts": standardizer.class_counts,
                "training_trace": trace,
                "validation": metrics,
                "references": lifecycle_references(validation),
                "beats_always_close": (
                    float(metrics["incremental_utility_mean_ticks_per_noncensored_row"]) > 0
                ),
            }
        results[fold] = fold_results

    all_positive = all(
        bool(results[fold][str(horizon)]["beats_always_close"])
        for fold in FOLDS
        for horizon in HORIZONS
    )
    artifact_source = (
        "xauusd_generation2_walk_forward_lifecycle_macro_logistic"
        if macro_features is not None
        else "xauusd_generation2_walk_forward_lifecycle_logistic"
    )
    report = {
        "schema_version": 1,
        "source": artifact_source,
        "research_id": research_id,
        "decision_problem": "OPEN_POSITION_HOLD_VS_CLOSE_BY_FIXED_FUTURE_HORIZON",
        "feature_context": (
            "PRICE_PLUS_POINT_IN_TIME_FRED_MACRO_M1_AND_TICK_POSITION_STATE"
            if macro_features is not None
            else "PRICE_ONLY_M1_CONTEXT_PLUS_TICK_EXECUTABLE_POSITION_STATE"
        ),
        "feature_count": len(feature_names),
        "feature_names": list(feature_names),
        "folds": results,
        "data_loading": dict(sorted(load_counts.items())),
        "fixed_training_configuration": {
            "l2_strength": l2_strength,
            "confidence_threshold": confidence_threshold,
            "epochs": epochs,
            "learning_rate": learning_rate,
            "batch_size": batch_size,
        },
        "promotion_summary": {
            "all_fold_horizon_validations_beat_always_close": all_positive,
            "status": (
                "PROMOTION_NOT_ALLOWED"
                if not all_positive
                else "REQUIRES_PROSPECTIVE_HOLDOUT"
            ),
            "reason": (
                "ONE_OR_MORE_DEVELOPMENT_VALIDATIONS_FAILED_ALWAYS_CLOSE"
                if not all_positive
                else "DEVELOPMENT_ONLY_RESULT_REQUIRES_SEALED_PROSPECTIVE_HOLDOUT"
            ),
        },
        "limitations": [
            "OVERLAPPING_POSITION_STATES_ARE_NOT_PORTFOLIO_PNL",
            "ONLY_LINEAR_LOGISTIC_PRICE_STATE_BASELINE",
            "VALIDATION_MONTHS_ARE_DEVELOPMENT_NOT_PROSPECTIVE_HOLDOUT",
            "ABSTAIN_IS_SCORED_AS_CLOSE_FOR_INCREMENTAL_UTILITY",
        ],
        "holdout": {"opened": False, "evaluated": False},
        "orders_enabled": False,
        "ml_training_performed": True,
    }
    if macro_metadata is not None and paired_price_only_artifact is not None:
        report["macro_feature_build"] = macro_metadata
        paired = _paired_price_only_comparison(
            price_only_artifact=paired_price_only_artifact,
            dataset_manifest_sha256=_sha256(manifest_path),
            macro_results=results,
            settings={
                "l2_strength": l2_strength,
                "confidence_threshold": confidence_threshold,
                "epochs": epochs,
                "learning_rate": learning_rate,
                "batch_size": batch_size,
            },
        )
        report["paired_price_only_comparison"] = paired
        approved = bool(paired["development_gate_passed"])
        report["promotion_summary"] = {
            "all_fold_horizon_validations_beat_always_close": paired[
                "all_macro_utilities_positive"
            ],
            "all_fold_horizon_utilities_improve_price_only": paired[
                "all_utilities_improve_price_only"
            ],
            "all_side_groups_positive": paired["all_side_groups_positive"],
            "status": (
                "REQUIRES_PROSPECTIVE_HOLDOUT" if approved else "PROMOTION_NOT_ALLOWED"
            ),
            "reason": (
                "PAIRED_DEVELOPMENT_GATE_PASSED_HOLDOUT_STILL_REQUIRED"
                if approved
                else "PAIRED_MACRO_DEVELOPMENT_GATE_FAILED"
            ),
        }
    artifact_request = {
        "schema_version": 1,
        "source": artifact_source,
        "research_id": research_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(manifest_path),
        "dataset_request_sha256": _sha256(request_path),
        "feature_file_sha256": manifest["files"]["features"]["sha256"],
        "lifecycle_file_sha256": manifest["files"]["lifecycle_labels"]["sha256"],
        "folds": list(FOLDS),
        "horizons_minutes": list(HORIZONS),
        "l2_strength": l2_strength,
        "confidence_threshold": confidence_threshold,
        "epochs": epochs,
        "learning_rate": learning_rate,
        "batch_size": batch_size,
        "selection_performed_on_validation": False,
        "macro_snapshot": str(macro_snapshot) if macro_snapshot is not None else None,
        "macro_manifest_sha256": (
            _sha256(macro_snapshot / "manifest.json")
            if macro_snapshot is not None
            else None
        ),
        "paired_price_only_artifact": (
            str(paired_price_only_artifact)
            if paired_price_only_artifact is not None
            else None
        ),
        "paired_price_only_manifest_sha256": (
            _sha256(paired_price_only_artifact / "manifest.json")
            if paired_price_only_artifact is not None
            else None
        ),
        "holdout_opened": False,
        "orders_enabled": False,
        "ml_training_performed": True,
    }
    return write_generation2_lifecycle_artifact(
        output_root=output_root,
        research_id=research_id,
        request=artifact_request,
        report=report,
        models=models,
        standardizers=standardizers,
        feature_names=feature_names,
        artifact_source=artifact_source,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Train generation-two price-only HOLD/CLOSE walk-forward baselines."
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/generation2_lifecycle_logistic"),
    )
    parser.add_argument("--l2-strength", type=float, default=DEFAULT_L2_STRENGTH)
    parser.add_argument(
        "--confidence-threshold", type=float, default=DEFAULT_CONFIDENCE_THRESHOLD
    )
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=0.01)
    parser.add_argument("--batch-size", type=int, default=4096)
    args = parser.parse_args(argv)
    try:
        manifest_path = run_generation2_lifecycle_baseline(
            dataset=args.dataset,
            output_root=args.output_root,
            research_id=args.research_id,
            l2_strength=args.l2_strength,
            confidence_threshold=args.confidence_threshold,
            epochs=args.epochs,
            learning_rate=args.learning_rate,
            batch_size=args.batch_size,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"generation-two lifecycle baseline failed safely: {exc}", file=sys.stderr)
        return 2
    print("generation-two price-only lifecycle baseline")
    for fold in FOLDS:
        for horizon in HORIZONS:
            item = report["folds"][fold][str(horizon)]
            metrics = item["validation"]
            references = item["references"]
            print(
                f"{fold} horizon={horizon}m train={item['train_rows']} "
                f"validation={item['validation_rows']} coverage={metrics['decision_coverage']} "
                f"accuracy={metrics['clear_decided_accuracy']} "
                "model_ticks_per_row="
                f"{metrics['incremental_utility_mean_ticks_per_noncensored_row']} "
                f"always_close=0 always_hold={references['ALWAYS_HOLD_mean_ticks_per_row']}"
            )
    summary = report["promotion_summary"]
    print(f"promotion={summary['status']} reason={summary['reason']}")
    print("holdout opened=False orders=False")
    print(f"wrote generation-two lifecycle artifact {manifest_path.parent}")
    return 0


def _validate_source(
    manifest: Mapping[str, Any], request: Mapping[str, Any], request_path: Path
) -> None:
    expected = "xauusd_generation2_multifidelity_development_dataset"
    if manifest.get("source") != expected or request.get("source") != expected:
        raise ValueError("unsupported generation-two development dataset")
    if manifest.get("request_sha256") != _sha256(request_path):
        raise ValueError("generation-two dataset request hash mismatch")
    for source in (manifest, request):
        if source.get("holdout_opened") is not False:
            raise ValueError("source indicates HOLDOUT was opened")
        if source.get("orders_enabled") is not False:
            raise ValueError("source indicates orders were enabled")
        if source.get("ml_training_performed") is not False:
            raise ValueError("source dataset must not contain prior training")
    names = set(request.get("feature_names", ()))
    missing = set(MARKET_FEATURES) - names
    if missing:
        raise ValueError(f"generation-two features are missing: {sorted(missing)}")


def _verified_file(dataset: Path, manifest: Mapping[str, Any], name: str) -> Path:
    record = manifest["files"][name]
    path = dataset / str(record["path"])
    if _sha256(path) != str(record["sha256"]):
        raise ValueError(f"generation-two {name} hash mismatch")
    return path


def _load_features(path: Path) -> _FeatureIndex:
    values: dict[str, np.ndarray] = {}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("quality_state") != "OK":
                continue
            raw = row.get("features")
            if not isinstance(raw, Mapping):
                raise ValueError("generation-two feature row has no feature object")
            vector = np.asarray([_numeric(raw, name) for name in MARKET_FEATURES])
            if not np.all(np.isfinite(vector)):
                raise ValueError("generation-two OK feature row is non-finite")
            values[str(row["checkpoint_time"])] = vector
    if not values:
        raise ValueError("generation-two feature index has no OK rows")
    return _FeatureIndex(values_by_time=values)


def _load_macro_features(
    snapshot: Path, *, lifecycle_path: Path
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Build one availability-safe macro vector for every lifecycle checkpoint."""

    observations, manifest = load_macro_snapshot(snapshot)
    for flag in ("holdout_file_opened", "ml_training_performed", "orders_enabled"):
        if manifest.get(flag) is not False:
            raise ValueError(f"macro snapshot safety flag is invalid: {flag}")
    checkpoints: set[datetime] = set()
    with gzip.open(lifecycle_path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = datetime.fromisoformat(str(row["state_checkpoint_time"]))
            if checkpoint.tzinfo is None or checkpoint.utcoffset() is None:
                raise ValueError("lifecycle macro checkpoint is not timezone-aware")
            checkpoints.add(checkpoint)
    stats = MacroFeatureStats()
    rows = list(
        generate_macro_feature_rows(
            observations=observations,
            checkpoints_by_split={"DEVELOPMENT": sorted(checkpoints)},
            stats=stats,
        )
    )
    # A paired comparison must use exactly the same lifecycle rows. Silently
    # dropping checkpoints with missing macro history would change the sample.
    if len(rows) != len(checkpoints):
        raise ValueError(
            "point-in-time macro coverage is incomplete for lifecycle checkpoints"
        )
    values: dict[str, np.ndarray] = {}
    for row in rows:
        raw = row["features"]
        vector = np.asarray([_numeric(raw, name) for name in MACRO_FEATURE_NAMES])
        if not np.all(np.isfinite(vector)):
            raise ValueError("point-in-time macro vector is non-finite")
        values[str(row["checkpoint_time"])] = vector
    metadata = {
        "snapshot": str(snapshot),
        "manifest_sha256": _sha256(snapshot / "manifest.json"),
        "checkpoint_count": len(checkpoints),
        "row_count": len(rows),
        "feature_names": list(MACRO_FEATURE_NAMES),
        "build_counts": dict(sorted(stats.counts.items())),
        "series_mean_age_days": {
            series_id: round(stats.age_sum_days[series_id] / len(rows), 12)
            for series_id in sorted(stats.age_sum_days)
        },
        "series_max_age_days": dict(sorted(stats.age_max_days.items())),
        "availability_policy": "LATEST_VERSION_AVAILABLE_AT_CHECKPOINT",
        "holdout_opened": False,
    }
    return values, metadata


def _paired_price_only_comparison(
    *,
    price_only_artifact: Path,
    dataset_manifest_sha256: str,
    macro_results: Mapping[str, Any],
    settings: Mapping[str, Any],
) -> dict[str, Any]:
    """Verify a like-for-like price reference and report macro-only deltas."""

    manifest_path = price_only_artifact / "manifest.json"
    request_path = price_only_artifact / "request.json"
    report_path = price_only_artifact / "report.json"
    manifest = _read_json(manifest_path)
    request = _read_json(request_path)
    report = _read_json(report_path)
    if manifest.get("source") != "xauusd_generation2_walk_forward_lifecycle_logistic":
        raise ValueError("paired reference is not the generation-two price-only model")
    if report.get("feature_context") != (
        "PRICE_ONLY_M1_CONTEXT_PLUS_TICK_EXECUTABLE_POSITION_STATE"
    ):
        raise ValueError("paired generation-two reference is not price-only")
    for name, path in (("request", request_path), ("report", report_path)):
        record = manifest.get("files", {}).get(name)
        if not isinstance(record, Mapping) or _sha256(path) != str(record["sha256"]):
            raise ValueError(f"paired price-only {name} hash mismatch")
    if request.get("dataset_manifest_sha256") != dataset_manifest_sha256:
        raise ValueError("paired price-only model used a different development dataset")
    for name, expected in settings.items():
        if request.get(name) != expected:
            raise ValueError(f"paired price-only training setting differs: {name}")

    comparisons: dict[str, Any] = {}
    all_improved = True
    all_positive = True
    all_side_positive = True
    for fold in FOLDS:
        fold_values: dict[str, Any] = {}
        for horizon in HORIZONS:
            macro_metrics = macro_results[fold][str(horizon)]["validation"]
            price_metrics = report["folds"][fold][str(horizon)]["validation"]
            macro_utility = float(
                macro_metrics["incremental_utility_mean_ticks_per_noncensored_row"]
            )
            price_utility = float(
                price_metrics["incremental_utility_mean_ticks_per_noncensored_row"]
            )
            side_values: dict[str, Any] = {}
            for side in ("LONG", "SHORT"):
                macro_side = float(
                    macro_metrics["by_side"][side][
                        "incremental_utility_mean_ticks_per_row"
                    ]
                )
                price_side = float(
                    price_metrics["by_side"][side][
                        "incremental_utility_mean_ticks_per_row"
                    ]
                )
                all_side_positive &= macro_side > 0
                side_values[side] = {
                    "macro_ticks_per_row": macro_side,
                    "price_only_ticks_per_row": price_side,
                    "macro_minus_price_ticks_per_row": round(
                        macro_side - price_side, 12
                    ),
                }
            all_improved &= macro_utility > price_utility
            all_positive &= macro_utility > 0
            fold_values[str(horizon)] = {
                "macro_ticks_per_row": macro_utility,
                "price_only_ticks_per_row": price_utility,
                "macro_minus_price_ticks_per_row": round(
                    macro_utility - price_utility, 12
                ),
                "by_side": side_values,
            }
        comparisons[fold] = fold_values
    return {
        "same_dataset_folds_algorithm_and_settings": True,
        "folds": comparisons,
        "all_utilities_improve_price_only": all_improved,
        "all_macro_utilities_positive": all_positive,
        "all_side_groups_positive": all_side_positive,
        "development_gate_passed": all_improved and all_positive and all_side_positive,
        "gate_rule": (
            "ALL_FOLD_HORIZON_MACRO_UTILITY_POSITIVE_AND_ABOVE_PRICE_ONLY_"
            "AND_EVERY_LONG_SHORT_GROUP_POSITIVE"
        ),
    }


def _load_matrices(
    path: Path,
    feature_index: _FeatureIndex,
    *,
    extra_features_by_time: Mapping[str, np.ndarray] | None = None,
) -> tuple[dict[tuple[str, int, str], LifecycleMatrix], Counter[str]]:
    buckets: dict[tuple[str, int, str], dict[str, list[Any]]] = {}
    for fold in FOLDS:
        for horizon in HORIZONS:
            for role in ("TRAIN", "VALIDATION"):
                buckets[(fold, horizon, role)] = _empty_bucket()
    counts: Counter[str] = Counter()
    candidate_index = {name: index for index, name in enumerate(STOP_CANDIDATES)}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            entry_key = str(row["entry_feature_checkpoint_time"])
            state_key = str(row["state_feature_checkpoint_time"])
            entry = feature_index.values_by_time.get(entry_key)
            state = feature_index.values_by_time.get(state_key)
            if entry is None or state is None:
                counts["rows_skipped_missing_ok_feature"] += 1
                continue
            extra = np.empty(0, dtype=np.float64)
            if extra_features_by_time is not None:
                value = extra_features_by_time.get(state_key)
                if value is None:
                    raise ValueError(
                        f"point-in-time macro feature is missing: {state_key}"
                    )
                extra = value
            candidate = str(row["stop_candidate_id"])
            if candidate not in candidate_index:
                raise ValueError(f"unknown generation-two stop candidate: {candidate}")
            vector = _lifecycle_vector(
                row, entry, state, candidate_index[candidate], extra=extra
            )
            labels = row.get("labels")
            if not isinstance(labels, Mapping):
                raise ValueError("generation-two lifecycle row has no labels")
            for horizon in HORIZONS:
                label = labels.get(str(horizon))
                if not isinstance(label, Mapping):
                    raise ValueError(f"generation-two row has no {horizon}m label")
                action = str(label["action"])
                label_value = {
                    "CENSORED": -1, "CLOSE_BETTER": 0,
                    "HOLD_BETTER": 1, "INDIFFERENT": 2,
                }.get(action)
                if label_value is None:
                    raise ValueError(f"unknown lifecycle action: {action}")
                roles = label.get("fold_roles")
                if not isinstance(roles, Mapping):
                    raise ValueError("lifecycle label has no fold roles")
                for fold in FOLDS:
                    role = str(roles.get(fold))
                    if role == "EXCLUDED":
                        continue
                    if role not in {"TRAIN", "VALIDATION"}:
                        raise ValueError(f"unknown fold role: {role}")
                    bucket = buckets[(fold, horizon, role)]
                    bucket["values"].append(vector)
                    bucket["labels"].append(label_value)
                    bucket["comparisons"].append(
                        0.0 if action == "CENSORED" else float(label["comparison_ticks"])
                    )
                    bucket["sides"].append(str(row["side"]))
                    bucket["candidates"].append(candidate)
                    bucket["months"].append(state_key[:7])
                    counts[f"{fold}:{horizon}:{role}"] += 1
            counts["source_rows_read"] += 1
    matrices = {key: _matrix(bucket, key) for key, bucket in buckets.items()}
    return matrices, counts


def _lifecycle_vector(
    row: Mapping[str, Any],
    entry: np.ndarray,
    state: np.ndarray,
    candidate_index: int,
    *,
    extra: np.ndarray,
) -> list[float]:
    entry_fill = float(row["entry_fill_ticks"])
    stop = float(row["protective_stop_ticks"])
    stop_distance = abs(entry_fill - stop)
    if stop_distance <= 0:
        raise ValueError("generation-two lifecycle stop distance must be positive")
    state_time = datetime.fromisoformat(str(row["state_checkpoint_time"]))
    hour_angle = 2 * math.pi * (state_time.hour * 60 + state_time.minute) / (24 * 60)
    weekday_angle = 2 * math.pi * state_time.weekday() / 7
    dynamic = [
        float(row["side"] == "LONG"),
        *[float(index == candidate_index) for index in range(len(STOP_CANDIDATES))],
        float(row["elapsed_minutes"]) / 240.0,
        float(row["unrealized_net_ticks"]) / stop_distance,
        float(row["observed_mfe_ticks"]) / stop_distance,
        float(row["observed_mae_ticks"]) / stop_distance,
        float(row["distance_to_protective_stop_ticks"]) / stop_distance,
        math.sin(hour_angle), math.cos(hour_angle),
        math.sin(weekday_angle), math.cos(weekday_angle),
    ]
    return [*entry.tolist(), *state.tolist(), *extra.tolist(), *dynamic]


def _model_feature_names(*, extra_feature_names: tuple[str, ...] = ()) -> tuple[str, ...]:
    return (
        *(f"entry:{name}" for name in MARKET_FEATURES),
        *(f"state:{name}" for name in MARKET_FEATURES),
        *extra_feature_names,
        "position:side_long",
        *(f"position:stop_{name}" for name in STOP_CANDIDATES),
        "position:elapsed_fraction_240m", "position:unrealized_per_stop",
        "position:mfe_per_stop", "position:mae_per_stop",
        "position:distance_to_stop_ratio", "state:utc_time_sin",
        "state:utc_time_cos", "state:utc_weekday_sin", "state:utc_weekday_cos",
    )


def _empty_bucket() -> dict[str, list[Any]]:
    names = ("values", "labels", "comparisons", "sides", "candidates", "months")
    return {name: [] for name in names}


def _matrix(bucket: Mapping[str, list[Any]], key: tuple[str, int, str]) -> LifecycleMatrix:
    values = np.asarray(bucket["values"], dtype=np.float64)
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError(f"generation-two matrix is empty or non-finite: {key}")
    return LifecycleMatrix(
        values=values,
        labels=np.asarray(bucket["labels"], dtype=np.int8),
        comparison_ticks=np.asarray(bucket["comparisons"], dtype=np.float64),
        sides=np.asarray(bucket["sides"]),
        stop_candidates=np.asarray(bucket["candidates"]),
        months=np.asarray(bucket["months"]),
    )


def _numeric(values: Mapping[str, Any], name: str) -> float:
    value = values.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"feature is missing or non-numeric: {name}")
    return float(value)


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


if __name__ == "__main__":
    raise SystemExit(main())
