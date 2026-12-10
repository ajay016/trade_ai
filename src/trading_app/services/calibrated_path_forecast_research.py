"""Fit calibrated LONG/SHORT direction and path forecasts on development only."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

from trading_app.data_storage.calibrated_path_forecast_artifacts import (
    write_calibrated_path_forecast_artifact,
)
from trading_app.data_storage.calibrated_path_forecast_protocols import (
    load_calibrated_path_forecast_protocol,
)
from trading_app.research.calibrated_path_forecast import (
    fit_calibrated_binary_candidates,
    fit_calibrated_regression,
)
from trading_app.research.calibrated_path_forecast_protocol import (
    BINARY_TARGETS,
    HORIZONS,
    REGRESSION_TARGETS,
    SCALE_FIELDS,
    SIDES,
)


@dataclass(frozen=True, slots=True)
class LoadedForecastData:
    """In-memory development rows with targets separated from model inputs."""

    values: NDArray[np.float64]
    timestamp_minutes: NDArray[np.int64]
    roles: Mapping[tuple[str, int], NDArray[np.str_]]
    binary_targets: Mapping[tuple[str, int, str], NDArray[np.int8]]
    regression_targets: Mapping[tuple[str, int, str], NDArray[np.float64]]
    row_count: int


def run_calibrated_path_forecast_research(
    *,
    protocol_path: Path,
    research_id: str,
    output_root: Path = Path("data/models/xauusd/calibrated_path_forecast"),
    progress: Callable[[str], None] | None = None,
) -> Path:
    """Fit the frozen nested-chronology forecast without opening later evidence."""

    notify = progress or (lambda _message: None)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_calibrated_path_forecast_protocol(protocol_root)
    dataset_root = Path(str(protocol["dataset"]))
    row_path = _verified_source(dataset_root, protocol)
    feature_names = tuple(str(value) for value in protocol["feature_names"])
    data = _load_forecast_data(row_path, feature_names=feature_names)
    if data.row_count != int(protocol["source_row_count"]):
        raise ValueError("calibrated path source row count changed")
    notify(
        f"loaded full executable-path development rows={data.row_count} "
        f"features={len(feature_names)}"
    )

    groups: dict[str, Any] = {}
    models: dict[str, Any] = {}
    ranker_config = protocol["ranker"]
    magnitude_config = protocol["magnitude_model"]
    binary_gates = protocol["rejection_gates"]["binary_each_fold"]
    regression_gates = protocol["rejection_gates"]["regression_each_fold"]
    fit_fraction = float(
        protocol["chronology"]["nested_rank_fit_fraction_of_train"]
    )

    for side in SIDES:
        for horizon in HORIZONS:
            group_id = f"{side.lower()}_{horizon}m"
            fold_reports: dict[str, Any] = {}
            for fold in tuple(str(value) for value in protocol["chronology"]["folds"]):
                roles = data.roles[(fold, horizon)]
                fit_mask, calibration_mask, validation_mask, split = _nested_masks(
                    data.timestamp_minutes,
                    roles,
                    horizon_minutes=horizon,
                    fit_fraction=fit_fraction,
                )
                fold_report: dict[str, Any] = {
                    "rows": {
                        "rank_fit": int(np.sum(fit_mask)),
                        "later_train_calibration": int(np.sum(calibration_mask)),
                        "outer_validation": int(np.sum(validation_mask)),
                        "purged_at_nested_boundary": split["purged_rows"],
                    },
                    "nested_calibration_start": split["calibration_start"],
                    "binary_targets": {},
                    "regression_targets": {},
                }
                for target_name in BINARY_TARGETS:
                    target = data.binary_targets[(side, horizon, target_name)]
                    report, model = fit_calibrated_binary_candidates(
                        fit_values=data.values[fit_mask],
                        fit_target=target[fit_mask],
                        calibration_values=data.values[calibration_mask],
                        calibration_target=target[calibration_mask],
                        validation_values=data.values[validation_mask],
                        validation_target=target[validation_mask],
                        full_train_target=target[roles == "TRAIN"],
                        ranker_config=ranker_config,
                        gates=binary_gates,
                    )
                    fold_report["binary_targets"][target_name] = report
                    models[f"{fold}_{group_id}_{target_name}"] = model
                    notify(
                        f"{fold} {group_id} binary={target_name} "
                        f"variant={report['selected_weighting_variant']} "
                        f"status={report['status']}"
                    )
                for target_name in REGRESSION_TARGETS:
                    target = data.regression_targets[(side, horizon, target_name)]
                    report, model = fit_calibrated_regression(
                        fit_values=data.values[fit_mask],
                        fit_target=target[fit_mask],
                        calibration_values=data.values[calibration_mask],
                        calibration_target=target[calibration_mask],
                        validation_values=data.values[validation_mask],
                        validation_target=target[validation_mask],
                        full_train_target=target[roles == "TRAIN"],
                        model_config=magnitude_config,
                        gates=regression_gates,
                    )
                    fold_report["regression_targets"][target_name] = report
                    models[f"{fold}_{group_id}_{target_name}"] = model
                    notify(
                        f"{fold} {group_id} regression={target_name} "
                        f"status={report['status']}"
                    )
                fold_report["status"] = (
                    "PASS"
                    if all(
                        value["status"] == "PASS"
                        for collection in (
                            fold_report["binary_targets"],
                            fold_report["regression_targets"],
                        )
                        for value in collection.values()
                    )
                    else "REJECT"
                )
                fold_reports[fold] = fold_report
            group_status = (
                "PASS"
                if all(value["status"] == "PASS" for value in fold_reports.values())
                else "REJECT"
            )
            groups[group_id] = {
                "side": side,
                "horizon_minutes": horizon,
                "folds": fold_reports,
                "status": group_status,
            }
            notify(f"completed {group_id} status={group_status}")

    eligible_horizons = [
        horizon
        for horizon in HORIZONS
        if groups[f"long_{horizon}m"]["status"] == "PASS"
        and groups[f"short_{horizon}m"]["status"] == "PASS"
    ]
    passed_groups = sum(value["status"] == "PASS" for value in groups.values())
    flags = {
        "development_outcomes_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        "trade_plan_created": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_calibrated_path_forecast_research",
        "research_id": research_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "dataset": str(dataset_root),
        "dataset_manifest_sha256": _sha256(dataset_root / "manifest.json"),
        "forecast_rows_sha256": _sha256(row_path),
        "feature_names": list(feature_names),
        "information_set": protocol.get("information_set", "CONTEXT_ONLY"),
        "validation_used_for_model_or_weighting_selection": False,
        "stop_or_take_profit_selected": False,
        **flags,
    }
    status = (
        "CALIBRATED_PATH_FORECAST_COMPONENTS_PASSED_VALIDATION"
        if eligible_horizons
        else "NO_COMPLETE_TWO_SIDED_CALIBRATED_PATH_FORECAST_PASSED"
    )
    report = {
        "schema_version": 1,
        "source": "xauusd_calibrated_path_forecast_research",
        "research_id": research_id,
        "dataset_rows": data.row_count,
        "feature_count": len(feature_names),
        "information_set": protocol.get("information_set", "CONTEXT_ONLY"),
        "model_group_summary": {
            "total": len(groups),
            "passed": passed_groups,
            "rejected": len(groups) - passed_groups,
        },
        "groups": groups,
        "eligible_two_sided_horizons": eligible_horizons,
        "test_candidate_selected": False,
        "interpretation": {
            "status": status,
            "what_is_proven": (
                "AT_LEAST_ONE_HORIZON_HAS_VALIDATED_LONG_AND_SHORT_FORECAST_COMPONENTS"
                if eligible_horizons
                else "NO_HORIZON_PASSED_ALL_DIRECTION_CALIBRATION_AND_MAGNITUDE_GATES"
            ),
            "what_is_not_proven": "NO_TRADE_PLAN_TEST_GENERALIZATION_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_action": (
                "FREEZE_DETERMINISTIC_CANDIDATE_TRADE_PLAN_PROTOCOL"
                if eligible_horizons
                else "REJECT_THIS_FORECAST_MODEL_FAMILY_OR_REVISE_INFORMATION_SET"
            ),
        },
        **flags,
    }
    return write_calibrated_path_forecast_artifact(
        output_root=output_root,
        research_id=research_id,
        request=request,
        report=report,
        models=models,
        feature_names=feature_names,
    )


def _verified_source(root: Path, protocol: Mapping[str, Any]) -> Path:
    manifest_path = root / "manifest.json"
    request_path = root / "request.json"
    quality_path = root / "quality_report.json"
    if _sha256(manifest_path) != protocol["dataset_manifest_sha256"]:
        raise ValueError("calibrated path dataset manifest changed")
    manifest = _read_json(manifest_path)
    if manifest.get("request_sha256") != protocol["dataset_request_sha256"]:
        raise ValueError("calibrated path dataset request binding changed")
    if (
        manifest.get("quality_report_sha256")
        != protocol["dataset_quality_report_sha256"]
    ):
        raise ValueError("calibrated path dataset quality binding changed")
    for payload in (manifest, _read_json(request_path), _read_json(quality_path)):
        for flag in (
            "holdout_opened",
            "prospective_outcomes_opened",
            "ml_training_performed",
            "pnl_calculated",
            "orders_enabled",
        ):
            if payload.get(flag) is not False:
                raise ValueError(f"unsafe calibrated path source flag: {flag}")
    record = manifest["files"]["forecast_rows"]
    row_path = root / str(record["path"])
    if _sha256(row_path) != record["sha256"]:
        raise ValueError("calibrated path source rows changed")
    return row_path


def _load_forecast_data(
    path: Path, *, feature_names: Sequence[str]
) -> LoadedForecastData:
    values: list[NDArray[np.float64]] = []
    timestamps: list[int] = []
    role_values: dict[tuple[str, int], list[str]] = {
        (fold, horizon): []
        for fold in ("fold_1", "fold_2")
        for horizon in HORIZONS
    }
    binary: dict[tuple[str, int, str], list[int]] = {
        (side, horizon, target): []
        for side in SIDES
        for horizon in HORIZONS
        for target in BINARY_TARGETS
    }
    regression: dict[tuple[str, int, str], list[float]] = {
        (side, horizon, target): []
        for side in SIDES
        for horizon in HORIZONS
        for target in REGRESSION_TARGETS
    }
    previous: int | None = None
    for row in _gzip_rows(path):
        timestamp = _epoch_minute(str(row["checkpoint_time"]))
        if previous is not None and timestamp <= previous:
            raise ValueError("calibrated path rows are not uniquely chronological")
        previous = timestamp
        raw_features = _mapping(row["features"], "forecast features")
        vector = np.asarray(
            [_finite(raw_features.get(name), name) for name in feature_names],
            dtype=np.float64,
        )
        cost = _finite(row["estimated_round_trip_cost_ticks"], "round-trip cost")
        values.append(vector)
        timestamps.append(timestamp)
        for horizon in HORIZONS:
            horizon_key = str(horizon)
            scale_field = SCALE_FIELDS[horizon]
            scale = max(_finite(raw_features.get(scale_field), scale_field), cost, 1.0)
            roles = _mapping(row["fold_roles"][horizon_key], "fold roles")
            for fold in ("fold_1", "fold_2"):
                role = str(roles[fold])
                if role not in {"TRAIN", "VALIDATION", "EXCLUDED"}:
                    raise ValueError("calibrated path row has an invalid fold role")
                role_values[(fold, horizon)].append(role)
            for side in SIDES:
                target = _mapping(
                    row[side.lower()]["horizons"][horizon_key],
                    f"{side} {horizon} target",
                )
                endpoint = _finite(
                    target["horizon_close_net_ticks"], "endpoint net ticks"
                )
                mfe = _finite(target["mfe_ticks"], "MFE ticks")
                mae = _finite(target["mae_ticks"], "MAE ticks")
                binary[(side, horizon, "POSITIVE_ENDPOINT")].append(
                    int(endpoint > 0)
                )
                binary[(side, horizon, "MEANINGFUL_FAVORABLE_PATH")].append(
                    int(mfe >= 2.0 * cost and mfe > mae)
                )
                regression[(side, horizon, "ENDPOINT_NET")].append(endpoint / scale)
                regression[(side, horizon, "MFE")].append(mfe / scale)
                regression[(side, horizon, "MAE")].append(mae / scale)
    matrix = np.asarray(values, dtype=np.float64)
    if matrix.ndim != 2 or not len(matrix) or not np.all(np.isfinite(matrix)):
        raise ValueError("calibrated path feature matrix is empty or non-finite")
    return LoadedForecastData(
        values=matrix,
        timestamp_minutes=np.asarray(timestamps, dtype=np.int64),
        roles={
            key: np.asarray(value, dtype=np.str_)
            for key, value in role_values.items()
        },
        binary_targets={
            key: np.asarray(value, dtype=np.int8) for key, value in binary.items()
        },
        regression_targets={
            key: np.asarray(value, dtype=np.float64)
            for key, value in regression.items()
        },
        row_count=len(matrix),
    )


def _nested_masks(
    timestamp_minutes: NDArray[np.int64],
    roles: NDArray[np.str_],
    *,
    horizon_minutes: int,
    fit_fraction: float,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_], dict[str, Any]]:
    train_positions = np.flatnonzero(roles == "TRAIN")
    if len(train_positions) < 20:
        raise ValueError("calibrated path fold has too few TRAIN rows")
    split_index = int(len(train_positions) * fit_fraction)
    if split_index <= 0 or split_index >= len(train_positions):
        raise ValueError("calibrated path nested split is empty")
    calibration_start = int(timestamp_minutes[train_positions[split_index]])
    fit = (roles == "TRAIN") & (
        timestamp_minutes + int(horizon_minutes) <= calibration_start
    )
    calibration = (roles == "TRAIN") & (timestamp_minutes >= calibration_start)
    validation = roles == "VALIDATION"
    purged = int(
        np.sum(
            (roles == "TRAIN")
            & ~fit
            & ~calibration
        )
    )
    if min(int(np.sum(fit)), int(np.sum(calibration)), int(np.sum(validation))) <= 0:
        raise ValueError("calibrated path nested chronology produced an empty split")
    return fit, calibration, validation, {
        "calibration_start": datetime.fromtimestamp(
            calibration_start * 60, tz=UTC
        ).isoformat(),
        "purged_rows": purged,
    }


def _epoch_minute(value: str) -> int:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("calibrated path timestamp must be timezone-aware")
    return int(parsed.timestamp() // 60)


def _mapping(value: object, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} is not a mapping")
    return value


def _finite(value: object, label: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} is not numeric") from exc
    if not np.isfinite(parsed):
        raise ValueError(f"{label} is not finite")
    return parsed


def _gzip_rows(path: Path) -> Iterable[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/calibrated_path_forecast"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_calibrated_path_forecast_research(
            protocol_path=args.protocol,
            research_id=args.research_id,
            output_root=args.output_root,
            progress=lambda message: print(message, flush=True),
        )
        report = _read_json(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"calibrated path forecast failed safely: {exc}", file=sys.stderr)
        return 2
    summary = report["model_group_summary"]
    print(
        f"forecast groups passed={summary['passed']} rejected={summary['rejected']} "
        f"total={summary['total']}"
    )
    print(f"eligible_two_sided_horizons={report['eligible_two_sided_horizons']}")
    print(f"status={report['interpretation']['status']}")
    print("test=False holdout=False prospective=False pnl=False orders=False")
    print(f"wrote calibrated path forecast {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
