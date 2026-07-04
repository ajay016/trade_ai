"""Audit frozen 60-minute lifecycle models at one decision per position/day."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.data_storage.diagnostic_reports import write_diagnostic_report
from trading_app.research.lifecycle_logistic import (
    BinaryLifecycleModel,
    BinaryStandardizer,
)
from trading_app.research.macro_features import MACRO_FEATURE_NAMES
from trading_app.services.generation2_lifecycle_baseline import (
    STOP_CANDIDATES,
    _lifecycle_vector,
    _load_features,
    _load_macro_features,
    _model_feature_names,
    _read_json,
    _validate_source,
    _verified_file,
)

HORIZON = 60
FOLDS = ("fold_1", "fold_2")


@dataclass(frozen=True, slots=True)
class _FrozenArtifact:
    models: Mapping[str, BinaryLifecycleModel]
    standardizers: Mapping[str, BinaryStandardizer]
    threshold: float
    manifest_sha256: str
    macro_manifest_sha256: str | None
    paired_price_manifest_sha256: str | None


def run_generation2_lifecycle_robustness(
    *,
    dataset: Path,
    price_only_artifact: Path,
    macro_artifact: Path,
    macro_snapshot: Path,
    output_root: Path,
    audit_id: str,
) -> Path:
    """Score frozen models once per position and quantify day concentration."""

    dataset_manifest_path = dataset / "manifest.json"
    dataset_request_path = dataset / "request.json"
    dataset_manifest = _read_json(dataset_manifest_path)
    dataset_request = _read_json(dataset_request_path)
    _validate_source(dataset_manifest, dataset_request, dataset_request_path)
    feature_path = _verified_file(dataset, dataset_manifest, "features")
    lifecycle_path = _verified_file(dataset, dataset_manifest, "lifecycle_labels")
    dataset_hash = _sha256(dataset_manifest_path)
    price_names = _model_feature_names()
    macro_names = _model_feature_names(
        extra_feature_names=tuple(f"macro:{name}" for name in MACRO_FEATURE_NAMES)
    )
    price = _load_frozen_artifact(
        price_only_artifact,
        expected_source="xauusd_generation2_walk_forward_lifecycle_logistic",
        expected_feature_names=price_names,
        dataset_manifest_sha256=dataset_hash,
    )
    macro = _load_frozen_artifact(
        macro_artifact,
        expected_source="xauusd_generation2_walk_forward_lifecycle_macro_logistic",
        expected_feature_names=macro_names,
        dataset_manifest_sha256=dataset_hash,
    )
    if macro.macro_manifest_sha256 != _sha256(macro_snapshot / "manifest.json"):
        raise ValueError("frozen macro model used a different macro snapshot")
    if macro.paired_price_manifest_sha256 != price.manifest_sha256:
        raise ValueError("frozen macro model used a different price-only reference")
    if price.threshold != macro.threshold:
        raise ValueError("frozen price and macro confidence thresholds differ")
    features = _load_features(feature_path)
    macro_features, macro_metadata = _load_macro_features(
        macro_snapshot, lifecycle_path=lifecycle_path
    )
    records, selection = _first_position_records(
        lifecycle_path,
        feature_values=features.values_by_time,
        macro_values=macro_features,
        price=price,
        macro=macro,
    )
    if not records:
        raise ValueError("robustness audit has no eligible position records")
    price_summary = _summarize(records, value_name="price_utility_ticks")
    macro_summary = _summarize(records, value_name="macro_utility_ticks")
    delta_summary = _summarize(records, value_name="macro_minus_price_ticks")
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_lifecycle_60m_robustness_audit",
        "audit_id": audit_id,
        "horizon_minutes": HORIZON,
        "selection_policy": (
            "FIRST_CHRONOLOGICAL_LIFECYCLE_STATE_PER_POSITION_NO_REPLACEMENT_"
            "IF_CENSORED_OR_FEATURE_UNAVAILABLE"
        ),
        "selection": dict(sorted(selection.items())),
        "price_only": price_summary,
        "price_plus_macro": macro_summary,
        "macro_minus_price": delta_summary,
        "paired_position_count": len(records),
        "macro_feature_build": macro_metadata,
        "interpretation": _interpret(price_summary, macro_summary, delta_summary),
        "limitations": [
            "ONE_DECISION_PER_HYPOTHETICAL_POSITION_NOT_A_SEQUENTIAL_EXIT_POLICY",
            "LONG_SHORT_AND_STOP_CANDIDATES_SHARE_ENTRY_TIMES_AND_ARE_COUNTERFACTUAL",
            "DAY_BLOCKS_ARE_NOT_PORTFOLIO_PNL",
            "PARTIAL_JULY_CONTAINS_ONLY_PRE_HOLDOUT_DEVELOPMENT_DAYS",
            "NO_PROSPECTIVE_HOLDOUT_OUTCOMES_OPENED",
        ],
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_generation2_lifecycle_60m_robustness_audit",
        "audit_id": audit_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": dataset_hash,
        "lifecycle_sha256": dataset_manifest["files"]["lifecycle_labels"]["sha256"],
        "price_only_artifact": str(price_only_artifact),
        "price_only_manifest_sha256": price.manifest_sha256,
        "macro_artifact": str(macro_artifact),
        "macro_artifact_manifest_sha256": macro.manifest_sha256,
        "macro_snapshot": str(macro_snapshot),
        "macro_snapshot_manifest_sha256": _sha256(macro_snapshot / "manifest.json"),
        "horizon_minutes": HORIZON,
        "confidence_threshold": price.threshold,
        "selection_policy": report["selection_policy"],
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_diagnostic_report(
        output_root=output_root,
        diagnostic_id=audit_id,
        request=request,
        report=report,
        artifact_source="xauusd_generation2_lifecycle_60m_robustness_audit",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit frozen generation-two 60-minute lifecycle models."
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--price-only-artifact", type=Path, required=True)
    parser.add_argument("--macro-artifact", type=Path, required=True)
    parser.add_argument("--macro-snapshot", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/generation2_lifecycle_robustness"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = run_generation2_lifecycle_robustness(
            dataset=args.dataset,
            price_only_artifact=args.price_only_artifact,
            macro_artifact=args.macro_artifact,
            macro_snapshot=args.macro_snapshot,
            output_root=args.output_root,
            audit_id=args.audit_id,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"generation-two lifecycle robustness failed safely: {exc}", file=sys.stderr)
        return 2
    print("generation-two 60-minute one-decision-per-position robustness")
    for name in ("price_only", "price_plus_macro", "macro_minus_price"):
        item = report[name]
        print(
            f"{name} positions={item['position_count']} days={item['day_count']} "
            f"mean_ticks={item['mean_ticks_per_position']} "
            f"without_july={item['without_partial_july']['mean_ticks_per_position']} "
            f"positive_days={item['positive_day_fraction']} "
            f"top_day_abs_share={item['concentration']['top_1_day_abs_share']}"
        )
    interpretation = report["interpretation"]
    print(
        f"status={interpretation['status']} reason={interpretation['reason']} "
        "holdout_opened=False orders=False"
    )
    print(f"wrote robustness audit {manifest_path.parent}")
    return 0


def _load_frozen_artifact(
    root: Path,
    *,
    expected_source: str,
    expected_feature_names: Sequence[str],
    dataset_manifest_sha256: str,
) -> _FrozenArtifact:
    manifest_path = root / "manifest.json"
    manifest = _read_json(manifest_path)
    request = _read_json(root / "request.json")
    if manifest.get("source") != expected_source or request.get("source") != expected_source:
        raise ValueError("frozen lifecycle artifact source is incorrect")
    if manifest.get("holdout_opened") is not False or manifest.get("orders_enabled") is not False:
        raise ValueError("frozen lifecycle artifact has unsafe flags")
    if manifest.get("ml_training_performed") is not True:
        raise ValueError("frozen lifecycle artifact does not contain trained models")
    if request.get("dataset_manifest_sha256") != dataset_manifest_sha256:
        raise ValueError("frozen lifecycle artifact used a different dataset")
    for name in ("request", "report", "models"):
        record = manifest["files"][name]
        path = root / str(record["path"])
        if _sha256(path) != str(record["sha256"]):
            raise ValueError(f"frozen lifecycle {name} hash mismatch")
    arrays = np.load(root / str(manifest["files"]["models"]["path"]))
    if tuple(arrays["feature_names"].tolist()) != tuple(expected_feature_names):
        raise ValueError("frozen lifecycle feature schema differs")
    models: dict[str, BinaryLifecycleModel] = {}
    standardizers: dict[str, BinaryStandardizer] = {}
    for fold in FOLDS:
        key = f"{fold}_h{HORIZON}"
        models[fold] = BinaryLifecycleModel(
            weights=arrays[f"{key}_weights"],
            bias=float(arrays[f"{key}_bias"][0]),
        )
        standardizers[fold] = BinaryStandardizer(
            mean=arrays[f"{key}_mean"],
            scale=arrays[f"{key}_scale"],
            clear_row_count=0,
            class_counts={},
        )
    return _FrozenArtifact(
        models=models,
        standardizers=standardizers,
        threshold=float(request["confidence_threshold"]),
        manifest_sha256=_sha256(manifest_path),
        macro_manifest_sha256=request.get("macro_manifest_sha256"),
        paired_price_manifest_sha256=request.get(
            "paired_price_only_manifest_sha256"
        ),
    )


def _first_position_records(
    lifecycle_path: Path,
    *,
    feature_values: Mapping[str, np.ndarray],
    macro_values: Mapping[str, np.ndarray],
    price: _FrozenArtifact,
    macro: _FrozenArtifact,
) -> tuple[list[dict[str, Any]], Counter[str]]:
    first_rows: dict[str, dict[str, Any]] = {}
    with gzip.open(lifecycle_path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            label = row["labels"][str(HORIZON)]
            validation_folds = [
                fold for fold in FOLDS if label["fold_roles"].get(fold) == "VALIDATION"
            ]
            if not validation_folds:
                continue
            if len(validation_folds) != 1:
                raise ValueError("lifecycle row belongs to multiple validation folds")
            value = dict(row)
            value["validation_fold"] = validation_folds[0]
            position_id = str(row["position_id"])
            current = first_rows.get(position_id)
            if current is None or str(row["state_checkpoint_time"]) < str(
                current["state_checkpoint_time"]
            ):
                first_rows[position_id] = value

    counts: Counter[str] = Counter()
    records: list[dict[str, Any]] = []
    candidate_index = {name: index for index, name in enumerate(STOP_CANDIDATES)}
    for position_id, row in sorted(
        first_rows.items(), key=lambda item: str(item[1]["state_checkpoint_time"])
    ):
        counts["positions_first_state_selected"] += 1
        label = row["labels"][str(HORIZON)]
        if label["action"] == "CENSORED":
            counts["positions_censored_first_state"] += 1
            continue
        entry_key = str(row["entry_feature_checkpoint_time"])
        state_key = str(row["state_feature_checkpoint_time"])
        entry = feature_values.get(entry_key)
        state = feature_values.get(state_key)
        macro_vector = macro_values.get(state_key)
        if entry is None or state is None or macro_vector is None:
            counts["positions_unusable_first_state"] += 1
            continue
        candidate = str(row["stop_candidate_id"])
        if candidate not in candidate_index:
            raise ValueError(f"unknown stop candidate in robustness audit: {candidate}")
        price_vector = np.asarray(
            _lifecycle_vector(
                row,
                entry,
                state,
                candidate_index[candidate],
                extra=np.empty(0, dtype=np.float64),
            )
        )
        macro_model_vector = np.asarray(
            _lifecycle_vector(
                row,
                entry,
                state,
                candidate_index[candidate],
                extra=macro_vector,
            )
        )
        fold = str(row["validation_fold"])
        price_probability = _probability(price, fold, price_vector)
        macro_probability = _probability(macro, fold, macro_model_vector)
        comparison = float(label["comparison_ticks"])
        price_utility = comparison if price_probability >= price.threshold else 0.0
        macro_utility = comparison if macro_probability >= macro.threshold else 0.0
        records.append(
            {
                "position_id": position_id,
                "fold": fold,
                "state_time": state_key,
                "date": state_key[:10],
                "month": state_key[:7],
                "side": str(row["side"]),
                "stop_candidate_id": candidate,
                "comparison_ticks": comparison,
                "price_hold_probability": round(price_probability, 12),
                "macro_hold_probability": round(macro_probability, 12),
                "price_utility_ticks": price_utility,
                "macro_utility_ticks": macro_utility,
                "macro_minus_price_ticks": macro_utility - price_utility,
            }
        )
        counts[f"positions_scored:{fold}"] += 1
    counts["positions_scored"] = len(records)
    return records, counts


def _probability(artifact: _FrozenArtifact, fold: str, vector: np.ndarray) -> float:
    standardizer = artifact.standardizers[fold]
    scaled = (vector - standardizer.mean) / standardizer.scale
    return float(artifact.models[fold].predict_hold_probability(scaled[None, :])[0])


def _summarize(
    records: Sequence[Mapping[str, Any]], *, value_name: str
) -> dict[str, Any]:
    values = np.asarray([float(row[value_name]) for row in records])
    days = _group_values(records, "date", value_name)
    months = _group_values(records, "month", value_name)
    sides = _group_values(records, "side", value_name)
    stops = _group_values(records, "stop_candidate_id", value_name)
    without_july = [row for row in records if str(row["month"]) != "2026-07"]
    day_totals = np.asarray([float(item["total_ticks"]) for item in days.values()])
    best_day = max(days, key=lambda key: float(days[key]["total_ticks"]))
    without_best = [row for row in records if str(row["date"]) != best_day]
    return {
        "position_count": len(records),
        "day_count": len(days),
        "total_ticks": _round(np.sum(values)),
        "mean_ticks_per_position": _round(np.mean(values)),
        "median_ticks_per_position": _round(np.median(values)),
        "positive_position_fraction": _round(np.mean(values > 0)),
        "negative_position_fraction": _round(np.mean(values < 0)),
        "positive_day_fraction": _round(np.mean(day_totals > 0)),
        "day_equal_weight_mean_ticks": _round(
            np.mean([float(item["mean_ticks"]) for item in days.values()])
        ),
        "by_month": months,
        "by_day": days,
        "by_side": sides,
        "by_stop_candidate": stops,
        "without_partial_july": _basic_summary(without_july, value_name),
        "without_best_day": {
            "removed_day": best_day,
            **_basic_summary(without_best, value_name),
        },
        "concentration": {
            "top_1_position_abs_share": _top_abs_share(values, 1),
            "top_5_position_abs_share": _top_abs_share(values, 5),
            "top_1_day_abs_share": _top_abs_share(day_totals, 1),
            "top_5_day_abs_share": _top_abs_share(day_totals, 5),
        },
    }


def _group_values(
    records: Sequence[Mapping[str, Any]], key_name: str, value_name: str
) -> dict[str, Any]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for row in records:
        grouped[str(row[key_name])].append(float(row[value_name]))
    return {
        key: {
            "positions": len(values),
            "total_ticks": _round(sum(values)),
            "mean_ticks": _round(np.mean(values)),
            "positive_fraction": _round(np.mean(np.asarray(values) > 0)),
        }
        for key, values in sorted(grouped.items())
    }


def _basic_summary(
    records: Sequence[Mapping[str, Any]], value_name: str
) -> dict[str, Any]:
    if not records:
        return {"position_count": 0, "total_ticks": 0.0, "mean_ticks_per_position": None}
    values = np.asarray([float(row[value_name]) for row in records])
    return {
        "position_count": len(records),
        "total_ticks": _round(np.sum(values)),
        "mean_ticks_per_position": _round(np.mean(values)),
    }


def _top_abs_share(values: np.ndarray, count: int) -> float | None:
    absolute = np.abs(values)
    denominator = float(np.sum(absolute))
    if denominator == 0:
        return None
    return _round(np.sum(np.sort(absolute)[-count:]) / denominator)


def _interpret(
    price: Mapping[str, Any], macro: Mapping[str, Any], delta: Mapping[str, Any]
) -> dict[str, Any]:
    macro_positive = float(macro["mean_ticks_per_position"]) > 0
    no_july = macro["without_partial_july"]["mean_ticks_per_position"]
    no_july_positive = no_july is not None and float(no_july) > 0
    delta_positive = float(delta["mean_ticks_per_position"]) > 0
    positive_days = float(macro["positive_day_fraction"]) >= 0.5
    concentrated = float(macro["concentration"]["top_1_day_abs_share"] or 0) > 0.25
    passed = (
        macro_positive
        and no_july_positive
        and delta_positive
        and positive_days
        and not concentrated
    )
    return {
        "status": "ROBUSTNESS_GATE_PASSED" if passed else "ROBUSTNESS_GATE_FAILED",
        "reason": (
            "POSITION_DAY_EVIDENCE_SUPPORTS_FUTURE_HOLDOUT_CANDIDATE"
            if passed
            else "POSITION_DAY_OR_CONCENTRATION_REQUIREMENT_FAILED"
        ),
        "gate_checks": {
            "macro_mean_positive": macro_positive,
            "macro_without_partial_july_positive": no_july_positive,
            "macro_improves_price_mean": delta_positive,
            "at_least_half_days_positive": positive_days,
            "top_day_abs_share_not_above_25_percent": not concentrated,
        },
        "price_mean_ticks_per_position": price["mean_ticks_per_position"],
        "macro_mean_ticks_per_position": macro["mean_ticks_per_position"],
    }


def _round(value: float | np.floating) -> float:
    return round(float(value), 12)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
