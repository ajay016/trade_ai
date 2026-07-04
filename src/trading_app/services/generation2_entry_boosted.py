"""Run one fixed nonlinear entry baseline paired to generation-two logistic."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping

import numpy as np

# Avoid Windows CPU-discovery subprocesses and keep the research run deterministic.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier

from trading_app.data_storage.generation2_entry_boosted_artifacts import (
    write_generation2_entry_boosted_artifact,
)
from trading_app.research.generation2_entry import (
    ENTRY_ACTIONS,
    entry_references,
    evaluate_entry_probabilities,
)
from trading_app.services.generation2_entry_baseline import _load_entry_matrices
from trading_app.services.generation2_lifecycle_baseline import (
    FOLDS,
    MARKET_FEATURES,
    _load_features,
    _read_json,
    _validate_source,
    _verified_file,
)


@dataclass(frozen=True, slots=True)
class EntryBoostedConfig:
    """One predeclared nonlinear complexity; validation does not select it."""

    max_leaf_nodes: int = 15
    learning_rate: float = 0.05
    max_iter: int = 100
    min_samples_leaf: int = 200
    l2_regularization: float = 1.0

    def __post_init__(self) -> None:
        if self.max_leaf_nodes < 2 or self.max_iter <= 0 or self.min_samples_leaf <= 0:
            raise ValueError("boosted entry complexity values must be positive")
        if self.learning_rate <= 0 or self.l2_regularization < 0:
            raise ValueError("boosted entry rate/L2 values are invalid")


def run_generation2_entry_boosted(
    *,
    dataset: Path,
    logistic_artifact: Path,
    output_root: Path,
    research_id: str,
    config: EntryBoostedConfig = EntryBoostedConfig(),
    trade_probability_threshold: float = 0.55,
) -> Path:
    """Fit one tree per fold/candidate and compare it with frozen logistic."""

    if not 0 <= trade_probability_threshold <= 1:
        raise ValueError("trade probability threshold must be between zero and one")
    dataset_manifest_path = dataset / "manifest.json"
    dataset_request_path = dataset / "request.json"
    dataset_manifest = _read_json(dataset_manifest_path)
    dataset_request = _read_json(dataset_request_path)
    _validate_source(dataset_manifest, dataset_request, dataset_request_path)
    feature_path = _verified_file(dataset, dataset_manifest, "features")
    barrier_path = _verified_file(dataset, dataset_manifest, "barrier_labels")
    candidate_ids = tuple(
        str(item["candidate_id"]) for item in dataset_request["barrier_candidates"]
    )
    logistic_report = _load_logistic_reference(
        logistic_artifact,
        dataset_manifest_sha256=_sha256(dataset_manifest_path),
        candidate_ids=candidate_ids,
        trade_probability_threshold=trade_probability_threshold,
    )
    features = _load_features(feature_path)
    matrices, load_counts = _load_entry_matrices(
        barrier_path,
        feature_values=features.values_by_time,
        candidate_ids=candidate_ids,
    )

    models: dict[str, HistGradientBoostingClassifier] = {}
    results: dict[str, Any] = {}
    all_positive = True
    all_beat_constant = True
    all_beat_logistic = True
    all_months_positive = True
    for fold in FOLDS:
        fold_results: dict[str, Any] = {}
        for candidate_index, candidate_id in enumerate(candidate_ids):
            train = matrices[(fold, candidate_id, "TRAIN")]
            validation = matrices[(fold, candidate_id, "VALIDATION")]
            if sorted(set(train.targets.tolist())) != [0, 1, 2]:
                raise ValueError(f"{fold}/{candidate_id} TRAIN requires all entry classes")
            model = HistGradientBoostingClassifier(
                loss="log_loss",
                learning_rate=config.learning_rate,
                max_iter=config.max_iter,
                max_leaf_nodes=config.max_leaf_nodes,
                min_samples_leaf=config.min_samples_leaf,
                l2_regularization=config.l2_regularization,
                early_stopping=False,
                random_state=0,
            )
            model.fit(train.values, train.targets)
            if model.classes_.tolist() != [0, 1, 2]:
                raise ValueError("boosted entry model classes are unexpected")
            metrics = evaluate_entry_probabilities(
                np.asarray(model.predict_proba(validation.values), dtype=np.float64),
                validation,
                trade_probability_threshold=trade_probability_threshold,
            )
            references = entry_references(validation)
            logistic_metrics = logistic_report["folds"][fold][candidate_id]["validation"]
            tree_utility = float(metrics["utility_mean_ticks_per_row"])
            logistic_utility = float(logistic_metrics["utility_mean_ticks_per_row"])
            best_constant = max(
                0.0,
                float(references["ALWAYS_LONG_mean_ticks_per_row"]),
                float(references["ALWAYS_SHORT_mean_ticks_per_row"]),
            )
            months_positive = all(
                float(item["utility_mean_ticks_per_row"]) > 0
                for item in metrics["by_month"].values()
            )
            all_positive &= tree_utility > 0
            all_beat_constant &= tree_utility > best_constant
            all_beat_logistic &= tree_utility > logistic_utility
            all_months_positive &= months_positive
            model_key = f"{fold}_c{candidate_index}"
            models[model_key] = model
            fold_results[candidate_id] = {
                "train_rows": len(train.targets),
                "validation_rows": len(validation.targets),
                "validation": metrics,
                "references": references,
                "logistic_utility_mean_ticks_per_row": logistic_utility,
                "tree_minus_logistic_ticks_per_row": round(
                    tree_utility - logistic_utility, 12
                ),
                "best_constant_mean_ticks_per_row": best_constant,
                "beats_no_trade": tree_utility > 0,
                "beats_best_constant_action": tree_utility > best_constant,
                "beats_logistic": tree_utility > logistic_utility,
                "all_validation_months_positive": months_positive,
            }
        results[fold] = fold_results
    gate_passed = (
        all_positive and all_beat_constant and all_beat_logistic and all_months_positive
    )
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_walk_forward_entry_hist_gradient_boosting",
        "research_id": research_id,
        "model_family": "SCIKIT_LEARN_HIST_GRADIENT_BOOSTING_CLASSIFIER",
        "sklearn_version": sklearn.__version__,
        "decision_problem": "ENTRY_LONG_SHORT_OR_NO_TRADE_BY_BARRIER_CANDIDATE",
        "candidate_ids": list(candidate_ids),
        "feature_names": list(MARKET_FEATURES),
        "fixed_tree_configuration": asdict(config),
        "trade_probability_threshold": trade_probability_threshold,
        "folds": results,
        "data_loading": dict(sorted(load_counts.items())),
        "paired_logistic_manifest_sha256": _sha256(
            logistic_artifact / "manifest.json"
        ),
        "promotion_summary": {
            "all_fold_candidates_positive_vs_no_trade": all_positive,
            "all_fold_candidates_beat_best_constant_action": all_beat_constant,
            "all_fold_candidates_beat_logistic": all_beat_logistic,
            "all_validation_months_positive": all_months_positive,
            "status": (
                "REQUIRES_PROSPECTIVE_HOLDOUT" if gate_passed else "PROMOTION_NOT_ALLOWED"
            ),
            "reason": (
                "BOOSTED_ENTRY_DEVELOPMENT_GATE_PASSED_HOLDOUT_STILL_REQUIRED"
                if gate_passed
                else "BOOSTED_ENTRY_DEVELOPMENT_GATE_FAILED"
            ),
        },
        "limitations": [
            "ONE_FIXED_NONLINEAR_CONFIGURATION_NO_SEARCH",
            "FIXED_BARRIER_LABELS_ARE_ENTRY_PROXIES_NOT_FINAL_DYNAMIC_EXITS",
            "CANDIDATE_ROWS_SHARE_CHECKPOINTS_AND_ARE_NOT_PORTFOLIO_PNL",
            "VALIDATION_IS_INSPECTED_DEVELOPMENT_NOT_PROSPECTIVE_HOLDOUT",
        ],
        "holdout": {"opened": False, "evaluated": False},
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_generation2_walk_forward_entry_hist_gradient_boosting",
        "research_id": research_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(dataset_manifest_path),
        "dataset_request_sha256": _sha256(dataset_request_path),
        "feature_file_sha256": dataset_manifest["files"]["features"]["sha256"],
        "barrier_file_sha256": dataset_manifest["files"]["barrier_labels"]["sha256"],
        "logistic_artifact": str(logistic_artifact),
        "logistic_manifest_sha256": _sha256(logistic_artifact / "manifest.json"),
        "candidate_ids": list(candidate_ids),
        "folds": list(FOLDS),
        "tree_configuration": asdict(config),
        "trade_probability_threshold": trade_probability_threshold,
        "early_stopping": False,
        "random_state": 0,
        "selection_performed_on_validation": False,
        "holdout_opened": False,
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    return write_generation2_entry_boosted_artifact(
        output_root=output_root,
        research_id=research_id,
        request=request,
        report=report,
        models=models,
        feature_names=MARKET_FEATURES,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Train one paired generation-two boosted entry baseline."
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--logistic-artifact", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/generation2_entry_boosted"),
    )
    parser.add_argument("--max-leaf-nodes", type=int, default=15)
    parser.add_argument("--learning-rate", type=float, default=0.05)
    parser.add_argument("--max-iter", type=int, default=100)
    parser.add_argument("--min-samples-leaf", type=int, default=200)
    parser.add_argument("--l2-regularization", type=float, default=1.0)
    parser.add_argument("--trade-probability-threshold", type=float, default=0.55)
    args = parser.parse_args(argv)
    try:
        manifest_path = run_generation2_entry_boosted(
            dataset=args.dataset,
            logistic_artifact=args.logistic_artifact,
            output_root=args.output_root,
            research_id=args.research_id,
            config=EntryBoostedConfig(
                max_leaf_nodes=args.max_leaf_nodes,
                learning_rate=args.learning_rate,
                max_iter=args.max_iter,
                min_samples_leaf=args.min_samples_leaf,
                l2_regularization=args.l2_regularization,
            ),
            trade_probability_threshold=args.trade_probability_threshold,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"generation-two boosted entry failed safely: {exc}", file=sys.stderr)
        return 2
    print("generation-two paired boosted entry baseline")
    for fold in FOLDS:
        for candidate_id in report["candidate_ids"]:
            item = report["folds"][fold][candidate_id]
            metrics = item["validation"]
            print(
                f"{fold} candidate={candidate_id} coverage={metrics['trade_coverage']} "
                f"utility={metrics['utility_mean_ticks_per_row']} "
                f"logistic={item['logistic_utility_mean_ticks_per_row']} "
                f"delta={item['tree_minus_logistic_ticks_per_row']}"
            )
    summary = report["promotion_summary"]
    print(f"promotion={summary['status']} reason={summary['reason']}")
    print("holdout opened=False orders=False")
    print(f"wrote generation-two boosted entry artifact {manifest_path.parent}")
    return 0


def _load_logistic_reference(
    root: Path,
    *,
    dataset_manifest_sha256: str,
    candidate_ids: tuple[str, ...],
    trade_probability_threshold: float,
) -> dict[str, Any]:
    manifest = _read_json(root / "manifest.json")
    request = _read_json(root / "request.json")
    report = _read_json(root / "report.json")
    expected = "xauusd_generation2_walk_forward_entry_logistic"
    if manifest.get("source") != expected or request.get("source") != expected:
        raise ValueError("paired reference is not generation-two entry logistic")
    for name in ("request", "report"):
        record = manifest["files"][name]
        if _sha256(root / str(record["path"])) != str(record["sha256"]):
            raise ValueError(f"paired entry logistic {name} hash mismatch")
    if request.get("dataset_manifest_sha256") != dataset_manifest_sha256:
        raise ValueError("paired entry logistic used a different dataset")
    if tuple(request.get("candidate_ids", ())) != candidate_ids:
        raise ValueError("paired entry logistic used different candidates")
    if float(request.get("trade_probability_threshold")) != trade_probability_threshold:
        raise ValueError("paired entry logistic threshold differs")
    if report.get("holdout", {}).get("opened") is not False:
        raise ValueError("paired entry logistic opened HOLDOUT")
    return report


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
