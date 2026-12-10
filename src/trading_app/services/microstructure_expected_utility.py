"""Run one paired M1-only versus M1-plus-microstructure utility experiment."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

# Keep scikit-learn from spawning CPU-discovery subprocesses on Windows. That
# makes local VS Code runs quieter and keeps the experiment deterministic.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor

from trading_app.data_storage.microstructure_expected_utility_artifacts import (
    write_microstructure_expected_utility_artifact,
)

FOLDS = ("fold_1", "fold_2")
SIDES = ("LONG", "SHORT")
FEATURE_SET_M1 = "M1_ONLY"
FEATURE_SET_MICRO = "M1_PLUS_MICROSTRUCTURE"
NO_TRADE_ACTION = "NO_TRADE"
_DATASET_SOURCE = "xauusd_generation2_microstructure_model_dataset"


@dataclass(frozen=True, slots=True)
class ExpectedUtilityConfig:
    """One fixed nonlinear regressor configuration; validation never tunes it."""

    max_leaf_nodes: int = 15
    learning_rate: float = 0.05
    max_iter: int = 120
    min_samples_leaf: int = 200
    l2_regularization: float = 1.0
    min_predicted_edge_ticks: float = 0.0

    def __post_init__(self) -> None:
        if self.max_leaf_nodes < 2 or self.max_iter <= 0 or self.min_samples_leaf <= 0:
            raise ValueError("expected-utility tree complexity values must be positive")
        if self.learning_rate <= 0 or self.l2_regularization < 0:
            raise ValueError("expected-utility rate/L2 values are invalid")
        if not np.isfinite(self.min_predicted_edge_ticks):
            raise ValueError("minimum predicted edge must be finite")


@dataclass(frozen=True, slots=True)
class UtilityMatrix:
    """Fold/candidate rows for one feature family."""

    values: NDArray[np.float64]
    long_ticks: NDArray[np.float64]
    short_ticks: NDArray[np.float64]
    months: NDArray[np.str_]


def run_microstructure_expected_utility(
    *,
    dataset: Path,
    output_root: Path,
    research_id: str,
    config: ExpectedUtilityConfig = ExpectedUtilityConfig(),
) -> Path:
    """Train fixed LONG/SHORT net-tick regressors and compare paired utilities."""

    manifest_path = dataset / "manifest.json"
    request_path = dataset / "request.json"
    quality_path = dataset / "quality_report.json"
    manifest = _read_json(manifest_path)
    request = _read_json(request_path)
    quality = _read_json(quality_path)
    _validate_dataset(
        manifest=manifest,
        request=request,
        quality=quality,
        request_path=request_path,
        quality_path=quality_path,
    )
    row_path = _verified_rows_file(dataset, manifest)
    m1_names = _feature_names(manifest, "m1_feature_names", "M1")
    micro_names = _feature_names(
        manifest, "microstructure_feature_names", "microstructure"
    )
    candidate_ids = tuple(str(value) for value in request["candidate_ids"])
    if not candidate_ids or len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError("microstructure model dataset candidate IDs are invalid")

    matrices, load_counts = _load_matrices(
        row_path,
        candidate_ids=candidate_ids,
        m1_feature_names=m1_names,
        microstructure_feature_names=micro_names,
    )
    models: dict[str, HistGradientBoostingRegressor] = {}
    folds: dict[str, Any] = {}
    all_micro_positive = True
    all_micro_beats_m1 = True
    all_micro_beats_constant = True
    all_micro_months_positive = True
    for fold in FOLDS:
        fold_results: dict[str, Any] = {}
        for candidate_id in candidate_ids:
            train_m1 = matrices[(fold, candidate_id, "TRAIN", FEATURE_SET_M1)]
            validation_m1 = matrices[(fold, candidate_id, "VALIDATION", FEATURE_SET_M1)]
            train_micro = matrices[(fold, candidate_id, "TRAIN", FEATURE_SET_MICRO)]
            validation_micro = matrices[
                (fold, candidate_id, "VALIDATION", FEATURE_SET_MICRO)
            ]
            _require_paired_targets(validation_m1, validation_micro, fold, candidate_id)
            m1_result, m1_models = _fit_and_evaluate(
                train_m1,
                validation_m1,
                config=config,
            )
            micro_result, micro_models = _fit_and_evaluate(
                train_micro,
                validation_micro,
                config=config,
            )
            for side, model in m1_models.items():
                models[f"{fold}:{candidate_id}:{FEATURE_SET_M1}:{side}"] = model
            for side, model in micro_models.items():
                models[f"{fold}:{candidate_id}:{FEATURE_SET_MICRO}:{side}"] = model
            references = _references(validation_m1)
            m1_utility = float(m1_result["utility_mean_ticks_per_row"])
            micro_utility = float(micro_result["utility_mean_ticks_per_row"])
            best_constant = max(
                0.0,
                float(references["ALWAYS_LONG_mean_ticks_per_row"]),
                float(references["ALWAYS_SHORT_mean_ticks_per_row"]),
            )
            micro_months_positive = all(
                float(item["utility_mean_ticks_per_row"]) > 0
                for item in micro_result["by_month"].values()
            )
            all_micro_positive &= micro_utility > 0
            all_micro_beats_m1 &= micro_utility > m1_utility
            all_micro_beats_constant &= micro_utility > best_constant
            all_micro_months_positive &= micro_months_positive
            fold_results[candidate_id] = {
                "train_rows": len(train_m1.long_ticks),
                "validation_rows": len(validation_m1.long_ticks),
                "m1_only": m1_result,
                "m1_plus_microstructure": micro_result,
                "references": references,
                "micro_minus_m1_ticks_per_row": _round(micro_utility - m1_utility),
                "best_constant_mean_ticks_per_row": _round(best_constant),
                "micro_beats_no_trade": micro_utility > 0,
                "micro_beats_m1_only": micro_utility > m1_utility,
                "micro_beats_best_constant_action": micro_utility > best_constant,
                "micro_all_validation_months_positive": micro_months_positive,
            }
        folds[fold] = fold_results

    gate_passed = (
        all_micro_positive
        and all_micro_beats_m1
        and all_micro_beats_constant
        and all_micro_months_positive
    )
    report = {
        "schema_version": 1,
        "source": "xauusd_microstructure_expected_utility",
        "research_id": research_id,
        "model_family": "SCIKIT_LEARN_HIST_GRADIENT_BOOSTING_REGRESSOR",
        "sklearn_version": sklearn.__version__,
        "decision_problem": "PREDICT_LONG_AND_SHORT_NET_TICKS_THEN_TRADE_IF_EXPECTED_EDGE_POSITIVE",
        "candidate_ids": list(candidate_ids),
        "m1_feature_names": list(m1_names),
        "microstructure_feature_names": list(micro_names),
        "fixed_tree_configuration": asdict(config),
        "folds": folds,
        "data_loading": dict(sorted(load_counts.items())),
        "paired_dataset_quality": {
            "rows": manifest["rows"]["row_count"],
            "join_counts": quality.get("join_counts", {}),
            "rows_by_candidate": quality.get("rows_by_candidate", {}),
        },
        "promotion_summary": {
            "all_micro_fold_candidates_positive_vs_no_trade": all_micro_positive,
            "all_micro_fold_candidates_beat_m1_only": all_micro_beats_m1,
            "all_micro_fold_candidates_beat_best_constant_action": all_micro_beats_constant,
            "all_micro_validation_months_positive": all_micro_months_positive,
            "status": (
                "REQUIRES_PROSPECTIVE_HOLDOUT" if gate_passed else "PROMOTION_NOT_ALLOWED"
            ),
            "reason": (
                "MICROSTRUCTURE_DEVELOPMENT_GATE_PASSED_HOLDOUT_STILL_REQUIRED"
                if gate_passed
                else "MICROSTRUCTURE_DEVELOPMENT_GATE_FAILED"
            ),
        },
        "limitations": [
            "EXPECTED_NET_TICKS_ARE_FIXED_BARRIER_PROXY_OUTCOMES_NOT_FINAL_DYNAMIC_EXITS",
            "CANDIDATE_ROWS_SHARE_CHECKPOINTS_AND_ARE_NOT_PORTFOLIO_PNL",
            "VALIDATION_IS_INSPECTED_DEVELOPMENT_NOT_PROSPECTIVE_HOLDOUT",
            "ONE_FIXED_MODEL_CONFIGURATION_NO_HYPERPARAMETER_SEARCH",
        ],
        "development_barrier_labels_opened": True,
        "holdout": {"opened": False, "evaluated": False},
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    artifact_request = {
        "schema_version": 1,
        "source": "xauusd_microstructure_expected_utility",
        "research_id": research_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(manifest_path),
        "dataset_request_sha256": _sha256(request_path),
        "dataset_quality_report_sha256": _sha256(quality_path),
        "rows_sha256": manifest["rows"]["sha256"],
        "candidate_ids": list(candidate_ids),
        "folds": list(FOLDS),
        "feature_sets": [FEATURE_SET_M1, FEATURE_SET_MICRO],
        "tree_configuration": asdict(config),
        "selection_performed_on_validation": False,
        "development_barrier_labels_opened": True,
        "holdout_opened": False,
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    return write_microstructure_expected_utility_artifact(
        output_root=output_root,
        research_id=research_id,
        request=artifact_request,
        report=report,
        models=models,
        m1_feature_names=m1_names,
        microstructure_feature_names=micro_names,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/microstructure_expected_utility"),
    )
    parser.add_argument("--max-leaf-nodes", type=int, default=15)
    parser.add_argument("--learning-rate", type=float, default=0.05)
    parser.add_argument("--max-iter", type=int, default=120)
    parser.add_argument("--min-samples-leaf", type=int, default=200)
    parser.add_argument("--l2-regularization", type=float, default=1.0)
    parser.add_argument("--min-predicted-edge-ticks", type=float, default=0.0)
    args = parser.parse_args(argv)
    try:
        manifest_path = run_microstructure_expected_utility(
            dataset=args.dataset,
            output_root=args.output_root,
            research_id=args.research_id,
            config=ExpectedUtilityConfig(
                max_leaf_nodes=args.max_leaf_nodes,
                learning_rate=args.learning_rate,
                max_iter=args.max_iter,
                min_samples_leaf=args.min_samples_leaf,
                l2_regularization=args.l2_regularization,
                min_predicted_edge_ticks=args.min_predicted_edge_ticks,
            ),
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"microstructure expected-utility failed safely: {exc}", file=sys.stderr)
        return 2
    print("microstructure expected-utility paired experiment")
    for fold in FOLDS:
        for candidate_id in report["candidate_ids"]:
            item = report["folds"][fold][candidate_id]
            m1 = item["m1_only"]
            micro = item["m1_plus_microstructure"]
            print(
                f"{fold} candidate={candidate_id} rows={item['validation_rows']} "
                f"m1_utility={m1['utility_mean_ticks_per_row']} "
                f"micro_utility={micro['utility_mean_ticks_per_row']} "
                f"micro_minus_m1={item['micro_minus_m1_ticks_per_row']} "
                f"m1_coverage={m1['trade_coverage']} "
                f"micro_coverage={micro['trade_coverage']}"
            )
    summary = report["promotion_summary"]
    print(f"promotion={summary['status']} reason={summary['reason']}")
    print("development_labels_opened=True holdout opened=False orders=False")
    print(f"wrote microstructure expected-utility artifact {manifest_path.parent}")
    return 0


def _validate_dataset(
    *,
    manifest: Mapping[str, Any],
    request: Mapping[str, Any],
    quality: Mapping[str, Any],
    request_path: Path,
    quality_path: Path,
) -> None:
    if manifest.get("source") != _DATASET_SOURCE:
        raise ValueError("unsupported microstructure model dataset source")
    if request.get("source") != _DATASET_SOURCE:
        raise ValueError("unsupported microstructure model request source")
    if manifest.get("request_sha256") != _sha256(request_path):
        raise ValueError("microstructure model request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(quality_path):
        raise ValueError("microstructure model quality report hash mismatch")
    if quality.get("comparison_rule") != "PAIRED_IDENTICAL_ROWS_FOR_M1_ONLY_AND_M1_PLUS_MICROSTRUCTURE":
        raise ValueError("microstructure model dataset is not declared paired")
    if manifest.get("development_barrier_labels_opened") is not True:
        raise ValueError("expected development barrier labels are not declared open")
    for name, source in (("manifest", manifest), ("request", request), ("quality", quality)):
        if source.get("holdout_opened") is not False:
            raise ValueError(f"{name} opened holdout")
        if source.get("orders_enabled") is not False:
            raise ValueError(f"{name} enabled orders")
    if manifest.get("ml_training_performed") is not False:
        raise ValueError("input dataset should not already be a trained model artifact")


def _load_matrices(
    path: Path,
    *,
    candidate_ids: Sequence[str],
    m1_feature_names: Sequence[str],
    microstructure_feature_names: Sequence[str],
) -> tuple[dict[tuple[str, str, str, str], UtilityMatrix], Counter[str]]:
    buckets = {
        (fold, candidate, role, feature_set): _empty_bucket()
        for fold in FOLDS
        for candidate in candidate_ids
        for role in ("TRAIN", "VALIDATION")
        for feature_set in (FEATURE_SET_M1, FEATURE_SET_MICRO)
    }
    counts: Counter[str] = Counter()
    previous_key: tuple[str, str] | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = str(row["checkpoint_time"])
            candidate = str(row["candidate_id"])
            if candidate not in candidate_ids:
                raise ValueError(f"unknown microstructure candidate: {candidate}")
            key = (checkpoint, candidate)
            if previous_key is not None and key <= previous_key:
                raise ValueError("microstructure model rows are not uniquely chronological")
            previous_key = key
            m1_values = _vector(row["m1_features"], m1_feature_names)
            micro_values = _vector(row["microstructure_features"], microstructure_feature_names)
            combined = np.concatenate((m1_values, micro_values)).astype(np.float64)
            outcomes = row["outcomes"]
            long_ticks = _finite(outcomes["long_net_ticks"], "long net ticks")
            short_ticks = _finite(outcomes["short_net_ticks"], "short net ticks")
            roles = row.get("fold_roles")
            if not isinstance(roles, Mapping):
                raise ValueError("microstructure row has no fold roles")
            for fold in FOLDS:
                role = str(roles.get(fold))
                if role == "EXCLUDED":
                    continue
                if role not in {"TRAIN", "VALIDATION"}:
                    raise ValueError(f"unknown fold role in microstructure row: {role}")
                for feature_set, values in (
                    (FEATURE_SET_M1, m1_values),
                    (FEATURE_SET_MICRO, combined),
                ):
                    bucket = buckets[(fold, candidate, role, feature_set)]
                    bucket["values"].append(values)
                    bucket["long_ticks"].append(long_ticks)
                    bucket["short_ticks"].append(short_ticks)
                    bucket["months"].append(checkpoint[:7])
                counts[f"{fold}:{candidate}:{role}"] += 1
            counts["source_rows_read"] += 1
    matrices = {
        key: _matrix(bucket, key)
        for key, bucket in buckets.items()
    }
    return matrices, counts


def _fit_and_evaluate(
    train: UtilityMatrix,
    validation: UtilityMatrix,
    *,
    config: ExpectedUtilityConfig,
) -> tuple[dict[str, Any], dict[str, HistGradientBoostingRegressor]]:
    models = {
        "LONG": _fit_regressor(train.values, train.long_ticks, config),
        "SHORT": _fit_regressor(train.values, train.short_ticks, config),
    }
    predictions = {
        side: np.asarray(model.predict(validation.values), dtype=np.float64)
        for side, model in models.items()
    }
    return _evaluate_predictions(
        validation,
        predicted_long=predictions["LONG"],
        predicted_short=predictions["SHORT"],
        min_predicted_edge_ticks=config.min_predicted_edge_ticks,
    ), models


def _fit_regressor(
    values: NDArray[np.float64],
    target: NDArray[np.float64],
    config: ExpectedUtilityConfig,
) -> HistGradientBoostingRegressor:
    model = HistGradientBoostingRegressor(
        loss="squared_error",
        learning_rate=config.learning_rate,
        max_iter=config.max_iter,
        max_leaf_nodes=config.max_leaf_nodes,
        min_samples_leaf=config.min_samples_leaf,
        l2_regularization=config.l2_regularization,
        early_stopping=False,
        random_state=0,
    )
    model.fit(values, target)
    return model


def _evaluate_predictions(
    matrix: UtilityMatrix,
    *,
    predicted_long: NDArray[np.float64],
    predicted_short: NDArray[np.float64],
    min_predicted_edge_ticks: float,
) -> dict[str, Any]:
    if predicted_long.shape != matrix.long_ticks.shape:
        raise ValueError("long prediction shape mismatch")
    if predicted_short.shape != matrix.short_ticks.shape:
        raise ValueError("short prediction shape mismatch")
    if not np.all(np.isfinite(predicted_long)) or not np.all(np.isfinite(predicted_short)):
        raise ValueError("expected-utility predictions contain non-finite values")
    best_predicted = np.maximum(predicted_long, predicted_short)
    long_selected = (predicted_long >= predicted_short) & (
        best_predicted > min_predicted_edge_ticks
    )
    short_selected = (predicted_short > predicted_long) & (
        best_predicted > min_predicted_edge_ticks
    )
    utilities = np.where(
        long_selected,
        matrix.long_ticks,
        np.where(short_selected, matrix.short_ticks, 0.0),
    )
    actions = np.where(
        long_selected,
        "LONG",
        np.where(short_selected, "SHORT", NO_TRADE_ACTION),
    )
    trade_mask = actions != NO_TRADE_ACTION
    return {
        "row_count": len(matrix.long_ticks),
        "trade_count": int(np.sum(trade_mask)),
        "trade_coverage": _round(np.mean(trade_mask)),
        "predicted_action_counts": _action_counts(actions),
        "positive_trade_fraction": (
            _round(np.mean(utilities[trade_mask] > 0)) if np.any(trade_mask) else None
        ),
        "utility_ticks_sum": _round(np.sum(utilities)),
        "utility_mean_ticks_per_row": _round(np.mean(utilities)),
        "utility_mean_ticks_per_trade": (
            _round(np.mean(utilities[trade_mask])) if np.any(trade_mask) else None
        ),
        "realized_long_mean_ticks": _round(np.mean(matrix.long_ticks)),
        "realized_short_mean_ticks": _round(np.mean(matrix.short_ticks)),
        "predicted_long_mean_ticks": _round(np.mean(predicted_long)),
        "predicted_short_mean_ticks": _round(np.mean(predicted_short)),
        "by_month": _group_metrics(matrix.months, utilities, trade_mask),
        "by_predicted_action": _predicted_action_metrics(actions, utilities),
        "utility_warning": "OVERLAPPING_CANDIDATE_ROWS_NOT_PORTFOLIO_PNL",
    }


def _references(matrix: UtilityMatrix) -> dict[str, Any]:
    return {
        "NO_TRADE_mean_ticks_per_row": 0.0,
        "ALWAYS_LONG_mean_ticks_per_row": _round(np.mean(matrix.long_ticks)),
        "ALWAYS_SHORT_mean_ticks_per_row": _round(np.mean(matrix.short_ticks)),
        "HINDSIGHT_ORACLE_mean_ticks_per_row": _round(
            np.mean(
                np.maximum.reduce(
                    (matrix.long_ticks, matrix.short_ticks, np.zeros(len(matrix.long_ticks)))
                )
            )
        ),
        "oracle_warning": "UPPER_BOUND_ONLY_NOT_A_TRADABLE_POLICY",
    }


def _require_paired_targets(
    left: UtilityMatrix, right: UtilityMatrix, fold: str, candidate: str
) -> None:
    if len(left.long_ticks) != len(right.long_ticks):
        raise ValueError(f"{fold}/{candidate} M1 and micro row counts differ")
    if not np.array_equal(left.long_ticks, right.long_ticks) or not np.array_equal(
        left.short_ticks, right.short_ticks
    ):
        raise ValueError(f"{fold}/{candidate} M1 and micro targets differ")
    if not np.array_equal(left.months, right.months):
        raise ValueError(f"{fold}/{candidate} M1 and micro chronology differs")


def _group_metrics(
    groups: NDArray[np.str_], utilities: NDArray[np.float64], trades: NDArray[np.bool_]
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name in sorted(set(groups.tolist())):
        selected = groups == name
        result[str(name)] = {
            "rows": int(np.sum(selected)),
            "trade_coverage": _round(np.mean(trades[selected])),
            "utility_mean_ticks_per_row": _round(np.mean(utilities[selected])),
        }
    return result


def _predicted_action_metrics(actions: NDArray[np.str_], utilities: NDArray[np.float64]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for action in (*SIDES, NO_TRADE_ACTION):
        selected = actions == action
        result[action] = {
            "rows": int(np.sum(selected)),
            "utility_mean_ticks": (
                _round(np.mean(utilities[selected])) if np.any(selected) else None
            ),
        }
    return result


def _action_counts(actions: NDArray[np.str_]) -> dict[str, int]:
    return {action: int(np.sum(actions == action)) for action in (*SIDES, NO_TRADE_ACTION)}


def _empty_bucket() -> dict[str, list[Any]]:
    return {"values": [], "long_ticks": [], "short_ticks": [], "months": []}


def _matrix(bucket: Mapping[str, list[Any]], key: tuple[str, str, str, str]) -> UtilityMatrix:
    values = np.asarray(bucket["values"], dtype=np.float64)
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError(f"expected-utility matrix is empty or non-finite: {key}")
    return UtilityMatrix(
        values=values,
        long_ticks=np.asarray(bucket["long_ticks"], dtype=np.float64),
        short_ticks=np.asarray(bucket["short_ticks"], dtype=np.float64),
        months=np.asarray(bucket["months"]),
    )


def _vector(raw: object, names: Sequence[str]) -> NDArray[np.float64]:
    if not isinstance(raw, Mapping):
        raise ValueError("feature group is missing")
    values = [_finite(raw.get(name), name) for name in names]
    return np.asarray(values, dtype=np.float64)


def _feature_names(source: Mapping[str, Any], key: str, kind: str) -> tuple[str, ...]:
    values = tuple(str(name) for name in source.get(key, ()))
    if not values or len(values) != len(set(values)):
        raise ValueError(f"{kind} feature names are empty or duplicated")
    return values


def _verified_rows_file(root: Path, manifest: Mapping[str, Any]) -> Path:
    record = manifest["rows"]
    path = root / str(record["path"])
    if _sha256(path) != str(record["sha256"]):
        raise ValueError("microstructure model rows hash mismatch")
    return path


def _finite(value: object, name: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} is not numeric") from exc
    if not np.isfinite(parsed):
        raise ValueError(f"{name} is not finite")
    return float(parsed)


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


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)


if __name__ == "__main__":
    raise SystemExit(main())
