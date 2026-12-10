"""Run the locked weekly rolling metadata gate with targets still sealed."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from trading_app.data_storage.historical_event_schedule_evidence import (
    load_historical_event_schedule_evidence,
)
from trading_app.data_storage.regime_adaptive_datasets import load_regime_adaptive_dataset
from trading_app.data_storage.revised_regime_drift_protocols import (
    load_revised_regime_drift_protocol,
)
from trading_app.data_storage.rolling_walk_forward_adaptation_protocols import (
    load_rolling_walk_forward_adaptation_protocol,
)
from trading_app.data_storage.rolling_walk_forward_metadata import (
    write_rolling_walk_forward_metadata,
)
from trading_app.research.rolling_walk_forward_metadata import build_weekly_metadata

DEFAULT_PROTOCOL = Path(
    "data/research_protocols/xauusd/rolling_walk_forward_adaptation/"
    "icmarkets-xauusd-weekly-rolling-adaptation-v1-20260802-01"
)
DEFAULT_OUTPUT_ROOT = Path("data/features/xauusd/rolling_walk_forward_metadata")
_FLAGS = {
    "source_feature_values_opened": True,
    "source_event_coverage_opened": True,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def run_rolling_walk_forward_metadata(
    *,
    protocol_path: Path,
    dataset_id: str,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Verify protocol lineage, open only features/events, and audit capacity."""

    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_rolling_walk_forward_adaptation_protocol(protocol_root)
    source_root = Path(str(protocol["source_dataset"]))
    source_manifest_path = source_root / "manifest.json"
    source_manifest = _load(source_manifest_path)
    if _sha256(source_manifest_path) != protocol["source_manifest_sha256"]:
        raise ValueError("weekly rolling source manifest changed after protocol lock")
    feature_record = source_manifest["files"]["feature_snapshots"]
    feature_path = source_root / str(feature_record["path"])
    if _sha256(feature_path) != protocol["source_feature_snapshots_sha256"]:
        raise ValueError("weekly rolling feature snapshots changed after protocol lock")

    event_root = Path(str(protocol["event_evidence"]))
    event_manifest_path = event_root / "manifest.json"
    event_manifest = load_historical_event_schedule_evidence(event_root)
    if _sha256(event_manifest_path) != protocol["event_evidence_manifest_sha256"]:
        raise ValueError("weekly rolling event evidence changed after protocol lock")
    coverage_record = event_manifest["files"]["checkpoint_coverage"]
    if coverage_record["sha256"] != protocol["event_coverage_sha256"]:
        raise ValueError("weekly rolling event coverage changed after protocol lock")
    coverage_path = event_root / str(coverage_record["path"])

    # The exact PSI mechanics are inherited through the immutable closed
    # adapter lineage, not reconstructed from a mutable command-line setting.
    closed_root = Path(str(protocol["closed_branch_adapter"]))
    load_regime_adaptive_dataset(closed_root)
    if _sha256(closed_root / "manifest.json") != protocol["closed_branch_manifest_sha256"]:
        raise ValueError("weekly rolling closed branch changed after protocol lock")
    closed_request = _load(closed_root / "request.json")
    revised_root = Path(str(closed_request["revised_drift_protocol"]))
    revised = load_revised_regime_drift_protocol(revised_root)
    if revised["replacement_drift"]["method_id"] != protocol["information_and_support"]["drift_method"]:
        raise ValueError("weekly rolling drift method differs from locked contract")

    snapshots = _read_gzip_rows(feature_path)
    coverage_rows = _read_gzip_rows(coverage_path)
    if len(snapshots) != int(feature_record["row_count"]):
        raise ValueError("weekly rolling feature row count mismatch")
    if len(coverage_rows) != int(coverage_record["row_count"]):
        raise ValueError("weekly rolling event coverage row count mismatch")
    annotations, reference_groups, summary = build_weekly_metadata(
        snapshots,
        coverage_rows,
        chronology=protocol["chronology"],
        information_and_support=protocol["information_and_support"],
        drift_rules=revised["replacement_drift"],
        forecast_contract=protocol["forecast_contract"],
        metadata_gates=protocol["gates"]["metadata_before_target_join"],
        evidence_audit_id=str(event_manifest["audit_id"]),
        evidence_manifest_sha256=_sha256(event_manifest_path),
    )
    references = {
        "schema_version": 1,
        "source": "xauusd_weekly_rolling_metadata_references",
        "dataset_id": dataset_id,
        **reference_groups,
        **_FLAGS,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_weekly_rolling_metadata_feasibility",
        "dataset_id": dataset_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "protocol_sha256": protocol["protocol_sha256"],
        "source_dataset": str(source_root),
        "source_manifest_sha256": _sha256(source_manifest_path),
        "source_feature_snapshots_sha256": _sha256(feature_path),
        "event_evidence": str(event_root),
        "event_evidence_manifest_sha256": _sha256(event_manifest_path),
        "event_coverage_sha256": _sha256(coverage_path),
        "closed_branch_manifest_sha256": _sha256(closed_root / "manifest.json"),
        "revised_drift_protocol_sha256": revised["protocol_sha256"],
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_weekly_rolling_metadata_feasibility_report",
        "dataset_id": dataset_id,
        "source_feature_rows": len(snapshots),
        "source_event_coverage_rows": len(coverage_rows),
        **summary,
        **_FLAGS,
    }
    return write_rolling_walk_forward_metadata(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        annotations=annotations,
        references=references,
        report=report,
    )


def _read_gzip_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError(f"JSON object required in {path}")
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


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = run_rolling_walk_forward_metadata(
            protocol_path=args.protocol,
            dataset_id=args.dataset_id,
            output_root=args.output_root,
        )
        report = _load(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"weekly rolling metadata failed safely: {error}", file=sys.stderr)
        return 2
    print(f"status={report['interpretation']['status']}")
    print(
        f"features={report['source_feature_rows']} event_rows={report['source_event_coverage_rows']} "
        f"annotations={report['annotation_rows']} in_scope={report['in_scope_rows']}"
    )
    print(f"eligible_by_role={report['eligible_by_role']}")
    print(f"drift_states={report['drift_states']}")
    print(f"metadata_gate_failures={len(report['metadata_gate_failures'])}")
    print(
        "feature_values=True event_coverage=True targets=False outcomes=False "
        "test=False holdout=False prospective=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={report['interpretation']['next_action']}")
    print(f"wrote weekly rolling metadata {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
