"""Audit frozen regime support and PSI drift rejections without outcomes."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from trading_app.data_storage.historical_event_schedule_evidence import (
    load_historical_event_schedule_evidence,
)
from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    load_regime_adaptive_protocol,
)
from trading_app.data_storage.regime_support_drift_audits import (
    write_regime_support_drift_audit,
)
from trading_app.research.regime_support_drift_audit import (
    audit_regime_support_and_drift,
)

DEFAULT_ADAPTER = Path(
    "data/features/xauusd/regime_adaptive/"
    "icmarkets-xauusd-regime-adaptive-event-evidence-v3-20260802-01"
)
DEFAULT_OUTPUT_ROOT = Path("data/research/xauusd/regime_support_drift_audits")
_FLAGS = {
    "source_feature_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "thresholds_changed": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def run_regime_support_drift_audit(
    *,
    adapter_path: Path,
    audit_id: str,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Verify complete lineage, then summarize existing gate fields only."""

    adapter_root = adapter_path if adapter_path.is_dir() else adapter_path.parent
    adapter_manifest = load_regime_adaptive_dataset(adapter_root)
    adapter_request = _load(adapter_root / "request.json")
    adapter_quality = _load(adapter_root / "quality_report.json")
    if adapter_quality.get("interpretation", {}).get("status") != (
        "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS"
    ):
        raise ValueError("adapter does not have the reviewed evaluation-row block")

    base_root = Path(str(adapter_request["base_adapter"]))
    base_manifest = load_regime_adaptive_dataset(base_root)
    if _sha256(base_root / "manifest.json") != adapter_request[
        "base_adapter_manifest_sha256"
    ]:
        raise ValueError("base adapter changed after event integration")
    evidence_root = Path(str(adapter_request["event_evidence"]))
    load_historical_event_schedule_evidence(evidence_root)
    if _sha256(evidence_root / "manifest.json") != adapter_request[
        "event_evidence_manifest_sha256"
    ]:
        raise ValueError("event evidence changed after integration")

    base_request = _load(base_root / "request.json")
    protocol_root = Path(str(base_request["protocol"]))
    protocol = load_regime_adaptive_protocol(protocol_root)
    if protocol["protocol_sha256"] != base_request["protocol_sha256"]:
        raise ValueError("base adapter uses a different regime protocol")
    support = protocol["regime_support"]
    warning = float(support["drift_warning_threshold"])
    block = float(support["drift_block_threshold"])

    annotation_record = adapter_manifest["files"]["checkpoint_annotations"]
    annotations = _read_rows(adapter_root / str(annotation_record["path"]))
    if len(annotations) != int(annotation_record["row_count"]):
        raise ValueError("canonical adapter annotation count changed")
    audit = audit_regime_support_and_drift(
        annotations,
        warning_threshold=warning,
        block_threshold=block,
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_regime_support_drift_audit_request",
        "audit_id": audit_id,
        "created_at": datetime.now(UTC).isoformat(),
        "adapter": str(adapter_root),
        "adapter_manifest_sha256": _sha256(adapter_root / "manifest.json"),
        "adapter_annotations_sha256": annotation_record["sha256"],
        "adapter_support_reference_sha256": adapter_manifest["files"][
            "support_reference"
        ]["sha256"],
        "base_adapter": str(base_root),
        "base_adapter_manifest_sha256": _sha256(base_root / "manifest.json"),
        "event_evidence": str(evidence_root),
        "event_evidence_manifest_sha256": _sha256(
            evidence_root / "manifest.json"
        ),
        "regime_protocol": str(protocol_root),
        "regime_protocol_sha256": protocol["protocol_sha256"],
        "warning_threshold": warning,
        "block_threshold": block,
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_regime_support_drift_audit_report",
        "audit_id": audit_id,
        "adapter_dataset_id": adapter_manifest["dataset_id"],
        "base_adapter_dataset_id": base_manifest["dataset_id"],
        **audit,
        **_FLAGS,
    }
    return write_regime_support_drift_audit(
        output_root=output_root,
        audit_id=audit_id,
        request=request,
        report=report,
    )


def _read_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("regime annotation must be a JSON object")
                rows.append(value)
    return rows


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
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--adapter", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = run_regime_support_drift_audit(
            adapter_path=args.adapter,
            audit_id=args.audit_id,
            output_root=args.output_root,
        )
        report = _load(manifest.parent / "report.json")
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as error:
        print(f"regime support/drift audit failed safely: {error}", file=sys.stderr)
        return 2
    evaluation = report["evaluation"]
    gates = evaluation["gate_survival"]
    print(f"status={report['interpretation']['status']}")
    print(
        f"evaluation_rows={evaluation['rows']} "
        f"event_normal={gates['event_normal_only']} "
        f"support_only={gates['row_support_only']} "
        f"drift_only={gates['drift_only']} "
        f"all_gates={gates['all_frozen_gates']}"
    )
    print(
        f"event_support={gates['event_and_support']} "
        f"event_drift={gates['event_and_drift']}"
    )
    print(
        "features=False outcomes=False thresholds_changed=False training=False "
        "pnl=False mt5=False orders=False"
    )
    print(f"next_action={report['interpretation']['next_action']}")
    print(f"wrote regime support/drift audit {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
