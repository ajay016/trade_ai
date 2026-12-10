"""Resumable read-only MT5 collector for the locked hybrid context symbols."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from trading_app.config import Settings, load_settings
from trading_app.data_storage.cross_asset_hybrid_protocols import (
    load_hybrid_context_protocol,
)
from trading_app.data_storage.cross_asset_m1 import (
    CrossAssetChunkResult,
    CrossAssetChunkStatus,
    cross_asset_chunk_manifest,
    load_cross_asset_m1_chunk,
    prepare_cross_asset_collection,
    write_cross_asset_progress,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError
from trading_app.services.mt5_cross_asset_m1 import (
    _chunks,
    _close,
    _collect_one,
    _initialize,
    _metadata_by_symbol,
    _print_report,
    _validate_settings,
)
from trading_app.services.mt5_cross_asset_probe import _verify_broker_identity
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

DEFAULT_PROTOCOL = Path(
    "data/research_protocols/xauusd/cross_asset_hybrid/"
    "icmarkets-xauusd-hybrid-context-v1-20260806-01"
)
EXPECTED_SYMBOLS = ("XAGUSD", "US500", "US30")
CHUNK_DAYS = 7


def collect_hybrid_context_m1(
    settings: Settings,
    *,
    collection_id: str,
    protocol_path: Path = DEFAULT_PROTOCOL,
    maximum_new_chunks: int = 3,
    gateway: MT5MarketDataGateway | None = None,
) -> Path:
    """Collect only the three MT5 sources authorized by the hybrid protocol."""

    if maximum_new_chunks < 0:
        raise ValueError("maximum_new_chunks must be zero or positive")
    _validate_settings(settings)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_hybrid_context_protocol(protocol_root)
    sources = _locked_mt5_sources(protocol)
    start = datetime.fromisoformat(protocol["chronology"]["development_start"])
    end = datetime.fromisoformat(protocol["chronology"]["development_end_exclusive"])
    chunks = list(_chunks(start, end, CHUNK_DAYS))
    request = {
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol["protocol_sha256"],
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "broker_pricing_type": settings.broker_pricing_type.value,
        "account_type": settings.account_type,
        "context_for": "XAUUSD",
        "context_symbols_are_tradeable": False,
        "broker_symbols": list(EXPECTED_SYMBOLS),
        "required_broker_symbols": ["XAGUSD", "US500"],
        "auxiliary_broker_symbols": ["US30"],
        "requested_start": start.isoformat(),
        "requested_end": end.isoformat(),
        "timeframe": "M1",
        "chunk_days": CHUNK_DAYS,
        "history_time_offset_mode": settings.mt5_history_offset_mode.value,
        "raw_market_prices_persisted": True,
        "feature_values_built": False,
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
    root = prepare_cross_asset_collection(
        data_dir=settings.data_dir,
        collection_id=collection_id,
        request=request,
    )
    active = gateway if gateway is not None else build_real_xauusd_gateway(settings)
    owned = gateway is None
    results: list[CrossAssetChunkResult] = []
    new_attempts = 0
    try:
        try:
            _initialize(active)
            _verify_broker_identity(settings, active.get_demo_identity())
            metadata = _metadata_by_symbol(active.list_symbol_metadata(), sources)
        except (LookupError, MT5GatewayError, OSError, TypeError, ValueError) as error:
            failure = CrossAssetChunkResult(
                broker_symbol="COLLECTION_PREFLIGHT",
                chunk_id="preflight",
                requested_start=start,
                requested_end=end,
                status=CrossAssetChunkStatus.FAILED,
                error=str(error),
            )
            write_cross_asset_progress(
                collection_root=root,
                expected_chunk_count=len(chunks) * len(sources),
                last_run_results=[failure],
            )
            raise
        # Date-major ordering means the default three-attempt smoke run checks
        # all sources over the same week instead of going deep on one symbol.
        for chunk_start, chunk_end in chunks:
            for source in sources:
                symbol = str(source["broker_symbol"])
                chunk_id = f"{chunk_start:%Y%m%d}-{chunk_end:%Y%m%d}-m1"
                existing = cross_asset_chunk_manifest(root, symbol, chunk_id)
                if existing.exists():
                    result = load_cross_asset_m1_chunk(existing)
                else:
                    if maximum_new_chunks and new_attempts >= maximum_new_chunks:
                        break
                    new_attempts += 1
                    result = _collect_one(
                        active,
                        collection_root=root,
                        collection_id=collection_id,
                        protocol=protocol,
                        source=source,
                        metadata=metadata[symbol],
                        chunk_start=chunk_start,
                        chunk_end=chunk_end,
                        history_offset_mode=settings.mt5_history_offset_mode.value,
                    )
                results.append(result)
            if maximum_new_chunks and new_attempts >= maximum_new_chunks:
                break
    finally:
        if owned:
            _close(active)
    return write_cross_asset_progress(
        collection_root=root,
        expected_chunk_count=len(chunks) * len(sources),
        last_run_results=results,
    )


def hybrid_context_collection_status(settings: Settings, collection_id: str) -> Path:
    """Refresh hash-verified progress without opening MT5."""

    root = (
        settings.data_dir
        / "raw"
        / "mt5"
        / "xauusd"
        / "cross_asset_context"
        / collection_id
    )
    request = _load(root / "request.json")
    if tuple(request.get("broker_symbols", ())) != EXPECTED_SYMBOLS:
        raise ValueError("collection is not the locked hybrid MT5 source set")
    start = datetime.fromisoformat(request["requested_start"])
    end = datetime.fromisoformat(request["requested_end"])
    expected = len(list(_chunks(start, end, int(request["chunk_days"])))) * len(
        EXPECTED_SYMBOLS
    )
    return write_cross_asset_progress(
        collection_root=root,
        expected_chunk_count=expected,
        last_run_results=None,
    )


def _locked_mt5_sources(protocol: Mapping[str, Any]) -> list[dict[str, Any]]:
    selected = []
    for row in list(protocol["sources"]["required"]) + list(
        protocol["sources"]["auxiliary"]
    ):
        if row.get("provider") != "ICMARKETS_MT5":
            continue
        selected.append(
            {
                "broker_symbol": str(row["series_or_symbol"]),
                "category": str(row["role"]),
                "role": str(row["requirement"]),
                "tradeable": bool(row["tradeable"]),
            }
        )
    symbols = tuple(row["broker_symbol"] for row in selected)
    if symbols != EXPECTED_SYMBOLS or any(row["tradeable"] for row in selected):
        raise ValueError("hybrid protocol MT5 source set changed")
    return selected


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
    subparsers = parser.add_subparsers(dest="command", required=True)
    collect = subparsers.add_parser("collect")
    collect.add_argument("--collection-id", required=True)
    collect.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    collect.add_argument("--max-new-chunks", type=int, default=3)
    status = subparsers.add_parser("status")
    status.add_argument("--collection-id", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = load_settings(args.env_file)
        if args.command == "collect":
            report = collect_hybrid_context_m1(
                settings,
                collection_id=args.collection_id,
                protocol_path=args.protocol,
                maximum_new_chunks=args.max_new_chunks,
                gateway=None,
            )
        else:
            report = hybrid_context_collection_status(settings, args.collection_id)
    except (FileNotFoundError, KeyError, MT5GatewayError, OSError, TypeError, ValueError) as error:
        print(f"hybrid context M1 collection failed safely: {error}", file=sys.stderr)
        return 2
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
