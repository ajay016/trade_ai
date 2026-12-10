"""Build normalized v3 entry/continuation model-ready rows without training."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping

from trading_app.data_storage.dynamic_model_contracts import (
    load_dynamic_model_contract,
)
from trading_app.data_storage.dynamic_model_datasets import (
    write_dynamic_model_dataset,
)
from trading_app.research.dynamic_model_rows import (
    build_continuation_model_example,
    build_entry_model_example,
    build_model_feature_snapshot,
)


def build_dynamic_model_dataset(
    *,
    contract_path: Path,
    dataset_id: str,
    output_root: Path = Path("data/features/xauusd/dynamic_model_ready"),
) -> Path:
    """Join hash-bound development inputs and preserve future/input separation."""

    contract = load_dynamic_model_contract(contract_path)
    dynamic_root = Path(str(contract["dynamic_target_dataset"]))
    micro_root = Path(str(contract["microstructure_dataset"]))
    _require_hash(
        dynamic_root / "manifest.json",
        str(contract["dynamic_target_manifest_sha256"]),
        "dynamic target manifest",
    )
    _require_hash(
        micro_root / "manifest.json",
        str(contract["microstructure_manifest_sha256"]),
        "microstructure manifest",
    )
    dynamic_manifest = _read_json(dynamic_root / "manifest.json")
    micro_manifest = _read_json(micro_root / "manifest.json")
    dynamic_files = _verified_files(dynamic_root, dynamic_manifest["files"])
    micro_path = _verified_file(micro_root, micro_manifest["features"], "microstructure")
    context_names = tuple(str(value) for value in contract["context_feature_names"])
    micro_names = tuple(
        str(value) for value in contract["microstructure_feature_names"]
    )
    if tuple(str(value) for value in micro_manifest["feature_names"]) != micro_names:
        raise ValueError("microstructure feature names differ from frozen contract")
    declared_probes = set(str(value) for value in contract["risk_boundary_probe_ids"])
    micro_rows, micro_counts = _load_microstructure(micro_path)
    available_features: set[str] = set()
    counts: Counter[str] = Counter()
    entry_groups: Counter[str] = Counter()
    continuation_groups: Counter[str] = Counter()
    fold_counts: dict[str, Counter[str]] = defaultdict(Counter)

    def feature_rows() -> Iterable[Mapping[str, Any]]:
        for source in _gzip_rows(dynamic_files["features"]):
            counts["source_feature_rows"] += 1
            checkpoint = str(source["feature_checkpoint_time"])
            micro = micro_rows.get(checkpoint)
            if micro is None:
                counts["skipped_feature_missing_quality_ok_microstructure"] += 1
                continue
            row = build_model_feature_snapshot(
                source,
                micro,
                context_feature_names=context_names,
                microstructure_feature_names=micro_names,
            )
            available_features.add(checkpoint)
            counts["feature_snapshots_written"] += 1
            yield row

    def entry_rows() -> Iterable[Mapping[str, Any]]:
        seen: set[str] = set()
        for source in _gzip_rows(dynamic_files["entry_targets"]):
            counts["source_entry_rows"] += 1
            entry_id = str(source["entry_id"])
            if entry_id in seen:
                raise ValueError("duplicate entry model example ID")
            seen.add(entry_id)
            checkpoint = str(source["feature_checkpoint_time"])
            if checkpoint not in available_features:
                counts["skipped_entry_missing_feature_snapshot"] += 1
                continue
            probe = str(source["risk_boundary_probe_id"])
            if probe not in declared_probes:
                raise ValueError("entry example uses an undeclared risk probe")
            row = build_entry_model_example(source)
            key = f"{row['side']}|{probe}|{row['future_targets']['opportunity_class']}"
            entry_groups[key] += 1
            _count_folds(fold_counts, "ENTRY", row["fold_roles"])
            counts["entry_examples_written"] += 1
            yield row

    def continuation_rows() -> Iterable[Mapping[str, Any]]:
        previous: tuple[str, str] | None = None
        for source in _gzip_rows(dynamic_files["continuation_targets"]):
            counts["source_continuation_rows"] += 1
            checkpoint = str(source["feature_checkpoint_time"])
            if checkpoint not in available_features:
                counts["skipped_continuation_missing_feature_snapshot"] += 1
                continue
            key = (str(source["entry_id"]), str(source["checkpoint_time"]))
            if previous is not None and key == previous:
                raise ValueError("duplicate continuation model example")
            previous = key
            probe = str(source["risk_boundary_probe_id"])
            if probe not in declared_probes:
                raise ValueError("continuation example uses an undeclared risk probe")
            row = build_continuation_model_example(source)
            group = (
                f"{row['side']}|{probe}|"
                f"{row['future_targets']['remaining_path_class']}"
            )
            continuation_groups[group] += 1
            _count_folds(fold_counts, "CONTINUATION", row["fold_roles"])
            counts["continuation_examples_written"] += 1
            yield row

    flags = {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    contract_root = contract_path if contract_path.is_dir() else contract_path.parent
    request = {
        "schema_version": 1,
        "source": "xauusd_dynamic_model_ready_dataset",
        "dataset_id": dataset_id,
        "contract": str(contract_root),
        "contract_manifest_sha256": _sha256(contract_root / "manifest.json"),
        "contract_sha256": contract["contract_sha256"],
        "dynamic_target_dataset": str(dynamic_root),
        "dynamic_target_manifest_sha256": _sha256(dynamic_root / "manifest.json"),
        "microstructure_dataset": str(micro_root),
        "microstructure_manifest_sha256": _sha256(micro_root / "manifest.json"),
        "context_feature_names": list(context_names),
        "microstructure_feature_names": list(micro_names),
        "risk_boundary_probe_ids": sorted(declared_probes),
        "normalized_tables": [
            "MODEL_FEATURE_SNAPSHOT",
            "ENTRY_MODEL_EXAMPLE",
            "CONTINUATION_MODEL_EXAMPLE",
        ],
        "future_targets_are_never_model_inputs": True,
        "recommended_action_target_present": False,
        **flags,
    }

    def report_factory(records: Mapping[str, Any]) -> Mapping[str, Any]:
        return {
            "schema_version": 1,
            "source": "xauusd_dynamic_model_ready_dataset_quality",
            "dataset_id": dataset_id,
            "build_counts": dict(sorted(counts.items())),
            "microstructure_loading": dict(sorted(micro_counts.items())),
            "entry_examples_by_side_probe_class": dict(sorted(entry_groups.items())),
            "continuation_examples_by_side_probe_class": dict(
                sorted(continuation_groups.items())
            ),
            "rows_by_task_fold_role": {
                key: dict(sorted(value.items()))
                for key, value in sorted(fold_counts.items())
            },
            "file_row_counts": {
                key: value["row_count"] for key, value in records.items()
            },
            "context_feature_count": len(context_names),
            "microstructure_feature_count": len(micro_names),
            "interpretation": {
                "status": "DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL",
                "what_is_proven": "POINT_IN_TIME_FEATURES_AND_FUTURE_TARGETS_ARE_SEPARATED",
                "what_is_not_proven": "NO_MODEL_PREDICTABILITY_UTILITY_OR_TRADING_APPROVAL",
                "next_action": "FREEZE_SIMPLE_SIDE_SPECIFIC_BASELINE_TRAINING_PROTOCOL",
            },
            **flags,
        }

    return write_dynamic_model_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        feature_rows=feature_rows(),
        entry_rows=entry_rows(),
        continuation_rows=continuation_rows(),
        report_factory=report_factory,
        context_feature_names=context_names,
        microstructure_feature_names=micro_names,
    )


def _load_microstructure(path: Path) -> tuple[dict[str, dict[str, Any]], Counter[str]]:
    rows: dict[str, dict[str, Any]] = {}
    counts: Counter[str] = Counter()
    previous: str | None = None
    for row in _gzip_rows(path):
        checkpoint = str(row["checkpoint_time"])
        if previous is not None and checkpoint <= previous:
            raise ValueError("microstructure rows are not uniquely chronological")
        previous = checkpoint
        state = str(row.get("quality_state"))
        counts[f"quality:{state}"] += 1
        if state != "OK":
            continue
        if row.get("latest_allowed_tick_time_exclusive") != checkpoint:
            raise ValueError("microstructure chronology rule was violated")
        rows[checkpoint] = row
        counts["indexed_quality_ok"] += 1
    if not rows:
        raise ValueError("no quality-OK microstructure rows were loaded")
    return rows, counts


def _count_folds(
    target: dict[str, Counter[str]], task: str, roles: Mapping[str, str]
) -> None:
    for fold, role in roles.items():
        target[f"{task}|{fold}"][str(role)] += 1


def _verified_files(root: Path, records: Mapping[str, Any]) -> dict[str, Path]:
    return {
        str(name): _verified_file(root, record, str(name))
        for name, record in records.items()
    }


def _verified_file(root: Path, record: Mapping[str, Any], label: str) -> Path:
    path = root / str(record["path"])
    _require_hash(path, str(record["sha256"]), label)
    return path


def _require_hash(path: Path, expected: str, label: str) -> None:
    if _sha256(path) != expected:
        raise ValueError(f"{label} hash mismatch")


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
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/features/xauusd/dynamic_model_ready"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = build_dynamic_model_dataset(
            contract_path=args.contract,
            dataset_id=args.dataset_id,
            output_root=args.output_root,
        )
        manifest = _read_json(manifest_path)
        report = _read_json(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"dynamic model dataset failed safely: {exc}", file=sys.stderr)
        return 2
    counts = report["file_row_counts"]
    print(
        f"model features={counts['feature_snapshots']} "
        f"entries={counts['entry_examples']} "
        f"continuations={counts['continuation_examples']}"
    )
    print(f"status={report['interpretation']['status']}")
    print("training=False selection=False holdout=False prospective=False orders=False")
    print(f"wrote dynamic model dataset {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
