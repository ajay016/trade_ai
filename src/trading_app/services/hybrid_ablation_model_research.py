"""Run the locked paired price-only versus hybrid-context development models."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

from trading_app.data_storage.hybrid_ablation_model_artifacts import (
    binding_hash,
    load_or_write_work_unit,
    write_hybrid_ablation_model_artifact,
)
from trading_app.data_storage.hybrid_ablation_protocols import (
    load_hybrid_ablation_protocol,
)
from trading_app.data_storage.hybrid_ablation_targets import (
    iter_verified_hybrid_ablation_targets,
    load_hybrid_ablation_target_dataset,
)
from trading_app.data_storage.hybrid_features import (
    iter_verified_paired_hybrid_rows,
    load_paired_hybrid_feature_dataset,
)
from trading_app.research.calibrated_path_forecast import (
    fit_calibrated_binary_candidates,
    fit_calibrated_regression,
)
from trading_app.research.hybrid_ablation_models import (
    paired_binary_checks,
    paired_regression_checks,
    summarize_branch,
    summarize_side_horizon,
)

_TRAIN = np.int8(1)
_VALIDATION = np.int8(2)
_EXCLUDED = np.int8(0)
_ROLE_CODES = {"TRAIN": _TRAIN, "VALIDATION": _VALIDATION, "EXCLUDED": _EXCLUDED}
_BINARY_FIELDS = {
    "POSITIVE_ENDPOINT": "positive_endpoint",
    "MEANINGFUL_FAVORABLE_PATH": "meaningful_favorable_path",
}
_REGRESSION_FIELDS = {
    "ENDPOINT_NET": "endpoint_net_normalized",
    "MFE": "mfe_normalized",
    "MAE": "mae_normalized",
}


@dataclass(frozen=True, slots=True)
class LoadedPairedAblationData:
    """One paired matrix plus shared roles and targets for both arms."""

    values: NDArray[np.float32]
    timestamp_minutes: NDArray[np.int64]
    roles: Mapping[tuple[str, int], NDArray[np.int8]]
    binary_targets: Mapping[tuple[str, int, str], NDArray[np.int8]]
    regression_targets: Mapping[tuple[str, int, str], NDArray[np.float32]]
    control_feature_count: int
    feature_names: tuple[str, ...]
    missing_counts: Mapping[str, int]

    @property
    def row_count(self) -> int:
        return len(self.values)

    def arm_values(self, arm: str) -> NDArray[np.float32]:
        if arm == "control":
            return self.values[:, : self.control_feature_count]
        if arm == "treatment":
            return self.values
        raise ValueError(f"unsupported hybrid ablation arm: {arm}")


def run_hybrid_ablation_model_research(
    *,
    protocol_path: Path,
    feature_dataset: Path,
    target_dataset: Path,
    research_id: str,
    output_root: Path = Path("data/models/xauusd/hybrid_ablation"),
    progress: Callable[[str], None] | None = None,
) -> Path:
    """Fit all frozen development units and evaluate treatment versus control."""

    if (output_root / research_id).exists():
        raise FileExistsError(
            f"hybrid ablation model artifact already exists: {output_root / research_id}"
        )
    notify = progress or (lambda _message: None)
    protocol_root = _root(protocol_path)
    feature_root = _root(feature_dataset)
    target_root = _root(target_dataset)
    protocol = load_hybrid_ablation_protocol(protocol_root)
    feature_manifest = load_paired_hybrid_feature_dataset(feature_root)
    target_manifest = load_hybrid_ablation_target_dataset(target_root)
    target_request = _load(target_root / "request.json")
    target_quality = _load(target_root / "quality_report.json")
    binding = _validate_bindings(
        protocol=protocol,
        protocol_root=protocol_root,
        feature_manifest=feature_manifest,
        feature_root=feature_root,
        target_manifest=target_manifest,
        target_request=target_request,
        target_quality=target_quality,
        target_root=target_root,
    )
    data = load_paired_ablation_data(
        feature_rows=iter_verified_paired_hybrid_rows(feature_root),
        target_rows=iter_verified_hybrid_ablation_targets(target_root),
        expected_rows=int(target_manifest["row_count"]),
        protocol=protocol,
    )
    notify(
        f"loaded paired development rows={data.row_count} "
        f"control_features={data.control_feature_count} "
        f"treatment_features={len(data.feature_names)}"
    )

    binding_sha256 = binding_hash(binding)
    work_root = output_root / ".work" / research_id
    groups = _fit_all_groups(
        protocol=protocol,
        data=data,
        work_root=work_root,
        binding_sha256=binding_sha256,
        notify=notify,
    )
    branch = summarize_branch(groups)
    flags = {
        "development_outcomes_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        # Weighting variants are selected inside TRAIN, but no deployable or
        # trading model is selected by this development ablation.
        "model_selected": False,
        "pnl_calculated": False,
        "trade_plan_created": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    status = (
        "HYBRID_CONTEXT_ABLATION_PASSED_DEVELOPMENT_GATES"
        if branch["status"] == "PASS"
        else "HYBRID_CONTEXT_ABLATION_REJECTED_ON_DEVELOPMENT"
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_paired_hybrid_ablation_model_research",
        "research_id": research_id,
        **binding,
        "binding_sha256": binding_sha256,
        "resumable_work_root": str(work_root),
        "development_models_persisted": False,
        "validation_used_for_weighting_selection": False,
        "threshold_rescue_performed": False,
        **flags,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_paired_hybrid_ablation_model_research",
        "research_id": research_id,
        "status": status,
        "dataset_rows": data.row_count,
        "control_feature_count": data.control_feature_count,
        "treatment_feature_count": len(data.feature_names),
        "missing_value_counts": dict(data.missing_counts),
        "groups": groups,
        "branch_summary": branch,
        "interpretation": {
            "what_a_pass_means": protocol["interpretation"]["what_a_pass_means"],
            "what_a_pass_does_not_mean": protocol["interpretation"][
                "what_a_pass_does_not_mean"
            ],
            "next_action": (
                protocol["interpretation"]["next_if_pass"]
                if branch["status"] == "PASS"
                else protocol["interpretation"]["next_if_fail"]
            ),
        },
        "development_models_persisted": False,
        **flags,
    }
    return write_hybrid_ablation_model_artifact(
        output_root=output_root,
        research_id=research_id,
        request=request,
        report=report,
    )


def load_paired_ablation_data(
    *,
    feature_rows: Iterator[Mapping[str, Any]],
    target_rows: Iterator[Mapping[str, Any]],
    expected_rows: int,
    protocol: Mapping[str, Any],
) -> LoadedPairedAblationData:
    """Merge hash-verified paired features and targets by exact checkpoint."""

    arms = protocol["experiment_arms"]
    control_names = tuple(str(value) for value in arms["control"]["features"])
    treatment_names = tuple(str(value) for value in arms["treatment"]["features"])
    added_names = tuple(str(value) for value in arms["treatment"]["added_features"])
    if treatment_names != control_names + added_names:
        raise ValueError("hybrid ablation treatment is not control plus context")
    folds = tuple(str(value["fold_id"]) for value in protocol["chronology"]["folds"])
    horizons = tuple(int(value) for value in protocol["target_contract"]["horizons_minutes"])
    sides = tuple(str(value) for value in protocol["target_contract"]["sides"])
    binary_names = tuple(protocol["target_contract"]["binary"])
    regression_names = tuple(protocol["target_contract"]["regression"])

    values = np.empty((expected_rows, len(treatment_names)), dtype=np.float32)
    timestamps = np.empty(expected_rows, dtype=np.int64)
    roles = {
        (fold, horizon): np.full(expected_rows, _EXCLUDED, dtype=np.int8)
        for fold in folds
        for horizon in horizons
    }
    binary = {
        (side, horizon, target): np.full(expected_rows, -1, dtype=np.int8)
        for side in sides
        for horizon in horizons
        for target in binary_names
    }
    regression = {
        (side, horizon, target): np.full(expected_rows, np.nan, dtype=np.float32)
        for side in sides
        for horizon in horizons
        for target in regression_names
    }
    missing = np.zeros(len(treatment_names), dtype=np.int64)
    feature_iterator = iter(feature_rows)
    feature = next(feature_iterator, None)
    previous_target: int | None = None
    written = 0
    for target_row in target_rows:
        if written >= expected_rows:
            raise ValueError("hybrid target stream exceeds its manifest row count")
        target_minute = _epoch_minute(target_row["checkpoint_time"])
        if previous_target is not None and target_minute <= previous_target:
            raise ValueError("hybrid target rows are not strictly chronological")
        previous_target = target_minute
        while feature is not None and _epoch_minute(feature["checkpoint_time"]) < target_minute:
            feature = next(feature_iterator, None)
        if feature is None or _epoch_minute(feature["checkpoint_time"]) != target_minute:
            raise ValueError("shared target checkpoint is missing from paired features")
        if feature.get("base_quality_state") != "OK":
            raise ValueError("target row joined to a non-OK base feature checkpoint")
        control = _mapping(feature["control_features"], "control features")
        context = _mapping(feature["hybrid_context_features"], "context features")
        vector = [_numeric_or_nan(control.get(name), name) for name in control_names]
        vector.extend(_numeric_or_nan(context.get(name), name) for name in added_names)
        row_values = np.asarray(vector, dtype=np.float32)
        if np.any(np.isinf(row_values)):
            raise ValueError("hybrid feature row contains infinity")
        values[written] = row_values
        missing += np.isnan(row_values)
        timestamps[written] = target_minute
        for horizon in horizons:
            outcome = _mapping(target_row["horizons"][str(horizon)], "horizon target")
            if outcome.get("quality_state") != "OK":
                continue
            for fold, role in _mapping(outcome["fold_roles"], "fold roles").items():
                if fold not in folds or str(role) not in _ROLE_CODES:
                    raise ValueError("hybrid target contains an invalid fold role")
                roles[(str(fold), horizon)][written] = _ROLE_CODES[str(role)]
            for side in sides:
                side_row = _mapping(outcome[side.lower()], f"{side} target")
                for target_name, field in _BINARY_FIELDS.items():
                    binary[(side, horizon, target_name)][written] = int(bool(side_row[field]))
                for target_name, field in _REGRESSION_FIELDS.items():
                    regression[(side, horizon, target_name)][written] = _finite(
                        side_row[field], field
                    )
        written += 1
        feature = next(feature_iterator, None)
    if written != expected_rows:
        raise ValueError("hybrid target stream row count differs from its manifest")
    return LoadedPairedAblationData(
        values=values,
        timestamp_minutes=timestamps,
        roles=roles,
        binary_targets=binary,
        regression_targets=regression,
        control_feature_count=len(control_names),
        feature_names=treatment_names,
        missing_counts={
            name: int(count) for name, count in zip(treatment_names, missing, strict=True)
        },
    )


def _fit_all_groups(
    *,
    protocol: Mapping[str, Any],
    data: LoadedPairedAblationData,
    work_root: Path,
    binding_sha256: str,
    notify: Callable[[str], None],
) -> dict[str, Any]:
    sides = tuple(str(value) for value in protocol["target_contract"]["sides"])
    horizons = tuple(int(value) for value in protocol["target_contract"]["horizons_minutes"])
    folds = tuple(str(value["fold_id"]) for value in protocol["chronology"]["folds"])
    fit_fraction = float(protocol["chronology"]["nested_rank_fit_fraction_of_train"])
    model_config = protocol["model_contract"]
    absolute_binary = protocol["gates"]["binary_fold_absolute"]
    paired_binary = protocol["gates"]["binary_fold_paired_improvement"]
    absolute_regression = protocol["gates"]["regression_fold_absolute"]
    paired_regression = protocol["gates"]["regression_fold_paired_improvement"]
    package_gate = protocol["gates"]["side_horizon_package"]
    groups: dict[str, Any] = {}
    completed = 0
    total = len(sides) * len(horizons) * len(folds) * 2 * (
        len(_BINARY_FIELDS) + len(_REGRESSION_FIELDS)
    )
    for side in sides:
        for horizon in horizons:
            group_id = f"{side.lower()}_{horizon}m"
            fold_reports: dict[str, Any] = {}
            for fold in folds:
                role = data.roles[(fold, horizon)]
                fit_mask, calibration_mask, validation_mask, split = _nested_masks(
                    data.timestamp_minutes,
                    role,
                    horizon_minutes=horizon,
                    fit_fraction=fit_fraction,
                )
                arm_reports: dict[str, Any] = {}
                for arm in ("control", "treatment"):
                    arm_values = data.arm_values(arm)
                    binary_reports: dict[str, Any] = {}
                    regression_reports: dict[str, Any] = {}
                    for target_name in _BINARY_FIELDS:
                        unit = f"{arm}-{fold}-{side.lower()}-{horizon}m-{target_name.lower()}"
                        cached = load_or_write_work_unit(
                            work_root=work_root,
                            unit_id=unit,
                            binding_sha256=binding_sha256,
                            report=None,
                        )
                        if cached is None:
                            target = data.binary_targets[(side, horizon, target_name)]
                            cached, _ = fit_calibrated_binary_candidates(
                                fit_values=arm_values[fit_mask],
                                fit_target=target[fit_mask],
                                calibration_values=arm_values[calibration_mask],
                                calibration_target=target[calibration_mask],
                                validation_values=arm_values[validation_mask],
                                validation_target=target[validation_mask],
                                full_train_target=target[role == _TRAIN],
                                ranker_config=model_config,
                                gates=absolute_binary,
                            )
                            load_or_write_work_unit(
                                work_root=work_root,
                                unit_id=unit,
                                binding_sha256=binding_sha256,
                                report=cached,
                            )
                            action = "fitted"
                        else:
                            action = "resumed"
                        binary_reports[target_name] = cached
                        completed += 1
                        notify(f"[{completed}/{total}] {action} {unit} status={cached['status']}")
                    for target_name in _REGRESSION_FIELDS:
                        unit = f"{arm}-{fold}-{side.lower()}-{horizon}m-{target_name.lower()}"
                        cached = load_or_write_work_unit(
                            work_root=work_root,
                            unit_id=unit,
                            binding_sha256=binding_sha256,
                            report=None,
                        )
                        if cached is None:
                            target = data.regression_targets[(side, horizon, target_name)]
                            cached, _ = fit_calibrated_regression(
                                fit_values=arm_values[fit_mask],
                                fit_target=target[fit_mask],
                                calibration_values=arm_values[calibration_mask],
                                calibration_target=target[calibration_mask],
                                validation_values=arm_values[validation_mask],
                                validation_target=target[validation_mask],
                                full_train_target=target[role == _TRAIN],
                                model_config=model_config,
                                gates=absolute_regression,
                            )
                            load_or_write_work_unit(
                                work_root=work_root,
                                unit_id=unit,
                                binding_sha256=binding_sha256,
                                report=cached,
                            )
                            action = "fitted"
                        else:
                            action = "resumed"
                        regression_reports[target_name] = cached
                        completed += 1
                        notify(f"[{completed}/{total}] {action} {unit} status={cached['status']}")
                    arm_reports[arm] = {
                        "binary_targets": binary_reports,
                        "regression_targets": regression_reports,
                    }
                binary_comparisons = {
                    target_name: paired_binary_checks(
                        control_report=arm_reports["control"]["binary_targets"][target_name],
                        treatment_report=arm_reports["treatment"]["binary_targets"][target_name],
                        gates=paired_binary,
                    )
                    for target_name in _BINARY_FIELDS
                }
                regression_comparisons = {
                    target_name: paired_regression_checks(
                        control_report=arm_reports["control"]["regression_targets"][target_name],
                        treatment_report=arm_reports["treatment"]["regression_targets"][target_name],
                        gates=paired_regression,
                    )
                    for target_name in _REGRESSION_FIELDS
                }
                passed = all(
                    value["status"] == "PASS"
                    for collection in (binary_comparisons, regression_comparisons)
                    for value in collection.values()
                )
                fold_reports[fold] = {
                    "rows": split["rows"],
                    "nested_calibration_start": split["calibration_start"],
                    "arms": arm_reports,
                    "paired_binary_targets": binary_comparisons,
                    "paired_regression_targets": regression_comparisons,
                    "status": "PASS" if passed else "REJECT",
                }
            groups[group_id] = {
                "side": side,
                "horizon_minutes": horizon,
                "folds": fold_reports,
                "package_summary": summarize_side_horizon(
                    fold_reports=fold_reports,
                    minimum_passing_folds=int(
                        package_gate["minimum_passing_folds_out_of_5"]
                    ),
                ),
            }
            notify(
                f"completed {group_id} "
                f"status={groups[group_id]['package_summary']['status']}"
            )
    return groups


def _nested_masks(
    timestamps: NDArray[np.int64],
    roles: NDArray[np.int8],
    *,
    horizon_minutes: int,
    fit_fraction: float,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_], dict[str, Any]]:
    train_positions = np.flatnonzero(roles == _TRAIN)
    if len(train_positions) < 20:
        raise ValueError("hybrid ablation fold has too few TRAIN rows")
    split_index = int(len(train_positions) * fit_fraction)
    if split_index <= 0 or split_index >= len(train_positions):
        raise ValueError("hybrid ablation nested split is empty")
    calibration_start = int(timestamps[train_positions[split_index]])
    fit = (roles == _TRAIN) & (timestamps + horizon_minutes <= calibration_start)
    calibration = (roles == _TRAIN) & (timestamps >= calibration_start)
    validation = roles == _VALIDATION
    purged = int(np.sum((roles == _TRAIN) & ~fit & ~calibration))
    counts = {
        "rank_fit": int(np.sum(fit)),
        "later_train_calibration": int(np.sum(calibration)),
        "outer_validation": int(np.sum(validation)),
        "purged_at_nested_boundary": purged,
    }
    if min(counts["rank_fit"], counts["later_train_calibration"], counts["outer_validation"]) <= 0:
        raise ValueError("hybrid ablation nested chronology produced an empty split")
    return fit, calibration, validation, {
        "calibration_start": datetime.fromtimestamp(
            calibration_start * 60, tz=UTC
        ).isoformat(),
        "rows": counts,
    }


def _validate_bindings(
    *,
    protocol: Mapping[str, Any],
    protocol_root: Path,
    feature_manifest: Mapping[str, Any],
    feature_root: Path,
    target_manifest: Mapping[str, Any],
    target_request: Mapping[str, Any],
    target_quality: Mapping[str, Any],
    target_root: Path,
) -> dict[str, Any]:
    expected = protocol["feature_source"]
    if feature_root.resolve() != Path(str(expected["dataset"])).resolve():
        raise ValueError("hybrid model feature source differs from locked protocol")
    feature_hash = _sha256(feature_root / "manifest.json")
    if feature_hash != expected["manifest_sha256"]:
        raise ValueError("hybrid model feature manifest changed")
    if target_quality.get("status") != "PAIRED_M1_TARGET_QUALITY_PASSED_MODEL_FIT_ALLOWED":
        raise ValueError("hybrid target quality does not authorize model fitting")
    if target_quality.get("branch_has_pretraining_support") is not True:
        raise ValueError("hybrid target branch lacks pretraining support")
    if target_request.get("protocol_sha256") != protocol["protocol_sha256"]:
        raise ValueError("hybrid target protocol binding changed")
    if target_request.get("feature_manifest_sha256") != feature_hash:
        raise ValueError("hybrid target feature binding changed")
    if target_manifest.get("ml_training_performed") is not False:
        raise ValueError("hybrid target source unexpectedly trained a model")
    return {
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "feature_dataset": str(feature_root),
        "feature_manifest_sha256": feature_hash,
        "feature_rows_sha256": feature_manifest["files"]["features"]["sha256"],
        "target_dataset": str(target_root),
        "target_manifest_sha256": _sha256(target_root / "manifest.json"),
        "target_rows_sha256": target_manifest["files"]["targets"]["sha256"],
        "same_checkpoint_rows": True,
        "same_targets": True,
        "same_folds": True,
        "same_model_budget": True,
        "same_random_seed": True,
    }


def _epoch_minute(value: object) -> int:
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("hybrid ablation timestamp must be timezone-aware")
    return int(parsed.timestamp() // 60)


def _numeric_or_nan(value: object, label: str) -> float:
    if value is None:
        return float("nan")
    return _finite(value, label)


def _finite(value: object, label: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} is not numeric") from error
    if not np.isfinite(parsed):
        raise ValueError(f"{label} is not finite")
    return parsed


def _mapping(value: object, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} is not a mapping")
    return value


def _root(path: Path) -> Path:
    return path.parent if path.name == "manifest.json" else path


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--targets", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/hybrid_ablation"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = run_hybrid_ablation_model_research(
            protocol_path=args.protocol,
            feature_dataset=args.features,
            target_dataset=args.targets,
            research_id=args.research_id,
            output_root=args.output_root,
            progress=lambda message: print(message, flush=True),
        )
        report = _load(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid ablation model research failed safely: {error}", file=sys.stderr)
        return 2
    branch = report["branch_summary"]
    print(f"status={report['status']}")
    print(f"passed_long_packages={branch['passed_long_packages']}")
    print(f"passed_short_packages={branch['passed_short_packages']}")
    print(
        "test=False holdout=False prospective=False model_selected=False "
        "pnl=False shadow=False orders=False"
    )
    print(f"wrote paired hybrid ablation {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
