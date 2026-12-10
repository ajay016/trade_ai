"""Build the frozen regime-adaptive checkpoint adapter without training."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from trading_app.data_storage.macro_releases import load_macro_release_batch
from trading_app.data_storage.regime_adaptive_datasets import (
    write_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    load_regime_adaptive_protocol,
)
from trading_app.research.regime_adaptive_dataset import (
    ScheduleSnapshot,
    annotate_snapshots,
    build_fold_references,
    summarize_annotations,
)

DEFAULT_PROTOCOL = Path(
    "data/research_protocols/xauusd/regime_adaptive/"
    "icmarkets-xauusd-regime-adaptive-v1-20260730-01"
)
DEFAULT_SCHEDULES = (
    Path("data/raw/events/bls_schedule/bls-xauusd-schedule-20260717-02"),
    Path("data/raw/events/fomc_schedule/fomc-xauusd-schedule-20260729-01"),
)
_FLAGS = {
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def build_regime_adaptive_dataset(
    *,
    protocol_path: Path,
    dataset_id: str,
    schedule_batches: Sequence[Path],
    output_root: Path = Path("data/features/xauusd/regime_adaptive"),
) -> Path:
    """Create FIT-derived annotations while leaving every outcome table sealed."""

    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_regime_adaptive_protocol(protocol_root)
    source_root = Path(str(protocol["model_dataset"]))
    manifest_path = source_root / "manifest.json"
    manifest = _load(manifest_path)
    if _sha256(manifest_path) != protocol["dataset_manifest_sha256"]:
        raise ValueError("source dataset manifest changed after protocol lock")
    if manifest.get("source") != "xauusd_dynamic_model_ready_dataset":
        raise ValueError("unsupported regime-adaptive source dataset")
    feature_record = manifest["files"]["feature_snapshots"]
    feature_path = source_root / str(feature_record["path"])
    if _sha256(feature_path) != feature_record["sha256"]:
        raise ValueError("source feature snapshots changed after protocol lock")
    snapshots = _read_gzip_rows(feature_path)
    if len(snapshots) != int(feature_record["row_count"]):
        raise ValueError("source feature snapshot count mismatch")
    if any(row.get("record_type") != "MODEL_FEATURE_SNAPSHOT" for row in snapshots):
        raise ValueError("source feature snapshot type mismatch")

    schedules = tuple(_load_schedule_snapshot(path) for path in schedule_batches)
    support = protocol["regime_support"]
    chronology = protocol["chronology"]
    references: list[dict[str, Any]] = []
    annotations: list[dict[str, Any]] = []
    summaries: dict[str, Any] = {}
    for fold in chronology["folds"]:
        for horizon in protocol["target_contract"]["horizons_minutes"]:
            reference = build_fold_references(
                snapshots,
                fold=fold,
                horizon_minutes=int(horizon),
                purge_minutes=int(
                    chronology["purge_minutes_before_calibration_and_validation"]
                ),
                minimum_fit_checkpoints=int(
                    support["minimum_unique_fit_checkpoints_per_regime"]
                ),
            )
            group_rows = annotate_snapshots(
                snapshots,
                fold=fold,
                horizon_minutes=int(horizon),
                purge_minutes=int(
                    chronology["purge_minutes_before_calibration_and_validation"]
                ),
                reference=reference,
                schedules=schedules,
                drift_warning_threshold=float(support["drift_warning_threshold"]),
                drift_block_threshold=float(support["drift_block_threshold"]),
            )
            key = f"{fold['fold']}|{horizon}m"
            references.append(reference)
            annotations.extend(group_rows)
            summaries[key] = summarize_annotations(group_rows)

    eligible = sum(bool(row["model_row_eligible"]) for row in annotations)
    unknown = sum(
        row["eligibility_reason"] == "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
        for row in annotations
    )
    usable_roles = sum(
        row["role"] in {"FIT", "CALIBRATION", "VALIDATION"}
        for row in annotations
    )
    if eligible:
        status = "REGIME_ADAPTIVE_CHECKPOINT_INDEX_READY_FOR_MODEL_DATASET_JOIN"
        next_action = "BUILD_REGIME_ADAPTIVE_TRAINING_TABLES_FROM_ELIGIBLE_ROWS"
    elif usable_roles and unknown == usable_roles:
        status = "BLOCKED_EVENT_CONTEXT_UNKNOWN_FOR_ALL_DEVELOPMENT_ROWS"
        next_action = "REVIEW_HISTORICAL_EVENT_SCHEDULE_RECONSTRUCTION_PROTOCOL"
    else:
        status = "BLOCKED_NO_ELIGIBLE_REGIME_ADAPTIVE_CHECKPOINTS"
        next_action = "REVIEW_SUPPORT_AND_DRIFT_BLOCK_COUNTS_WITHOUT_RETUNING"

    request = {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_dataset_adapter",
        "dataset_id": dataset_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": str(protocol["protocol_sha256"]),
        "source_dataset": str(source_root),
        "source_manifest_sha256": _sha256(manifest_path),
        "source_feature_snapshots_sha256": _sha256(feature_path),
        "source_outcome_tables_opened": False,
        "schedule_batches": [
            {
                "path": item.path,
                "source_id": item.source_id,
                "received_at": item.received_at.isoformat(),
                "manifest_sha256": item.manifest_sha256,
            }
            for item in schedules
        ],
        "storage_design": (
            "COMPACT_CHECKPOINT_INDEX_JOINED_LATER_BY_"
            "FEATURE_CHECKPOINT_TIME_FOLD_AND_HORIZON"
        ),
        **_FLAGS,
    }
    support_reference = {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_fit_support_reference",
        "dataset_id": dataset_id,
        "fit_only": True,
        "references": references,
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_dataset_adapter_quality",
        "dataset_id": dataset_id,
        "source_feature_snapshot_rows": len(snapshots),
        "source_example_rows_not_opened": {
            "entry_examples": int(manifest["files"]["entry_examples"]["row_count"]),
            "continuation_examples": int(
                manifest["files"]["continuation_examples"]["row_count"]
            ),
        },
        "checkpoint_annotation_rows": len(annotations),
        "model_row_eligible_annotations": eligible,
        "usable_chronology_annotations": usable_roles,
        "event_context_unknown_annotations": unknown,
        "eligibility_reasons": dict(
            sorted(Counter(str(row["eligibility_reason"]) for row in annotations).items())
        ),
        "groups": summaries,
        "interpretation": {
            "status": status,
            "what_is_proven": (
                "FOLD_REGIME_SUPPORT_DRIFT_AND_EVENT_FIELDS_CAN_BE_"
                "CREATED_WITHOUT_OPENING_OUTCOMES"
            ),
            "what_is_not_proven": (
                "NO_MODEL_PREDICTABILITY_PROFITABILITY_OR_TRADING_APPROVAL"
            ),
            "event_chronology_finding": (
                "JULY_SCHEDULE_SNAPSHOTS_CANNOT_BE_BACKDATED_INTO_"
                "APRIL_TO_JUNE_DEVELOPMENT_ROWS"
            ),
            "next_action": next_action,
        },
        **_FLAGS,
    }
    return write_regime_adaptive_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        annotations=annotations,
        support_reference=support_reference,
        quality_report=report,
    )


def _load_schedule_snapshot(path: Path) -> ScheduleSnapshot:
    raw, releases, _ = load_macro_release_batch(path)
    if not raw or not releases:
        raise ValueError(f"empty schedule batch: {path}")
    sources = {release.source_id for release in releases}
    if len(sources) != 1:
        raise ValueError(f"schedule batch mixes providers: {path}")
    received = max(
        datetime.fromisoformat(str(row["system_received_at"])).astimezone(UTC)
        for row in raw
    )
    return ScheduleSnapshot(
        source_id=next(iter(sources)),
        received_at=received,
        releases=tuple(releases),
        path=str(path),
        manifest_sha256=_sha256(path / "manifest.json"),
    )


def _read_gzip_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("feature snapshot JSON object required")
                rows.append(value)
    return rows


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--schedule-batch",
        action="append",
        type=Path,
        default=None,
        help="Repeat for each official schedule snapshot; defaults to latest BLS/FOMC batches.",
    )
    args = parser.parse_args(argv)
    try:
        manifest = build_regime_adaptive_dataset(
            protocol_path=args.protocol,
            dataset_id=args.dataset_id,
            schedule_batches=tuple(args.schedule_batch or DEFAULT_SCHEDULES),
        )
        report = _load(manifest.parent / "quality_report.json")
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"regime-adaptive dataset failed safely: {exc}", file=sys.stderr)
        return 2
    interpretation = report["interpretation"]
    print(f"status={interpretation['status']}")
    print(
        f"snapshots={report['source_feature_snapshot_rows']} "
        f"annotations={report['checkpoint_annotation_rows']} "
        f"usable_chronology={report['usable_chronology_annotations']} "
        f"eligible={report['model_row_eligible_annotations']}"
    )
    print(
        f"event_context_unknown={report['event_context_unknown_annotations']} "
        "outcomes_opened=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={interpretation['next_action']}")
    print(f"wrote regime-adaptive dataset adapter {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
