"""Train and evaluate the first offline regularized logistic XAUUSD baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from trading_app.data_storage.model_artifacts import write_logistic_artifact
from trading_app.research.logistic_baseline import (
    ACTION_CLASSES,
    LogisticModel,
    LogisticTrainingConfig,
    evaluate_constant_action,
    evaluate_model,
    fit_standardizer,
    train_logistic_model,
)


def run_logistic_baseline_research(
    *,
    model_dataset: Path,
    output_root: Path,
    research_id: str,
    l2_strengths: Sequence[float] = (0.0001, 0.001, 0.01),
    trade_probability_thresholds: Sequence[float] = (0.0, 0.45, 0.55),
    epochs: int = 5,
    learning_rate: float = 0.01,
    batch_size: int = 4096,
) -> Path:
    """Select on validation, evaluate test once, and never open holdout data."""

    artifact_target = output_root / research_id
    if artifact_target.exists():
        raise FileExistsError(f"logistic research artifact already exists: {artifact_target}")
    manifest_path = model_dataset / "manifest.json"
    request_path = model_dataset / "request.json"
    if not manifest_path.is_file() or not request_path.is_file():
        raise ValueError("model-ready dataset is missing manifest/request")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_request = json.loads(request_path.read_text(encoding="utf-8"))
    if manifest.get("source") != "xauusd_model_ready_barrier_dataset":
        raise ValueError("unsupported model-ready dataset source")
    feature_names = tuple(str(name) for name in manifest["feature_names"])
    candidate_ids = _candidate_ids(manifest)
    # Deliberately verify/open only the three development splits. Merely reading
    # the manifest does not read holdout.jsonl.gz; that file remains untouched.
    train_path = _verified_split(model_dataset, manifest, "TRAIN")
    validation_path = _verified_split(model_dataset, manifest, "VALIDATION")
    test_path = _verified_split(model_dataset, manifest, "TEST")
    _validate_search(l2_strengths, trade_probability_thresholds)

    standardizer = fit_standardizer(
        train_path,
        feature_names=feature_names,
        batch_size=batch_size,
    )
    missing_classes = set(ACTION_CLASSES) - set(standardizer.class_counts)
    if missing_classes:
        raise ValueError(f"training split is missing action classes: {sorted(missing_classes)}")
    attempts: list[dict[str, object]] = []
    selected_model: LogisticModel | None = None
    selected_attempt: dict[str, object] | None = None
    selected_trace: list[dict[str, float | int]] | None = None
    # Fit one model per declared L2 value on TRAIN, then test only its action
    # thresholds on VALIDATION. Every attempted combination is retained.
    for l2_strength in l2_strengths:
        config = LogisticTrainingConfig(
            l2_strength=float(l2_strength),
            epochs=epochs,
            learning_rate=learning_rate,
            batch_size=batch_size,
        )
        model, trace = train_logistic_model(
            train_path,
            feature_names=feature_names,
            candidate_ids=candidate_ids,
            standardizer=standardizer,
            config=config,
        )
        for threshold in trade_probability_thresholds:
            validation = evaluate_model(
                model,
                validation_path,
                feature_names=feature_names,
                candidate_ids=candidate_ids,
                standardizer=standardizer,
                batch_size=batch_size,
                trade_probability_threshold=float(threshold),
            )
            attempt = {
                "l2_strength": float(l2_strength),
                "trade_probability_threshold": float(threshold),
                "validation": validation,
            }
            attempts.append(attempt)
            # Selection never sees TEST. Utility is primary because a classifier
            # can have acceptable accuracy while choosing economically bad rows.
            if selected_attempt is None or _selection_key(attempt) > _selection_key(
                selected_attempt
            ):
                selected_attempt = attempt
                selected_model = LogisticModel(
                    weights=model.weights.copy(),
                    bias=model.bias.copy(),
                )
                selected_trace = list(trace)
    if selected_attempt is None or selected_model is None or selected_trace is None:
        raise ValueError("no logistic candidate was selected")

    selected_threshold = float(selected_attempt["trade_probability_threshold"])
    # This is the single TEST evaluation of the frozen validation winner.
    test = evaluate_model(
        selected_model,
        test_path,
        feature_names=feature_names,
        candidate_ids=candidate_ids,
        standardizer=standardizer,
        batch_size=batch_size,
        trade_probability_threshold=selected_threshold,
    )
    majority_action = max(
        ACTION_CLASSES,
        key=lambda action: (standardizer.class_counts.get(action, 0), action),
    )
    references = {
        "validation": {
            "NO_TRADE": evaluate_constant_action(validation_path, "NO_EDGE"),
            "TRAIN_MAJORITY": evaluate_constant_action(validation_path, majority_action),
        },
        "test": {
            "NO_TRADE": evaluate_constant_action(test_path, "NO_EDGE"),
            "TRAIN_MAJORITY": evaluate_constant_action(test_path, majority_action),
        },
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_regularized_logistic_research",
        "research_id": research_id,
        "decision_problem": "PREDICT_GOOD_LONG_GOOD_SHORT_OR_NO_EDGE_PER_BARRIER_CANDIDATE",
        "training_rows": standardizer.row_count,
        "training_source_rows": standardizer.source_row_count,
        "training_excluded_unsafe_utility_rows": (
            standardizer.excluded_unsafe_utility_rows
        ),
        "training_class_counts": dict(standardizer.class_counts),
        "feature_count": len(feature_names),
        "candidate_ids": list(candidate_ids),
        "candidate_search_attempts": attempts,
        "selection_rule": (
            "MAX_VALIDATION_LABEL_UTILITY_MEAN_TICKS_PER_ROW_THEN_MACRO_F1_THEN_"
            "LOWER_LOG_LOSS"
        ),
        "selected": {
            "l2_strength": selected_attempt["l2_strength"],
            "trade_probability_threshold": selected_threshold,
            "training_trace": selected_trace,
            "validation": selected_attempt["validation"],
            "test": test,
        },
        "references": references,
        "holdout": {
            "file_opened": False,
            "evaluated": False,
            "reason": "RESERVED_FOR_FINAL_PROMOTION_DECISION",
        },
        "limitations": [
            "BAR_LABEL_SCREENING_NOT_TICK_EXECUTION_BACKTEST",
            "OVERLAPPING_CANDIDATE_ROWS_ARE_NOT_A_PORTFOLIO_EQUITY_CURVE",
            "NO_NEWS_MACRO_OR_TICK_MICROSTRUCTURE_FEATURES",
            "NO_PROBABILITY_CALIBRATION_YET",
            "ROWS_WITH_UNKNOWN_LONG_OR_SHORT_UTILITY_EXCLUDED_FROM_ALL_MODEL_SPLITS",
            "TEST_EVALUATED_ONCE_AFTER_VALIDATION_SELECTION",
        ],
        "orders_enabled": False,
        "shadow_mode_enabled": False,
        "demo_execution_enabled": False,
        "live_execution_enabled": False,
        "ml_training_performed": True,
    }
    artifact_request = {
        "schema_version": 1,
        "source": "xauusd_regularized_logistic_research",
        "research_id": research_id,
        "model_dataset": str(model_dataset),
        "model_dataset_manifest_sha256": _sha256(manifest_path),
        "model_dataset_request_sha256": _sha256(request_path),
        "input_split_hashes_verified": ["TRAIN", "VALIDATION", "TEST"],
        "holdout_file_opened": False,
        "source_orders_enabled": source_request.get("orders_enabled"),
        "source_ml_training_performed": source_request.get("ml_training_performed"),
        "feature_names": list(feature_names),
        "candidate_ids": list(candidate_ids),
        "action_classes": list(ACTION_CLASSES),
        "l2_strengths": [float(value) for value in l2_strengths],
        "trade_probability_thresholds": [
            float(value) for value in trade_probability_thresholds
        ],
        "epochs": epochs,
        "learning_rate": learning_rate,
        "batch_size": batch_size,
        "optimizer": "DETERMINISTIC_ADAM",
        "preprocessing": "TRAIN_ONLY_MEAN_AND_STANDARD_DEVIATION",
        "orders_enabled": False,
        "ml_training_performed": True,
    }
    # Store weights, TRAIN-only preprocessing, reports, and hashes together so
    # a later diagnostic can reproduce exactly what was evaluated.
    return write_logistic_artifact(
        output_root=output_root,
        research_id=research_id,
        request=artifact_request,
        report=report,
        model=selected_model,
        standardizer=standardizer,
        feature_names=feature_names,
        candidate_ids=candidate_ids,
        trade_probability_threshold=selected_threshold,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Train the offline XAUUSD regularized logistic baseline without opening holdout."
        )
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument("--output-root", type=Path, default=Path("data/models/xauusd/logistic"))
    parser.add_argument("--l2-strengths", default="0.0001,0.001,0.01")
    parser.add_argument("--trade-probability-thresholds", default="0,0.45,0.55")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--learning-rate", type=float, default=0.01)
    parser.add_argument("--batch-size", type=int, default=4096)
    args = parser.parse_args(argv)
    try:
        path = run_logistic_baseline_research(
            model_dataset=args.dataset,
            output_root=args.output_root,
            research_id=args.research_id,
            l2_strengths=_float_values(args.l2_strengths),
            trade_probability_thresholds=_float_values(
                args.trade_probability_thresholds
            ),
            epochs=args.epochs,
            learning_rate=args.learning_rate,
            batch_size=args.batch_size,
        )
        report = json.loads((path.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, ValueError) as exc:
        print(f"logistic research failed safely: {exc}", file=sys.stderr)
        return 2
    selected = report["selected"]
    print("selected logistic baseline")
    print(
        f"l2={selected['l2_strength']} threshold={selected['trade_probability_threshold']}"
    )
    for split in ("validation", "test"):
        metrics = selected[split]
        print(
            f"{split} rows={metrics['row_count']} macro_f1={metrics['macro_f1']} "
            f"trade_coverage={metrics['trade_coverage']} "
            f"label_utility_mean_ticks_per_row="
            f"{metrics['label_utility_mean_ticks_per_row']}"
        )
    print("holdout opened=False evaluated=False")
    print(f"wrote logistic research artifact {path.parent}")
    return 0


def _verified_split(dataset: Path, manifest: dict[str, Any], split: str) -> Path:
    record = manifest["files"][split]
    path = dataset / record["path"]
    if not path.is_file() or _sha256(path) != record["sha256"]:
        raise ValueError(f"{split} split is missing or has a hash mismatch")
    if int(record["row_count"]) <= 0:
        raise ValueError(f"{split} split is empty")
    return path


def _candidate_ids(manifest: dict[str, Any]) -> tuple[str, ...]:
    candidates = {
        key.split(":", 1)[1]
        for key in manifest["candidate_counts"]
        if key.startswith("TRAIN:")
    }
    if not candidates:
        raise ValueError("model-ready manifest has no training candidates")
    return tuple(sorted(candidates))


def _validate_search(l2_strengths: Sequence[float], thresholds: Sequence[float]) -> None:
    if not l2_strengths or any(value <= 0 for value in l2_strengths):
        raise ValueError("at least one positive L2 strength is required")
    if not thresholds or any(value < 0 or value > 1 for value in thresholds):
        raise ValueError("trade thresholds must be between zero and one")


def _selection_key(attempt: dict[str, object]) -> tuple[float, float, float]:
    metrics = attempt["validation"]
    if not isinstance(metrics, dict):
        raise ValueError("validation attempt is malformed")
    return (
        float(metrics["label_utility_mean_ticks_per_row"]),
        float(metrics["macro_f1"]),
        -float(metrics["log_loss"]),
    )


def _float_values(raw: str) -> tuple[float, ...]:
    values = tuple(float(value.strip()) for value in raw.split(",") if value.strip())
    if not values:
        raise ValueError("at least one numeric value is required")
    return values


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
