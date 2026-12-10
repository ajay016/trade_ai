"""Lock a weekly rolling-adaptation branch while targets remain sealed."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator, Mapping

from trading_app.data_storage.regime_adaptive_datasets import load_regime_adaptive_dataset
from trading_app.data_storage.regime_adaptive_protocols import load_regime_adaptive_protocol
from trading_app.data_storage.revised_regime_drift_protocols import (
    load_revised_regime_drift_protocol,
)
from trading_app.data_storage.rolling_walk_forward_adaptation_protocols import (
    write_rolling_walk_forward_adaptation_protocol,
)
from trading_app.research.rolling_walk_forward_adaptation_protocol import (
    build_rolling_walk_forward_adaptation_protocol,
)

DEFAULT_CLOSED_ADAPTER = Path(
    "data/features/xauusd/regime_adaptive/"
    "icmarkets-xauusd-regime-adaptive-revised-drift-v1-20260802-01"
)
DEFAULT_OUTPUT_ROOT = Path(
    "data/research_protocols/xauusd/rolling_walk_forward_adaptation"
)


def lock_rolling_walk_forward_adaptation_protocol(
    *,
    closed_adapter_path: Path,
    protocol_id: str,
    reviewed_at: datetime,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Verify the closed branch lineage and persist one new hypothesis."""

    if reviewed_at.tzinfo is None or reviewed_at.utcoffset() is None:
        raise ValueError("reviewed_at must be timezone-aware")
    closed_root = (
        closed_adapter_path if closed_adapter_path.is_dir() else closed_adapter_path.parent
    )
    closed_manifest_path = closed_root / "manifest.json"
    closed_manifest = load_regime_adaptive_dataset(closed_root)
    closed_report_path = closed_root / "quality_report.json"
    closed_report = _load(closed_report_path)
    if closed_report.get("interpretation", {}).get("status") != (
        "REVISED_DRIFT_CAPACITY_GATE_FAILED_BRANCH_CLOSED"
    ):
        raise ValueError("rolling adaptation source branch is not the reviewed closure")

    closed_request = _load(closed_root / "request.json")
    revised_root = Path(str(closed_request["revised_drift_protocol"]))
    revised = load_revised_regime_drift_protocol(revised_root)
    if closed_request["revised_drift_protocol_sha256"] != revised["protocol_sha256"]:
        raise ValueError("closed adapter uses a different revised drift protocol")

    original_root = Path(str(revised["original_regime_protocol"]))
    original = load_regime_adaptive_protocol(original_root)
    source_root = Path(str(original["model_dataset"]))
    source_manifest_path = source_root / "manifest.json"
    source_manifest = _load(source_manifest_path)
    if source_manifest.get("source") != "xauusd_dynamic_model_ready_dataset":
        raise ValueError("unsupported rolling adaptation source dataset")
    if _sha256(source_manifest_path) != original["dataset_manifest_sha256"]:
        raise ValueError("rolling adaptation source manifest changed")
    feature_record = source_manifest["files"]["feature_snapshots"]
    feature_path = source_root / str(feature_record["path"])
    if _sha256(feature_path) != feature_record["sha256"]:
        raise ValueError("rolling adaptation feature snapshots changed")

    evidence_adapter_root = Path(str(revised["evidence_backed_adapter"]))
    load_regime_adaptive_dataset(evidence_adapter_root)
    evidence_adapter_request = _load(evidence_adapter_root / "request.json")
    event_root = Path(str(evidence_adapter_request["event_evidence"]))
    event_manifest_path = event_root / "manifest.json"
    event_manifest = _load(event_manifest_path)
    if event_manifest.get("source") != "xauusd_historical_event_schedule_evidence_audit":
        raise ValueError("unsupported rolling adaptation event evidence")
    _verify_manifest_files(event_root, event_manifest)
    coverage_record = event_manifest["files"]["checkpoint_coverage"]

    gates = closed_report["gate_survival"]
    eligible = closed_report["eligible_by_role"]
    protocol = build_rolling_walk_forward_adaptation_protocol(
        protocol_id=protocol_id,
        reviewed_on=reviewed_at.astimezone(UTC).isoformat(),
        closed_branch_adapter=str(closed_root),
        closed_branch_manifest_sha256=_sha256(closed_manifest_path),
        closed_branch_report_sha256=_sha256(closed_report_path),
        source_dataset=str(source_root),
        source_manifest_sha256=_sha256(source_manifest_path),
        source_feature_snapshots_sha256=_sha256(feature_path),
        event_evidence=str(event_root),
        event_evidence_manifest_sha256=_sha256(event_manifest_path),
        event_coverage_sha256=str(coverage_record["sha256"]),
        context_feature_names=source_manifest["context_feature_names"],
        microstructure_feature_names=source_manifest["microstructure_feature_names"],
        source_feature_rows=int(feature_record["row_count"]),
        source_first_time=str(feature_record["first_time"]),
        source_last_time=str(feature_record["last_time"]),
        measured_annotations=int(closed_report["annotation_rows"]),
        measured_evaluation_rows=int(closed_report["evaluation_rows"]),
        measured_eligible_calibration_rows=int(eligible["CALIBRATION"]),
        measured_eligible_validation_rows=int(eligible["VALIDATION"]),
        measured_drift_block_rows=int(closed_report["drift_states"]["BLOCK"]),
        measured_all_gate_survivors=int(gates["all_gates"]),
    )
    return write_rolling_walk_forward_adaptation_protocol(
        output_root=output_root,
        protocol=protocol,
    )


def _verify_manifest_files(root: Path, manifest: dict[str, Any]) -> None:
    for record in _file_records(manifest.get("files", {})):
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError("rolling adaptation event evidence hash mismatch")


def _file_records(value: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    """Yield direct records and records nested under groups such as raw_pages."""

    if "path" in value and "sha256" in value:
        yield value
        return
    for child in value.values():
        if not isinstance(child, Mapping):
            raise ValueError("rolling adaptation event file record is invalid")
        yield from _file_records(child)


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


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError("--reviewed-at must include a UTC offset")
    return parsed


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument("--closed-adapter", type=Path, default=DEFAULT_CLOSED_ADAPTER)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--reviewed-at", type=_parse_datetime, default=datetime.now(UTC))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = lock_rolling_walk_forward_adaptation_protocol(
            closed_adapter_path=args.closed_adapter,
            protocol_id=args.protocol_id,
            reviewed_at=args.reviewed_at,
            output_root=args.output_root,
        )
        protocol = _load(manifest.parent / "protocol.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"rolling adaptation protocol failed safely: {error}", file=sys.stderr)
        return 2
    chronology = protocol["chronology"]
    gates = protocol["gates"]["metadata_before_target_join"]
    print(f"status={protocol['interpretation']['status']}")
    print(
        f"folds={len(chronology['folds'])} lookback_days={chronology['training_lookback_days']} "
        f"calibration_days={chronology['calibration_days']} validation_days={chronology['validation_days']} "
        f"refit_step_days={chronology['refit_step_days']}"
    )
    print(
        f"minimum_fit={gates['minimum_eligible_fit_rows_per_fold_horizon']} "
        f"minimum_calibration={gates['minimum_eligible_calibration_rows_per_fold_horizon']} "
        f"minimum_validation={gates['minimum_eligible_validation_rows_per_fold_horizon']}"
    )
    print(
        "features=False targets=False outcomes=False test=False holdout=False "
        "prospective=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={protocol['interpretation']['next_action']}")
    print(f"wrote rolling adaptation protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
