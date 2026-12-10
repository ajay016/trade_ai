"""Resumable read-only MT5 M1 collector for locked XAUUSD context symbols."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings, load_settings
from trading_app.data_storage.bar_history import summarize_bar_chunk
from trading_app.data_storage.cross_asset_collection_protocols import (
    load_cross_asset_collection_protocol,
)
from trading_app.data_storage.cross_asset_m1 import (
    CrossAssetChunkResult,
    CrossAssetChunkStatus,
    cross_asset_chunk_manifest,
    load_cross_asset_m1_chunk,
    prepare_cross_asset_collection,
    write_cross_asset_m1_chunk,
    write_cross_asset_progress,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError, MT5HistoryUnavailableError
from trading_app.schemas import BrokerSymbolMetadata
from trading_app.services.mt5_cross_asset_probe import _verify_broker_identity
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

Clock = Callable[[], datetime]
ChunkCallback = Callable[[CrossAssetChunkResult], None]
DEFAULT_PROTOCOL = Path(
    "data/research_protocols/xauusd/cross_asset_collection/"
    "icmarkets-xauusd-cross-asset-collection-v1-20260803-01"
)


def collect_cross_asset_m1(
    settings: Settings,
    *,
    collection_id: str,
    protocol_path: Path = DEFAULT_PROTOCOL,
    maximum_new_chunks: int = 12,
    gateway: MT5MarketDataGateway | None = None,
    clock: Clock | None = None,
    on_chunk: ChunkCallback | None = None,
) -> Path:
    """Collect separate immutable chunks and stop safely at the run cap."""

    if maximum_new_chunks < 0:
        raise ValueError("maximum_new_chunks must be zero or positive")
    _validate_settings(settings)
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_cross_asset_collection_protocol(protocol_root)
    start = datetime.fromisoformat(protocol["chronology"]["requested_development_start"])
    end = datetime.fromisoformat(protocol["chronology"]["development_end_exclusive"])
    sources = list(protocol["sources"]["required"]) + list(
        protocol["sources"]["auxiliary"]
    )
    chunks = list(_chunks(start, end, int(protocol["raw_collection"]["chunk_days"])))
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
        "broker_symbols": [row["broker_symbol"] for row in sources],
        "requested_start": start.isoformat(),
        "requested_end": end.isoformat(),
        "timeframe": "M1",
        "chunk_days": int(protocol["raw_collection"]["chunk_days"]),
        "history_time_offset_mode": settings.mt5_history_offset_mode.value,
        "raw_market_prices_persisted": True,
        "feature_values_built": False,
        "source_target_values_opened": False,
        "source_outcome_tables_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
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
            identity = active.get_demo_identity()
            _verify_broker_identity(settings, identity)
            metadata = _metadata_by_symbol(active.list_symbol_metadata(), sources)
        except (LookupError, MT5GatewayError, OSError, TypeError, ValueError) as error:
            # Persist a preflight failure before re-raising. A later read-only
            # status refresh must not erase the only explanation for 0 chunks.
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
        for chunk_start, chunk_end in chunks:
            for source in sources:
                symbol = str(source["broker_symbol"])
                chunk_id = _chunk_id(chunk_start, chunk_end)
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
                if on_chunk:
                    on_chunk(result)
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


def cross_asset_collection_status(settings: Settings, collection_id: str) -> Path:
    """Refresh and return progress without connecting to MT5."""

    root = (
        settings.data_dir
        / "raw"
        / "mt5"
        / "xauusd"
        / "cross_asset_context"
        / collection_id
    )
    request = _load(root / "request.json")
    start = datetime.fromisoformat(request["requested_start"])
    end = datetime.fromisoformat(request["requested_end"])
    chunks = list(_chunks(start, end, int(request["chunk_days"])))
    expected = len(chunks) * len(request["broker_symbols"])
    return write_cross_asset_progress(
        collection_root=root,
        expected_chunk_count=expected,
        last_run_results=None,
    )


def _collect_one(
    gateway: MT5MarketDataGateway,
    *,
    collection_root: Path,
    collection_id: str,
    protocol: Mapping[str, Any],
    source: Mapping[str, Any],
    metadata: BrokerSymbolMetadata,
    chunk_start: datetime,
    chunk_end: datetime,
    history_offset_mode: str,
) -> CrossAssetChunkResult:
    symbol = str(source["broker_symbol"])
    chunk_id = _chunk_id(chunk_start, chunk_end)
    try:
        bars = gateway.get_bars_range(symbol, "M1", chunk_start, chunk_end)
        if not bars:
            raise LookupError("MT5 returned no M1 bars")
        quality = summarize_bar_chunk(
            bars,
            requested_start=chunk_start,
            requested_end=chunk_end,
        )
        manifest = write_cross_asset_m1_chunk(
            collection_root=collection_root,
            collection_id=collection_id,
            protocol_id=str(protocol["protocol_id"]),
            protocol_sha256=str(protocol["protocol_sha256"]),
            category=str(source["category"]),
            source_role=str(source["role"]),
            metadata=metadata,
            bars=bars,
            quality=quality,
            chunk_id=chunk_id,
            requested_start=chunk_start,
            requested_end=chunk_end,
            history_offset_mode=history_offset_mode,
        )
        return CrossAssetChunkResult(
            broker_symbol=symbol,
            chunk_id=chunk_id,
            requested_start=chunk_start,
            requested_end=chunk_end,
            status=CrossAssetChunkStatus.WRITTEN,
            bar_count=len(bars),
            quality_state=quality.quality_state,
            manifest_path=manifest,
        )
    except (LookupError, MT5HistoryUnavailableError) as error:
        return CrossAssetChunkResult(
            broker_symbol=symbol,
            chunk_id=chunk_id,
            requested_start=chunk_start,
            requested_end=chunk_end,
            status=CrossAssetChunkStatus.UNAVAILABLE,
            error=str(error),
        )
    except (MT5GatewayError, OSError, TypeError, ValueError) as error:
        return CrossAssetChunkResult(
            broker_symbol=symbol,
            chunk_id=chunk_id,
            requested_start=chunk_start,
            requested_end=chunk_end,
            status=CrossAssetChunkStatus.FAILED,
            error=str(error),
        )


def _metadata_by_symbol(
    catalog: Iterable[BrokerSymbolMetadata], sources: list[Mapping[str, Any]]
) -> dict[str, BrokerSymbolMetadata]:
    values = {row.broker_symbol: row for row in catalog}
    selected: dict[str, BrokerSymbolMetadata] = {}
    for source in sources:
        symbol = str(source["broker_symbol"])
        if symbol not in values:
            raise ValueError(f"locked cross-asset symbol missing from MT5: {symbol}")
        metadata = values[symbol]
        if source.get("futures_contract") is True and (
            metadata.start_time is None or metadata.expiration_time is None
        ):
            raise ValueError(
                f"futures symbol lacks broker start/expiration metadata: {symbol}"
            )
        selected[symbol] = metadata
    return selected


def _validate_settings(settings: Settings) -> None:
    if settings.account_type != "demo":
        raise ValueError("cross-asset M1 collection is demo-only")
    if settings.canonical_symbol != "XAUUSD":
        raise ValueError("XAUUSD must remain the only trading instrument")
    if settings.broker_name != "ICMarkets":
        raise ValueError("cross-asset M1 collection is locked to ICMarkets")
    if settings.broker_pricing_type != BrokerPricingType.STANDARD:
        raise ValueError("cross-asset protocol is locked to ICMarkets STANDARD pricing")
    if settings.mt5_history_offset_mode != HistoryOffsetMode.ICMARKETS_US_DST:
        raise ValueError("cross-asset history requires ICMARKETS_US_DST normalization")


def _chunks(start: datetime, end: datetime, chunk_days: int) -> Iterable[tuple[datetime, datetime]]:
    current = start
    while current < end:
        chunk_end = min(current + timedelta(days=chunk_days), end)
        yield current, chunk_end
        current = chunk_end


def _chunk_id(start: datetime, end: datetime) -> str:
    return f"{start:%Y%m%d}-{end:%Y%m%d}-m1"


def _initialize(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "initialize"):
        gateway.initialize()  # type: ignore[attr-defined]


def _close(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "close"):
        gateway.close()  # type: ignore[attr-defined]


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


def _print_chunk(row: CrossAssetChunkResult) -> None:
    print(
        f"cross-asset chunk symbol={row.broker_symbol} id={row.chunk_id} "
        f"status={row.status.value} bars={row.bar_count} "
        f"quality={row.quality_state or '-'} error={row.error or '-'}"
    )


def _print_report(path: Path) -> None:
    report = _load(path)
    print(
        f"cross-asset collection id={report['collection_id']} "
        f"saved={report['verified_saved_chunk_count']}/"
        f"{report['expected_chunk_count']} remaining={report['remaining_chunk_count']} "
        f"bars={report['verified_bar_count']} complete={report['collection_complete']}"
    )
    print(
        "features=False targets=False outcomes=False training=False "
        "pnl=False orders=False"
    )
    print(f"report={path}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    subparsers = parser.add_subparsers(dest="command", required=True)
    collect = subparsers.add_parser("collect")
    collect.add_argument("--collection-id", required=True)
    collect.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    collect.add_argument("--max-new-chunks", type=int, default=12)
    status = subparsers.add_parser("status")
    status.add_argument("--collection-id", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = load_settings(args.env_file)
        if args.command == "collect":
            report = collect_cross_asset_m1(
                settings,
                collection_id=args.collection_id,
                protocol_path=args.protocol,
                maximum_new_chunks=args.max_new_chunks,
                on_chunk=_print_chunk,
            )
        else:
            report = cross_asset_collection_status(settings, args.collection_id)
    except (FileNotFoundError, KeyError, MT5GatewayError, OSError, TypeError, ValueError) as error:
        print(f"cross-asset M1 collection failed safely: {error}", file=sys.stderr)
        return 2
    _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
