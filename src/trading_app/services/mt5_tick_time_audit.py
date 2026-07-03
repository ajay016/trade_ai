"""Audit whether MT5 historical ticks require broker-time or native-UTC normalization."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any, Mapping

from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings, load_settings
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError, MT5HistoryUnavailableError
from trading_app.schemas import HistoricalMarketTick, MarketBar
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class TickTimeRule(StrEnum):
    BROKER_SEASONAL_OFFSET = "BROKER_SEASONAL_OFFSET"
    NATIVE_UTC = "NATIVE_UTC"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True, slots=True)
class WindowComparison:
    start: str
    end: str
    m1_bars: int
    broker_offset_ticks: int
    native_utc_ticks: int
    broker_offset_compared_bars: int
    native_utc_compared_bars: int
    broker_offset_ohlc_fields_matched: int
    native_utc_ohlc_fields_matched: int
    broker_offset_ohlc_fields_compared: int
    native_utc_ohlc_fields_compared: int
    broker_offset_match_rate: float | None
    native_utc_match_rate: float | None
    error: str | None = None


def audit_tick_time_normalization(
    settings: Settings,
    *,
    probe_report: Path,
    audit_id: str,
    maximum_windows: int = 9,
    broker_offset_gateway: MT5MarketDataGateway | None = None,
    native_utc_gateway: MT5MarketDataGateway | None = None,
) -> Path:
    """Compare both tick-time hypotheses against the same normalized M1 OHLC."""

    _validate_settings(settings)
    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("tick-time audit ID contains unsupported characters")
    if not 1 <= maximum_windows <= 20:
        raise ValueError("maximum-windows must be between 1 and 20")
    probe = _read_verified_probe(probe_report, settings)
    windows = _available_windows(probe)[:maximum_windows]
    if not windows:
        raise ValueError("tick probe has no available windows to audit")
    output = settings.data_dir / "research" / "xauusd" / "tick_time_audits"
    report_path = output / f"{audit_id}.json"
    if report_path.exists():
        raise FileExistsError(f"tick-time audit already exists: {report_path}")

    configured = broker_offset_gateway or build_real_xauusd_gateway(settings)
    utc_settings = replace(
        settings,
        mt5_history_time_offset_hours=0,
        mt5_history_offset_mode=HistoryOffsetMode.FIXED,
    )
    native = native_utc_gateway or build_real_xauusd_gateway(utc_settings)
    configured_owned = broker_offset_gateway is None
    native_owned = native_utc_gateway is None
    configured_rows: dict[str, tuple[list[MarketBar], list[HistoricalMarketTick]]] = {}
    native_rows: dict[str, list[HistoricalMarketTick]] = {}
    try:
        _initialize(configured)
        for start, end in windows:
            key = start.isoformat()
            configured_rows[key] = (
                configured.get_bars_range(settings.broker_symbol, "M1", start, end),
                configured.get_ticks_range(settings.broker_symbol, start, end),
            )
    finally:
        if configured_owned:
            _close(configured)
    try:
        _initialize(native)
        for start, end in windows:
            native_rows[start.isoformat()] = native.get_ticks_range(
                settings.broker_symbol, start, end
            )
    finally:
        if native_owned:
            _close(native)

    comparisons: list[WindowComparison] = []
    for start, end in windows:
        key = start.isoformat()
        try:
            bars, broker_ticks = configured_rows[key]
            utc_ticks = native_rows[key]
            broker_metrics = _ohlc_match(bars, broker_ticks)
            utc_metrics = _ohlc_match(bars, utc_ticks)
            comparisons.append(
                WindowComparison(
                    start=start.isoformat(),
                    end=end.isoformat(),
                    m1_bars=len(bars),
                    broker_offset_ticks=len(broker_ticks),
                    native_utc_ticks=len(utc_ticks),
                    broker_offset_compared_bars=broker_metrics[0],
                    native_utc_compared_bars=utc_metrics[0],
                    broker_offset_ohlc_fields_matched=broker_metrics[1],
                    native_utc_ohlc_fields_matched=utc_metrics[1],
                    broker_offset_ohlc_fields_compared=broker_metrics[2],
                    native_utc_ohlc_fields_compared=utc_metrics[2],
                    broker_offset_match_rate=broker_metrics[3],
                    native_utc_match_rate=utc_metrics[3],
                )
            )
        except (KeyError, LookupError, MT5GatewayError, TypeError, ValueError) as exc:
            comparisons.append(
                WindowComparison(
                    start=start.isoformat(),
                    end=end.isoformat(),
                    m1_bars=0,
                    broker_offset_ticks=0,
                    native_utc_ticks=0,
                    broker_offset_compared_bars=0,
                    native_utc_compared_bars=0,
                    broker_offset_ohlc_fields_matched=0,
                    native_utc_ohlc_fields_matched=0,
                    broker_offset_ohlc_fields_compared=0,
                    native_utc_ohlc_fields_compared=0,
                    broker_offset_match_rate=None,
                    native_utc_match_rate=None,
                    error=str(exc),
                )
            )

    summary = _summarize(comparisons)
    payload: dict[str, Any] = {
        "schema_version": 1,
        "source": "mt5_tick_timestamp_normalization_audit",
        "audit_id": audit_id,
        "probe_report": str(probe_report),
        "probe_content_sha256": probe["content_sha256"],
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "broker_symbol": settings.broker_symbol,
        "broker_pricing_type": settings.broker_pricing_type.value,
        "bar_normalization": "ICMARKETS_US_DST",
        "tick_hypotheses": [
            TickTimeRule.BROKER_SEASONAL_OFFSET.value,
            TickTimeRule.NATIVE_UTC.value,
        ],
        "selection_rule": (
            "AT_LEAST_30_COMPARED_BARS_AND_WINNER_MATCH_RATE_GTE_0.80_AND_"
            "WINNER_MARGIN_GTE_0.05"
        ),
        "summary": summary,
        "windows": [asdict(comparison) for comparison in comparisons],
        "bulk_collection_performed": False,
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    payload["content_sha256"] = _content_hash(payload)
    output.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return report_path


def _ohlc_match(
    bars: list[MarketBar], ticks: list[HistoricalMarketTick]
) -> tuple[int, int, int, float | None]:
    ticks_by_minute: dict[datetime, list[HistoricalMarketTick]] = {}
    for tick in ticks:
        minute = tick.event_time.replace(second=0, microsecond=0)
        ticks_by_minute.setdefault(minute, []).append(tick)
    compared_bars = 0
    matched = 0
    compared_fields = 0
    for bar in bars:
        minute_ticks = ticks_by_minute.get(bar.start_time)
        if not minute_ticks:
            continue
        bids = [tick.bid for tick in minute_ticks]
        tick_ohlc = (bids[0], max(bids), min(bids), bids[-1])
        bar_ohlc = (bar.open, bar.high, bar.low, bar.close)
        tolerance = Decimal("0.0000001")
        matched += sum(abs(left - right) <= tolerance for left, right in zip(tick_ohlc, bar_ohlc))
        compared_fields += 4
        compared_bars += 1
    rate = round(matched / compared_fields, 12) if compared_fields else None
    return compared_bars, matched, compared_fields, rate


def _summarize(comparisons: list[WindowComparison]) -> dict[str, object]:
    broker_matched = sum(row.broker_offset_ohlc_fields_matched for row in comparisons)
    broker_compared = sum(row.broker_offset_ohlc_fields_compared for row in comparisons)
    utc_matched = sum(row.native_utc_ohlc_fields_matched for row in comparisons)
    utc_compared = sum(row.native_utc_ohlc_fields_compared for row in comparisons)
    broker_rate = broker_matched / broker_compared if broker_compared else 0.0
    utc_rate = utc_matched / utc_compared if utc_compared else 0.0
    winner_rate = max(broker_rate, utc_rate)
    margin = abs(broker_rate - utc_rate)
    compared_bars = max(broker_compared, utc_compared) // 4
    if compared_bars < 30 or winner_rate < 0.80 or margin < 0.05:
        selected = TickTimeRule.INCONCLUSIVE
    elif utc_rate > broker_rate:
        selected = TickTimeRule.NATIVE_UTC
    else:
        selected = TickTimeRule.BROKER_SEASONAL_OFFSET
    return {
        "windows_requested": len(comparisons),
        "windows_failed": sum(row.error is not None for row in comparisons),
        "broker_offset_compared_bars": broker_compared // 4,
        "native_utc_compared_bars": utc_compared // 4,
        "broker_offset_match_rate": round(broker_rate, 12),
        "native_utc_match_rate": round(utc_rate, 12),
        "winner_margin": round(margin, 12),
        "selected_tick_time_rule": selected.value,
        "safe_for_bulk_collection": selected != TickTimeRule.INCONCLUSIVE,
    }


def _available_windows(probe: Mapping[str, Any]) -> list[tuple[datetime, datetime]]:
    result: list[tuple[datetime, datetime]] = []
    for chunk in probe["chunks_detail"]:
        for window in chunk["windows"]:
            if window["status"] == "AVAILABLE":
                result.append(
                    (datetime.fromisoformat(window["start"]), datetime.fromisoformat(window["end"]))
                )
    return result


def _read_verified_probe(path: Path, settings: Settings) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("source") != "mt5_read_only_tick_history_probe":
        raise ValueError("unsupported tick probe source")
    expected_hash = payload.pop("content_sha256", None)
    actual_hash = _content_hash(payload)
    payload["content_sha256"] = expected_hash
    if expected_hash != actual_hash:
        raise ValueError("tick probe content hash mismatch")
    for field, expected in (
        ("broker_name", settings.broker_name),
        ("broker_server", settings.broker_server),
        ("broker_symbol", settings.broker_symbol),
        ("broker_pricing_type", settings.broker_pricing_type.value),
    ):
        if payload.get(field) != expected:
            raise ValueError(f"tick probe {field} differs from active settings")
    return payload


def _content_hash(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _validate_settings(settings: Settings) -> None:
    if (
        settings.account_type != "demo"
        or settings.broker_name != "ICMarkets"
        or settings.broker_symbol != "XAUUSD"
        or settings.broker_pricing_type != BrokerPricingType.STANDARD
        or settings.mt5_history_offset_mode != HistoryOffsetMode.ICMARKETS_US_DST
    ):
        raise ValueError("tick-time audit requires ICMarkets Standard XAUUSD demo settings")


def _initialize(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "initialize"):
        gateway.initialize()  # type: ignore[attr-defined]


def _close(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "close"):
        gateway.close()  # type: ignore[attr-defined]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--probe-report", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--maximum-windows", type=int, default=9)
    args = parser.parse_args(argv)
    try:
        path = audit_tick_time_normalization(
            load_settings(args.env_file),
            probe_report=args.probe_report,
            audit_id=args.audit_id,
            maximum_windows=args.maximum_windows,
        )
        report = json.loads(path.read_text(encoding="utf-8"))
    except (FileExistsError, MT5GatewayError, OSError, TypeError, ValueError) as exc:
        print(f"MT5 tick-time audit failed safely: {exc}", file=sys.stderr)
        return 2
    summary = report["summary"]
    print(
        "tick-time audit "
        f"windows={summary['windows_requested']} failed={summary['windows_failed']} "
        f"broker_bars={summary['broker_offset_compared_bars']} "
        f"broker_match={summary['broker_offset_match_rate']} "
        f"utc_bars={summary['native_utc_compared_bars']} "
        f"utc_match={summary['native_utc_match_rate']} "
        f"selected={summary['selected_tick_time_rule']} "
        f"safe_for_bulk={summary['safe_for_bulk_collection']}"
    )
    print("bulk_collection=False orders=False")
    print(f"wrote tick-time audit {path}")
    return 0 if summary["safe_for_bulk_collection"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
