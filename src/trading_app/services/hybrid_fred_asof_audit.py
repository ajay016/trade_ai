"""Audit point-in-time FRED coverage for the passed hybrid MT5 dataset."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Sequence

from trading_app.config import Settings, load_settings
from trading_app.data_storage.cross_asset_hybrid_protocols import (
    load_hybrid_context_protocol,
)
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.hybrid_context_quality import (
    load_hybrid_quality_artifact,
    load_verified_hybrid_chunk,
)
from trading_app.data_storage.hybrid_fred_asof import (
    sha256_file,
    write_hybrid_fred_asof_audit,
)
from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.research.hybrid_fred_asof import audit_hybrid_fred_asof
from trading_app.services.hybrid_context_quality_audit import DEFAULT_XAUUSD_SOURCE
from trading_app.services.mt5_cross_asset_m1 import _validate_settings
from trading_app.services.mt5_hybrid_context_m1 import DEFAULT_PROTOCOL

DEFAULT_FRED_SNAPSHOT = Path(
    "data/raw/macro/fred_vintages/fred-xauusd-vintages-20260703-01"
)
DEFAULT_COLLECTION = Path(
    "data/raw/mt5/xauusd/cross_asset_context/"
    "icmarkets-xauusd-hybrid-m1-development-01"
)
DEFAULT_MT5_QUALITY = Path(
    "data/research/xauusd/hybrid_context_quality/"
    "icmarkets-xauusd-hybrid-quality-full-20260806-01"
)


def run_hybrid_fred_asof_audit(
    settings: Settings,
    *,
    audit_id: str,
    mt5_quality: Path = DEFAULT_MT5_QUALITY,
    collection_root: Path = DEFAULT_COLLECTION,
    xauusd_source: Path = DEFAULT_XAUUSD_SOURCE,
    macro_snapshot: Path = DEFAULT_FRED_SNAPSHOT,
    protocol_path: Path = DEFAULT_PROTOCOL,
) -> Path:
    """Require safe, fresh FRED context at every common development date."""

    _validate_settings(settings)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_hybrid_context_protocol(protocol_root)
    mt5_report = load_hybrid_quality_artifact(mt5_quality)
    if mt5_report.get("status") != "MT5_QUALITY_GATE_PASSED_FRED_ASOF_AUDIT_REQUIRED":
        raise ValueError("full MT5 hybrid quality gate has not passed")
    if mt5_report.get("protocol_sha256") != protocol.get("protocol_sha256"):
        raise ValueError("MT5 quality artifact protocol hash mismatch")

    checkpoints = _common_checkpoints(
        collection_root=collection_root,
        xauusd_source=xauusd_source,
        protocol=protocol,
    )
    if len(checkpoints) != int(mt5_report["required_common_trading_day_count"]):
        raise ValueError("reconstructed common trading-day count changed")
    observations, macro_manifest = load_macro_snapshot(macro_snapshot)
    expected_fred_hash = protocol["evidence"]["fred_snapshot"]["manifest_sha256"]
    actual_fred_hash = sha256_file(macro_snapshot / "manifest.json")
    if actual_fred_hash != expected_fred_hash:
        raise ValueError("FRED snapshot manifest hash differs from locked protocol")
    if macro_manifest.get("collection_id") != protocol["evidence"]["fred_snapshot"].get(
        "collection_id"
    ):
        raise ValueError("FRED snapshot collection ID differs from locked protocol")

    fred_sources = [
        row
        for row in list(protocol["sources"]["required"])
        + list(protocol["sources"]["auxiliary"])
        if row["provider"] == "FRED_ALFRED"
    ]
    required = [
        str(row["series_or_symbol"])
        for row in fred_sources
        if row["requirement"] == "REQUIRED"
    ]
    auxiliary = [
        str(row["series_or_symbol"])
        for row in fred_sources
        if row["requirement"] == "AUXILIARY"
    ]
    result = audit_hybrid_fred_asof(
        observations=observations,
        checkpoints=checkpoints,
        required_series=required,
        auxiliary_series=auxiliary,
        maximum_age_days=int(protocol["frequency_contract"]["maximum_fred_age_days"]),
        required_coverage=float(
            protocol["quality_gate"]["fred_strict_asof_coverage_required"]
        ),
    )
    status = (
        "HYBRID_SOURCE_QUALITY_GATE_PASSED_FEATURE_PROTOCOL_ALLOWED"
        if result["gate_passed"]
        else "FRED_ASOF_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN"
    )
    report = {
        "schema_version": 1,
        "source": "xauusd_hybrid_fred_asof_audit",
        "audit_id": audit_id,
        "status": status,
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol["protocol_sha256"],
        "mt5_quality_status": mt5_report["status"],
        "fred_snapshot_collection_id": macro_manifest["collection_id"],
        "fred_snapshot_manifest_sha256": actual_fred_hash,
        "result": result,
        "interpretation": {
            "mt5_quality_passed": True,
            "fred_asof_quality_passed": bool(result["gate_passed"]),
            "source_quality_can_approve_model": False,
            "feature_protocol_allowed": bool(result["gate_passed"]),
            "next_action": (
                "LOCK_HYBRID_FEATURE_ABLATION_PROTOCOL"
                if result["gate_passed"]
                else "STOP_HYBRID_BRANCH_BEFORE_FEATURE_JOIN"
            ),
        },
        "macro_observation_values_opened": True,
        "macro_observation_values_persisted_in_audit": False,
        "source_target_values_opened": False,
        "source_outcome_tables_opened": False,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    request = {
        "source": "xauusd_hybrid_fred_asof_audit",
        "audit_id": audit_id,
        "protocol_path": str(protocol_root),
        "protocol_manifest_sha256": sha256_file(protocol_root / "manifest.json"),
        "mt5_quality_path": str(mt5_quality),
        "mt5_quality_manifest_sha256": sha256_file(mt5_quality / "manifest.json"),
        "collection_root": str(collection_root),
        "collection_request_sha256": sha256_file(collection_root / "request.json"),
        "xauusd_source": str(xauusd_source),
        "xauusd_request_sha256": sha256_file(xauusd_source / "request.json"),
        "macro_snapshot": str(macro_snapshot),
        "macro_manifest_sha256": actual_fred_hash,
        "required_series": required,
        "auxiliary_series": auxiliary,
        "checkpoint_policy": result["checkpoint_policy"],
        "outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    output_root = settings.data_dir / "research" / "xauusd" / "hybrid_fred_asof"
    return write_hybrid_fred_asof_audit(
        output_root=output_root,
        audit_id=audit_id,
        request=request,
        report=report,
    )


def _common_checkpoints(
    *, collection_root: Path, xauusd_source: Path, protocol: dict[str, Any]
) -> list[datetime]:
    earliest_xauusd: dict[date, datetime] = {}
    for manifest_path in discover_m1_chunk_manifests(xauusd_source):
        _, bars = load_verified_m1_chunk(manifest_path)
        for row in bars:
            timestamp = row.start_time.astimezone(UTC)
            current = earliest_xauusd.get(timestamp.date())
            if current is None or timestamp < current:
                earliest_xauusd[timestamp.date()] = timestamp
    context_days = {symbol: set() for symbol in ("XAGUSD", "US500")}
    for manifest_path in sorted(
        (collection_root / "symbols").glob("*/chunks/*/manifest.json")
    ):
        raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        symbol = str(raw_manifest.get("broker_symbol"))
        if symbol not in context_days:
            continue
        verified = load_verified_hybrid_chunk(
            manifest_path,
            protocol_id=str(protocol["protocol_id"]),
            protocol_sha256=str(protocol["protocol_sha256"]),
        )
        context_days[symbol].update(
            row.start_time.astimezone(UTC).date() for row in verified.bars
        )
    common = set(earliest_xauusd)
    for days in context_days.values():
        common &= days
    return [earliest_xauusd[value] for value in sorted(common)]


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--mt5-quality", type=Path, default=DEFAULT_MT5_QUALITY)
    parser.add_argument("--collection", type=Path, default=DEFAULT_COLLECTION)
    parser.add_argument("--xauusd-source", type=Path, default=DEFAULT_XAUUSD_SOURCE)
    parser.add_argument("--macro-snapshot", type=Path, default=DEFAULT_FRED_SNAPSHOT)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = run_hybrid_fred_asof_audit(
            load_settings(args.env_file),
            audit_id=args.audit_id,
            mt5_quality=args.mt5_quality,
            collection_root=args.collection,
            xauusd_source=args.xauusd_source,
            macro_snapshot=args.macro_snapshot,
            protocol_path=args.protocol,
        )
        report = _load(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid FRED as-of audit failed safely: {error}", file=sys.stderr)
        return 2
    result = report["result"]
    print(
        f"hybrid FRED status={report['status']} checkpoints={result['checkpoint_count']} "
        f"required_strict={result['all_required_strict_coverage_fraction']:.6f} "
        f"required_fresh={result['all_required_fresh_coverage_fraction']:.6f}"
    )
    for series, row in result["per_series"].items():
        print(
            f"  series={series} requirement={row['requirement']} "
            f"strict={row['strict_coverage_fraction']:.6f} "
            f"fresh={row['fresh_coverage_fraction']:.6f} "
            f"max_age_days={row['maximum_age_days']}"
        )
    print("targets=False outcomes=False training=False pnl=False orders=False")
    print(f"wrote hybrid FRED as-of audit {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
