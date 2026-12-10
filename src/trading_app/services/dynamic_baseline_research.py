"""Fit frozen dynamic XAUUSD baselines on TRAIN and score VALIDATION only."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

from trading_app.data_storage.dynamic_baseline_artifacts import (
    write_dynamic_baseline_artifact,
)
from trading_app.data_storage.dynamic_baseline_protocols import (
    load_dynamic_baseline_protocol,
)
from trading_app.research.dynamic_baseline_protocol import PATH_CLASSES, PROBE_SPECS
from trading_app.research.dynamic_baseline_training import (
    ModelGroupRows,
    branch_score,
    fit_and_score_group,
)

_ROLE_INDEX = {"EXCLUDED": 0, "TRAIN": 1, "VALIDATION": 2}
_PATH_INDEX = {name: index for index, name in enumerate(PATH_CLASSES)}


def run_dynamic_baseline_research(
    *,
    protocol_path: Path,
    research_id: str,
    output_root: Path = Path("data/models/xauusd/dynamic_baseline"),
    progress: Callable[[str], None] | None = None,
) -> Path:
    """Train the 20 frozen groups without opening later evidence or trading."""

    notify = progress or (lambda _message: None)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_dynamic_baseline_protocol(protocol_root)
    dataset_root = Path(str(protocol["model_dataset"]))
    manifest, request, report, files = _verified_dataset(dataset_root, protocol)
    context_names = tuple(str(value) for value in protocol["context_feature_names"])
    micro_names = tuple(
        str(value) for value in protocol["microstructure_feature_names"]
    )
    feature_names = (*context_names, *micro_names)
    features = _load_feature_index(
        files["feature_snapshots"], context_names=context_names, micro_names=micro_names
    )
    notify(f"loaded point-in-time feature snapshots={len(features)}")
    entry_groups, entry_geometry = _load_entry_groups(
        files["entry_examples"], features=features, shared_feature_names=feature_names
    )
    notify(
        f"loaded entry examples={manifest['files']['entry_examples']['row_count']}"
    )

    group_reports: dict[str, Any] = {}
    model_arrays: dict[str, NDArray[np.float64]] = {}
    task_lookup = _task_lookup(protocol)
    for group_id in sorted(entry_groups):
        task = task_lookup[group_id]
        result, arrays = fit_and_score_group(
            entry_groups[group_id],
            task=task,
            protocol=protocol,
            progress=lambda message, group=group_id: notify(f"{group} {message}"),
        )
        group_reports[group_id] = result
        _merge_arrays(model_arrays, group_id, arrays)
        notify(f"fitted {group_id} status={result['status']}")

    continuation_group_ids = tuple(
        value["model_group_id"]
        for value in protocol["model_tasks"]["CONTINUATION_PATH"]
    )
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".dynamic-baseline-", dir=output_root) as name:
        partitions, partition_counts = _partition_continuations(
            files["continuation_examples"],
            Path(name),
            continuation_group_ids=continuation_group_ids,
        )
        notify(
            "partitioned continuation examples="
            f"{sum(partition_counts.values())} groups={len(partition_counts)}"
        )
        for group_id in sorted(continuation_group_ids):
            rows = _load_continuation_group(
                partitions[group_id],
                row_count=partition_counts[group_id],
                features=features,
                entry_geometry=entry_geometry,
                shared_feature_names=feature_names,
            )
            result, arrays = fit_and_score_group(
                rows,
                task="CONTINUATION_PATH",
                protocol=protocol,
                progress=lambda message, group=group_id: notify(
                    f"{group} {message}"
                ),
            )
            group_reports[group_id] = result
            _merge_arrays(model_arrays, group_id, arrays)
            notify(f"fitted {group_id} status={result['status']}")
            del rows

    branches, selected = _coherent_branches(protocol, group_reports)
    flags = {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": True,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    request_payload = {
        "schema_version": 1,
        "source": "xauusd_dynamic_baseline_research",
        "research_id": research_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "model_dataset": str(dataset_root),
        "model_dataset_manifest_sha256": _sha256(dataset_root / "manifest.json"),
        "dataset_request_sha256": manifest["request_sha256"],
        "dataset_quality_report_sha256": manifest["quality_report_sha256"],
        "tasks_fitted": {
            key: len(value) for key, value in protocol["model_tasks"].items()
        },
        "test_candidate_selection_uses_validation_only": True,
        "probability_threshold_search_performed": False,
        "future_target_fields_used_as_inputs": False,
        **flags,
    }
    passed_groups = sum(value["status"] == "PASS" for value in group_reports.values())
    report_payload = {
        "schema_version": 1,
        "source": "xauusd_dynamic_baseline_research_report",
        "research_id": research_id,
        "dataset_identity": {
            "dataset_id": manifest["dataset_id"],
            "feature_snapshot_rows": manifest["files"]["feature_snapshots"][
                "row_count"
            ],
            "entry_rows": manifest["files"]["entry_examples"]["row_count"],
            "continuation_rows": manifest["files"]["continuation_examples"][
                "row_count"
            ],
            "source_quality_status": report["interpretation"]["status"],
        },
        "model_group_summary": {
            "total": len(group_reports),
            "passed": passed_groups,
            "rejected": len(group_reports) - passed_groups,
        },
        "model_groups": group_reports,
        "coherent_branches": branches,
        "selected_test_candidate": selected,
        "interpretation": {
            "status": (
                "VALIDATION_CANDIDATE_READY_FOR_SEALED_TEST_PROTOCOL"
                if selected is not None
                else "NO_COHERENT_DYNAMIC_BASELINE_PASSED_VALIDATION"
            ),
            "what_is_proven": (
                "ONE_DEVELOPMENT_BRANCH_PASSED_ALL_PREDECLARED_VALIDATION_GATES"
                if selected is not None
                else "NO_BRANCH_PASSED_ENTRY_PATH_STOP_AND_CONTINUATION_TOGETHER"
            ),
            "what_is_not_proven": "NO_TEST_GENERALIZATION_PROFITABILITY_OR_TRADING_APPROVAL",
            "next_action": (
                "FREEZE_ONE_TIME_TEST_EVALUATION_PROTOCOL"
                if selected is not None
                else "REJECT_THIS_LINEAR_DYNAMIC_BASELINE_AND_REVIEW_INFORMATION_OR_MODEL_FAMILY"
            ),
        },
        **flags,
    }
    return write_dynamic_baseline_artifact(
        output_root=output_root,
        research_id=research_id,
        request=request_payload,
        report=report_payload,
        model_arrays=model_arrays,
    )


def _verified_dataset(
    root: Path, protocol: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Path]]:
    manifest = _read_json(root / "manifest.json")
    request = _read_json(root / "request.json")
    report = _read_json(root / "quality_report.json")
    if manifest.get("source") != "xauusd_dynamic_model_ready_dataset":
        raise ValueError("unexpected dynamic model-ready dataset source")
    if _sha256(root / "manifest.json") != protocol["model_dataset_manifest_sha256"]:
        raise ValueError("model-ready dataset differs from frozen baseline protocol")
    if _sha256(root / "request.json") != manifest["request_sha256"]:
        raise ValueError("model-ready request hash mismatch")
    if _sha256(root / "quality_report.json") != manifest["quality_report_sha256"]:
        raise ValueError("model-ready report hash mismatch")
    for source in (manifest, request, report):
        if source.get("development_outcomes_opened") is not True:
            raise ValueError("model-ready development provenance is invalid")
        for key in (
            "holdout_opened",
            "prospective_outcomes_opened",
            "ml_training_performed",
            "risk_variant_selection_performed",
            "target_approved_for_trading",
            "pnl_calculated",
            "shadow_mode_activated",
            "orders_enabled",
        ):
            if source.get(key) is not False:
                raise ValueError(f"unsafe model-ready source flag: {key}")
    if report.get("interpretation", {}).get("status") != (
        "DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL"
    ):
        raise ValueError("model-ready quality gate did not pass")
    files: dict[str, Path] = {}
    for key, record in manifest["files"].items():
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"model-ready {key} hash mismatch")
        files[key] = path
    return manifest, request, report, files


def _load_feature_index(
    path: Path,
    *,
    context_names: Sequence[str],
    micro_names: Sequence[str],
) -> dict[str, NDArray[np.float32]]:
    result: dict[str, NDArray[np.float32]] = {}
    previous: str | None = None
    for row in _gzip_rows(path):
        checkpoint = str(row["feature_checkpoint_time"])
        if previous is not None and checkpoint <= previous:
            raise ValueError("model feature snapshots are not uniquely chronological")
        previous = checkpoint
        context = _numeric_values(row["context_features"], context_names)
        micro = _numeric_values(row["microstructure_features"], micro_names)
        result[checkpoint] = np.asarray([*context, *micro], dtype=np.float32)
    if not result:
        raise ValueError("model-ready dataset has no feature snapshots")
    return result


def _load_entry_groups(
    path: Path,
    *,
    features: Mapping[str, NDArray[np.float32]],
    shared_feature_names: Sequence[str],
) -> tuple[dict[str, ModelGroupRows], dict[str, Mapping[str, Any]]]:
    examples: dict[str, list[tuple[NDArray[np.float32], int, tuple[int, int], str]]] = {}
    geometry_by_entry: dict[str, Mapping[str, Any]] = {}
    path_seen: dict[tuple[str, str, int], tuple[int, NDArray[np.float32]]] = {}
    for row in _gzip_rows(path):
        side = str(row["side"])
        probe = str(row["risk_boundary_probe_id"])
        horizon = int(row["maximum_horizon_minutes"])
        entry_id = str(row["entry_id"])
        checkpoint = str(row["feature_checkpoint_time"])
        base = features.get(checkpoint)
        if base is None:
            raise ValueError("entry example references a missing feature snapshot")
        geometry = _geometry(row["known_geometry"])
        geometry_by_entry[entry_id] = geometry
        roles = _roles(row["fold_roles"])
        side_key = side.lower()
        path_group = f"entry_path_{side_key}_{horizon}m"
        path_vector = np.concatenate(
            (base, np.asarray(_path_geometry(geometry), dtype=np.float32))
        )
        target = _PATH_INDEX[str(row["future_targets"]["opportunity_class"])]
        dedup_key = (checkpoint, side, horizon)
        existing = path_seen.get(dedup_key)
        if existing is None:
            path_seen[dedup_key] = (target, path_vector)
            examples.setdefault(path_group, []).append(
                (path_vector, target, roles, entry_id)
            )
        elif existing[0] != target or not np.allclose(existing[1], path_vector):
            raise ValueError("duplicate entry path variants disagree")
        stop_group = f"entry_stop_{side_key}_{probe}"
        stop_vector = np.concatenate(
            (
                base,
                np.asarray(
                    [*_path_geometry(geometry), _stop_geometry(geometry)],
                    dtype=np.float32,
                ),
            )
        )
        stop_target = int(bool(row["future_targets"]["hard_stop_touched"]))
        examples.setdefault(stop_group, []).append(
            (stop_vector, stop_target, roles, entry_id)
        )
    groups: dict[str, ModelGroupRows] = {}
    for group_id, values in examples.items():
        task = "ENTRY_PATH" if group_id.startswith("entry_path_") else "ENTRY_HARD_STOP"
        suffix = (
            (
                "estimated_cost_over_pre_entry_volatility",
                "favorable_probe_over_pre_entry_volatility",
                "adverse_probe_over_pre_entry_volatility",
            )
            if task == "ENTRY_PATH"
            else (
                "estimated_cost_over_pre_entry_volatility",
                "favorable_probe_over_pre_entry_volatility",
                "adverse_probe_over_pre_entry_volatility",
                "hard_stop_over_pre_entry_volatility",
            )
        )
        groups[group_id] = _group_rows(
            values,
            feature_names=(*shared_feature_names, *suffix),
            class_names=(PATH_CLASSES if task == "ENTRY_PATH" else ("NO_STOP", "STOP")),
        )
    return groups, geometry_by_entry


def _partition_continuations(
    source: Path,
    root: Path,
    *,
    continuation_group_ids: Sequence[str],
) -> tuple[dict[str, Path], dict[str, int]]:
    paths = {group: root / f"{group}.jsonl.gz" for group in continuation_group_ids}
    counts = {group: 0 for group in continuation_group_ids}
    with ExitStack() as stack:
        handles = {
            group: stack.enter_context(gzip.open(path, "wt", encoding="utf-8"))
            for group, path in paths.items()
        }
        for row in _gzip_rows(source):
            group = (
                f"continuation_path_{str(row['side']).lower()}_"
                f"{row['risk_boundary_probe_id']}"
            )
            if group not in handles:
                raise ValueError("continuation row uses an undeclared model group")
            handles[group].write(json.dumps(row, separators=(",", ":")) + "\n")
            counts[group] += 1
    if any(value == 0 for value in counts.values()):
        raise ValueError("one or more continuation model groups are empty")
    return paths, counts


def _load_continuation_group(
    path: Path,
    *,
    row_count: int,
    features: Mapping[str, NDArray[np.float32]],
    entry_geometry: Mapping[str, Mapping[str, Any]],
    shared_feature_names: Sequence[str],
) -> ModelGroupRows:
    suffix = (
        "estimated_cost_over_pre_entry_volatility",
        "favorable_probe_over_pre_entry_volatility",
        "adverse_probe_over_pre_entry_volatility",
        "hard_stop_over_pre_entry_volatility",
        "elapsed_fraction_of_horizon",
        "immediate_close_net_over_hard_stop",
        "hard_stop_headroom_over_hard_stop",
    )
    matrix = np.empty((row_count, len(shared_feature_names) + len(suffix)), np.float32)
    targets = np.empty(row_count, np.int8)
    roles = np.empty((row_count, 2), np.int8)
    entry_ids: list[str] = []
    index = 0
    for row in _gzip_rows(path):
        if index >= row_count:
            raise ValueError("continuation partition contains unexpected extra rows")
        entry_id = str(row["entry_id"])
        geometry = entry_geometry.get(entry_id)
        if geometry is None:
            raise ValueError("continuation row references a missing entry geometry")
        base = features.get(str(row["feature_checkpoint_time"]))
        if base is None:
            raise ValueError("continuation row references a missing feature snapshot")
        state = row["known_position_state"]
        hard_stop = float(geometry["hard_stop_distance_ticks"])
        horizon = float(row["maximum_horizon_minutes"])
        extra = [
            *_path_geometry(geometry),
            _stop_geometry(geometry),
            float(state["checkpoint_minutes"]) / horizon,
            float(state["immediate_executable_close_net_ticks"]) / hard_stop,
            float(state["hard_stop_headroom_ticks"]) / hard_stop,
        ]
        matrix[index] = np.concatenate((base, np.asarray(extra, dtype=np.float32)))
        targets[index] = _PATH_INDEX[
            str(row["future_targets"]["remaining_path_class"])
        ]
        roles[index] = _roles(row["fold_roles"])
        entry_ids.append(entry_id)
        index += 1
    if index != row_count:
        raise ValueError("continuation partition row count changed")
    if not np.all(np.isfinite(matrix)):
        raise ValueError("continuation model features contain non-finite values")
    return ModelGroupRows(
        values=matrix,
        targets=targets,
        fold_roles=roles,
        entry_ids=tuple(entry_ids),
        feature_names=(*shared_feature_names, *suffix),
        class_names=PATH_CLASSES,
    )


def _group_rows(
    values: Sequence[tuple[NDArray[np.float32], int, tuple[int, int], str]],
    *,
    feature_names: Sequence[str],
    class_names: Sequence[str],
) -> ModelGroupRows:
    matrix = np.vstack([value[0] for value in values]).astype(np.float32, copy=False)
    if not np.all(np.isfinite(matrix)):
        raise ValueError("entry model features contain non-finite values")
    return ModelGroupRows(
        values=matrix,
        targets=np.asarray([value[1] for value in values], dtype=np.int8),
        fold_roles=np.asarray([value[2] for value in values], dtype=np.int8),
        entry_ids=tuple(value[3] for value in values),
        feature_names=tuple(feature_names),
        class_names=tuple(class_names),
    )


def _geometry(value: object) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("entry known geometry is invalid")
    for field in (
        "estimated_round_trip_cost_ticks",
        "pre_entry_volatility_ticks",
        "hard_stop_distance_ticks",
        "favorable_probe_distance_ticks",
        "adverse_probe_distance_ticks",
    ):
        number = float(value[field])
        if not np.isfinite(number) or number <= 0:
            raise ValueError(f"entry geometry denominator is invalid: {field}")
    return value


def _path_geometry(value: Mapping[str, Any]) -> tuple[float, float, float]:
    volatility = float(value["pre_entry_volatility_ticks"])
    return (
        float(value["estimated_round_trip_cost_ticks"]) / volatility,
        float(value["favorable_probe_distance_ticks"]) / volatility,
        float(value["adverse_probe_distance_ticks"]) / volatility,
    )


def _stop_geometry(value: Mapping[str, Any]) -> float:
    return float(value["hard_stop_distance_ticks"]) / float(
        value["pre_entry_volatility_ticks"]
    )


def _roles(value: object) -> tuple[int, int]:
    if not isinstance(value, Mapping):
        raise ValueError("model row fold roles are invalid")
    try:
        return tuple(_ROLE_INDEX[str(value[fold])] for fold in ("fold_1", "fold_2"))  # type: ignore[return-value]
    except KeyError as exc:
        raise ValueError("model row has an invalid fold role") from exc


def _numeric_values(value: object, names: Sequence[str]) -> list[float]:
    if not isinstance(value, Mapping):
        raise ValueError("model feature vector is invalid")
    numbers = [float(value[name]) for name in names]
    if not all(np.isfinite(number) for number in numbers):
        raise ValueError("model feature vector contains non-finite values")
    return numbers


def _task_lookup(protocol: Mapping[str, Any]) -> dict[str, str]:
    return {
        str(group["model_group_id"]): task
        for task, groups in protocol["model_tasks"].items()
        for group in groups
    }


def _coherent_branches(
    protocol: Mapping[str, Any], group_reports: Mapping[str, Mapping[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    branches: list[dict[str, Any]] = []
    for side in ("LONG", "SHORT"):
        for probe in sorted(protocol["risk_boundary_probe_ids"]):
            horizon = PROBE_SPECS[str(probe)][0]
            group_ids = [
                f"entry_path_{side.lower()}_{horizon}m",
                f"entry_stop_{side.lower()}_{probe}",
                f"continuation_path_{side.lower()}_{probe}",
            ]
            reports = [group_reports[value] for value in group_ids]
            passed = all(value["status"] == "PASS" for value in reports)
            brier, lift = branch_score(reports) if passed else (None, None)
            branches.append(
                {
                    "branch_id": f"{side.lower()}_{probe}",
                    "side": side,
                    "risk_boundary_probe_id": probe,
                    "model_group_ids": group_ids,
                    "passed": passed,
                    "worst_fold_mean_relative_brier_improvement": brier,
                    "worst_fold_mean_favorable_top_decile_lift": lift,
                }
            )
    passing = [value for value in branches if value["passed"]]
    passing.sort(
        key=lambda value: (
            -float(value["worst_fold_mean_relative_brier_improvement"]),
            -float(value["worst_fold_mean_favorable_top_decile_lift"]),
            str(value["branch_id"]),
        )
    )
    if not passing:
        return branches, None
    winner = dict(passing[0])
    winner["selection_scope"] = "VALIDATION_ONLY_TEST_REMAINS_SEALED"
    winner["model_regularization_c"] = {
        group_id: group_reports[group_id]["selected_regularization_c"]
        for group_id in winner["model_group_ids"]
    }
    return branches, winner


def _merge_arrays(
    target: dict[str, NDArray[np.float64]],
    group_id: str,
    source: Mapping[str, NDArray[np.float64]],
) -> None:
    for key, value in source.items():
        target[f"{group_id}__{key}"] = value


def _gzip_rows(path: Path) -> Iterable[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"JSONL row is not an object: {path}")
            yield value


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
    args = parser.parse_args(argv)
    try:
        manifest = run_dynamic_baseline_research(
            protocol_path=args.protocol,
            research_id=args.research_id,
            progress=lambda message: print(message, flush=True),
        )
        report = _read_json(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"dynamic baseline research failed safely: {exc}", file=sys.stderr)
        return 2
    summary = report["model_group_summary"]
    selected = report["selected_test_candidate"]
    print(
        f"model groups passed={summary['passed']} rejected={summary['rejected']} "
        f"total={summary['total']}"
    )
    print(
        "selected_test_candidate="
        f"{selected['branch_id'] if selected is not None else 'NONE'}"
    )
    print(f"status={report['interpretation']['status']}")
    print("test=False holdout=False prospective=False pnl=False orders=False")
    print(f"wrote dynamic baseline research {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
