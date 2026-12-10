"""Rebuild regime drift metadata under the locked capacity-aware protocol."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
    write_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    load_regime_adaptive_protocol,
)
from trading_app.data_storage.revised_regime_drift_protocols import (
    load_revised_regime_drift_protocol,
)
from trading_app.research.revised_regime_drift_adapter import (
    apply_revised_drift,
    summarize_revised_drift,
)

DEFAULT_PROTOCOL = Path(
    "data/research_protocols/xauusd/revised_regime_drift/"
    "icmarkets-xauusd-revised-drift-capacity-v1-20260802-01"
)
DEFAULT_OUTPUT_ROOT = Path("data/features/xauusd/regime_adaptive")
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


def build_revised_regime_drift_adapter(
    *,
    protocol_path: Path,
    dataset_id: str,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Recalculate only drift fields and write the required capacity audit."""

    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_revised_regime_drift_protocol(protocol_root)
    adapter_root = Path(str(protocol["evidence_backed_adapter"]))
    adapter_manifest_path = adapter_root / "manifest.json"
    adapter_manifest = load_regime_adaptive_dataset(adapter_root)
    if _sha256(adapter_manifest_path) != protocol["evidence_backed_adapter_manifest_sha256"]:
        raise ValueError("evidence-backed adapter changed after revised protocol lock")
    adapter_quality_path = adapter_root / "quality_report.json"
    if _sha256(adapter_quality_path) != protocol["evidence_backed_adapter_quality_sha256"]:
        raise ValueError("evidence-backed adapter quality changed after protocol lock")
    adapter_quality = _load(adapter_quality_path)
    if adapter_quality.get("interpretation", {}).get("status") != "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS":
        raise ValueError("revised drift protocol is bound to a different adapter state")

    original_root = Path(str(protocol["original_regime_protocol"]))
    original = load_regime_adaptive_protocol(original_root)
    if _sha256(original_root / "manifest.json") != protocol["original_regime_protocol_manifest_sha256"]:
        raise ValueError("original regime protocol manifest changed")
    if original["protocol_sha256"] != protocol["original_regime_protocol_sha256"]:
        raise ValueError("original regime protocol content changed")

    source_root = Path(str(original["model_dataset"]))
    source_manifest_path = source_root / "manifest.json"
    source_manifest = _load(source_manifest_path)
    if source_manifest.get("source") != "xauusd_dynamic_model_ready_dataset":
        raise ValueError("unsupported revised drift feature source")
    if _sha256(source_manifest_path) != original["dataset_manifest_sha256"]:
        raise ValueError("feature source manifest changed after original protocol lock")
    feature_record = source_manifest["files"]["feature_snapshots"]
    feature_path = source_root / str(feature_record["path"])
    if _sha256(feature_path) != feature_record["sha256"]:
        raise ValueError("feature snapshots changed after source manifest")

    annotation_path = adapter_root / str(
        adapter_manifest["files"]["checkpoint_annotations"]["path"]
    )
    support_path = adapter_root / str(adapter_manifest["files"]["support_reference"]["path"])
    annotations = _read_gzip_rows(annotation_path)
    snapshots = _read_gzip_rows(feature_path)
    if len(annotations) != int(adapter_manifest["files"]["checkpoint_annotations"]["row_count"]):
        raise ValueError("evidence-backed annotation count mismatch")
    if len(snapshots) != int(feature_record["row_count"]):
        raise ValueError("feature snapshot count mismatch")

    revised, drift_references = apply_revised_drift(
        annotations,
        snapshots,
        drift_rules=protocol["replacement_drift"],
    )
    _verify_only_drift_and_eligibility_changed(annotations, revised)
    summary = summarize_revised_drift(
        revised,
        drift_references,
        evaluation_rules=protocol["evaluation_rules"],
    )
    original_support = _load(support_path)
    support_reference = {
        **original_support,
        "dataset_id": dataset_id,
        "base_adapter_dataset_id": adapter_manifest["dataset_id"],
        "base_support_reference_sha256": _sha256(support_path),
        "revised_drift_protocol": str(protocol_root),
        "revised_drift_protocol_sha256": protocol["protocol_sha256"],
        "revised_drift_references": drift_references,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_dataset_adapter",
        "dataset_id": dataset_id,
        "adapter_mode": "LOCKED_REVISED_DRIFT_CAPACITY_RERUN",
        "revised_drift_protocol": str(protocol_root),
        "revised_drift_protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "revised_drift_protocol_sha256": protocol["protocol_sha256"],
        "base_adapter": str(adapter_root),
        "base_adapter_manifest_sha256": _sha256(adapter_manifest_path),
        "source_dataset": str(source_root),
        "source_manifest_sha256": _sha256(source_manifest_path),
        "source_feature_snapshots_sha256": _sha256(feature_path),
        "source_feature_values_opened": True,
        "source_outcome_tables_opened": False,
        "only_mutable_fields": ["drift", "model_row_eligible", "eligibility_reason"],
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_revised_regime_drift_capacity_audit",
        "dataset_id": dataset_id,
        "adapter_mode": "LOCKED_REVISED_DRIFT_CAPACITY_RERUN",
        "source_feature_values_opened": True,
        "source_outcome_tables_opened": False,
        **summary,
        **_FLAGS,
    }
    return write_regime_adaptive_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        annotations=revised,
        support_reference=support_reference,
        quality_report=report,
    )


def _verify_only_drift_and_eligibility_changed(
    before: Sequence[Mapping[str, Any]], after: Sequence[Mapping[str, Any]]
) -> None:
    allowed = {"drift", "model_row_eligible", "eligibility_reason"}
    if len(before) != len(after):
        raise ValueError("revised drift rerun changed adapter row count")
    for original, revised in zip(before, after, strict=True):
        left = {key: value for key, value in original.items() if key not in allowed}
        right = {key: value for key, value in revised.items() if key not in allowed}
        if left != right:
            raise ValueError("revised drift rerun changed a frozen non-drift field")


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
        manifest = build_revised_regime_drift_adapter(
            protocol_path=args.protocol,
            dataset_id=args.dataset_id,
            output_root=args.output_root,
        )
        report = _load(manifest.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"revised regime drift adapter failed safely: {error}", file=sys.stderr)
        return 2
    print(f"status={report['interpretation']['status']}")
    print(
        f"annotations={report['annotation_rows']} evaluation={report['evaluation_rows']} "
        f"reference_cells={report['reference_capacity']['cells']} "
        f"supported_reference_cells={report['reference_capacity']['supported_cells']}"
    )
    roles = report["eligible_by_role"]
    print(
        f"eligible_fit={roles['FIT']} eligible_calibration={roles['CALIBRATION']} "
        f"eligible_validation={roles['VALIDATION']}"
    )
    print(f"drift_states={report['drift_states']}")
    print(f"gate_survival={report['gate_survival']}")
    print(f"capacity_gate_failures={len(report['capacity_gate_failures'])}")
    print(
        "feature_values_opened=True outcomes_opened=False test=False holdout=False "
        "prospective=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={report['interpretation']['next_action']}")
    print(f"wrote revised regime drift adapter {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
