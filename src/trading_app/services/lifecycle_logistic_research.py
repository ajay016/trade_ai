"""Train simple HOLD/CLOSE lifecycle baselines without opening HOLDOUT."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

from trading_app.data_storage.lifecycle_model_artifacts import (
    write_lifecycle_logistic_artifact,
)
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
from trading_app.research.macro_features import MACRO_FEATURE_NAMES

HORIZONS = (5, 15, 60)
MARKET_FEATURES = (
    "candle_body_return_1m",
    "high_low_range_1m",
    "upper_wick_ratio_1m",
    "lower_wick_ratio_1m",
    "spread_points",
    "tick_volume",
    "session_asia",
    "session_london",
    "session_new_york",
    "return_5m",
    "sma_distance_5m",
    "range_position_5m",
    "avg_range_5m",
    "realized_abs_return_5m",
    "return_15m",
    "sma_distance_15m",
    "range_position_15m",
    "avg_range_15m",
    "realized_abs_return_15m",
    "return_60m",
    "sma_distance_60m",
    "range_position_60m",
    "avg_range_60m",
    "realized_abs_return_60m",
    "return_240m",
    "sma_distance_240m",
    "range_position_240m",
    "avg_range_240m",
    "realized_abs_return_240m",
)


@dataclass(frozen=True, slots=True)
class _FeatureIndex:
    row_by_time: Mapping[str, int]
    values: NDArray[np.float64]


def run_lifecycle_logistic_research(
    *,
    lifecycle_dataset: Path,
    output_root: Path,
    research_id: str,
    l2_strengths: Sequence[float] = (0.0001, 0.001, 0.01),
    confidence_thresholds: Sequence[float] = (0.5, 0.55, 0.6),
    epochs: int = 5,
    learning_rate: float = 0.01,
    batch_size: int = 4096,
    macro_feature_dataset: Path | None = None,
    paired_price_only_artifact: Path | None = None,
) -> Path:
    """Select each horizon on VALIDATION and evaluate its frozen TEST once."""

    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"lifecycle research artifact already exists: {target}")
    _validate_search(l2_strengths, confidence_thresholds)
    manifest_path = lifecycle_dataset / "manifest.json"
    request_path = lifecycle_dataset / "request.json"
    manifest = _read_json(manifest_path)
    source_request = _read_json(request_path)
    if manifest.get("source") != "xauusd_position_lifecycle_dataset":
        raise ValueError("unsupported lifecycle dataset source")
    if manifest.get("request_sha256") != _sha256(request_path):
        raise ValueError("lifecycle request hash mismatch")
    if any(
        source_request.get(flag) is not False
        for flag in ("holdout_file_opened", "orders_enabled", "ml_training_performed")
    ):
        raise ValueError("lifecycle source safety flags are invalid")
    train_path = _verified_split(lifecycle_dataset, manifest, "TRAIN")
    validation_path = _verified_split(lifecycle_dataset, manifest, "VALIDATION")
    test_path = _verified_split(lifecycle_dataset, manifest, "TEST")
    feature_dataset = Path(str(source_request["source_feature_dataset"]))
    _verify_hash(
        feature_dataset / "manifest.json",
        str(source_request["source_feature_manifest_sha256"]),
        "feature manifest",
    )
    feature_manifest = _read_json(feature_dataset / "manifest.json")
    missing = set(MARKET_FEATURES) - set(feature_manifest["feature_names"])
    if missing:
        raise ValueError(f"lifecycle market features are missing: {sorted(missing)}")
    feature_index = _load_feature_index(
        feature_dataset,
        feature_manifest,
        holdout_start=str(source_request["holdout_start"]),
    )
    macro_feature_index: _FeatureIndex | None = None
    macro_manifest: Mapping[str, Any] | None = None
    if macro_feature_dataset is not None:
        macro_manifest = _read_json(macro_feature_dataset / "manifest.json")
        macro_feature_index = _load_macro_feature_index(
            macro_feature_dataset, macro_manifest
        )
    if paired_price_only_artifact is not None and macro_feature_dataset is None:
        raise ValueError("paired comparison requires a macro feature dataset")
    stop_candidates = _stop_candidates(_read_json(lifecycle_dataset / "quality_report.json"))
    feature_names = _model_feature_names(
        stop_candidates,
        extra_feature_names=(
            tuple(f"macro:{name}" for name in MACRO_FEATURE_NAMES)
            if macro_feature_index is not None
            else ()
        ),
    )
    matrices = {
        "TRAIN": _load_lifecycle_matrix(
            train_path,
            feature_index,
            stop_candidates=stop_candidates,
            macro_feature_index=macro_feature_index,
        ),
        "VALIDATION": _load_lifecycle_matrix(
            validation_path,
            feature_index,
            stop_candidates=stop_candidates,
            macro_feature_index=macro_feature_index,
        ),
        "TEST": _load_lifecycle_matrix(
            test_path,
            feature_index,
            stop_candidates=stop_candidates,
            macro_feature_index=macro_feature_index,
        ),
    }

    models: dict[int, BinaryLifecycleModel] = {}
    standardizers: dict[int, BinaryStandardizer] = {}
    thresholds: dict[int, float] = {}
    horizon_reports: dict[str, object] = {}
    for horizon in HORIZONS:
        train = _for_horizon(matrices["TRAIN"], horizon)
        validation = _for_horizon(matrices["VALIDATION"], horizon)
        test = _for_horizon(matrices["TEST"], horizon)
        standardizer = fit_binary_standardizer(train)
        attempts: list[dict[str, object]] = []
        selected: dict[str, object] | None = None
        selected_model: BinaryLifecycleModel | None = None
        selected_trace: list[dict[str, float | int]] | None = None
        for l2_strength in l2_strengths:
            model, trace = train_binary_lifecycle_model(
                train,
                standardizer=standardizer,
                config=LifecycleTrainingConfig(
                    l2_strength=float(l2_strength),
                    epochs=epochs,
                    learning_rate=learning_rate,
                    batch_size=batch_size,
                ),
            )
            for threshold in confidence_thresholds:
                validation_metrics = evaluate_lifecycle_model(
                    model,
                    validation,
                    standardizer=standardizer,
                    confidence_threshold=float(threshold),
                )
                attempt = {
                    "l2_strength": float(l2_strength),
                    "confidence_threshold": float(threshold),
                    "validation": validation_metrics,
                }
                attempts.append(attempt)
                if selected is None or _selection_key(attempt) > _selection_key(selected):
                    selected = attempt
                    selected_model = BinaryLifecycleModel(
                        weights=model.weights.copy(), bias=model.bias
                    )
                    selected_trace = list(trace)
        if selected is None or selected_model is None or selected_trace is None:
            raise ValueError(f"no lifecycle model selected for {horizon} minutes")
        threshold = float(selected["confidence_threshold"])
        test_metrics = evaluate_lifecycle_model(
            selected_model,
            test,
            standardizer=standardizer,
            confidence_threshold=threshold,
        )
        models[horizon] = selected_model
        standardizers[horizon] = standardizer
        thresholds[horizon] = threshold
        horizon_reports[str(horizon)] = {
            "training_clear_rows": standardizer.clear_row_count,
            "training_class_counts": standardizer.class_counts,
            "candidate_search_attempts": attempts,
            "selected": {
                "l2_strength": selected["l2_strength"],
                "confidence_threshold": threshold,
                "training_trace": selected_trace,
                "validation": selected["validation"],
                "test": test_metrics,
            },
            "references": {
                "validation": lifecycle_references(validation),
                "test": lifecycle_references(test),
            },
            "feature_drift": {
                "validation": _feature_drift(
                    validation, standardizer, feature_names=feature_names
                ),
                "test": _feature_drift(test, standardizer, feature_names=feature_names),
            },
        }
    report = {
        "schema_version": 1,
        "source": "xauusd_lifecycle_logistic_research",
        "research_id": research_id,
        "decision_problem": "OPEN_POSITION_HOLD_VS_CLOSE_BY_FIXED_FUTURE_HORIZON",
        "feature_context": (
            "PRICE_PLUS_POINT_IN_TIME_FRED_MACRO"
            if macro_feature_index is not None
            else "PRICE_ONLY"
        ),
        "horizons_minutes": list(HORIZONS),
        "feature_count": len(feature_names),
        "feature_names": list(feature_names),
        "selection_rule": (
            "MAX_VALIDATION_INCREMENTAL_UTILITY_THEN_MACRO_F1_THEN_COVERAGE_"
            "THEN_LOWER_LOG_LOSS"
        ),
        "horizons": horizon_reports,
        "holdout": {
            "file_opened": False,
            "evaluated": False,
            "reason": "RESERVED_FOR_FINAL_PROMOTION_DECISION",
        },
        "limitations": [
            "OVERLAPPING_POSITION_STATES_ARE_NOT_PORTFOLIO_PNL",
            "M1_BID_OHLC_PLUS_SPREAD_APPROXIMATION_NOT_TICK_CONFIRMATION",
            (
                "POINT_IN_TIME_FRED_MACRO_WITH_CONSERVATIVE_NEXT_DAY_AVAILABILITY"
                if macro_feature_index is not None
                else "PRICE_ONLY_NO_FRED_NEWS_OR_MACRO_CONTEXT"
            ),
            "ABSTAIN_IS_SCORED_AS_DETERMINISTIC_CLOSE",
            "TEST_EVALUATED_ONCE_AFTER_VALIDATION_SELECTION",
        ],
        "orders_enabled": False,
        "shadow_mode_enabled": False,
        "demo_execution_enabled": False,
        "live_execution_enabled": False,
        "ml_training_performed": True,
    }
    if paired_price_only_artifact is not None:
        report["paired_price_only_comparison"] = _paired_comparison(
            price_only_artifact=paired_price_only_artifact,
            lifecycle_manifest_sha256=_sha256(manifest_path),
            macro_horizon_reports=horizon_reports,
            l2_strengths=l2_strengths,
            confidence_thresholds=confidence_thresholds,
            epochs=epochs,
            learning_rate=learning_rate,
            batch_size=batch_size,
        )
    artifact_request = {
        "schema_version": 1,
        "source": "xauusd_lifecycle_logistic_research",
        "research_id": research_id,
        "lifecycle_dataset": str(lifecycle_dataset),
        "lifecycle_manifest_sha256": _sha256(manifest_path),
        "lifecycle_request_sha256": _sha256(request_path),
        "source_feature_dataset": str(feature_dataset),
        "source_feature_manifest_sha256": source_request[
            "source_feature_manifest_sha256"
        ],
        "macro_feature_dataset": (
            str(macro_feature_dataset) if macro_feature_dataset is not None else None
        ),
        "macro_feature_manifest_sha256": (
            _sha256(macro_feature_dataset / "manifest.json")
            if macro_feature_dataset is not None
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
        "input_splits_opened": ["TRAIN", "VALIDATION", "TEST"],
        "holdout_file_opened": False,
        "horizons_minutes": list(HORIZONS),
        "l2_strengths": [float(value) for value in l2_strengths],
        "confidence_thresholds": [float(value) for value in confidence_thresholds],
        "epochs": epochs,
        "learning_rate": learning_rate,
        "batch_size": batch_size,
        "optimizer": "DETERMINISTIC_ADAM",
        "preprocessing": "HORIZON_CLEAR_TRAIN_ROWS_ONLY_MEAN_STD",
        "orders_enabled": False,
        "ml_training_performed": True,
    }
    return write_lifecycle_logistic_artifact(
        output_root=output_root,
        research_id=research_id,
        request=artifact_request,
        report=report,
        models=models,
        standardizers=standardizers,
        thresholds=thresholds,
        feature_names=feature_names,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Train offline XAUUSD lifecycle HOLD/CLOSE baselines."
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root", type=Path, default=Path("data/models/xauusd/lifecycle_logistic")
    )
    parser.add_argument("--l2-strengths", default="0.0001,0.001,0.01")
    parser.add_argument("--confidence-thresholds", default="0.5,0.55,0.6")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--learning-rate", type=float, default=0.01)
    parser.add_argument("--batch-size", type=int, default=4096)
    args = parser.parse_args(argv)
    try:
        manifest_path = run_lifecycle_logistic_research(
            lifecycle_dataset=args.dataset,
            output_root=args.output_root,
            research_id=args.research_id,
            l2_strengths=_float_values(args.l2_strengths),
            confidence_thresholds=_float_values(args.confidence_thresholds),
            epochs=args.epochs,
            learning_rate=args.learning_rate,
            batch_size=args.batch_size,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"lifecycle logistic research failed safely: {exc}", file=sys.stderr)
        return 2
    print("selected lifecycle logistic baselines")
    for horizon in HORIZONS:
        selected = report["horizons"][str(horizon)]["selected"]
        print(
            f"horizon={horizon}m l2={selected['l2_strength']} "
            f"threshold={selected['confidence_threshold']}"
        )
        for split in ("validation", "test"):
            metrics = selected[split]
            print(
                f"  {split} rows={metrics['noncensored_row_count']} "
                f"coverage={metrics['decision_coverage']} "
                f"macro_f1={metrics['clear_macro_f1_with_abstention']} "
                f"incremental_ticks_per_row="
                f"{metrics['incremental_utility_mean_ticks_per_noncensored_row']}"
            )
    print("holdout opened=False evaluated=False")
    print(f"wrote lifecycle logistic artifact {manifest_path.parent}")
    return 0


def _load_feature_index(
    dataset: Path, manifest: Mapping[str, Any], *, holdout_start: str
) -> _FeatureIndex:
    record = manifest["files"]["features"]
    path = dataset / str(record["path"])
    _verify_hash(path, str(record["sha256"]), "feature rows")
    rows: list[list[float]] = []
    row_by_time: dict[str, int] = {}
    holdout_epoch = _epoch(holdout_start)
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = str(row["checkpoint_time"])
            if _epoch(checkpoint) >= holdout_epoch:
                break
            if row.get("quality_state") != "OK":
                continue
            features = row.get("features")
            if not isinstance(features, Mapping):
                raise ValueError("feature row has no feature object")
            vector = [_numeric_feature(features, name) for name in MARKET_FEATURES]
            row_by_time[checkpoint] = len(rows)
            rows.append(vector)
    if not rows:
        raise ValueError("feature index contains no development rows")
    return _FeatureIndex(row_by_time=row_by_time, values=np.asarray(rows, dtype=np.float64))


def _load_lifecycle_matrix(
    path: Path,
    feature_index: _FeatureIndex,
    *,
    stop_candidates: tuple[str, ...],
    macro_feature_index: _FeatureIndex | None = None,
) -> dict[int, LifecycleMatrix]:
    values: list[list[float]] = []
    label_values = {horizon: [] for horizon in HORIZONS}
    comparison_values = {horizon: [] for horizon in HORIZONS}
    sides: list[str] = []
    candidates: list[str] = []
    months: list[str] = []
    candidate_index = {name: index for index, name in enumerate(stop_candidates)}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            entry_key = str(row["entry_feature_checkpoint_time"])
            state_key = str(row["state_feature_checkpoint_time"])
            try:
                entry = feature_index.values[feature_index.row_by_time[entry_key]]
                current = feature_index.values[feature_index.row_by_time[state_key]]
                macro = (
                    macro_feature_index.values[
                        macro_feature_index.row_by_time[state_key]
                    ]
                    if macro_feature_index is not None
                    else np.empty(0, dtype=np.float64)
                )
                candidate_position = candidate_index[str(row["stop_candidate_id"])]
            except KeyError as exc:
                raise ValueError(f"lifecycle feature/candidate reference is unknown: {exc}") from exc
            stop_distance = float(row["stop_distance_ticks"])
            if stop_distance <= 0:
                raise ValueError("lifecycle stop distance must be positive")
            state_time = datetime.fromisoformat(state_key)
            hour_angle = 2 * math.pi * state_time.hour / 24
            weekday_angle = 2 * math.pi * state_time.weekday() / 7
            dynamic = [
                float(row["side"] == "LONG"),
                *[
                    float(index == candidate_position)
                    for index in range(len(stop_candidates))
                ],
                float(row["elapsed_minutes"]) / 240.0,
                float(row["unrealized_net_ticks"]) / stop_distance,
                float(row["progress_since_entry_ticks"]) / stop_distance,
                float(row["observed_mfe_ticks"]) / stop_distance,
                float(row["observed_mae_ticks"]) / stop_distance,
                float(row["distance_to_protective_stop_ticks"]) / stop_distance,
                math.sin(hour_angle),
                math.cos(hour_angle),
                math.sin(weekday_angle),
                math.cos(weekday_angle),
            ]
            # Macro context is attached at the decision checkpoint only. Adding
            # the same slow daily vector at entry and state would duplicate
            # columns without adding information to this paired comparison.
            values.append(
                [*entry.tolist(), *current.tolist(), *macro.tolist(), *dynamic]
            )
            sides.append(str(row["side"]))
            candidates.append(str(row["stop_candidate_id"]))
            months.append(state_key[:7])
            labels = row.get("labels")
            if not isinstance(labels, Mapping):
                raise ValueError("lifecycle row has no labels object")
            for horizon in HORIZONS:
                label = labels.get(str(horizon))
                if not isinstance(label, Mapping):
                    raise ValueError(f"lifecycle row has no {horizon}m label")
                action = str(label["action"])
                label_values[horizon].append(
                    {"CENSORED": -1, "CLOSE_BETTER": 0, "HOLD_BETTER": 1,
                     "INDIFFERENT": 2}[action]
                )
                comparison_values[horizon].append(
                    0.0 if action == "CENSORED" else float(label["comparison_ticks"])
                )
    matrix = np.asarray(values, dtype=np.float64)
    if not len(matrix) or not np.all(np.isfinite(matrix)):
        raise ValueError("lifecycle matrix is empty or non-finite")
    side_array = np.asarray(sides)
    candidate_array = np.asarray(candidates)
    month_array = np.asarray(months)
    return {
        horizon: LifecycleMatrix(
            values=matrix,
            labels=np.asarray(label_values[horizon], dtype=np.int8),
            comparison_ticks=np.asarray(comparison_values[horizon], dtype=np.float64),
            sides=side_array,
            stop_candidates=candidate_array,
            months=month_array,
        )
        for horizon in HORIZONS
    }


def _for_horizon(values: Mapping[int, LifecycleMatrix], horizon: int) -> LifecycleMatrix:
    return values[horizon]


def _model_feature_names(
    stop_candidates: Sequence[str],
    *,
    extra_feature_names: Sequence[str] = (),
) -> tuple[str, ...]:
    return (
        *(f"entry:{name}" for name in MARKET_FEATURES),
        *(f"current:{name}" for name in MARKET_FEATURES),
        *extra_feature_names,
        "state:side_long",
        *(f"state:stop_{name}" for name in stop_candidates),
        "state:elapsed_fraction_240m",
        "state:unrealized_per_stop",
        "state:progress_per_stop",
        "state:mfe_per_stop",
        "state:mae_per_stop",
        "state:distance_to_stop_ratio",
        "state:utc_hour_sin",
        "state:utc_hour_cos",
        "state:utc_weekday_sin",
        "state:utc_weekday_cos",
    )


def _load_macro_feature_index(
    dataset: Path, manifest: Mapping[str, Any]
) -> _FeatureIndex:
    if manifest.get("source") != "xauusd_point_in_time_macro_features":
        raise ValueError("unsupported macro feature dataset source")
    if tuple(manifest.get("feature_names", ())) != MACRO_FEATURE_NAMES:
        raise ValueError("macro feature schema does not match the paired experiment")
    for flag in ("holdout_file_opened", "ml_training_performed", "orders_enabled"):
        if manifest.get(flag) is not False:
            raise ValueError(f"macro feature safety flag is invalid: {flag}")
    request_path = dataset / "request.json"
    _verify_hash(request_path, str(manifest["request_sha256"]), "macro feature request")
    rows: list[list[float]] = []
    row_by_time: dict[str, int] = {}
    previous_epoch: int | None = None
    for split in ("TRAIN", "VALIDATION", "TEST"):
        record = manifest["files"][split]
        path = dataset / str(record["path"])
        _verify_hash(path, str(record["sha256"]), f"{split} macro feature split")
        split_count = 0
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("split") != split:
                    raise ValueError(f"macro feature row has wrong split: {split}")
                checkpoint = str(row["checkpoint_time"])
                epoch = _epoch(checkpoint)
                if previous_epoch is not None and epoch <= previous_epoch:
                    raise ValueError("macro feature checkpoints are not chronological")
                previous_epoch = epoch
                if checkpoint in row_by_time:
                    raise ValueError("macro feature checkpoint is duplicated")
                features = row.get("features")
                if not isinstance(features, Mapping):
                    raise ValueError("macro feature row has no feature object")
                row_by_time[checkpoint] = len(rows)
                rows.append(
                    [_numeric_feature(features, name) for name in MACRO_FEATURE_NAMES]
                )
                split_count += 1
        if split_count != int(record["row_count"]):
            raise ValueError(f"{split} macro feature row count mismatch")
    values = np.asarray(rows, dtype=np.float64)
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError("macro feature index is empty or non-finite")
    return _FeatureIndex(row_by_time=row_by_time, values=values)


def _paired_comparison(
    *,
    price_only_artifact: Path,
    lifecycle_manifest_sha256: str,
    macro_horizon_reports: Mapping[str, object],
    l2_strengths: Sequence[float],
    confidence_thresholds: Sequence[float],
    epochs: int,
    learning_rate: float,
    batch_size: int,
) -> dict[str, object]:
    manifest_path = price_only_artifact / "manifest.json"
    request_path = price_only_artifact / "request.json"
    report_path = price_only_artifact / "report.json"
    manifest = _read_json(manifest_path)
    request = _read_json(request_path)
    price_report = _read_json(report_path)
    if manifest.get("source") != "xauusd_lifecycle_logistic_research":
        raise ValueError("paired artifact is not a lifecycle logistic model")
    for name, path in (("request", request_path), ("report", report_path)):
        record = manifest.get("files", {}).get(name)
        if not isinstance(record, Mapping):
            raise ValueError(f"paired artifact has no {name} hash")
        _verify_hash(path, str(record["sha256"]), f"paired price-only {name}")
    if request.get("lifecycle_manifest_sha256") != lifecycle_manifest_sha256:
        raise ValueError("paired price-only model used a different lifecycle dataset")
    expected = {
        "l2_strengths": [float(value) for value in l2_strengths],
        "confidence_thresholds": [float(value) for value in confidence_thresholds],
        "epochs": epochs,
        "learning_rate": learning_rate,
        "batch_size": batch_size,
    }
    for field, value in expected.items():
        if request.get(field) != value:
            raise ValueError(f"paired price-only training setting differs: {field}")
    if price_report.get("feature_context", "PRICE_ONLY") != "PRICE_ONLY":
        raise ValueError("paired reference is not price-only")
    horizons: dict[str, object] = {}
    improved_all = True
    positive_all = True
    for horizon in HORIZONS:
        macro_selected = macro_horizon_reports[str(horizon)]["selected"]
        price_selected = price_report["horizons"][str(horizon)]["selected"]
        splits: dict[str, object] = {}
        for split in ("validation", "test"):
            macro_value = float(
                macro_selected[split][
                    "incremental_utility_mean_ticks_per_noncensored_row"
                ]
            )
            price_value = float(
                price_selected[split][
                    "incremental_utility_mean_ticks_per_noncensored_row"
                ]
            )
            splits[split] = {
                "macro_ticks_per_row": macro_value,
                "price_only_ticks_per_row": price_value,
                "delta_ticks_per_row": round(macro_value - price_value, 12),
            }
        test = splits["test"]
        improved_all = improved_all and test["delta_ticks_per_row"] > 0
        positive_all = positive_all and test["macro_ticks_per_row"] > 0
        horizons[str(horizon)] = splits
    return {
        "price_only_artifact": str(price_only_artifact),
        "price_only_manifest_sha256": _sha256(manifest_path),
        "same_labels_splits_algorithm_and_search_grid": True,
        "horizons": horizons,
        "test_utility_improved_all_horizons": improved_all,
        "test_utility_positive_all_horizons": positive_all,
        "automatic_promotion_allowed": False,
        "interpretation": (
            "PAIRED_INPUT_ABLATION_ONLY_REQUIRES_STABILITY_REVIEW_BEFORE_PROMOTION"
        ),
    }


def _feature_drift(
    matrix: LifecycleMatrix,
    standardizer: BinaryStandardizer,
    *,
    feature_names: Sequence[str],
) -> dict[str, object]:
    clear = (matrix.labels == 0) | (matrix.labels == 1)
    shifts = np.mean((matrix.values[clear] - standardizer.mean) / standardizer.scale, axis=0)
    order = np.argsort(np.abs(shifts))[::-1][:10]
    return {
        "maximum_absolute_mean_shift_train_std": round(float(np.max(np.abs(shifts))), 12),
        "top_absolute_mean_shifts": [
            {"feature": feature_names[index], "shift_train_std": round(float(shifts[index]), 12)}
            for index in order
        ],
    }


def _stop_candidates(quality: Mapping[str, Any]) -> tuple[str, ...]:
    names = {
        key.split(":", 1)[1]
        for key in quality["stop_candidate_counts"]
        if key.startswith("TRAIN:")
    }
    if not names:
        raise ValueError("lifecycle quality report has no TRAIN stop candidates")
    return tuple(sorted(names))


def _selection_key(attempt: Mapping[str, object]) -> tuple[float, float, float, float]:
    metrics = attempt["validation"]
    if not isinstance(metrics, Mapping):
        raise ValueError("lifecycle validation attempt is malformed")
    return (
        float(metrics["incremental_utility_mean_ticks_per_noncensored_row"]),
        float(metrics["clear_macro_f1_with_abstention"]),
        float(metrics["decision_coverage"]),
        -float(metrics["clear_log_loss"]),
    )


def _verified_split(dataset: Path, manifest: Mapping[str, Any], split: str) -> Path:
    record = manifest["files"][split]
    path = dataset / str(record["path"])
    _verify_hash(path, str(record["sha256"]), f"{split} lifecycle split")
    if int(record["row_count"]) <= 0:
        raise ValueError(f"{split} lifecycle split is empty")
    return path


def _numeric_feature(features: Mapping[str, Any], name: str) -> float:
    value = features.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"market feature is missing or nonnumeric: {name}")
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"market feature is non-finite: {name}")
    return parsed


def _validate_search(l2_strengths: Sequence[float], thresholds: Sequence[float]) -> None:
    if not l2_strengths or any(value <= 0 for value in l2_strengths):
        raise ValueError("at least one positive L2 strength is required")
    if not thresholds or any(value < 0.5 or value > 1 for value in thresholds):
        raise ValueError("confidence thresholds must be between 0.5 and 1")


def _float_values(raw: str) -> tuple[float, ...]:
    values = tuple(float(value.strip()) for value in raw.split(",") if value.strip())
    if not values:
        raise ValueError("at least one numeric value is required")
    return values


def _verify_hash(path: Path, expected: str, label: str) -> None:
    if not path.is_file() or _sha256(path) != expected:
        raise ValueError(f"{label} is missing or has a hash mismatch: {path}")


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _epoch(value: str) -> int:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("model timestamp must be timezone-aware")
    return int(parsed.timestamp())


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
