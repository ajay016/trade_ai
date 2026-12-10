"""Train and chronologically confirm simple two-sided XAUUSD baselines."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import itertools
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.data_storage.two_sided_linear_artifacts import (
    write_two_sided_linear_artifact,
)
from trading_app.research.two_sided_linear import (
    ForecastMatrix,
    SideLinearModel,
    TwoSidedPolicy,
    constant_references,
    evaluate_two_sided_policy,
    predict_two_sided,
    train_side_linear_model,
)

FOLDS = ("fold_1", "fold_2")
HORIZONS = (15, 60, 240)
MINIMUM_SELECTION_TRADES = 100
MINIMUM_TRADES_PER_DIRECTION = 25


def run_two_sided_linear_baseline(
    *,
    dataset: Path,
    output_root: Path,
    research_id: str,
    ridge_alpha: float = 10.0,
    logistic_c: float = 1.0,
    minimum_edges: Sequence[float] = (0.0, 10.0, 25.0, 50.0),
    probability_thresholds: Sequence[float] = (0.5, 0.55, 0.6),
    direction_margins: Sequence[float] = (0.0, 10.0, 25.0),
    uncertainty_fractions: Sequence[float] = (0.0, 0.1, 0.25),
) -> Path:
    """Select on fold 1, confirm once on fold 2, and never open prospective data."""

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
    matrices, load_counts = _load_matrices(row_path, feature_names=feature_names)
    models: dict[str, SideLinearModel] = {}
    predictions: dict[tuple[str, int], Any] = {}
    fit_summaries: dict[str, Any] = {}
    for fold in FOLDS:
        fold_summary: dict[str, Any] = {}
        for horizon in HORIZONS:
            train = matrices[(fold, horizon, "TRAIN")]
            validation = matrices[(fold, horizon, "VALIDATION")]
            long_model = train_side_linear_model(
                train.values,
                train.long_net_ticks,
                ridge_alpha=ridge_alpha,
                logistic_c=logistic_c,
            )
            short_model = train_side_linear_model(
                train.values,
                train.short_net_ticks,
                ridge_alpha=ridge_alpha,
                logistic_c=logistic_c,
            )
            models[f"{fold}_h{horizon}_LONG"] = long_model
            models[f"{fold}_h{horizon}_SHORT"] = short_model
            predictions[(fold, horizon)] = predict_two_sided(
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

    # Fold 1 (April -> May) is the only place where horizon and gates are
    # selected. Fold 2 (April+May -> June/early July) is a later confirmation
    # and is never fed back into the selected policy.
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
    pool = selectable or attempts
    selected = max(pool, key=_selection_key)
    selected_horizon = int(selected["horizon_minutes"])
    selected_policy = TwoSidedPolicy(**selected["policy"])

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
    checks = {
        "selection_policy_had_minimum_two_sided_sample": bool(selected["selection_eligible"]),
        "calibration_positive_vs_no_trade": float(calibration["utility_mean_ticks_per_row"]) > 0,
        "calibration_beats_best_constant": float(calibration["utility_mean_ticks_per_row"]) > calibration_best_constant,
        "confirmation_positive_vs_no_trade": float(confirmation["utility_mean_ticks_per_row"]) > 0,
        "confirmation_beats_best_constant": float(confirmation["utility_mean_ticks_per_row"]) > confirmation_best_constant,
        "confirmation_positive_after_extra_10_ticks": float(confirmation["cost_stress_mean_ticks_per_row"]["10"]) > 0,
        "confirmation_uses_long_and_short": (
            int(confirmation["predicted_action_counts"]["LONG"]) >= MINIMUM_TRADES_PER_DIRECTION
            and int(confirmation["predicted_action_counts"]["SHORT"]) >= MINIMUM_TRADES_PER_DIRECTION
        ),
        "confirmation_months_positive": all(
            float(value["utility_mean_ticks_per_row"]) > 0
            for value in confirmation["by_month"].values()
        ),
    }
    gate_passed = all(checks.values())
    report = {
        "schema_version": 1,
        "source": "xauusd_two_sided_linear_baseline",
        "research_id": research_id,
        "model_family": "RIDGE_EXPECTED_NET_PLUS_LOGISTIC_POSITIVE_PROBABILITY",
        "decision_problem": "INDEPENDENT_LONG_AND_SHORT_AFTER_COST_FORECASTS_THEN_NO_TRADE_ARBITRATION",
        "feature_names": list(feature_names),
        "horizons_minutes": list(HORIZONS),
        "fit_summaries": fit_summaries,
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
                "TWO_SIDED_LINEAR_DEVELOPMENT_GATE_PASSED"
                if gate_passed
                else "TWO_SIDED_LINEAR_DEVELOPMENT_GATE_FAILED"
            ),
        },
        "limitations": [
            "OVERLAPPING_CHECKPOINT_LABEL_UTILITY_IS_NOT_PORTFOLIO_PNL",
            "MAY_WAS_USED_FOR_SELECTION_AND_IS_NOT_AN_UNTOUCHED_TEST",
            "JUNE_TO_JULY_2_IS_DEVELOPMENT_CONFIRMATION_NOT_PROSPECTIVE_HOLDOUT",
            "SIMPLE_LINEAR_BASELINE_ONLY_NOT_FINAL_DYNAMIC_POSITION_SYSTEM",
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
        "source": "xauusd_two_sided_linear_baseline",
        "research_id": research_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(manifest_path),
        "dataset_request_sha256": _sha256(request_path),
        "dataset_quality_report_sha256": _sha256(quality_path),
        "forecast_rows_sha256": manifest["files"]["forecast_rows"]["sha256"],
        "feature_names": list(feature_names),
        "ridge_alpha": ridge_alpha,
        "logistic_c": logistic_c,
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
    return write_two_sided_linear_artifact(
        output_root=output_root,
        research_id=research_id,
        request=artifact_request,
        report=report,
        models=models,
        feature_names=feature_names,
    )


def _validate_dataset(
    root: Path,
    *,
    manifest: Mapping[str, Any],
    request: Mapping[str, Any],
    quality: Mapping[str, Any],
    request_path: Path,
    quality_path: Path,
) -> tuple[Path, tuple[str, ...]]:
    expected = "xauusd_two_sided_tick_forecast_dataset"
    if manifest.get("source") != expected or request.get("source") != expected:
        raise ValueError("unsupported two-sided forecast dataset source")
    if manifest.get("request_sha256") != _sha256(request_path):
        raise ValueError("two-sided forecast request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(quality_path):
        raise ValueError("two-sided forecast quality hash mismatch")
    for payload_name, payload in (
        ("manifest", manifest), ("request", request), ("quality", quality)
    ):
        for flag in ("holdout_opened", "prospective_outcomes_opened", "orders_enabled"):
            if payload.get(flag) is not False:
                raise ValueError(f"{payload_name} has unsafe flag: {flag}")
    if manifest.get("ml_training_performed") is not False:
        raise ValueError("forecast dataset unexpectedly contains model training")
    record = manifest["files"]["forecast_rows"]
    row_path = root / str(record["path"])
    if _sha256(row_path) != str(record["sha256"]):
        raise ValueError("two-sided forecast rows hash mismatch")
    context_root = Path(str(request["multitimeframe_context"]))
    if _sha256(context_root / "manifest.json") != request["multitimeframe_manifest_sha256"]:
        raise ValueError("bound multi-timeframe context manifest changed")
    context_manifest = _read_json(context_root / "manifest.json")
    feature_names = tuple(str(value) for value in context_manifest["feature_names"])
    if not feature_names or len(feature_names) != len(set(feature_names)):
        raise ValueError("two-sided feature names are empty or duplicated")
    return row_path, feature_names


def _load_matrices(
    path: Path, *, feature_names: Sequence[str]
) -> tuple[dict[tuple[str, int, str], ForecastMatrix], Counter[str]]:
    buckets = {
        (fold, horizon, role): _empty_bucket()
        for fold in FOLDS
        for horizon in HORIZONS
        for role in ("TRAIN", "VALIDATION")
    }
    counts: Counter[str] = Counter()
    previous: str | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = str(row["checkpoint_time"])
            if previous is not None and checkpoint <= previous:
                raise ValueError("two-sided forecast rows are not uniquely chronological")
            previous = checkpoint
            values = _vector(row["features"], feature_names)
            cost = _finite(row["estimated_round_trip_cost_ticks"], "round-trip cost")
            for horizon in HORIZONS:
                key = str(horizon)
                long_ticks = _finite(
                    row["long"]["horizons"][key]["horizon_close_net_ticks"],
                    "long net ticks",
                )
                short_ticks = _finite(
                    row["short"]["horizons"][key]["horizon_close_net_ticks"],
                    "short net ticks",
                )
                roles = row["fold_roles"][key]
                for fold in FOLDS:
                    role = str(roles[fold])
                    if role == "EXCLUDED":
                        continue
                    if role not in {"TRAIN", "VALIDATION"}:
                        raise ValueError(f"unknown two-sided fold role: {role}")
                    bucket = buckets[(fold, horizon, role)]
                    bucket["values"].append(values)
                    bucket["long"].append(long_ticks)
                    bucket["short"].append(short_ticks)
                    bucket["cost"].append(cost)
                    bucket["months"].append(checkpoint[:7])
                    counts[f"{fold}:h{horizon}:{role}"] += 1
            counts["source_rows_read"] += 1
    return {key: _matrix(value, key) for key, value in buckets.items()}, counts


def _selection_key(attempt: Mapping[str, Any]) -> tuple[float, float, float, float]:
    metrics = attempt["metrics"]
    positive = metrics["positive_trade_fraction"]
    return (
        float(metrics["utility_mean_ticks_per_row"]),
        -float(metrics["sequential_label_utility_max_drawdown_ticks"]),
        float(positive) if positive is not None else -1.0,
        -float(metrics["trade_coverage"]),
    )


def _best_constant(references: Mapping[str, Any]) -> float:
    return max(
        0.0,
        float(references["ALWAYS_LONG_mean_ticks_per_row"]),
        float(references["ALWAYS_SHORT_mean_ticks_per_row"]),
    )


def _empty_bucket() -> dict[str, list[Any]]:
    return {name: [] for name in ("values", "long", "short", "cost", "months")}


def _matrix(bucket: Mapping[str, list[Any]], key: tuple[str, int, str]) -> ForecastMatrix:
    values = np.asarray(bucket["values"], dtype=np.float64)
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError(f"two-sided matrix is empty or non-finite: {key}")
    return ForecastMatrix(
        values=values,
        long_net_ticks=np.asarray(bucket["long"], dtype=np.float64),
        short_net_ticks=np.asarray(bucket["short"], dtype=np.float64),
        round_trip_cost_ticks=np.asarray(bucket["cost"], dtype=np.float64),
        months=np.asarray(bucket["months"]),
    )


def _vector(raw: object, names: Sequence[str]) -> np.ndarray:
    if not isinstance(raw, Mapping):
        raise ValueError("two-sided feature mapping is missing")
    return np.asarray([_finite(raw.get(name), name) for name in names], dtype=np.float64)


def _finite(value: object, name: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} is not numeric") from exc
    if not np.isfinite(parsed):
        raise ValueError(f"{name} is not finite")
    return parsed


def _validate_search(*groups: Sequence[float]) -> None:
    if any(not group for group in groups):
        raise ValueError("two-sided policy search groups cannot be empty")
    if any(not np.isfinite(float(value)) for group in groups for value in group):
        raise ValueError("two-sided policy search contains non-finite values")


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


def _float_values(text: str) -> tuple[float, ...]:
    return tuple(float(value.strip()) for value in text.split(",") if value.strip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/two_sided_linear"),
    )
    parser.add_argument("--ridge-alpha", type=float, default=10.0)
    parser.add_argument("--logistic-c", type=float, default=1.0)
    parser.add_argument("--minimum-edges", default="0,10,25,50")
    parser.add_argument("--probability-thresholds", default="0.5,0.55,0.6")
    parser.add_argument("--direction-margins", default="0,10,25")
    parser.add_argument("--uncertainty-fractions", default="0,0.1,0.25")
    args = parser.parse_args(argv)
    try:
        manifest_path = run_two_sided_linear_baseline(
            dataset=args.dataset,
            output_root=args.output_root,
            research_id=args.research_id,
            ridge_alpha=args.ridge_alpha,
            logistic_c=args.logistic_c,
            minimum_edges=_float_values(args.minimum_edges),
            probability_thresholds=_float_values(args.probability_thresholds),
            direction_margins=_float_values(args.direction_margins),
            uncertainty_fractions=_float_values(args.uncertainty_fractions),
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"two-sided linear baseline failed safely: {exc}", file=sys.stderr)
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
        f"best_constant={confirmation['best_constant_mean_ticks_per_row']}"
    )
    print(f"development_gate={gate['status']} reason={gate['reason']}")
    print("prospective_outcomes=False pnl=False orders=False")
    print(f"wrote two-sided linear artifact {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
