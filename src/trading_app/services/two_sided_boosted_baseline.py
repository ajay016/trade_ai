"""Run one bounded nonlinear comparison for the two-sided XAUUSD branch."""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.data_storage.two_sided_boosted_artifacts import (
    write_two_sided_boosted_artifact,
)
from trading_app.research.two_sided_boosted import (
    BoostedConfig,
    BoostedSideModel,
    predict_two_sided_boosted,
    train_boosted_side_model,
)
from trading_app.research.two_sided_linear import (
    TwoSidedPolicy,
    constant_references,
    evaluate_two_sided_policy,
)
from trading_app.services.two_sided_linear_baseline import (
    FOLDS,
    HORIZONS,
    MINIMUM_SELECTION_TRADES,
    MINIMUM_TRADES_PER_DIRECTION,
    _best_constant,
    _float_values,
    _load_matrices,
    _read_json,
    _round,
    _selection_key,
    _sha256,
    _validate_dataset,
    _validate_search,
)


def run_two_sided_boosted_baseline(
    *,
    dataset: Path,
    linear_artifact: Path,
    output_root: Path,
    research_id: str,
    config: BoostedConfig = BoostedConfig(),
    minimum_edges: Sequence[float] = (0.0, 10.0, 25.0, 50.0),
    probability_thresholds: Sequence[float] = (0.5, 0.55, 0.6),
    direction_margins: Sequence[float] = (0.0, 10.0, 25.0),
    uncertainty_fractions: Sequence[float] = (0.0, 0.1, 0.25),
) -> Path:
    """Select gates in May and confirm once later without opening prospective outcomes."""

    _validate_search(
        minimum_edges,
        probability_thresholds,
        direction_margins,
        uncertainty_fractions,
    )
    manifest_path = dataset / "manifest.json"
    request_path = dataset / "request.json"
    quality_path = dataset / "quality_report.json"
    manifest = _read_json(manifest_path)
    request = _read_json(request_path)
    quality = _read_json(quality_path)
    row_path, feature_names = _validate_dataset(
        dataset,
        manifest=manifest,
        request=request,
        quality=quality,
        request_path=request_path,
        quality_path=quality_path,
    )
    linear = _validate_linear_reference(
        linear_artifact,
        dataset_manifest_sha256=_sha256(manifest_path),
    )
    matrices, load_counts = _load_matrices(row_path, feature_names=feature_names)
    models: dict[str, BoostedSideModel] = {}
    predictions: dict[tuple[str, int], Any] = {}
    fit_summaries: dict[str, Any] = {}
    for fold in FOLDS:
        fold_summary: dict[str, Any] = {}
        for horizon in HORIZONS:
            train = matrices[(fold, horizon, "TRAIN")]
            validation = matrices[(fold, horizon, "VALIDATION")]
            long_model = train_boosted_side_model(
                train.values, train.long_net_ticks, config=config
            )
            short_model = train_boosted_side_model(
                train.values, train.short_net_ticks, config=config
            )
            models[f"{fold}_h{horizon}_LONG"] = long_model
            models[f"{fold}_h{horizon}_SHORT"] = short_model
            predictions[(fold, horizon)] = predict_two_sided_boosted(
                long_model, short_model, validation.values
            )
            fold_summary[str(horizon)] = {
                "train_rows": len(train.values),
                "validation_rows": len(validation.values),
                "long_train_residual_mae_ticks": _round(long_model.residual_mae_ticks),
                "short_train_residual_mae_ticks": _round(short_model.residual_mae_ticks),
                "references": constant_references(validation),
            }
        fit_summaries[fold] = fold_summary

    # Model complexity is frozen. Only the same abstention/arbitration policy
    # grid used by the linear baseline may be selected on fold 1 (May).
    attempts: list[dict[str, Any]] = []
    selectable: list[dict[str, Any]] = []
    for horizon in HORIZONS:
        validation = matrices[("fold_1", horizon, "VALIDATION")]
        long_model = models[f"fold_1_h{horizon}_LONG"]
        short_model = models[f"fold_1_h{horizon}_SHORT"]
        for values in itertools.product(
            minimum_edges,
            probability_thresholds,
            direction_margins,
            uncertainty_fractions,
        ):
            policy = TwoSidedPolicy(*map(float, values))
            metrics = evaluate_two_sided_policy(
                validation,
                predictions[("fold_1", horizon)],
                long_residual_mae_ticks=long_model.residual_mae_ticks,
                short_residual_mae_ticks=short_model.residual_mae_ticks,
                long_training_rows=long_model.training_rows,
                short_training_rows=short_model.training_rows,
                policy=policy,
            )
            counts = metrics["predicted_action_counts"]
            eligible = (
                int(metrics["trade_count"]) >= MINIMUM_SELECTION_TRADES
                and int(counts["LONG"]) >= MINIMUM_TRADES_PER_DIRECTION
                and int(counts["SHORT"]) >= MINIMUM_TRADES_PER_DIRECTION
            )
            attempt = {
                "horizon_minutes": horizon,
                "policy": asdict(policy),
                "selection_eligible": eligible,
                "metrics": metrics,
            }
            attempts.append(attempt)
            if eligible:
                selectable.append(attempt)
    selected = max(selectable or attempts, key=_selection_key)
    selected_horizon = int(selected["horizon_minutes"])
    selected_policy = TwoSidedPolicy(**selected["policy"])

    # Fold 2 is a one-shot chronological confirmation. Its outcomes cannot
    # alter the selected horizon, policy, or fixed model configuration.
    confirmation_matrix = matrices[("fold_2", selected_horizon, "VALIDATION")]
    confirmation_long = models[f"fold_2_h{selected_horizon}_LONG"]
    confirmation_short = models[f"fold_2_h{selected_horizon}_SHORT"]
    confirmation = evaluate_two_sided_policy(
        confirmation_matrix,
        predictions[("fold_2", selected_horizon)],
        long_residual_mae_ticks=confirmation_long.residual_mae_ticks,
        short_residual_mae_ticks=confirmation_short.residual_mae_ticks,
        long_training_rows=confirmation_long.training_rows,
        short_training_rows=confirmation_short.training_rows,
        policy=selected_policy,
    )
    calibration = selected["metrics"]
    calibration_references = fit_summaries["fold_1"][str(selected_horizon)]["references"]
    confirmation_references = fit_summaries["fold_2"][str(selected_horizon)]["references"]
    calibration_best_constant = _best_constant(calibration_references)
    confirmation_best_constant = _best_constant(confirmation_references)
    linear_confirmation = float(linear["confirmation_utility_mean_ticks_per_row"])
    checks = {
        "selection_policy_had_minimum_two_sided_sample": bool(
            selected["selection_eligible"]
        ),
        "calibration_positive_vs_no_trade": float(
            calibration["utility_mean_ticks_per_row"]
        )
        > 0,
        "calibration_beats_best_constant": float(
            calibration["utility_mean_ticks_per_row"]
        )
        > calibration_best_constant,
        "confirmation_positive_vs_no_trade": float(
            confirmation["utility_mean_ticks_per_row"]
        )
        > 0,
        "confirmation_beats_best_constant": float(
            confirmation["utility_mean_ticks_per_row"]
        )
        > confirmation_best_constant,
        "confirmation_beats_linear_baseline": float(
            confirmation["utility_mean_ticks_per_row"]
        )
        > linear_confirmation,
        "confirmation_positive_after_extra_10_ticks": float(
            confirmation["cost_stress_mean_ticks_per_row"]["10"]
        )
        > 0,
        "confirmation_uses_long_and_short": (
            int(confirmation["predicted_action_counts"]["LONG"])
            >= MINIMUM_TRADES_PER_DIRECTION
            and int(confirmation["predicted_action_counts"]["SHORT"])
            >= MINIMUM_TRADES_PER_DIRECTION
        ),
        "confirmation_months_positive": all(
            float(value["utility_mean_ticks_per_row"]) > 0
            for value in confirmation["by_month"].values()
        ),
    }
    gate_passed = all(checks.values())
    report = {
        "schema_version": 1,
        "source": "xauusd_two_sided_boosted_baseline",
        "research_id": research_id,
        "model_family": "FIXED_HISTOGRAM_GRADIENT_BOOSTING_EXPECTED_NET_AND_PROBABILITY",
        "model_config": asdict(config),
        "model_hyperparameter_search_performed": False,
        "decision_problem": "INDEPENDENT_LONG_AND_SHORT_AFTER_COST_FORECASTS_THEN_NO_TRADE_ARBITRATION",
        "feature_names": list(feature_names),
        "horizons_minutes": list(HORIZONS),
        "fit_summaries": fit_summaries,
        "linear_reference": linear,
        "selection": {
            "fold": "fold_1",
            "train_period_role": "APRIL_DEVELOPMENT",
            "validation_period_role": "MAY_SELECTION",
            "attempt_count": len(attempts),
            "eligible_attempt_count": len(selectable),
            "selected_horizon_minutes": selected_horizon,
            "selected_policy": asdict(selected_policy),
            "metrics": calibration,
            "references": calibration_references,
            "best_constant_mean_ticks_per_row": calibration_best_constant,
        },
        "confirmation": {
            "fold": "fold_2",
            "train_period_role": "APRIL_PLUS_MAY_DEVELOPMENT",
            "validation_period_role": "JUNE_TO_JULY_2_CONFIRMATION",
            "policy_reselected": False,
            "metrics": confirmation,
            "references": confirmation_references,
            "best_constant_mean_ticks_per_row": confirmation_best_constant,
            "linear_baseline_mean_ticks_per_row": linear_confirmation,
        },
        "selection_attempts": attempts,
        "data_loading": dict(sorted(load_counts.items())),
        "development_gate": {
            "checks": checks,
            "passed": gate_passed,
            "status": (
                "REQUIRES_FRESH_PROSPECTIVE_BOUNDARY"
                if gate_passed
                else "PROMOTION_NOT_ALLOWED"
            ),
            "reason": (
                "TWO_SIDED_BOOSTED_DEVELOPMENT_GATE_PASSED"
                if gate_passed
                else "TWO_SIDED_BOOSTED_DEVELOPMENT_GATE_FAILED"
            ),
        },
        "limitations": [
            "OVERLAPPING_CHECKPOINT_LABEL_UTILITY_IS_NOT_PORTFOLIO_PNL",
            "MAY_WAS_USED_FOR_POLICY_SELECTION_AND_IS_NOT_AN_UNTOUCHED_TEST",
            "JUNE_TO_JULY_2_IS_DEVELOPMENT_CONFIRMATION_NOT_PROSPECTIVE_HOLDOUT",
            "ONE_BOUNDED_NONLINEAR_COMPARISON_NOT_FINAL_DYNAMIC_POSITION_SYSTEM",
            "CURRENT_PROSPECTIVE_OUTCOMES_REMAIN_SEALED",
        ],
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    artifact_request = {
        "schema_version": 1,
        "source": "xauusd_two_sided_boosted_baseline",
        "research_id": research_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(manifest_path),
        "dataset_request_sha256": _sha256(request_path),
        "dataset_quality_report_sha256": _sha256(quality_path),
        "forecast_rows_sha256": manifest["files"]["forecast_rows"]["sha256"],
        "linear_artifact": str(linear_artifact),
        "linear_manifest_sha256": linear["manifest_sha256"],
        "feature_names": list(feature_names),
        "model_config": asdict(config),
        "model_hyperparameter_search_performed": False,
        "selection_grid": {
            "minimum_edges": list(map(float, minimum_edges)),
            "probability_thresholds": list(map(float, probability_thresholds)),
            "direction_margins": list(map(float, direction_margins)),
            "uncertainty_fractions": list(map(float, uncertainty_fractions)),
        },
        "selection_fold": "fold_1",
        "confirmation_fold": "fold_2",
        "confirmation_policy_reselected": False,
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    return write_two_sided_boosted_artifact(
        output_root=output_root,
        research_id=research_id,
        request=artifact_request,
        report=report,
        models=models,
        feature_names=feature_names,
    )


def _validate_linear_reference(
    root: Path, *, dataset_manifest_sha256: str
) -> dict[str, Any]:
    manifest_path = root / "manifest.json"
    manifest = _read_json(manifest_path)
    if manifest.get("source") != "xauusd_two_sided_linear_baseline":
        raise ValueError("linear comparison artifact has an unsupported source")
    for flag in ("holdout_opened", "prospective_outcomes_opened", "orders_enabled"):
        if manifest.get(flag) is not False:
            raise ValueError(f"linear comparison artifact has unsafe flag: {flag}")
    for name in ("request", "report", "models"):
        record = manifest["files"][name]
        if _sha256(root / str(record["path"])) != str(record["sha256"]):
            raise ValueError(f"linear comparison {name} hash mismatch")
    linear_request = _read_json(root / str(manifest["files"]["request"]["path"]))
    linear_report = _read_json(root / str(manifest["files"]["report"]["path"]))
    if linear_request.get("dataset_manifest_sha256") != dataset_manifest_sha256:
        raise ValueError("linear comparison used a different two-sided dataset")
    return {
        "research_id": manifest["research_id"],
        "manifest_sha256": _sha256(manifest_path),
        "selected_horizon_minutes": linear_report["selection"][
            "selected_horizon_minutes"
        ],
        "confirmation_utility_mean_ticks_per_row": linear_report["confirmation"][
            "metrics"
        ]["utility_mean_ticks_per_row"],
        "confirmation_best_constant_mean_ticks_per_row": linear_report[
            "confirmation"
        ]["best_constant_mean_ticks_per_row"],
        "development_gate_status": linear_report["development_gate"]["status"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--linear-artifact", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/two_sided_boosted"),
    )
    parser.add_argument("--max-iter", type=int, default=120)
    parser.add_argument("--learning-rate", type=float, default=0.05)
    parser.add_argument("--max-leaf-nodes", type=int, default=15)
    parser.add_argument("--min-samples-leaf", type=int, default=200)
    parser.add_argument("--l2-regularization", type=float, default=1.0)
    parser.add_argument("--minimum-edges", default="0,10,25,50")
    parser.add_argument("--probability-thresholds", default="0.5,0.55,0.6")
    parser.add_argument("--direction-margins", default="0,10,25")
    parser.add_argument("--uncertainty-fractions", default="0,0.1,0.25")
    args = parser.parse_args(argv)
    try:
        manifest_path = run_two_sided_boosted_baseline(
            dataset=args.dataset,
            linear_artifact=args.linear_artifact,
            output_root=args.output_root,
            research_id=args.research_id,
            config=BoostedConfig(
                max_iter=args.max_iter,
                learning_rate=args.learning_rate,
                max_leaf_nodes=args.max_leaf_nodes,
                min_samples_leaf=args.min_samples_leaf,
                l2_regularization=args.l2_regularization,
            ),
            minimum_edges=_float_values(args.minimum_edges),
            probability_thresholds=_float_values(args.probability_thresholds),
            direction_margins=_float_values(args.direction_margins),
            uncertainty_fractions=_float_values(args.uncertainty_fractions),
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"two-sided boosted baseline failed safely: {exc}", file=sys.stderr)
        return 2
    selection = report["selection"]
    confirmation = report["confirmation"]
    gate = report["development_gate"]
    print(
        f"selected horizon={selection['selected_horizon_minutes']}m "
        f"policy={selection['selected_policy']}"
    )
    print(
        f"may selection utility={selection['metrics']['utility_mean_ticks_per_row']} "
        f"coverage={selection['metrics']['trade_coverage']} "
        f"best_constant={selection['best_constant_mean_ticks_per_row']}"
    )
    print(
        f"june-july2 confirmation utility={confirmation['metrics']['utility_mean_ticks_per_row']} "
        f"coverage={confirmation['metrics']['trade_coverage']} "
        f"best_constant={confirmation['best_constant_mean_ticks_per_row']} "
        f"linear={confirmation['linear_baseline_mean_ticks_per_row']}"
    )
    print(f"development_gate={gate['status']} reason={gate['reason']}")
    print("prospective_outcomes=False pnl=False orders=False")
    print(f"wrote two-sided boosted artifact {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
