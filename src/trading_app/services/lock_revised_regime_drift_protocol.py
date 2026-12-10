"""Lock one sample-capacity-aware drift method before adapter rerun."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    load_regime_adaptive_protocol,
)
from trading_app.data_storage.regime_support_drift_audits import (
    load_regime_support_drift_audit,
)
from trading_app.data_storage.revised_regime_drift_protocols import (
    write_revised_regime_drift_protocol,
)
from trading_app.research.revised_regime_drift_protocol import (
    build_revised_regime_drift_protocol,
)

DEFAULT_ADAPTER = Path(
    "data/features/xauusd/regime_adaptive/"
    "icmarkets-xauusd-regime-adaptive-event-evidence-v3-20260802-01"
)
DEFAULT_AUDIT = Path(
    "data/research/xauusd/regime_support_drift_audits/"
    "icmarkets-xauusd-regime-support-drift-v2-20260802-01"
)
DEFAULT_OUTPUT_ROOT = Path("data/research_protocols/xauusd/revised_regime_drift")


def lock_revised_regime_drift_protocol(
    *,
    adapter_path: Path,
    capacity_audit_path: Path,
    protocol_id: str,
    reviewed_at: datetime,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Verify the no-outcome failure evidence and persist replacement rules."""

    if reviewed_at.tzinfo is None or reviewed_at.utcoffset() is None:
        raise ValueError("reviewed_at must be timezone-aware")
    adapter_root = adapter_path if adapter_path.is_dir() else adapter_path.parent
    audit_root = (
        capacity_audit_path
        if capacity_audit_path.is_dir()
        else capacity_audit_path.parent
    )
    adapter_manifest = load_regime_adaptive_dataset(adapter_root)
    adapter_quality_path = adapter_root / "quality_report.json"
    adapter_quality = _load(adapter_quality_path)
    if adapter_quality.get("interpretation", {}).get("status") != (
        "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS"
    ):
        raise ValueError("adapter does not have the reviewed evaluation block")

    audit_manifest = load_regime_support_drift_audit(audit_root)
    audit_request = _load(audit_root / "request.json")
    audit_report_path = audit_root / "report.json"
    audit_report = _load(audit_report_path)
    if audit_request.get("adapter_manifest_sha256") != _sha256(
        adapter_root / "manifest.json"
    ):
        raise ValueError("capacity audit is bound to a different adapter")
    if audit_report.get("interpretation", {}).get("status") != (
        "BLOCKED_DRIFT_GATE_HAS_ZERO_EVENT_NORMAL_EVALUATION_SURVIVORS"
    ):
        raise ValueError("capacity audit does not prove the reviewed drift block")

    original_root = Path(str(audit_request["regime_protocol"]))
    original = load_regime_adaptive_protocol(original_root)
    if original["protocol_sha256"] != audit_request["regime_protocol_sha256"]:
        raise ValueError("capacity audit uses a different original protocol")
    evaluation = audit_report["evaluation"]
    gates = evaluation["gate_survival"]
    samples = evaluation["drift"]["prior_window_rows"]
    protocol = build_revised_regime_drift_protocol(
        protocol_id=protocol_id,
        reviewed_on=reviewed_at.astimezone(UTC).isoformat(),
        original_regime_protocol=str(original_root),
        original_regime_protocol_manifest_sha256=_sha256(
            original_root / "manifest.json"
        ),
        original_regime_protocol_sha256=str(original["protocol_sha256"]),
        evidence_backed_adapter=str(adapter_root),
        evidence_backed_adapter_manifest_sha256=_sha256(
            adapter_root / "manifest.json"
        ),
        evidence_backed_adapter_quality_sha256=_sha256(adapter_quality_path),
        capacity_audit=str(audit_root),
        capacity_audit_manifest_sha256=_sha256(audit_root / "manifest.json"),
        capacity_audit_report_sha256=_sha256(audit_report_path),
        measured_evaluation_rows=int(evaluation["rows"]),
        measured_event_support_rows=int(gates["event_and_support"]),
        measured_drift_survivors=int(gates["drift_only"]),
        measured_psi_rows=int(samples["count"]),
        measured_median_current_sample=float(samples["median"]),
        measured_maximum_current_sample=int(samples["maximum"]),
    )
    return write_revised_regime_drift_protocol(
        output_root=output_root,
        protocol=protocol,
    )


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
    parser.add_argument("--adapter", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--capacity-audit", type=Path, default=DEFAULT_AUDIT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument(
        "--reviewed-at",
        type=_parse_datetime,
        default=datetime.now(UTC),
        help="Aware review timestamp; defaults to current UTC time.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = lock_revised_regime_drift_protocol(
            adapter_path=args.adapter,
            capacity_audit_path=args.capacity_audit,
            protocol_id=args.protocol_id,
            reviewed_at=args.reviewed_at,
            output_root=args.output_root,
        )
        protocol = _load(manifest.parent / "protocol.json")
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as error:
        print(f"revised drift protocol failed safely: {error}", file=sys.stderr)
        return 2
    drift = protocol["replacement_drift"]
    print(f"status={protocol['interpretation']['status']}")
    print(
        f"method={drift['method_id']} grouping={drift['grouping']} "
        f"window_hours={drift['maximum_current_age_hours']} "
        f"bins=5 min_reference={drift['minimum_reference_observations_per_session']} "
        f"min_current={drift['minimum_current_observations']}"
    )
    print(
        f"warning={drift['warning_threshold']} block={drift['block_threshold']} "
        "thresholds_changed=False"
    )
    print(
        "features=False outcomes=False test=False holdout=False prospective=False "
        "training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={protocol['interpretation']['next_action']}")
    print(f"wrote revised drift protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
