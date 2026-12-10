"""Derive hybrid context bars and audit collection quality without outcomes."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

from trading_app.config import Settings, load_settings
from trading_app.data_storage.cross_asset_hybrid_protocols import (
    load_hybrid_context_protocol,
)
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.hybrid_context_quality import (
    load_verified_hybrid_chunk,
    write_hybrid_quality_artifact,
)
from trading_app.research.bar_resampling import ResampleResult
from trading_app.research.hybrid_context_quality import (
    HybridChunkAnalysis,
    analyze_hybrid_chunk,
    build_hybrid_quality_report,
)
from trading_app.services.mt5_cross_asset_m1 import _validate_settings
from trading_app.services.mt5_hybrid_context_m1 import DEFAULT_PROTOCOL

DEFAULT_XAUUSD_SOURCE = Path(
    "data/raw/mt5/xauusd/bar_history/icmarkets-icmarkets-demo-xauusd/"
    "icmarkets-xauusd-m1-two-year-01"
)


def audit_hybrid_context_quality(
    settings: Settings,
    *,
    collection_root: Path,
    audit_id: str,
    xauusd_source: Path = DEFAULT_XAUUSD_SOURCE,
    protocol_path: Path = DEFAULT_PROTOCOL,
) -> Path:
    """Create a partial or final immutable quality-and-derivation artifact."""

    _validate_settings(settings)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_hybrid_context_protocol(protocol_root)
    collection_request_path = collection_root / "request.json"
    collection_request = _load(collection_request_path)
    _validate_collection_request(collection_request, protocol)
    manifests = tuple(
        sorted((collection_root / "symbols").glob("*/chunks/*/manifest.json"))
    )
    if not manifests:
        raise ValueError("hybrid collection contains no saved M1 chunks")

    # The first pass retains summaries only. Full bar arrays are deliberately
    # released per chunk so a two-year audit does not require multi-gigabyte RAM.
    summaries = []
    for manifest_path in manifests:
        analysis = _analyze(manifest_path, protocol)
        summaries.append(_compact(analysis))
    xauusd_days, xauusd_hash, xauusd_manifests = _xauusd_days(xauusd_source)
    report = build_hybrid_quality_report(
        protocol=protocol,
        collection_request=collection_request,
        analyses=summaries,
        xauusd_trading_days=xauusd_days,
        xauusd_source_sha256=xauusd_hash,
    )
    request = {
        "source": "xauusd_hybrid_mt5_context_quality_audit",
        "audit_id": audit_id,
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol["protocol_sha256"],
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "collection_root": str(collection_root),
        "collection_request_sha256": _sha256(collection_request_path),
        "source_chunk_manifest_sha256": {
            str(path): _sha256(path) for path in manifests
        },
        "xauusd_source": str(xauusd_source),
        "xauusd_source_request_sha256": xauusd_hash,
        "xauusd_source_chunk_manifest_sha256": xauusd_manifests,
        "derived_timeframes": ["M5", "M15", "H1"],
        "alignment": "UTC_EPOCH_ALIGNED_COMPLETE_BUCKETS_ONLY",
        "incomplete_bucket_policy": "DROP_AND_REPORT",
        "fred_observation_values_opened": False,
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
    output_root = settings.data_dir / "research" / "xauusd" / "hybrid_context_quality"
    return write_hybrid_quality_artifact(
        output_root=output_root,
        audit_id=audit_id,
        request=request,
        report=report,
        # The second pass streams one chunk's derived data at a time into the
        # immutable artifact; it never opens targets or outcome files.
        analyses=(_analyze(path, protocol) for path in manifests),
    )


def _analyze(path: Path, protocol: dict[str, Any]) -> HybridChunkAnalysis:
    verified = load_verified_hybrid_chunk(
        path,
        protocol_id=str(protocol["protocol_id"]),
        protocol_sha256=str(protocol["protocol_sha256"]),
    )
    manifest = verified.manifest
    return analyze_hybrid_chunk(
        broker_symbol=str(manifest["broker_symbol"]),
        chunk_id=str(manifest["chunk_id"]),
        source_manifest_path=str(path),
        source_manifest_sha256=_sha256(path),
        source_bars_sha256=str(manifest["files"]["bars"]["sha256"]),
        requested_start=str(manifest["requested_start"]),
        requested_end=str(manifest["requested_end"]),
        quality_state=str(manifest["quality"]["quality_state"]),
        bars=verified.bars,
    )


def _compact(value: HybridChunkAnalysis) -> HybridChunkAnalysis:
    """Discard price arrays while preserving counts needed by the report."""

    derived = tuple(replace(result, bars=()) for result in value.derived)
    return replace(value, bars=(), derived=derived)


def _xauusd_days(source: Path) -> tuple[set[date], str, dict[str, str]]:
    request_path = source / "request.json"
    request = _load(request_path)
    if request.get("broker_symbol") != "XAUUSD" or request.get("timeframe") != "M1":
        raise ValueError("XAUUSD comparison source must be native XAUUSD M1 history")
    days: set[date] = set()
    hashes = {}
    for manifest_path in discover_m1_chunk_manifests(source):
        _, bars = load_verified_m1_chunk(manifest_path)
        days.update(row.start_time.date() for row in bars)
        hashes[str(manifest_path)] = _sha256(manifest_path)
    return days, _sha256(request_path), hashes


def _validate_collection_request(
    request: dict[str, Any], protocol: dict[str, Any]
) -> None:
    expected = {
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol["protocol_sha256"],
        "broker_symbols": ["XAGUSD", "US500", "US30"],
        "required_broker_symbols": ["XAGUSD", "US500"],
        "auxiliary_broker_symbols": ["US30"],
        "timeframe": "M1",
        "context_symbols_are_tradeable": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    for key, value in expected.items():
        if request.get(key) != value:
            raise ValueError(f"hybrid collection request mismatch: {key}")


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
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--collection", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--xauusd-source", type=Path, default=DEFAULT_XAUUSD_SOURCE)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = audit_hybrid_context_quality(
            load_settings(args.env_file),
            collection_root=args.collection,
            audit_id=args.audit_id,
            xauusd_source=args.xauusd_source,
            protocol_path=args.protocol,
        )
        report = _load(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid context quality audit failed safely: {error}", file=sys.stderr)
        return 2
    print(
        f"hybrid quality status={report['status']} "
        f"chunks={report['verified_chunk_count']}/{report['expected_chunk_count']} "
        f"common_days={report['required_common_trading_day_count']}"
    )
    for symbol, row in report["symbol_reports"].items():
        print(
            f"  symbol={symbol} coverage={row['chunk_coverage']:.6f} "
            f"m1={row['m1_bar_count']} days={row['trading_day_count']} "
            f"M5={row['derived']['M5']['complete_bar_count']} "
            f"M15={row['derived']['M15']['complete_bar_count']} "
            f"H1={row['derived']['H1']['complete_bar_count']}"
        )
    print("targets=False outcomes=False training=False pnl=False orders=False")
    print(f"wrote hybrid quality artifact {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
