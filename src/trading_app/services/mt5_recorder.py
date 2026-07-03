"""One-shot read-only XAUUSD MT5 data recorder."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from trading_app.config import HistoryOffsetMode, Settings, load_settings
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import (
    MT5GatewayError,
    MT5ReadOnlyGateway,
    icmarkets_us_dst_history_offset,
)
from trading_app.schemas import CanonicalSymbol, MarketTick, SpreadObservation, SymbolSpecification


@dataclass(frozen=True, slots=True)
class RecorderResult:
    """Location and summary for a written observation."""

    output_path: Path
    spread: SpreadObservation
    collection_run_id: str


@dataclass(frozen=True, slots=True)
class RecorderLoopSummary:
    """Counters from a controlled read-only recorder loop."""

    attempts: int = 0
    written: int = 0
    failures: int = 0
    stopped_by_user: bool = False
    last_output_path: Path | None = None
    collection_run_id: str | None = None


class XAUUSDSnapshotRecorder:
    """Collect and persist one read-only XAUUSD market-data observation."""

    def __init__(
        self,
        *,
        gateway: MT5MarketDataGateway,
        data_dir: Path,
        broker_name: str | None = None,
        broker_server: str | None = None,
        account_type: str = "demo",
        collection_run_id: str = "manual",
        collection_mode: str = "once",
        collection_started_at: datetime | None = None,
    ) -> None:
        self._gateway = gateway
        self._data_dir = data_dir
        self._broker_name = broker_name
        self._broker_server = broker_server
        self._account_type = account_type
        self._collection_run_id = collection_run_id
        self._collection_mode = collection_mode
        self._collection_started_at = collection_started_at or _utc_now()

    def collect_once(self, broker_symbol: str) -> RecorderResult:
        """Read symbol info + latest tick and append one JSONL observation."""

        specification = self._gateway.get_symbol_specification(broker_symbol)
        tick = self._gateway.get_latest_tick(broker_symbol)
        _require_xauusd(specification, tick)

        spread = SpreadObservation.from_tick(tick, specification)
        output_path = self._output_path(tick.received_at)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            "",
            encoding="utf-8",
        ) if not output_path.exists() else None

        with output_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(_observation_record(specification, tick, spread, self)) + "\n")

        return RecorderResult(
            output_path=output_path,
            spread=spread,
            collection_run_id=self._collection_run_id,
        )

    def _output_path(self, received_at: datetime) -> Path:
        date_part = received_at.astimezone(UTC).date().isoformat()
        return self._data_dir / "raw" / "mt5" / "xauusd" / f"{date_part}.jsonl"


def build_real_xauusd_gateway(settings: Settings) -> MT5ReadOnlyGateway:
    """Build the isolated real MT5 reader from safe local settings."""

    if not settings.allow_real_mt5:
        raise ValueError("set TRADE_AI_ALLOW_REAL_MT5=true to enable read-only MT5 collection")
    if settings.canonical_symbol != CanonicalSymbol.XAUUSD.value:
        raise ValueError(
            "the MT5 recorder currently supports "
            "TRADE_AI_CANONICAL_SYMBOL=XAUUSD only"
        )

    return MT5ReadOnlyGateway(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        terminal_path=settings.mt5_terminal_path,
        max_tick_age=timedelta(seconds=settings.mt5_max_tick_age_seconds),
        history_time_offset=timedelta(hours=settings.mt5_history_time_offset_hours),
        history_time_offset_resolver=(
            icmarkets_us_dst_history_offset
            if settings.mt5_history_offset_mode
            == HistoryOffsetMode.ICMARKETS_US_DST
            else None
        ),
    )


def run_once(
    settings: Settings,
    gateway: MT5MarketDataGateway | None = None,
    *,
    collection_run_id: str | None = None,
) -> RecorderResult:
    """Collect one XAUUSD observation using a supplied fake or the real MT5 reader."""

    if settings.account_type.lower() != "demo":
        raise ValueError("the MT5 recorder is demo-only")
    if settings.canonical_symbol != CanonicalSymbol.XAUUSD.value:
        raise ValueError("the MT5 recorder currently supports XAUUSD only")

    owned_gateway = gateway is None
    active_gateway = gateway if gateway is not None else build_real_xauusd_gateway(settings)
    started_at = _utc_now()
    run_id = collection_run_id or _build_collection_run_id(settings, started_at, "once")

    try:
        if hasattr(active_gateway, "initialize"):
            active_gateway.initialize()  # type: ignore[attr-defined]

        recorder = XAUUSDSnapshotRecorder(
            gateway=active_gateway,
            data_dir=settings.data_dir,
            broker_name=settings.broker_name,
            broker_server=settings.broker_server,
            account_type=settings.account_type,
            collection_run_id=run_id,
            collection_mode="once",
            collection_started_at=started_at,
        )
        return recorder.collect_once(settings.broker_symbol)
    finally:
        if owned_gateway and hasattr(active_gateway, "close"):
            active_gateway.close()  # type: ignore[attr-defined]


def run_loop(
    settings: Settings,
    *,
    interval_seconds: float,
    max_samples: int | None = None,
    gateway: MT5MarketDataGateway | None = None,
    sleep: Callable[[float], None] = time.sleep,
    on_result: Callable[[RecorderResult], None] | None = None,
    on_error: Callable[[Exception], None] | None = None,
    collection_run_id: str | None = None,
) -> RecorderLoopSummary:
    """Run a controlled read-only XAUUSD collection loop."""

    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    if max_samples is not None and max_samples <= 0:
        raise ValueError("max_samples must be positive when supplied")
    if settings.account_type.lower() != "demo":
        raise ValueError("the MT5 recorder loop is demo-only")
    if settings.canonical_symbol != CanonicalSymbol.XAUUSD.value:
        raise ValueError("the MT5 recorder loop currently supports XAUUSD only")

    owned_gateway = gateway is None
    active_gateway = gateway if gateway is not None else build_real_xauusd_gateway(settings)
    started_at = _utc_now()
    run_id = collection_run_id or _build_collection_run_id(settings, started_at, "loop")
    recorder = XAUUSDSnapshotRecorder(
        gateway=active_gateway,
        data_dir=settings.data_dir,
        broker_name=settings.broker_name,
        broker_server=settings.broker_server,
        account_type=settings.account_type,
        collection_run_id=run_id,
        collection_mode="loop",
        collection_started_at=started_at,
    )

    attempts = 0
    written = 0
    failures = 0
    last_output_path: Path | None = None

    try:
        while max_samples is None or written < max_samples:
            attempts += 1
            try:
                if hasattr(active_gateway, "initialize"):
                    active_gateway.initialize()  # type: ignore[attr-defined]
                result = recorder.collect_once(settings.broker_symbol)
            except (MT5GatewayError, LookupError) as exc:
                failures += 1
                if on_error is not None:
                    on_error(exc)
                if owned_gateway and hasattr(active_gateway, "close"):
                    active_gateway.close()  # type: ignore[attr-defined]
            else:
                written += 1
                last_output_path = result.output_path
                if on_result is not None:
                    on_result(result)

            if max_samples is not None and written >= max_samples:
                break
            sleep(interval_seconds)
    except KeyboardInterrupt:
        return RecorderLoopSummary(
            attempts=attempts,
            written=written,
            failures=failures,
            stopped_by_user=True,
            last_output_path=last_output_path,
            collection_run_id=run_id,
        )
    finally:
        if owned_gateway and hasattr(active_gateway, "close"):
            active_gateway.close()  # type: ignore[attr-defined]

    return RecorderLoopSummary(
        attempts=attempts,
        written=written,
        failures=failures,
        stopped_by_user=False,
        last_output_path=last_output_path,
        collection_run_id=run_id,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read XAUUSD ticks from local MT5 demo terminal.")
    parser.add_argument("--env-file", default=".env", help="dotenv file to load; defaults to .env")
    parser.add_argument("--once", action="store_true", help="collect exactly one observation")
    parser.add_argument(
        "--loop",
        action="store_true",
        help="run a controlled read-only collection loop until --samples or Ctrl+C",
    )
    parser.add_argument(
        "--interval-seconds",
        type=float,
        default=60.0,
        help="seconds to wait between loop samples; defaults to 60",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=None,
        help="number of successful samples to collect in loop mode; omit to run until Ctrl+C",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="optional explicit collection_run_id to save into every row for this command",
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        if args.loop:
            summary = run_loop(
                settings,
                interval_seconds=args.interval_seconds,
                max_samples=args.samples,
                on_result=_print_result,
                on_error=_print_loop_error,
                collection_run_id=args.run_id,
            )
            print(
                "loop summary "
                f"run_id={summary.collection_run_id} "
                f"attempts={summary.attempts} "
                f"written={summary.written} "
                f"failures={summary.failures} "
                f"stopped_by_user={summary.stopped_by_user} "
                f"last_output_path={summary.last_output_path}"
            )
            return 0 if summary.written > 0 or summary.stopped_by_user else 2

        result = run_once(settings, collection_run_id=args.run_id)
    except (MT5GatewayError, ValueError) as exc:
        print(f"MT5 recorder failed safely: {exc}", file=sys.stderr)
        return 2

    _print_result(result)
    return 0


def _require_xauusd(specification: SymbolSpecification, tick: MarketTick) -> None:
    if specification.canonical_symbol != CanonicalSymbol.XAUUSD:
        raise ValueError("symbol specification must be for XAUUSD")
    if tick.canonical_symbol != CanonicalSymbol.XAUUSD:
        raise ValueError("market tick must be for XAUUSD")


def _observation_record(
    specification: SymbolSpecification,
    tick: MarketTick,
    spread: SpreadObservation,
    recorder: XAUUSDSnapshotRecorder,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": "mt5",
        "broker_name": recorder._broker_name,
        "broker_server": recorder._broker_server,
        "account_type": recorder._account_type,
        "collection_run_id": recorder._collection_run_id,
        "collection_mode": recorder._collection_mode,
        "collection_started_at": recorder._collection_started_at.isoformat(),
        "canonical_symbol": tick.canonical_symbol.value,
        "broker_symbol": tick.broker_symbol,
        "event_time": tick.event_time.isoformat(),
        "received_at": tick.received_at.isoformat(),
        "source_event_time": tick.source_event_time.isoformat()
        if tick.source_event_time is not None
        else None,
        "source_timestamp_status": tick.source_timestamp_status.value,
        "source_time_offset_ms": tick.source_time_offset_ms,
        "source_time_raw": dict(tick.source_time_raw),
        "bid": _json_value(tick.bid),
        "ask": _json_value(tick.ask),
        "last": _json_value(tick.last),
        "volume": _json_value(tick.volume),
        "spread_price": _json_value(spread.spread_price),
        "spread_points": _json_value(spread.spread_points),
        "tick_age_ms": spread.tick_age_ms,
        "flags": tick.flags,
        "sequence_or_hash": tick.sequence_or_hash,
        "symbol_specification": {
            "observed_at": specification.observed_at.isoformat(),
            "digits": specification.digits,
            "point": _json_value(specification.point),
            "tick_size": _json_value(specification.tick_size),
            "tick_value": _json_value(specification.tick_value),
            "contract_size": _json_value(specification.contract_size),
            "volume_min": _json_value(specification.volume_min),
            "volume_max": _json_value(specification.volume_max),
            "volume_step": _json_value(specification.volume_step),
            "stops_level_points": specification.stops_level_points,
            "freeze_level_points": specification.freeze_level_points,
            "trade_enabled": specification.trade_enabled,
            "filling_modes": list(specification.filling_modes),
            "currency_base": specification.currency_base,
            "currency_profit": specification.currency_profit,
        },
    }


def _json_value(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value, "f")


def _print_result(result: RecorderResult) -> None:
    print(
        "wrote "
        f"{result.output_path} "
        f"run_id={result.collection_run_id} "
        f"spread_price={result.spread.spread_price} "
        f"spread_points={result.spread.spread_points}"
    )


def _print_loop_error(exc: Exception) -> None:
    print(f"MT5 recorder loop sample failed safely: {exc}", file=sys.stderr)


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


def _build_collection_run_id(settings: Settings, started_at: datetime, mode: str) -> str:
    broker = _slug(settings.broker_name or "unlabeled")
    symbol = _slug(settings.broker_symbol)
    timestamp = started_at.strftime("%Y%m%dT%H%M%SZ")
    return f"{timestamp}-{broker}-{symbol}-{mode}"


def _slug(value: str) -> str:
    normalized = "".join(character.lower() if character.isalnum() else "-" for character in value)
    return "-".join(part for part in normalized.split("-") if part)


if __name__ == "__main__":
    raise SystemExit(main())
