"""Lock the v3 duration-aware XAUUSD target geometry before v3 outcomes."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from trading_app.data_storage.duration_aware_target_protocols import (
    write_duration_aware_target_protocol,
)
from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol


def lock_duration_aware_target_protocol(
    *,
    source_protocol: Path,
    source_quality_audit: Path,
    protocol_id: str,
    output_root: Path = Path("data/research_protocols/xauusd/dynamic_targets"),
) -> Path:
    """Bind the semantic H1/H4 grid to verified development evidence."""

    base = load_multifidelity_protocol(source_protocol)
    audit_root = (
        source_quality_audit
        if source_quality_audit.is_dir()
        else source_quality_audit.parent
    )
    audit_manifest = _read_json(audit_root / "manifest.json")
    audit_report = _read_json(audit_root / "report.json")
    if audit_manifest.get("source") != "xauusd_dynamic_target_quality_audit":
        raise ValueError("unexpected source quality audit")
    report_record = audit_manifest["files"]["report"]
    if _sha256(audit_root / str(report_record["path"])) != report_record["sha256"]:
        raise ValueError("source quality report hash mismatch")
    if audit_report.get("interpretation", {}).get("status") != (
        "RISK_PROBES_TOO_NARROW_AND_PATH_COVERAGE_SESSION_BIASED"
    ):
        raise ValueError("source audit does not require duration-aware geometry")
    for key in (
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "risk_variant_selection_performed",
        "orders_enabled",
    ):
        if audit_manifest.get(key) is not False:
            raise ValueError(f"source audit has unsafe flag: {key}")

    flags = {
        "development_outcomes_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    protocol: dict[str, Any] = {
        "schema_version": 3,
        "source": "xauusd_duration_aware_target_protocol",
        "protocol_id": protocol_id,
        "status": "LOCKED_BEFORE_V3_OUTCOME_BUILD",
        "created_at": datetime.now(tz=UTC).isoformat(),
        "canonical_symbol": "XAUUSD",
        "broker_name": base["broker_name"],
        "broker_server": base["broker_server"],
        "broker_symbol": base["broker_symbol"],
        "account_pricing_type": base["account_pricing_type"],
        "base_multifidelity_protocol": str(source_protocol),
        "base_multifidelity_protocol_sha256": base["protocol_sha256"],
        "source_quality_audit": str(audit_root),
        "source_quality_manifest_sha256": _sha256(audit_root / "manifest.json"),
        "source_quality_report_sha256": report_record["sha256"],
        "design_reason": (
            "V2 used average one-minute noise for a four-hour boundary; v3 matches "
            "completed past-only H1/H4 range scale to the declared path duration."
        ),
        "risk_boundary_probes": [
            {
                "probe_id": "h1_range_60m_x1",
                "risk_scale_field": "h1_range_ticks",
                "maximum_horizon_minutes": 60,
                "risk_scale_multiple": 1.0,
            },
            {
                "probe_id": "h1_range_60m_x1.5",
                "risk_scale_field": "h1_range_ticks",
                "maximum_horizon_minutes": 60,
                "risk_scale_multiple": 1.5,
            },
            {
                "probe_id": "h4_range_240m_x1",
                "risk_scale_field": "h4_range_ticks",
                "maximum_horizon_minutes": 240,
                "risk_scale_multiple": 1.0,
            },
            {
                "probe_id": "h4_range_240m_x1.5",
                "risk_scale_field": "h4_range_ticks",
                "maximum_horizon_minutes": 240,
                "risk_scale_multiple": 1.5,
            },
        ],
        "grid_rule": "EMIT_ALL_FOUR_VARIANTS_AND_SELECT_NONE_FROM_V3_OUTCOMES",
        "entry_eligibility": {
            "rule": "ICMARKETS_SAME_BROKER_LOCAL_TRADING_DATE",
            "comparison_horizon_minutes": 240,
            "future_quote_availability_used": False,
            "price_outcomes_used": False,
            "all_probes_share_eligible_checkpoints": True,
        },
        "diagnostic_gates": {
            "maximum_acceptable_stop_rate_per_side_probe": 0.75,
            "maximum_acceptable_missing_path_rate": 0.25,
            "maximum_acceptable_group_missing_path_rate": 0.50,
        },
        "fixed_horizon_forces_exit": False,
        "continuation_action_preselected": False,
        "hard_stop_is_a_safety_boundary_not_profit_target": True,
        **flags,
    }
    protocol["protocol_sha256"] = hashlib.sha256(
        json.dumps(protocol, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return write_duration_aware_target_protocol(
        output_root=output_root, protocol=protocol
    )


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
    parser.add_argument("--source-protocol", type=Path, required=True)
    parser.add_argument("--source-quality-audit", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest = lock_duration_aware_target_protocol(
            source_protocol=args.source_protocol,
            source_quality_audit=args.source_quality_audit,
            protocol_id=args.protocol_id,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"duration-aware target protocol failed safely: {exc}", file=sys.stderr)
        return 2
    print("status=LOCKED_BEFORE_V3_OUTCOME_BUILD probes=4 selection=False")
    print("holdout=False prospective=False training=False pnl=False orders=False")
    print(f"wrote duration-aware target protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
