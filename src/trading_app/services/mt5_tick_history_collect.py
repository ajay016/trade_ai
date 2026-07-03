"""Collect resumable, compressed IC Markets Standard XAUUSD tick history."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings, load_settings
from trading_app.data_storage.tick_history import (
    prepare_tick_dataset, summarize_ticks, verify_existing_chunk, write_tick_chunk,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError, MT5HistoryUnavailableError
from trading_app.services.mt5_recorder import build_real_xauusd_gateway
from trading_app.services.mt5_tick_time_audit import TickTimeRule


def collect_tick_history(
    settings: Settings, *, start_date: date, end_date: date, dataset_id: str,
    timestamp_audit: Path, gateway: MT5MarketDataGateway | None = None,
) -> dict[str, Any]:
    """Collect weekday-sized chunks after validating account and timestamp provenance."""

    _validate_settings(settings)
    if start_date > end_date:
        raise ValueError("from-date must not be after to-date")
    audit = _read_verified_audit(timestamp_audit, settings)
    start = datetime.combine(start_date, datetime.min.time(), tzinfo=UTC)
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    root = prepare_tick_dataset(
        root=settings.data_dir / "raw" / "mt5" / "xauusd" / "tick_history" / "icmarkets-icmarkets-demo-xauusd",
        dataset_id=dataset_id,
        request={
            "source": "mt5_compressed_tick_history",
            "dataset_id": dataset_id,
            "broker_name": settings.broker_name,
            "broker_server": settings.broker_server,
            "broker_symbol": settings.broker_symbol,
            "account_type": settings.account_type,
            "broker_pricing_type": settings.broker_pricing_type.value,
            "requested_start": start,
            "requested_end": end,
            "tick_time_rule": TickTimeRule.BROKER_SEASONAL_OFFSET.value,
            "timestamp_audit": str(timestamp_audit),
            "timestamp_audit_content_sha256": audit["content_sha256"],
            "compression": "gzip",
            "chunk_unit": "UTC_CALENDAR_DAY",
            "orders_enabled": False,
        },
    )
    active = gateway or build_real_xauusd_gateway(settings)
    owned = gateway is None
    results: list[dict[str, Any]] = []
    try:
        if hasattr(active, "initialize"):
            active.initialize()  # type: ignore[attr-defined]
        active.get_symbol_specification(settings.broker_symbol)
        current = start
        while current < end:
            chunk_end = current + timedelta(days=1)
            chunk_id = current.date().isoformat()
            manifest = root / "chunks" / chunk_id / "manifest.json"
            if current.weekday() >= 5:
                results.append({"chunk_id": chunk_id, "status": "SKIPPED_WEEKEND"})
            elif manifest.exists():
                quality = verify_existing_chunk(manifest)
                results.append({"chunk_id": chunk_id, "status": "SKIPPED_EXISTING", "ticks": quality.tick_count})
            else:
                try:
                    ticks = active.get_ticks_range(settings.broker_symbol, current, chunk_end)
                    if not ticks:
                        raise MT5HistoryUnavailableError("MT5 returned no ticks")
                    quality = summarize_ticks(ticks)
                    written = write_tick_chunk(
                        dataset_root=root, chunk_id=chunk_id, ticks=ticks, quality=quality,
                        requested_start=current, requested_end=chunk_end,
                    )
                    results.append({"chunk_id": chunk_id, "status": "WRITTEN", "ticks": quality.tick_count, "manifest": str(written)})
                except MT5HistoryUnavailableError as exc:
                    results.append({"chunk_id": chunk_id, "status": "UNAVAILABLE", "error": str(exc)})
                except (MT5GatewayError, OSError, TypeError, ValueError) as exc:
                    results.append({"chunk_id": chunk_id, "status": "FAILED", "error": str(exc)})
            current = chunk_end
    finally:
        if owned and hasattr(active, "close"):
            active.close()  # type: ignore[attr-defined]
    report = {
        "dataset_id": dataset_id,
        "results": results,
        "summary": {status: sum(row["status"] == status for row in results) for status in ("WRITTEN", "SKIPPED_EXISTING", "SKIPPED_WEEKEND", "UNAVAILABLE", "FAILED")},
        "total_ticks_referenced": sum(row.get("ticks", 0) for row in results),
        "orders_enabled": False,
    }
    (root / "collection_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _read_verified_audit(path: Path, settings: Settings) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    expected = payload.pop("content_sha256", None)
    actual = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    payload["content_sha256"] = expected
    if expected != actual:
        raise ValueError("tick timestamp audit content hash mismatch")
    summary = payload.get("summary", {})
    if summary.get("selected_tick_time_rule") != TickTimeRule.BROKER_SEASONAL_OFFSET.value or not summary.get("safe_for_bulk_collection"):
        raise ValueError("timestamp audit does not approve broker seasonal normalization")
    for field, expected_value in (("broker_name", settings.broker_name), ("broker_server", settings.broker_server), ("broker_symbol", settings.broker_symbol), ("broker_pricing_type", settings.broker_pricing_type.value)):
        if payload.get(field) != expected_value:
            raise ValueError(f"tick timestamp audit {field} differs from active settings")
    return payload


def _validate_settings(settings: Settings) -> None:
    if settings.account_type != "demo" or settings.broker_name != "ICMarkets" or settings.broker_symbol != "XAUUSD" or settings.broker_pricing_type != BrokerPricingType.STANDARD or settings.mt5_history_offset_mode != HistoryOffsetMode.ICMARKETS_US_DST:
        raise ValueError("tick collection requires ICMarkets Standard XAUUSD demo settings")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--from-date", type=date.fromisoformat, required=True)
    parser.add_argument("--to-date", type=date.fromisoformat, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--timestamp-audit", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = collect_tick_history(load_settings(args.env_file), start_date=args.from_date, end_date=args.to_date, dataset_id=args.dataset_id, timestamp_audit=args.timestamp_audit)
    except (FileNotFoundError, MT5GatewayError, OSError, TypeError, ValueError) as exc:
        print(f"MT5 tick collection failed safely: {exc}", file=sys.stderr)
        return 2
    summary = report["summary"]
    print("tick collection " + " ".join(f"{key.lower()}={value}" for key, value in summary.items()) + f" ticks={report['total_ticks_referenced']}")
    print("compression=gzip resumable=True orders=False")
    return 0 if summary["FAILED"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
