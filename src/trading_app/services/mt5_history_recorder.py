"""Read-only MT5 historical tick and M1 bar recorder for XAUUSD."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from trading_app.config import Settings, load_settings
from trading_app.data_storage.history import (
    HistoricalQualitySummary,
    summarize_historical_data,
    write_historical_run,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError
from trading_app.services.mt5_recorder import build_real_xauusd_gateway
from trading_app.schemas import CanonicalSymbol


@dataclass(frozen=True, slots=True)
class HistoricalRecorderResult:
    run_id: str
    manifest_path: Path
    quality: HistoricalQualitySummary


def collect_historical_xauusd(
    settings: Settings,
    *,
    start: datetime,
    end: datetime,
    run_id: str,
    gateway: MT5MarketDataGateway | None = None,
) -> HistoricalRecorderResult:
    """Download and immutably save one exact XAUUSD tick/M1-bar window."""

    start_utc, end_utc = _validated_window(start, end)
    _validate_settings(settings)
    owned_gateway = gateway is None
    active_gateway = gateway if gateway is not None else build_real_xauusd_gateway(settings)

    try:
        if hasattr(active_gateway, "initialize"):
            active_gateway.initialize()  # type: ignore[attr-defined]
        specification = active_gateway.get_symbol_specification(settings.broker_symbol)
        ticks = active_gateway.get_ticks_range(settings.broker_symbol, start_utc, end_utc)
        bars = active_gateway.get_bars_range(
            settings.broker_symbol,
            "M1",
            start_utc,
            end_utc,
        )
        if not ticks:
            raise ValueError("MT5 returned no ticks inside the requested half-open range")
        if not bars:
            raise ValueError("MT5 returned no M1 bars inside the requested half-open range")
        quality = summarize_historical_data(
            ticks,
            bars,
            requested_start=start_utc,
            requested_end=end_utc,
        )
        retrieved_at = max(
            max(row.retrieved_at for row in ticks),
            max(row.retrieved_at for row in bars),
        )
        manifest_path = write_historical_run(
            data_dir=settings.data_dir,
            run_id=run_id,
            broker_name=settings.broker_name or "UNLABELED",
            broker_server=settings.broker_server or "UNLABELED",
            account_type=settings.account_type,
            broker_symbol=settings.broker_symbol,
            requested_start=start_utc,
            requested_end=end_utc,
            retrieved_at=retrieved_at,
            specification=specification,
            ticks=ticks,
            bars=bars,
            quality=quality,
            history_time_offset_hours=settings.mt5_history_time_offset_hours,
        )
        return HistoricalRecorderResult(
            run_id=run_id,
            manifest_path=manifest_path,
            quality=quality,
        )
    finally:
        if owned_gateway and hasattr(active_gateway, "close"):
            active_gateway.close()  # type: ignore[attr-defined]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download existing XAUUSD tick and M1 bar history from local MT5 demo."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file; defaults to .env")
    parser.add_argument(
        "--from",
        dest="start_time",
        required=True,
        help="inclusive start with timezone, e.g. 2026-06-29T12:00:00+00:00",
    )
    parser.add_argument(
        "--to",
        dest="end_time",
        required=True,
        help="exclusive end with timezone, e.g. 2026-06-29T13:00:00+00:00",
    )
    parser.add_argument(
        "--run-id",
        required=True,
        help="unique immutable run ID using letters, numbers, dot, underscore, or hyphen",
    )
    args = parser.parse_args(argv)

    try:
        result = collect_historical_xauusd(
            load_settings(env_file=args.env_file),
            start=_parse_datetime(args.start_time),
            end=_parse_datetime(args.end_time),
            run_id=args.run_id,
        )
    except (FileExistsError, MT5GatewayError, LookupError, OSError, ValueError) as exc:
        print(f"MT5 history recorder failed safely: {exc}", file=sys.stderr)
        return 2

    quality = result.quality
    print(
        "wrote historical run "
        f"run_id={result.run_id} "
        f"ticks={quality.tick_count} "
        f"bars={quality.bar_count}/{quality.expected_bar_count} "
        f"missing_bars={quality.missing_bar_estimate} "
        f"spread_p50={quality.p50_spread_price} "
        f"spread_p90={quality.p90_spread_price} "
        f"spread_p99={quality.p99_spread_price} "
        f"manifest={result.manifest_path}"
    )
    return 0


def _validate_settings(settings: Settings) -> None:
    if settings.account_type.lower() != "demo":
        raise ValueError("the MT5 history recorder is demo-only")
    if settings.canonical_symbol != CanonicalSymbol.XAUUSD.value:
        raise ValueError("the MT5 history recorder currently supports XAUUSD only")
    if not settings.broker_name or not settings.broker_server:
        raise ValueError("set broker name and server labels in .env before collecting history")


def _validated_window(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("--from and --to must include a timezone offset")
    start_utc = start.astimezone(UTC)
    end_utc = end.astimezone(UTC)
    if start_utc >= end_utc:
        raise ValueError("--from must be before --to")
    if any((start_utc.second, start_utc.microsecond, end_utc.second, end_utc.microsecond)):
        raise ValueError("M1 history windows must start and end on exact minute boundaries")
    if end_utc - start_utc > timedelta(days=1):
        raise ValueError("one history command is limited to 24 hours to protect local memory")
    return start_utc, end_utc


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


if __name__ == "__main__":
    raise SystemExit(main())
