"""Read-only bars-only MT5 availability probe and resumable collector."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Callable, Iterable

from trading_app.config import HistoryOffsetMode, Settings, load_settings
from trading_app.data_storage.bar_history import (
    BarChunkResult,
    BarChunkStatus,
    BarHistorySummary,
    load_bar_chunk_result,
    prepare_dataset_request,
    summarize_bar_chunk,
    write_bar_chunk,
    write_summary_report,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError, MT5HistoryUnavailableError
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

Clock = Callable[[], datetime]
ChunkCallback = Callable[[BarChunkResult], None]
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def probe_m1_bar_history(
    settings: Settings,
    *,
    start_date: date,
    end_date: date,
    probe_id: str,
    chunk_days: int = 31,
    gateway: MT5MarketDataGateway | None = None,
    clock: Clock | None = None,
    on_chunk: ChunkCallback | None = None,
) -> BarHistorySummary:
    """Measure available native M1 history without writing market bars."""

    start, end = _validate_request(
        settings,
        start_date=start_date,
        end_date=end_date,
        operation_id=probe_id,
        chunk_days=chunk_days,
        clock=clock,
    )
    active, owned = _active_gateway(settings, gateway)
    results: list[BarChunkResult] = []
    try:
        _initialize(active)
        active.get_symbol_specification(settings.broker_symbol)
        for chunk_start, chunk_end in _chunks(start, end, chunk_days):
            chunk_id = _chunk_id(chunk_start, chunk_end)
            try:
                bars = active.get_bars_range(
                    settings.broker_symbol,
                    "M1",
                    chunk_start,
                    chunk_end,
                )
                if not bars:
                    raise LookupError("MT5 returned no M1 bars")
                quality = summarize_bar_chunk(
                    bars,
                    requested_start=chunk_start,
                    requested_end=chunk_end,
                )
                result = BarChunkResult(
                    chunk_id=chunk_id,
                    requested_start=chunk_start,
                    requested_end=chunk_end,
                    status=BarChunkStatus.AVAILABLE,
                    quality=quality,
                )
            except (LookupError, MT5HistoryUnavailableError) as exc:
                result = BarChunkResult(
                    chunk_id=chunk_id,
                    requested_start=chunk_start,
                    requested_end=chunk_end,
                    status=BarChunkStatus.UNAVAILABLE,
                    error=str(exc),
                )
            except (MT5GatewayError, OSError, ValueError) as exc:
                result = BarChunkResult(
                    chunk_id=chunk_id,
                    requested_start=chunk_start,
                    requested_end=chunk_end,
                    status=BarChunkStatus.FAILED,
                    error=str(exc),
                )
            results.append(result)
            if on_chunk:
                on_chunk(result)
    finally:
        if owned:
            _close(active)
    summary = BarHistorySummary(
        operation_id=probe_id,
        mode="probe",
        requested_start=start,
        requested_end=end,
        chunks=tuple(results),
    )
    report_path = write_summary_report(settings.data_dir, summary, immutable=True)
    return replace(summary, report_path=report_path)


def collect_m1_bar_history(
    settings: Settings,
    *,
    start_date: date,
    end_date: date,
    dataset_id: str,
    chunk_days: int = 7,
    gateway: MT5MarketDataGateway | None = None,
    clock: Clock | None = None,
    on_chunk: ChunkCallback | None = None,
) -> BarHistorySummary:
    """Collect native M1 bars into resumable immutable calendar chunks."""

    start, end = _validate_request(
        settings,
        start_date=start_date,
        end_date=end_date,
        operation_id=dataset_id,
        chunk_days=chunk_days,
        clock=clock,
    )
    request = {
        "source": "mt5_bar_history",
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "account_type": settings.account_type,
        "broker_pricing_type": settings.broker_pricing_type.value,
        "canonical_symbol": settings.canonical_symbol,
        "broker_symbol": settings.broker_symbol,
        "timeframe": "M1",
        "requested_start": start,
        "requested_end": end,
        "chunk_days": chunk_days,
        "history_time_offset_hours": settings.mt5_history_time_offset_hours,
        "history_time_offset_mode": settings.mt5_history_offset_mode.value,
    }
    root = prepare_dataset_request(
        data_dir=settings.data_dir,
        dataset_id=dataset_id,
        request=request,
    )
    active, owned = _active_gateway(settings, gateway)
    results: list[BarChunkResult] = []
    try:
        _initialize(active)
        specification = active.get_symbol_specification(settings.broker_symbol)
        for chunk_start, chunk_end in _chunks(start, end, chunk_days):
            chunk_id = _chunk_id(chunk_start, chunk_end)
            existing = root / "chunks" / chunk_id / "manifest.json"
            if existing.exists():
                result = load_bar_chunk_result(
                    existing,
                    status=BarChunkStatus.SKIPPED_EXISTING,
                )
            else:
                try:
                    bars = active.get_bars_range(
                        settings.broker_symbol,
                        "M1",
                        chunk_start,
                        chunk_end,
                    )
                    if not bars:
                        raise LookupError("MT5 returned no M1 bars")
                    quality = summarize_bar_chunk(
                        bars,
                        requested_start=chunk_start,
                        requested_end=chunk_end,
                    )
                    manifest_path = write_bar_chunk(
                        dataset_root=root,
                        dataset_id=dataset_id,
                        chunk_id=chunk_id,
                        broker_name=settings.broker_name or "UNKNOWN",
                        broker_server=settings.broker_server or "UNKNOWN",
                        account_type=settings.account_type,
                        bars=bars,
                        quality=quality,
                        requested_start=chunk_start,
                        requested_end=chunk_end,
                        history_time_offset_hours=(
                            settings.mt5_history_time_offset_hours
                        ),
                        history_time_offset_mode=(
                            settings.mt5_history_offset_mode.value
                        ),
                        specification=specification,
                    )
                    result = BarChunkResult(
                        chunk_id=chunk_id,
                        requested_start=chunk_start,
                        requested_end=chunk_end,
                        status=BarChunkStatus.WRITTEN,
                        quality=quality,
                        manifest_path=manifest_path,
                    )
                except (LookupError, MT5GatewayError, OSError, ValueError) as exc:
                    result = BarChunkResult(
                        chunk_id=chunk_id,
                        requested_start=chunk_start,
                        requested_end=chunk_end,
                        status=BarChunkStatus.FAILED,
                        error=str(exc),
                    )
            results.append(result)
            if on_chunk:
                on_chunk(result)
    finally:
        if owned:
            _close(active)
    summary = BarHistorySummary(
        operation_id=dataset_id,
        mode="collect",
        requested_start=start,
        requested_end=end,
        chunks=tuple(results),
    )
    if any(row.manifest_path is not None for row in results):
        report_path = write_summary_report(settings.data_dir, summary, immutable=False)
        return replace(summary, report_path=report_path)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Probe or collect completed native XAUUSD M1 bars from MT5."
    )
    parser.add_argument("--env-file", default=".env")
    subparsers = parser.add_subparsers(dest="mode", required=True)
    probe = subparsers.add_parser("probe", help="measure available M1 history")
    _add_range_arguments(probe)
    probe.add_argument("--probe-id", required=True)
    collect = subparsers.add_parser("collect", help="write resumable M1 chunks")
    _add_range_arguments(collect)
    collect.add_argument("--dataset-id", required=True)
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        callback = _print_chunk
        if args.mode == "probe":
            summary = probe_m1_bar_history(
                settings,
                start_date=date.fromisoformat(args.from_date),
                end_date=date.fromisoformat(args.to_date),
                probe_id=args.probe_id,
                chunk_days=args.chunk_days,
                on_chunk=callback,
            )
        else:
            summary = collect_m1_bar_history(
                settings,
                start_date=date.fromisoformat(args.from_date),
                end_date=date.fromisoformat(args.to_date),
                dataset_id=args.dataset_id,
                chunk_days=args.chunk_days,
                on_chunk=callback,
            )
    except (FileExistsError, MT5GatewayError, OSError, ValueError) as exc:
        print(f"MT5 bar history failed safely: {exc}", file=sys.stderr)
        return 2

    print(
        "bar history summary "
        f"mode={summary.mode} "
        f"bars={summary.bar_count} "
        f"estimated_jsonl_mb={summary.estimated_jsonl_bytes / (1024 * 1024):.2f} "
        f"available={summary.available} "
        f"written={summary.written} "
        f"skipped_existing={summary.skipped_existing} "
        f"unavailable={summary.unavailable} "
        f"failed={summary.failed} "
        f"first={summary.first_bar_time or '-'} "
        f"last={summary.last_bar_time or '-'} "
        f"report={summary.report_path or '-'}"
    )
    return 0 if summary.failed == 0 else 2


def _add_range_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--from-date", required=True, help="inclusive YYYY-MM-DD")
    parser.add_argument("--to-date", required=True, help="inclusive completed date")
    parser.add_argument("--chunk-days", type=int, default=31)


def _print_chunk(result: BarChunkResult) -> None:
    quality = result.quality
    print(
        "bar chunk "
        f"id={result.chunk_id} "
        f"status={result.status.value} "
        f"bars={quality.bar_count if quality else 0} "
        f"quality={quality.quality_state if quality else '-'} "
        f"first={quality.first_bar_time if quality else '-'} "
        f"last={quality.last_bar_time if quality else '-'} "
        f"error={result.error or '-'}"
    )


def _validate_request(
    settings: Settings,
    *,
    start_date: date,
    end_date: date,
    operation_id: str,
    chunk_days: int,
    clock: Clock | None,
) -> tuple[datetime, datetime]:
    if settings.account_type.lower() != "demo":
        raise ValueError("bars-only MT5 history is demo-only")
    if settings.canonical_symbol != "XAUUSD":
        raise ValueError("bars-only MT5 history currently supports XAUUSD only")
    if not settings.broker_name or not settings.broker_server:
        raise ValueError("broker name and server are required for bars-only history")
    normalized_broker = "".join(
        character.lower()
        for character in settings.broker_name
        if character.isalnum()
    )
    if (
        normalized_broker == "icmarkets"
        and settings.mt5_history_offset_mode
        != HistoryOffsetMode.ICMARKETS_US_DST
    ):
        raise ValueError(
            "ICMarkets bulk history requires "
            "TRADE_AI_MT5_HISTORY_OFFSET_MODE=ICMARKETS_US_DST"
        )
    if not _SAFE_ID.fullmatch(operation_id):
        raise ValueError("probe/dataset ID contains unsupported characters")
    if start_date > end_date:
        raise ValueError("from-date must not be after to-date")
    if (end_date - start_date).days > 6 * 366:
        raise ValueError("one bars-history request is limited to six years")
    if not 1 <= chunk_days <= 93:
        raise ValueError("chunk-days must be between 1 and 93")
    now = (clock or _utc_now)()
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("bars-history clock must be timezone-aware")
    if end_date >= now.astimezone(UTC).date():
        raise ValueError("to-date must be a completed UTC date before today")
    start = datetime.combine(start_date, datetime.min.time(), tzinfo=UTC)
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    return start, end


def _chunks(
    start: datetime,
    end: datetime,
    chunk_days: int,
) -> Iterable[tuple[datetime, datetime]]:
    current = start
    while current < end:
        chunk_end = min(current + timedelta(days=chunk_days), end)
        yield current, chunk_end
        current = chunk_end


def _chunk_id(start: datetime, end: datetime) -> str:
    return f"{start:%Y%m%d}-{end:%Y%m%d}-m1"


def _active_gateway(
    settings: Settings,
    gateway: MT5MarketDataGateway | None,
) -> tuple[MT5MarketDataGateway, bool]:
    if gateway is not None:
        return gateway, False
    return build_real_xauusd_gateway(settings), True


def _initialize(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "initialize"):
        gateway.initialize()  # type: ignore[attr-defined]


def _close(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "close"):
        gateway.close()  # type: ignore[attr-defined]


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


if __name__ == "__main__":
    raise SystemExit(main())
