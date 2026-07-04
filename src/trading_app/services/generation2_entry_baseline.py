"""Train generation-two tick-accurate LONG/SHORT/NO_TRADE entry baselines."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from trading_app.data_storage.generation2_entry_artifacts import (
    write_generation2_entry_artifact,
)
from trading_app.research.generation2_entry import (
    ACTION_INDEX,
    EntryMatrix,
    EntryModel,
    EntryStandardizer,
    entry_references,
    evaluate_entry_model,
    fit_entry_standardizer,
    train_entry_model,
)
from trading_app.services.generation2_lifecycle_baseline import (
    FOLDS,
    MARKET_FEATURES,
    _load_features,
    _read_json,
    _validate_source,
    _verified_file,
)

DEFAULT_L2_STRENGTH = 0.001
DEFAULT_TRADE_THRESHOLD = 0.55


def run_generation2_entry_baseline(
    *,
    dataset: Path,
    output_root: Path,
    research_id: str,
    l2_strength: float = DEFAULT_L2_STRENGTH,
    trade_probability_threshold: float = DEFAULT_TRADE_THRESHOLD,
    epochs: int = 8,
    learning_rate: float = 0.01,
    batch_size: int = 4096,
) -> Path:
    """Train fixed candidate-specific entry models on chronological folds."""

    if not 0 <= trade_probability_threshold <= 1:
        raise ValueError("trade probability threshold must be between zero and one")
    manifest_path = dataset / "manifest.json"
    request_path = dataset / "request.json"
    manifest = _read_json(manifest_path)
    request = _read_json(request_path)
    _validate_source(manifest, request, request_path)
    feature_path = _verified_file(dataset, manifest, "features")
    barrier_path = _verified_file(dataset, manifest, "barrier_labels")
    feature_index = _load_features(feature_path)
    candidate_ids = tuple(
        str(item["candidate_id"]) for item in request["barrier_candidates"]
    )
    if not candidate_ids or len(set(candidate_ids)) != len(candidate_ids):
        raise ValueError("generation-two barrier candidate IDs are invalid")
    matrices, load_counts = _load_entry_matrices(
        barrier_path,
        feature_values=feature_index.values_by_time,
        candidate_ids=candidate_ids,
    )

    models: dict[str, EntryModel] = {}
    standardizers: dict[str, EntryStandardizer] = {}
    results: dict[str, Any] = {}
    all_positive = True
    all_beat_constant = True
    all_months_positive = True
    for fold in FOLDS:
        fold_results: dict[str, Any] = {}
        for candidate_index, candidate_id in enumerate(candidate_ids):
            train = matrices[(fold, candidate_id, "TRAIN")]
            validation = matrices[(fold, candidate_id, "VALIDATION")]
            standardizer = fit_entry_standardizer(train)
            model, trace = train_entry_model(
                train,
                standardizer=standardizer,
                l2_strength=l2_strength,
                epochs=epochs,
                learning_rate=learning_rate,
                batch_size=batch_size,
            )
            metrics = evaluate_entry_model(
                model,
                validation,
                standardizer=standardizer,
                trade_probability_threshold=trade_probability_threshold,
            )
            references = entry_references(validation)
            utility = float(metrics["utility_mean_ticks_per_row"])
            best_constant = max(
                0.0,
                float(references["ALWAYS_LONG_mean_ticks_per_row"]),
                float(references["ALWAYS_SHORT_mean_ticks_per_row"]),
            )
            months_positive = all(
                float(item["utility_mean_ticks_per_row"]) > 0
                for item in metrics["by_month"].values()
            )
            beats_constant = utility > best_constant
            all_positive &= utility > 0
            all_beat_constant &= beats_constant
            all_months_positive &= months_positive
            model_key = f"{fold}_c{candidate_index}"
            models[model_key] = model
            standardizers[model_key] = standardizer
            fold_results[candidate_id] = {
                "train_rows": len(train.targets),
                "validation_rows": len(validation.targets),
                "train_class_counts": standardizer.class_counts,
                "training_trace": trace,
                "validation": metrics,
                "references": references,
                "best_constant_mean_ticks_per_row": best_constant,
                "beats_no_trade": utility > 0,
                "beats_best_constant_action": beats_constant,
                "all_validation_months_positive": months_positive,
            }
        results[fold] = fold_results
    gate_passed = all_positive and all_beat_constant and all_months_positive
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_walk_forward_entry_logistic",
        "research_id": research_id,
        "decision_problem": "ENTRY_LONG_SHORT_OR_NO_TRADE_BY_BARRIER_CANDIDATE",
        "candidate_ids": list(candidate_ids),
        "feature_names": list(MARKET_FEATURES),
        "folds": results,
        "data_loading": dict(sorted(load_counts.items())),
        "fixed_training_configuration": {
            "l2_strength": l2_strength,
            "trade_probability_threshold": trade_probability_threshold,
            "epochs": epochs,
            "learning_rate": learning_rate,
            "batch_size": batch_size,
        },
        "promotion_summary": {
            "all_fold_candidates_positive_vs_no_trade": all_positive,
            "all_fold_candidates_beat_best_constant_action": all_beat_constant,
            "all_validation_months_positive": all_months_positive,
            "status": (
                "REQUIRES_PROSPECTIVE_HOLDOUT" if gate_passed else "PROMOTION_NOT_ALLOWED"
            ),
            "reason": (
                "DEVELOPMENT_ENTRY_GATE_PASSED_HOLDOUT_STILL_REQUIRED"
                if gate_passed
                else "ENTRY_DEVELOPMENT_GATE_FAILED"
            ),
        },
        "limitations": [
            "FIXED_BARRIER_LABELS_ARE_ENTRY_PROXIES_NOT_FINAL_DYNAMIC_EXITS",
            "CANDIDATE_ROWS_SHARE_CHECKPOINTS_AND_ARE_NOT_PORTFOLIO_PNL",
            "VALIDATION_IS_INSPECTED_DEVELOPMENT_NOT_PROSPECTIVE_HOLDOUT",
            "NO_REJECTED_LIFECYCLE_MODEL_USED_IN_ENTRY_LABELS",
        ],
        "holdout": {"opened": False, "evaluated": False},
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    artifact_request = {
        "schema_version": 1,
        "source": "xauusd_generation2_walk_forward_entry_logistic",
        "research_id": research_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": _sha256(manifest_path),
        "dataset_request_sha256": _sha256(request_path),
        "feature_file_sha256": manifest["files"]["features"]["sha256"],
        "barrier_file_sha256": manifest["files"]["barrier_labels"]["sha256"],
        "candidate_ids": list(candidate_ids),
        "folds": list(FOLDS),
        "l2_strength": l2_strength,
        "trade_probability_threshold": trade_probability_threshold,
        "epochs": epochs,
        "learning_rate": learning_rate,
        "batch_size": batch_size,
        "selection_performed_on_validation": False,
        "holdout_opened": False,
        "ml_training_performed": True,
        "orders_enabled": False,
    }
    return write_generation2_entry_artifact(
        output_root=output_root,
        research_id=research_id,
        request=artifact_request,
        report=report,
        models=models,
        standardizers=standardizers,
        feature_names=MARKET_FEATURES,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Train generation-two tick-accurate entry screening baselines."
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/generation2_entry_logistic"),
    )
    parser.add_argument("--l2-strength", type=float, default=DEFAULT_L2_STRENGTH)
    parser.add_argument(
        "--trade-probability-threshold", type=float, default=DEFAULT_TRADE_THRESHOLD
    )
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=0.01)
    parser.add_argument("--batch-size", type=int, default=4096)
    args = parser.parse_args(argv)
    try:
        manifest_path = run_generation2_entry_baseline(
            dataset=args.dataset,
            output_root=args.output_root,
            research_id=args.research_id,
            l2_strength=args.l2_strength,
            trade_probability_threshold=args.trade_probability_threshold,
            epochs=args.epochs,
            learning_rate=args.learning_rate,
            batch_size=args.batch_size,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"generation-two entry baseline failed safely: {exc}", file=sys.stderr)
        return 2
    print("generation-two tick-accurate entry baseline")
    for fold in FOLDS:
        for candidate_id in report["candidate_ids"]:
            item = report["folds"][fold][candidate_id]
            metrics = item["validation"]
            references = item["references"]
            print(
                f"{fold} candidate={candidate_id} train={item['train_rows']} "
                f"validation={item['validation_rows']} coverage={metrics['trade_coverage']} "
                f"accuracy={metrics['accuracy']} utility={metrics['utility_mean_ticks_per_row']} "
                f"always_long={references['ALWAYS_LONG_mean_ticks_per_row']} "
                f"always_short={references['ALWAYS_SHORT_mean_ticks_per_row']}"
            )
    summary = report["promotion_summary"]
    print(f"promotion={summary['status']} reason={summary['reason']}")
    print("holdout opened=False orders=False")
    print(f"wrote generation-two entry artifact {manifest_path.parent}")
    return 0


def _load_entry_matrices(
    path: Path,
    *,
    feature_values: Mapping[str, np.ndarray],
    candidate_ids: tuple[str, ...],
) -> tuple[dict[tuple[str, str, str], EntryMatrix], Counter[str]]:
    buckets = {
        (fold, candidate, role): _empty_bucket()
        for fold in FOLDS
        for candidate in candidate_ids
        for role in ("TRAIN", "VALIDATION")
    }
    counts: Counter[str] = Counter()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            candidate = str(row["candidate_id"])
            if candidate not in candidate_ids:
                raise ValueError(f"unknown generation-two barrier candidate: {candidate}")
            checkpoint = str(row["feature_checkpoint_time"])
            features = feature_values.get(checkpoint)
            if features is None:
                counts["rows_skipped_missing_ok_feature"] += 1
                continue
            long_ticks = _side_ticks(row, "long")
            short_ticks = _side_ticks(row, "short")
            if long_ticks is None or short_ticks is None:
                counts["rows_skipped_censored_side"] += 1
                continue
            action = _target_action(str(row["best_action"]), long_ticks, short_ticks)
            roles = row.get("fold_roles")
            if not isinstance(roles, Mapping):
                raise ValueError("generation-two barrier row has no fold roles")
            for fold in FOLDS:
                role = str(roles.get(fold))
                if role == "EXCLUDED":
                    continue
                if role not in {"TRAIN", "VALIDATION"}:
                    raise ValueError(f"unknown entry fold role: {role}")
                bucket = buckets[(fold, candidate, role)]
                bucket["values"].append(features)
                bucket["targets"].append(ACTION_INDEX[action])
                bucket["long_ticks"].append(long_ticks)
                bucket["short_ticks"].append(short_ticks)
                bucket["months"].append(checkpoint[:7])
                counts[f"{fold}:{candidate}:{role}"] += 1
            counts["source_rows_read"] += 1
    return {key: _matrix(value, key) for key, value in buckets.items()}, counts


def _target_action(best_action: str, long_ticks: float, short_ticks: float) -> str:
    expected = (
        "NO_TRADE"
        if long_ticks <= 0 and short_ticks <= 0
        else "LONG" if long_ticks >= short_ticks else "SHORT"
    )
    stored = {
        "GOOD_LONG": "LONG",
        "GOOD_SHORT": "SHORT",
        "NO_EDGE": "NO_TRADE",
    }.get(best_action)
    if stored != expected:
        raise ValueError("stored barrier best action disagrees with executable utility")
    return expected


def _side_ticks(row: Mapping[str, Any], side: str) -> float | None:
    value = row.get(side)
    if not isinstance(value, Mapping) or value.get("net_ticks") is None:
        return None
    parsed = float(value["net_ticks"])
    return parsed if np.isfinite(parsed) else None


def _empty_bucket() -> dict[str, list[Any]]:
    return {
        name: []
        for name in ("values", "targets", "long_ticks", "short_ticks", "months")
    }


def _matrix(bucket: Mapping[str, list[Any]], key: tuple[str, str, str]) -> EntryMatrix:
    values = np.asarray(bucket["values"], dtype=np.float64)
    if not len(values) or not np.all(np.isfinite(values)):
        raise ValueError(f"entry matrix is empty or non-finite: {key}")
    return EntryMatrix(
        values=values,
        targets=np.asarray(bucket["targets"], dtype=np.int8),
        long_ticks=np.asarray(bucket["long_ticks"], dtype=np.float64),
        short_ticks=np.asarray(bucket["short_ticks"], dtype=np.float64),
        months=np.asarray(bucket["months"]),
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
