"""Train one controlled nonlinear HOLD/CLOSE lifecycle research baseline."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

# Keep this research command deterministic and avoid joblib probing the removed
# Windows WMIC utility merely to discover physical CPU count.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier

from trading_app.data_storage.lifecycle_boosted_artifacts import (
    write_lifecycle_boosted_artifact,
)
from trading_app.research.lifecycle_logistic import (
    LifecycleMatrix,
    evaluate_lifecycle_probabilities,
    lifecycle_references,
)
from trading_app.research.macro_features import MACRO_FEATURE_NAMES
from trading_app.services.lifecycle_logistic_research import (
    HORIZONS,
    _load_feature_index,
    _load_lifecycle_matrix,
    _load_macro_feature_index,
    _model_feature_names,
    _read_json,
    _selection_key,
    _sha256,
    _stop_candidates,
    _verified_split,
    _verify_hash,
)


@dataclass(frozen=True, slots=True)
class BoostedTreeConfig:
    """Small predeclared complexity choice; TEST never selects these values."""

    max_leaf_nodes: int
    learning_rate: float = 0.05
    max_iter: int = 100
    min_samples_leaf: int = 200
    l2_regularization: float = 1.0

    def __post_init__(self) -> None:
        if self.max_leaf_nodes < 2 or self.max_iter <= 0 or self.min_samples_leaf <= 0:
            raise ValueError("boosted-tree complexity values must be positive")
        if self.learning_rate <= 0 or self.l2_regularization < 0:
            raise ValueError("boosted-tree rate/L2 values are invalid")


DEFAULT_TREE_CONFIGS = (
    BoostedTreeConfig(max_leaf_nodes=7),
    BoostedTreeConfig(max_leaf_nodes=15),
)
DEFAULT_THRESHOLDS = (0.5, 0.55, 0.6)


def run_lifecycle_boosted_research(
    *,
    lifecycle_dataset: Path,
    macro_feature_dataset: Path,
    price_logistic_artifact: Path,
    macro_logistic_artifact: Path,
    output_root: Path,
    research_id: str,
    tree_configs: Sequence[BoostedTreeConfig] = DEFAULT_TREE_CONFIGS,
    confidence_thresholds: Sequence[float] = DEFAULT_THRESHOLDS,
) -> Path:
    """Select on VALIDATION, evaluate TEST once, and never open HOLDOUT."""

    target = output_root / research_id
    if target.exists():
        raise FileExistsError(f"boosted lifecycle artifact already exists: {target}")
    _validate_search(tree_configs, confidence_thresholds)
    lifecycle_manifest_path = lifecycle_dataset / "manifest.json"
    lifecycle_request_path = lifecycle_dataset / "request.json"
    manifest = _read_json(lifecycle_manifest_path)
    source_request = _read_json(lifecycle_request_path)
    if manifest.get("source") != "xauusd_position_lifecycle_dataset":
        raise ValueError("unsupported lifecycle dataset source")
    if manifest.get("request_sha256") != _sha256(lifecycle_request_path):
        raise ValueError("lifecycle request hash mismatch")
    if any(
        source_request.get(flag) is not False
        for flag in ("holdout_file_opened", "orders_enabled", "ml_training_performed")
    ):
        raise ValueError("lifecycle source safety flags are invalid")

    split_paths = {
        split: _verified_split(lifecycle_dataset, manifest, split)
        for split in ("TRAIN", "VALIDATION", "TEST")
    }
    feature_dataset = Path(str(source_request["source_feature_dataset"]))
    _verify_hash(
        feature_dataset / "manifest.json",
        str(source_request["source_feature_manifest_sha256"]),
        "feature manifest",
    )
    feature_manifest = _read_json(feature_dataset / "manifest.json")
    feature_index = _load_feature_index(
        feature_dataset,
        feature_manifest,
        holdout_start=str(source_request["holdout_start"]),
    )
    macro_manifest = _read_json(macro_feature_dataset / "manifest.json")
    macro_index = _load_macro_feature_index(macro_feature_dataset, macro_manifest)
    stop_candidates = _stop_candidates(_read_json(lifecycle_dataset / "quality_report.json"))
    feature_names = _model_feature_names(
        stop_candidates,
        extra_feature_names=tuple(f"macro:{name}" for name in MACRO_FEATURE_NAMES),
    )
    matrices = {
        split: _load_lifecycle_matrix(
            path,
            feature_index,
            stop_candidates=stop_candidates,
            macro_feature_index=macro_index,
        )
        for split, path in split_paths.items()
    }

    models: dict[int, HistGradientBoostingClassifier] = {}
    thresholds: dict[int, float] = {}
    horizon_reports: dict[str, object] = {}
    for horizon in HORIZONS:
        train = matrices["TRAIN"][horizon]
        validation = matrices["VALIDATION"][horizon]
        test = matrices["TEST"][horizon]
        clear_train = (train.labels == 0) | (train.labels == 1)
        if len(set(train.labels[clear_train].tolist())) != 2:
            raise ValueError(f"{horizon}m TRAIN requires both HOLD and CLOSE labels")
        attempts: list[dict[str, object]] = []
        selected: dict[str, object] | None = None
        selected_model: HistGradientBoostingClassifier | None = None
        for config in tree_configs:
            # Internal random validation would violate the chronological split.
            # Every tree count is fixed; only the external VALIDATION period selects.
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
            model.fit(train.values[clear_train], train.labels[clear_train])
            probabilities = _hold_probabilities(model, validation.values)
            for threshold in confidence_thresholds:
                metrics = evaluate_lifecycle_probabilities(
                    probabilities,
                    validation,
                    confidence_threshold=float(threshold),
                )
                attempt = {
                    "tree_config": asdict(config),
                    "confidence_threshold": float(threshold),
                    "validation": metrics,
                }
                attempts.append(attempt)
                if selected is None or _selection_key(attempt) > _selection_key(selected):
                    selected = attempt
                    selected_model = model
        if selected is None or selected_model is None:
            raise ValueError(f"no boosted lifecycle model selected for {horizon}m")
        threshold = float(selected["confidence_threshold"])
        test_metrics = evaluate_lifecycle_probabilities(
            _hold_probabilities(selected_model, test.values),
            test,
            confidence_threshold=threshold,
        )
        models[horizon] = selected_model
        thresholds[horizon] = threshold
        horizon_reports[str(horizon)] = {
            "training_clear_rows": int(np.sum(clear_train)),
            "candidate_search_attempts": attempts,
            "selected": {
                "tree_config": selected["tree_config"],
                "confidence_threshold": threshold,
                "validation": selected["validation"],
                "test": test_metrics,
            },
            "references": {
                "validation": lifecycle_references(validation),
                "test": lifecycle_references(test),
            },
            "test_stability": _stability(test_metrics),
        }

    lifecycle_hash = _sha256(lifecycle_manifest_path)
    price_reference = _reference_report(
        price_logistic_artifact,
        lifecycle_hash=lifecycle_hash,
        feature_context="PRICE_ONLY",
    )
    macro_reference = _reference_report(
        macro_logistic_artifact,
        lifecycle_hash=lifecycle_hash,
        feature_context="PRICE_PLUS_POINT_IN_TIME_FRED_MACRO",
    )
    comparison = _paired_comparison(
        horizon_reports,
        price_reference=price_reference,
        macro_reference=macro_reference,
    )
    report = {
        "schema_version": 1,
        "source": "xauusd_lifecycle_hist_gradient_boosting_research",
        "research_id": research_id,
        "decision_problem": "OPEN_POSITION_HOLD_VS_CLOSE_BY_FIXED_FUTURE_HORIZON",
        "model_family": "SCIKIT_LEARN_HIST_GRADIENT_BOOSTING_CLASSIFIER",
        "sklearn_version": sklearn.__version__,
        "feature_context": "PRICE_PLUS_POINT_IN_TIME_FRED_MACRO",
        "feature_count": len(feature_names),
        "feature_names": list(feature_names),
        "horizons_minutes": list(HORIZONS),
        "selection_rule": (
            "MAX_VALIDATION_INCREMENTAL_UTILITY_THEN_MACRO_F1_THEN_COVERAGE_"
            "THEN_LOWER_LOG_LOSS"
        ),
        "horizons": horizon_reports,
        "paired_comparison": comparison,
        "promotion_gate": {
            "test_positive_all_horizons": comparison["test_positive_all_horizons"],
            "beats_both_logistics_all_horizons": comparison[
                "beats_both_logistics_all_horizons"
            ],
            "stable_all_horizons": all(
                value["test_stability"]["all_sides_and_stops_positive"]
                for value in horizon_reports.values()
            ),
            "automatic_promotion_allowed": False,
        },
        "holdout": {
            "file_opened": False,
            "evaluated": False,
            "reason": "RESERVED_FOR_FINAL_PROMOTION_DECISION",
        },
        "limitations": [
            "OVERLAPPING_POSITION_STATES_ARE_NOT_PORTFOLIO_PNL",
            "M1_BID_OHLC_PLUS_SPREAD_APPROXIMATION_NOT_TICK_CONFIRMATION",
            "POINT_IN_TIME_FRED_MACRO_WITH_CONSERVATIVE_NEXT_DAY_AVAILABILITY",
            "SMALL_PREDECLARED_TREE_GRID_SELECTED_ON_VALIDATION_ONLY",
            "TEST_EVALUATED_ONCE_AFTER_VALIDATION_SELECTION",
        ],
        "orders_enabled": False,
        "shadow_mode_enabled": False,
        "demo_execution_enabled": False,
        "live_execution_enabled": False,
        "ml_training_performed": True,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_lifecycle_hist_gradient_boosting_research",
        "research_id": research_id,
        "lifecycle_dataset": str(lifecycle_dataset),
        "lifecycle_manifest_sha256": lifecycle_hash,
        "lifecycle_request_sha256": _sha256(lifecycle_request_path),
        "macro_feature_dataset": str(macro_feature_dataset),
        "macro_feature_manifest_sha256": _sha256(
            macro_feature_dataset / "manifest.json"
        ),
        "price_logistic_artifact": str(price_logistic_artifact),
        "price_logistic_manifest_sha256": _sha256(
            price_logistic_artifact / "manifest.json"
        ),
        "macro_logistic_artifact": str(macro_logistic_artifact),
        "macro_logistic_manifest_sha256": _sha256(
            macro_logistic_artifact / "manifest.json"
        ),
        "input_splits_opened": ["TRAIN", "VALIDATION", "TEST"],
        "holdout_file_opened": False,
        "tree_configs": [asdict(value) for value in tree_configs],
        "confidence_thresholds": [float(value) for value in confidence_thresholds],
        "early_stopping": False,
        "random_state": 0,
        "orders_enabled": False,
        "ml_training_performed": True,
    }
    return write_lifecycle_boosted_artifact(
        output_root=output_root,
        research_id=research_id,
        request=request,
        report=report,
        models=models,
        thresholds=thresholds,
        feature_names=feature_names,
    )


def _hold_probabilities(
    model: HistGradientBoostingClassifier,
    values: np.ndarray,
) -> np.ndarray:
    classes = model.classes_.tolist()
    if classes != [0, 1]:
        raise ValueError(f"boosted lifecycle classes are unexpected: {classes}")
    return np.asarray(model.predict_proba(values)[:, 1], dtype=np.float64)


def _reference_report(
    artifact: Path,
    *,
    lifecycle_hash: str,
    feature_context: str,
) -> dict[str, Any]:
    manifest = _read_json(artifact / "manifest.json")
    request = _read_json(artifact / "request.json")
    report = _read_json(artifact / "report.json")
    if manifest.get("source") != "xauusd_lifecycle_logistic_research":
        raise ValueError("paired reference is not a lifecycle logistic artifact")
    for key in ("request", "report"):
        record = manifest.get("files", {}).get(key)
        if not isinstance(record, Mapping):
            raise ValueError(f"paired reference has no {key} hash")
        _verify_hash(artifact / str(record["path"]), str(record["sha256"]), key)
    if request.get("lifecycle_manifest_sha256") != lifecycle_hash:
        raise ValueError("paired reference used a different lifecycle dataset")
    if report.get("feature_context") != feature_context:
        raise ValueError("paired reference feature context differs")
    if report.get("holdout", {}).get("file_opened") is not False:
        raise ValueError("paired reference opened HOLDOUT")
    return report


def _paired_comparison(
    tree_reports: Mapping[str, object],
    *,
    price_reference: Mapping[str, Any],
    macro_reference: Mapping[str, Any],
) -> dict[str, object]:
    horizons: dict[str, object] = {}
    positive_all = True
    beats_all = True
    for horizon in HORIZONS:
        key = str(horizon)
        tree = float(
            tree_reports[key]["selected"]["test"][  # type: ignore[index]
                "incremental_utility_mean_ticks_per_noncensored_row"
            ]
        )
        price = float(
            price_reference["horizons"][key]["selected"]["test"][
                "incremental_utility_mean_ticks_per_noncensored_row"
            ]
        )
        macro = float(
            macro_reference["horizons"][key]["selected"]["test"][
                "incremental_utility_mean_ticks_per_noncensored_row"
            ]
        )
        positive_all = positive_all and tree > 0
        beats_all = beats_all and tree > price and tree > macro
        horizons[key] = {
            "tree_ticks_per_row": tree,
            "price_logistic_ticks_per_row": price,
            "macro_logistic_ticks_per_row": macro,
            "tree_minus_price": round(tree - price, 12),
            "tree_minus_macro": round(tree - macro, 12),
            "tree_minus_always_close": tree,
        }
    return {
        "horizons": horizons,
        "test_positive_all_horizons": positive_all,
        "beats_both_logistics_all_horizons": beats_all,
        "automatic_promotion_allowed": False,
    }


def _stability(metrics: Mapping[str, Any]) -> dict[str, object]:
    sides = metrics["by_side"]
    stops = metrics["by_stop_candidate"]
    months = metrics["by_month"]
    positive_months = sum(
        float(value["incremental_utility_mean_ticks_per_row"]) > 0
        for value in months.values()
    )
    return {
        "all_sides_and_stops_positive": all(
            float(value["incremental_utility_mean_ticks_per_row"]) > 0
            for collection in (sides, stops)
            for value in collection.values()
        ),
        "positive_months": positive_months,
        "month_count": len(months),
        "positive_month_fraction": round(positive_months / max(1, len(months)), 12),
    }


def _validate_search(
    configs: Sequence[BoostedTreeConfig], thresholds: Sequence[float]
) -> None:
    if not configs or len(set(configs)) != len(configs):
        raise ValueError("tree configurations must be nonempty and unique")
    if not thresholds or any(value < 0.5 or value > 1 for value in thresholds):
        raise ValueError("confidence thresholds must be between 0.5 and 1")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--macro-features", type=Path, required=True)
    parser.add_argument("--price-logistic-artifact", type=Path, required=True)
    parser.add_argument("--macro-logistic-artifact", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/lifecycle_boosted"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = run_lifecycle_boosted_research(
            lifecycle_dataset=args.dataset,
            macro_feature_dataset=args.macro_features,
            price_logistic_artifact=args.price_logistic_artifact,
            macro_logistic_artifact=args.macro_logistic_artifact,
            output_root=args.output_root,
            research_id=args.research_id,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"lifecycle boosted research failed safely: {exc}", file=sys.stderr)
        return 2
    print("paired lifecycle gradient-boosted results")
    for horizon in HORIZONS:
        row = report["paired_comparison"]["horizons"][str(horizon)]
        stability = report["horizons"][str(horizon)]["test_stability"]
        print(
            f"horizon={horizon}m tree={row['tree_ticks_per_row']} "
            f"price_logistic={row['price_logistic_ticks_per_row']} "
            f"macro_logistic={row['macro_logistic_ticks_per_row']} "
            f"positive_months={stability['positive_months']}/{stability['month_count']}"
        )
    gate = report["promotion_gate"]
    print(
        f"positive_all={gate['test_positive_all_horizons']} "
        f"beats_both_all={gate['beats_both_logistics_all_horizons']} "
        f"stable_all={gate['stable_all_horizons']} "
        "holdout_opened=False automatic_promotion=False"
    )
    print(f"wrote lifecycle boosted artifact {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
