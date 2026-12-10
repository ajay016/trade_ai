"""Audit scale and path sensitivity of two-sided XAUUSD development targets."""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from trading_app.data_storage.two_sided_target_audit_artifacts import (
    write_two_sided_target_audit_artifact,
)
from trading_app.research.two_sided_target_formulation import (
    TargetAuditConfig,
    TargetSeries,
    audit_target_formulations,
)
from trading_app.services.two_sided_linear_baseline import (
    _read_json,
    _sha256,
    _validate_dataset,
)

_VOLATILITY_SCALE_FEATURES = {
    15: "m15_range_ticks",
    60: "h1_range_ticks",
    240: "h4_range_ticks",
}


def run_two_sided_target_formulation_audit(
    *,
    dataset: Path,
    stability_artifact: Path,
    output_root: Path,
    audit_id: str,
) -> Path:
    """Inspect existing labels without training or selecting a replacement target."""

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
    dataset_manifest_sha256 = _sha256(manifest_path)
    stability_reference = _validate_stability_reference(
        stability_artifact,
        dataset_manifest_sha256=dataset_manifest_sha256,
    )
    horizons = tuple(int(value) for value in request["forecast_horizons_minutes"])
    if set(horizons) != set(_VOLATILITY_SCALE_FEATURES):
        raise ValueError("target audit has no declared volatility scale for a horizon")
    stop_multipliers = tuple(float(value) for value in request["stop_range_multipliers"])
    months, series, loading = _load_target_rows(
        row_path,
        feature_names=feature_names,
        horizons=horizons,
        stop_multipliers=stop_multipliers,
        development_start=str(request["development_start"]),
        development_end_exclusive=str(request["development_end_exclusive"]),
        prospective_holdout_start=str(request["prospective_holdout_start"]),
    )
    end = datetime.fromisoformat(str(request["development_end_exclusive"]))
    partial_months = (end.strftime("%Y-%m"),) if end.day != 1 else ()
    ordered_months = tuple(sorted(set(months.tolist())))
    complete_months = tuple(
        month for month in ordered_months if month not in partial_months
    )
    config = TargetAuditConfig(
        complete_months=complete_months,
        partial_months=partial_months,
    )
    audit = audit_target_formulations(
        months=months,
        series=series,
        horizons=horizons,
        stop_multipliers=stop_multipliers,
        config=config,
    )
    flags = {
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "feature_selection_performed": False,
        "target_selection_performed": False,
        "target_approved": False,
        "candidate_selected": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_two_sided_target_formulation_audit",
        "audit_id": audit_id,
        "dataset_id": manifest["dataset_id"],
        "dataset_manifest_sha256": dataset_manifest_sha256,
        "stability_reference": stability_reference,
        "config": asdict(config),
        "volatility_scale_features": {
            str(key): value for key, value in _VOLATILITY_SCALE_FEATURES.items()
        },
        "volatility_scale_floor": "MAX(PRE_ENTRY_RANGE,ROUND_TRIP_COST,1_TICK)",
        "horizons_minutes": list(horizons),
        "stop_range_multipliers": list(stop_multipliers),
        "development_start": request["development_start"],
        "development_end_exclusive": request["development_end_exclusive"],
        "prospective_holdout_start": request["prospective_holdout_start"],
        "data_loading": loading,
        **audit,
        "limitations": [
            "DEVELOPMENT_DIAGNOSTIC_ONLY_NOT_TARGET_SELECTION",
            "MFE_BEST_EXIT_AND_STOP_PATHS_ARE_HINDSIGHT_DIAGNOSTICS",
            "VOLATILITY_NORMALIZATION_DOES_NOT_CREATE_PREDICTABILITY",
            "EARLY_JULY_IS_REPORTED_BUT_EXCLUDED_FROM_STABILITY_CONCLUSION",
            "OVERLAPPING_HORIZON_LABELS_ARE_NOT_PORTFOLIO_PNL",
            "CURRENT_PROSPECTIVE_OUTCOMES_REMAIN_SEALED",
        ],
        **flags,
    }
    artifact_request = {
        "schema_version": 1,
        "source": "xauusd_two_sided_target_formulation_audit",
        "audit_id": audit_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": dataset_manifest_sha256,
        "dataset_request_sha256": _sha256(request_path),
        "dataset_quality_report_sha256": _sha256(quality_path),
        "forecast_rows_sha256": manifest["files"]["forecast_rows"]["sha256"],
        "stability_artifact": str(stability_artifact),
        "stability_manifest_sha256": stability_reference["manifest_sha256"],
        "config": asdict(config),
        "volatility_scale_features": {
            str(key): value for key, value in _VOLATILITY_SCALE_FEATURES.items()
        },
        "diagnostic_only": True,
        **flags,
    }
    return write_two_sided_target_audit_artifact(
        output_root=output_root,
        audit_id=audit_id,
        request=artifact_request,
        report=report,
    )


def _load_target_rows(
    path: Path,
    *,
    feature_names: Sequence[str],
    horizons: Sequence[int],
    stop_multipliers: Sequence[float],
    development_start: str,
    development_end_exclusive: str,
    prospective_holdout_start: str,
) -> tuple[np.ndarray, dict[tuple[int, str], TargetSeries], dict[str, Any]]:
    required_scale_features = {
        _VOLATILITY_SCALE_FEATURES[horizon] for horizon in horizons
    }
    if not required_scale_features.issubset(set(feature_names)):
        raise ValueError("target audit volatility-scale feature is missing")
    start = datetime.fromisoformat(development_start)
    end = datetime.fromisoformat(development_end_exclusive)
    holdout = datetime.fromisoformat(prospective_holdout_start)
    months: list[str] = []
    raw: dict[tuple[int, str], dict[str, Any]] = {
        (horizon, side): {
            "close": [],
            "best": [],
            "mfe": [],
            "mae": [],
            "cost": [],
            "scale": [],
            "stop_distance": {multiplier: [] for multiplier in stop_multipliers},
            "stop_touched": {multiplier: [] for multiplier in stop_multipliers},
        }
        for horizon in horizons
        for side in ("LONG", "SHORT")
    }
    previous: datetime | None = None
    first: str | None = None
    last: str | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint_text = str(row["checkpoint_time"])
            checkpoint = datetime.fromisoformat(checkpoint_text)
            if previous is not None and checkpoint <= previous:
                raise ValueError("target audit source rows are not uniquely chronological")
            if checkpoint < start or checkpoint >= end or checkpoint >= holdout:
                raise ValueError("target audit source crosses its development boundary")
            previous = checkpoint
            first = first or checkpoint_text
            last = checkpoint_text
            months.append(checkpoint_text[:7])
            features = row["features"]
            if not isinstance(features, Mapping):
                raise ValueError("target audit feature mapping is missing")
            cost = _finite(row["estimated_round_trip_cost_ticks"], "round-trip cost")
            for horizon in horizons:
                scale_feature = _VOLATILITY_SCALE_FEATURES[horizon]
                scale = max(_finite(features.get(scale_feature), scale_feature), cost, 1.0)
                for side, key in (("LONG", "long"), ("SHORT", "short")):
                    label = row[key]["horizons"][str(horizon)]
                    bucket = raw[(horizon, side)]
                    bucket["close"].append(
                        _finite(label["horizon_close_net_ticks"], "close target")
                    )
                    bucket["best"].append(
                        _finite(label["best_exit_net_ticks"], "best-exit target")
                    )
                    bucket["mfe"].append(_finite(label["mfe_ticks"], "MFE target"))
                    bucket["mae"].append(_finite(label["mae_ticks"], "MAE target"))
                    bucket["cost"].append(cost)
                    bucket["scale"].append(scale)
                    paths = label["protective_stop_paths"]
                    if len(paths) != len(stop_multipliers):
                        raise ValueError("target audit stop-path count does not match request")
                    for multiplier, stop_path in zip(stop_multipliers, paths):
                        bucket["stop_distance"][multiplier].append(
                            _finite(stop_path["distance_ticks"], "stop distance")
                        )
                        bucket["stop_touched"][multiplier].append(
                            bool(stop_path["touched"])
                        )
    series = {
        key: TargetSeries(
            close_net_ticks=np.asarray(value["close"], dtype=np.float64),
            best_exit_net_ticks=np.asarray(value["best"], dtype=np.float64),
            mfe_ticks=np.asarray(value["mfe"], dtype=np.float64),
            mae_ticks=np.asarray(value["mae"], dtype=np.float64),
            round_trip_cost_ticks=np.asarray(value["cost"], dtype=np.float64),
            volatility_scale_ticks=np.asarray(value["scale"], dtype=np.float64),
            stop_distance_ticks={
                multiplier: np.asarray(items, dtype=np.float64)
                for multiplier, items in value["stop_distance"].items()
            },
            stop_touched={
                multiplier: np.asarray(items, dtype=np.bool_)
                for multiplier, items in value["stop_touched"].items()
            },
        )
        for key, value in raw.items()
    }
    month_array = np.asarray(months)
    return month_array, series, {
        "rows": len(month_array),
        "first_checkpoint": first,
        "last_checkpoint": last,
        "month_counts": {
            month: int(np.sum(month_array == month))
            for month in sorted(set(months))
        },
    }


def _validate_stability_reference(
    root: Path, *, dataset_manifest_sha256: str
) -> dict[str, Any]:
    manifest_path = root / "manifest.json"
    manifest = _read_json(manifest_path)
    if manifest.get("source") != "xauusd_two_sided_stability_audit":
        raise ValueError("target audit stability reference has an unsupported source")
    for flag in (
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "feature_selection_performed",
        "candidate_selected",
        "pnl_calculated",
        "orders_enabled",
    ):
        if manifest.get(flag) is not False:
            raise ValueError(f"target audit stability reference has unsafe flag: {flag}")
    for name, record in manifest["files"].items():
        if _sha256(root / str(record["path"])) != str(record["sha256"]):
            raise ValueError(f"target audit stability {name} hash mismatch")
    report = _read_json(root / str(manifest["files"]["report"]["path"]))
    if report.get("dataset_manifest_sha256") != dataset_manifest_sha256:
        raise ValueError("target audit stability reference used a different dataset")
    if report["interpretation"]["status"] != (
        "DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED"
    ):
        raise ValueError("target audit requires the declared instability diagnosis")
    return {
        "audit_id": manifest["audit_id"],
        "manifest_sha256": _sha256(manifest_path),
        "status": report["interpretation"]["status"],
    }


def _finite(value: object, name: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} is not numeric") from exc
    if not np.isfinite(result):
        raise ValueError(f"{name} is not finite")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--stability-artifact", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/two_sided_target_formulation"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = run_two_sided_target_formulation_audit(
            dataset=args.dataset,
            stability_artifact=args.stability_artifact,
            output_root=args.output_root,
            audit_id=args.audit_id,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"two-sided target formulation audit failed safely: {exc}", file=sys.stderr)
        return 2
    aggregate = report["aggregate_diagnostics"]
    interpretation = report["interpretation"]
    print(
        f"audited rows={report['data_loading']['rows']} "
        f"complete_months={report['complete_months_used_for_stability']} "
        f"partial_months={report['partial_months_reported_but_excluded_from_stability']}"
    )
    print(
        f"normalization_helped={aggregate['normalization_helped_count']}/"
        f"{aggregate['pair_count']} high_giveback={aggregate['high_giveback_count']}/"
        f"{aggregate['pair_count']} stopped_then_positive="
        f"{aggregate['high_stopped_winner_count']}/{aggregate['pair_count']}"
    )
    print(
        f"status={interpretation['status']} next={interpretation['next_action']}"
    )
    print("training=False target_selection=False prospective=False pnl=False orders=False")
    print(f"wrote two-sided target audit {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
