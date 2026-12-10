"""Build the locked v2 paired XAUUSD control/treatment feature dataset."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

from trading_app.data_storage.hybrid_context_quality import (
    load_hybrid_quality_artifact,
)
from trading_app.data_storage.hybrid_features import (
    derived_context_bar_iterators,
    iter_verified_base_feature_rows,
    write_paired_hybrid_feature_dataset,
)
from trading_app.data_storage.hybrid_fred_asof import (
    load_hybrid_fred_asof_audit,
)
from trading_app.data_storage.hybrid_source_protocols_v2 import (
    load_hybrid_source_protocol_v2,
)
from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.research.hybrid_features import (
    HybridFeatureStats,
    MACRO_MAX_AGE_DAYS,
    MARKET_MAX_AGE_MINUTES,
    build_macro_states,
    build_market_series,
    generate_paired_hybrid_rows,
    hybrid_context_feature_names,
)


def build_hybrid_feature_dataset(
    *,
    protocol_path: Path,
    base_features: Path,
    context_quality: Path,
    fred_asof_audit: Path,
    macro_snapshot: Path,
    output_root: Path,
    dataset_id: str,
) -> Path:
    """Verify frozen sources, join past-only context, and write paired rows."""

    protocol = load_hybrid_source_protocol_v2(protocol_path)
    context_report = load_hybrid_quality_artifact(context_quality)
    fred_report = load_hybrid_fred_asof_audit(fred_asof_audit)
    macro_observations, macro_manifest = load_macro_snapshot(macro_snapshot)
    base_manifest = _load(base_features / "manifest.json")
    base_request = _load(base_features / "request.json")
    _validate_bindings(
        protocol=protocol,
        context_quality=context_quality,
        context_report=context_report,
        fred_asof_audit=fred_asof_audit,
        fred_report=fred_report,
        macro_snapshot=macro_snapshot,
        macro_manifest=macro_manifest,
        base_manifest=base_manifest,
        base_request=base_request,
    )
    control_names = tuple(str(value) for value in base_manifest["feature_names"])
    context_names = hybrid_context_feature_names()
    stats = HybridFeatureStats()
    market_series = build_market_series(
        derived_context_bar_iterators(context_quality)
    )
    macro_states = build_macro_states(macro_observations)
    chronology = protocol["chronology"]
    rows = generate_paired_hybrid_rows(
        base_rows=iter_verified_base_feature_rows(base_features),
        market_series=market_series,
        macro_states=macro_states,
        development_start=datetime.fromisoformat(chronology["development_start"]),
        development_end_exclusive=datetime.fromisoformat(
            chronology["development_end_exclusive"]
        ),
        stats=stats,
    )
    request = {
        "source": "xauusd_paired_hybrid_feature_dataset",
        "dataset_id": dataset_id,
        "protocol": str(protocol_path),
        "protocol_sha256": protocol["protocol_sha256"],
        "protocol_manifest_sha256": _sha256(_manifest_path(protocol_path)),
        "base_features": str(base_features),
        "base_feature_manifest_sha256": _sha256(base_features / "manifest.json"),
        "context_quality": str(context_quality),
        "context_quality_manifest_sha256": _sha256(
            _manifest_path(context_quality)
        ),
        "fred_asof_audit": str(fred_asof_audit),
        "fred_asof_audit_manifest_sha256": _sha256(
            _manifest_path(fred_asof_audit)
        ),
        "macro_snapshot": str(macro_snapshot),
        "macro_snapshot_manifest_sha256": _sha256(
            macro_snapshot / "manifest.json"
        ),
        "development_start": chronology["development_start"],
        "development_end_exclusive": chronology["development_end_exclusive"],
        "market_join": "BACKWARD_ASOF_COMPLETED_DERIVED_BARS_ONLY",
        "market_max_age_minutes": dict(MARKET_MAX_AGE_MINUTES),
        "macro_join": "LATEST_VERSION_AVAILABLE_AT_OR_BEFORE_CHECKPOINT",
        "macro_max_age_days": MACRO_MAX_AGE_DAYS,
        "stale_value_policy": "VALUE_NULL_WITH_AVAILABLE_AGE_AND_STALE_FLAGS",
        "control": "EXACT_EXISTING_XAUUSD_FEATURE_MAPPING",
        "treatment": "CONTROL_PLUS_HYBRID_CONTEXT_FEATURE_MAPPING",
        "same_checkpoints_required": True,
        "context_symbols_are_tradeable": False,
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
    return write_paired_hybrid_feature_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=rows,
        control_feature_names=control_names,
        context_feature_names=context_names,
        stats=stats,
    )


def _validate_bindings(
    *,
    protocol: dict[str, Any],
    context_quality: Path,
    context_report: dict[str, Any],
    fred_asof_audit: Path,
    fred_report: dict[str, Any],
    macro_snapshot: Path,
    macro_manifest: dict[str, Any],
    base_manifest: dict[str, Any],
    base_request: dict[str, Any],
) -> None:
    evidence = protocol["evidence"]["artifact_hashes"]
    if _sha256(_manifest_path(context_quality)) != evidence[
        "mt5_quality_manifest_sha256"
    ]:
        raise ValueError("v2 protocol MT5 quality artifact hash mismatch")
    if _sha256(_manifest_path(fred_asof_audit)) != evidence[
        "fred_v1_audit_manifest_sha256"
    ]:
        raise ValueError("v2 protocol FRED audit artifact hash mismatch")
    if context_report.get("status") != "MT5_QUALITY_GATE_PASSED_FRED_ASOF_AUDIT_REQUIRED":
        raise ValueError("hybrid MT5 source quality did not pass")
    if fred_report.get("status") != "FRED_ASOF_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN":
        raise ValueError("v2 requires the preserved v1 FRED result")
    if _sha256(macro_snapshot / "manifest.json") != fred_report.get(
        "fred_snapshot_manifest_sha256"
    ):
        raise ValueError("FRED audit and macro snapshot hash mismatch")
    if macro_manifest.get("collection_id") != fred_report.get(
        "fred_snapshot_collection_id"
    ):
        raise ValueError("FRED audit and macro snapshot identity mismatch")
    if base_manifest.get("source") != "xauusd_m1_checkpoint_features":
        raise ValueError("unsupported base feature source")
    # The legacy XAUUSD feature manifest predates explicit capability flags;
    # its hash-bound request is the authoritative safety declaration.
    for document in (macro_manifest, base_request):
        if document.get("ml_training_performed") is not False:
            raise ValueError("feature source unexpectedly performed ML training")
        if document.get("orders_enabled") is not False:
            raise ValueError("feature source unexpectedly enabled orders")


def _manifest_path(path: Path) -> Path:
    return path if path.name == "manifest.json" else path / "manifest.json"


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
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--base-features", type=Path, required=True)
    parser.add_argument("--context-quality", type=Path, required=True)
    parser.add_argument("--fred-asof-audit", type=Path, required=True)
    parser.add_argument("--macro-snapshot", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/features/xauusd/hybrid_context"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = build_hybrid_feature_dataset(
            protocol_path=args.protocol,
            base_features=args.base_features,
            context_quality=args.context_quality,
            fred_asof_audit=args.fred_asof_audit,
            macro_snapshot=args.macro_snapshot,
            output_root=args.output_root,
            dataset_id=args.dataset_id,
        )
        manifest = _load(manifest_path)
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid feature dataset failed safely: {error}", file=sys.stderr)
        return 1
    print(
        f"wrote paired hybrid features {manifest_path.parent} "
        f"rows={manifest['row_count']} dates={manifest['trading_date_count']} "
        f"control_features={len(manifest['control_feature_names'])} "
        f"treatment_features={manifest['treatment_feature_count']} "
        f"status={manifest['status']} outcomes_opened=False ml_training=False "
        "orders_enabled=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
