"""Audit month-to-month stability of the rejected two-sided development branch."""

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

from trading_app.data_storage.two_sided_stability_artifacts import (
    write_two_sided_stability_artifact,
)
from trading_app.research.two_sided_stability import (
    StabilityAuditConfig,
    audit_two_sided_stability,
)
from trading_app.services.two_sided_linear_baseline import (
    _read_json,
    _sha256,
    _validate_dataset,
)


def run_two_sided_stability_audit(
    *,
    dataset: Path,
    linear_artifact: Path,
    boosted_artifact: Path,
    output_root: Path,
    audit_id: str,
    reference_month: str | None = None,
) -> Path:
    """Measure development drift without training, selecting, or opening holdout data."""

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
    triggering_results = {
        "linear": _validate_failed_model_reference(
            linear_artifact,
            expected_source="xauusd_two_sided_linear_baseline",
            dataset_manifest_sha256=dataset_manifest_sha256,
        ),
        "boosted": _validate_failed_model_reference(
            boosted_artifact,
            expected_source="xauusd_two_sided_boosted_baseline",
            dataset_manifest_sha256=dataset_manifest_sha256,
        ),
    }
    horizons = tuple(int(value) for value in request["forecast_horizons_minutes"])
    values, months, targets, row_summary = _load_development_rows(
        row_path,
        feature_names=feature_names,
        horizons=horizons,
        development_start=str(request["development_start"]),
        development_end_exclusive=str(request["development_end_exclusive"]),
        prospective_holdout_start=str(request["prospective_holdout_start"]),
    )
    selected_reference = reference_month or str(request["development_start"])[:7]
    config = StabilityAuditConfig(reference_month=selected_reference)
    audit = audit_two_sided_stability(
        feature_names=feature_names,
        values=values,
        months=months,
        targets=targets,
        horizons=horizons,
        config=config,
    )
    end = datetime.fromisoformat(str(request["development_end_exclusive"]))
    partial_months = [end.strftime("%Y-%m")] if end.day != 1 else []
    flags = {
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "feature_selection_performed": False,
        "candidate_selected": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_two_sided_stability_audit",
        "audit_id": audit_id,
        "dataset_id": manifest["dataset_id"],
        "dataset_manifest_sha256": dataset_manifest_sha256,
        "triggering_rejected_models": triggering_results,
        "config": asdict(config),
        "feature_count": len(feature_names),
        "features": list(feature_names),
        "horizons_minutes": list(horizons),
        "development_start": request["development_start"],
        "development_end_exclusive": request["development_end_exclusive"],
        "prospective_holdout_start": request["prospective_holdout_start"],
        "partial_months": partial_months,
        "data_loading": row_summary,
        **audit,
        "limitations": [
            "DEVELOPMENT_DIAGNOSTIC_ONLY_NOT_MODEL_SELECTION",
            "EARLY_JULY_IS_A_PARTIAL_MONTH",
            "ASSOCIATION_CHANGES_DO_NOT_PROVE_CAUSATION",
            "OVERLAPPING_HORIZON_LABELS_ARE_NOT_PORTFOLIO_PNL",
            "CURRENT_PROSPECTIVE_OUTCOMES_REMAIN_SEALED",
        ],
        **flags,
    }
    artifact_request = {
        "schema_version": 1,
        "source": "xauusd_two_sided_stability_audit",
        "audit_id": audit_id,
        "dataset": str(dataset),
        "dataset_manifest_sha256": dataset_manifest_sha256,
        "dataset_request_sha256": _sha256(request_path),
        "dataset_quality_report_sha256": _sha256(quality_path),
        "forecast_rows_sha256": manifest["files"]["forecast_rows"]["sha256"],
        "linear_artifact": str(linear_artifact),
        "linear_manifest_sha256": triggering_results["linear"]["manifest_sha256"],
        "boosted_artifact": str(boosted_artifact),
        "boosted_manifest_sha256": triggering_results["boosted"]["manifest_sha256"],
        "config": asdict(config),
        "diagnostic_only": True,
        **flags,
    }
    return write_two_sided_stability_artifact(
        output_root=output_root,
        audit_id=audit_id,
        request=artifact_request,
        report=report,
    )


def _load_development_rows(
    path: Path,
    *,
    feature_names: Sequence[str],
    horizons: Sequence[int],
    development_start: str,
    development_end_exclusive: str,
    prospective_holdout_start: str,
) -> tuple[
    np.ndarray,
    np.ndarray,
    dict[tuple[int, str], np.ndarray],
    dict[str, Any],
]:
    start = datetime.fromisoformat(development_start)
    end = datetime.fromisoformat(development_end_exclusive)
    holdout = datetime.fromisoformat(prospective_holdout_start)
    raw_values: list[list[float]] = []
    raw_months: list[str] = []
    raw_targets = {
        (horizon, side): []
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
                raise ValueError("stability source rows are not uniquely chronological")
            if checkpoint < start or checkpoint >= end or checkpoint >= holdout:
                raise ValueError("stability source crosses its declared development boundary")
            previous = checkpoint
            first = first or checkpoint_text
            last = checkpoint_text
            features = row["features"]
            if not isinstance(features, Mapping):
                raise ValueError("stability source feature mapping is missing")
            raw_values.append([_finite(features.get(name), name) for name in feature_names])
            raw_months.append(checkpoint_text[:7])
            for horizon in horizons:
                key = str(horizon)
                raw_targets[(horizon, "LONG")].append(
                    _finite(row["long"]["horizons"][key]["horizon_close_net_ticks"], "LONG target")
                )
                raw_targets[(horizon, "SHORT")].append(
                    _finite(
                        row["short"]["horizons"][key]["horizon_close_net_ticks"],
                        "SHORT target",
                    )
                )
    values = np.asarray(raw_values, dtype=np.float64)
    months = np.asarray(raw_months)
    targets = {
        key: np.asarray(target, dtype=np.float64) for key, target in raw_targets.items()
    }
    return values, months, targets, {
        "rows": len(values),
        "first_checkpoint": first,
        "last_checkpoint": last,
        "month_counts": {
            month: int(np.sum(months == month)) for month in sorted(set(raw_months))
        },
    }


def _validate_failed_model_reference(
    root: Path,
    *,
    expected_source: str,
    dataset_manifest_sha256: str,
) -> dict[str, Any]:
    manifest_path = root / "manifest.json"
    manifest = _read_json(manifest_path)
    if manifest.get("source") != expected_source:
        raise ValueError(f"triggering model has unsupported source: {root}")
    for flag in ("holdout_opened", "prospective_outcomes_opened", "orders_enabled"):
        if manifest.get(flag) is not False:
            raise ValueError(f"triggering model has unsafe flag: {flag}")
    for name, record in manifest["files"].items():
        if _sha256(root / str(record["path"])) != str(record["sha256"]):
            raise ValueError(f"triggering model {name} hash mismatch")
    request = _read_json(root / str(manifest["files"]["request"]["path"]))
    report = _read_json(root / str(manifest["files"]["report"]["path"]))
    if request.get("dataset_manifest_sha256") != dataset_manifest_sha256:
        raise ValueError("triggering model used a different development dataset")
    if report["development_gate"]["status"] != "PROMOTION_NOT_ALLOWED":
        raise ValueError("stability audit requires a rejected triggering model")
    return {
        "id": manifest.get("research_id"),
        "source": expected_source,
        "manifest_sha256": _sha256(manifest_path),
        "development_gate_status": report["development_gate"]["status"],
        "confirmation_utility_mean_ticks_per_row": report["confirmation"]["metrics"][
            "utility_mean_ticks_per_row"
        ],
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
    parser.add_argument("--linear-artifact", type=Path, required=True)
    parser.add_argument("--boosted-artifact", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--reference-month")
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/two_sided_stability"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = run_two_sided_stability_audit(
            dataset=args.dataset,
            linear_artifact=args.linear_artifact,
            boosted_artifact=args.boosted_artifact,
            output_root=args.output_root,
            audit_id=args.audit_id,
            reference_month=args.reference_month,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"two-sided stability audit failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"audited rows={report['data_loading']['rows']} features={report['feature_count']} "
        f"months={report['month_row_counts']} reference={report['reference_month']}"
    )
    for month, summary in report["comparison_summary"].items():
        print(
            f"month={month} severe_feature_shifts={summary['severe_distribution_shift_count']} "
            f"relationship_sign_flip_fraction={summary['relationship_sign_flip_fraction']} "
            f"median_relationship_correlation={summary['median_bin_mean_correlation']}"
        )
    interpretation = report["interpretation"]
    print(
        f"status={interpretation['status']} next={interpretation['next_action']}"
    )
    print("training=False prospective_outcomes=False pnl=False orders=False")
    print(f"wrote two-sided stability audit {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
