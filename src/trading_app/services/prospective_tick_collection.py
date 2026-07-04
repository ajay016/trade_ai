"""Collect outcome-sealed prospective XAUUSD ticks under the locked protocol."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping

from trading_app.config import Settings, load_settings
from trading_app.data_storage.multifidelity_protocols import load_multifidelity_protocol
from trading_app.data_storage.tick_history import (
    TickChunkQuality,
    prepare_tick_dataset,
    summarize_ticks,
    verify_existing_chunk,
    write_tick_chunk,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError, MT5HistoryUnavailableError
from trading_app.services.mt5_recorder import build_real_xauusd_gateway
from trading_app.services.mt5_tick_history_collect import (
    _read_verified_audit,
    _validate_settings,
)


def collect_prospective_ticks(
    settings: Settings,
    *,
    protocol_path: Path,
    timestamp_audit: Path,
    start_date: date,
    end_date: date,
    gateway: MT5MarketDataGateway | None = None,
    as_of: datetime | None = None,
) -> dict[str, Any]:
    """Append completed UTC days while keeping every outcome and model sealed."""

    _validate_settings(settings)
    protocol = load_multifidelity_protocol(protocol_path)
    _validate_protocol_settings(protocol, settings)
    now = (as_of or datetime.now(UTC)).astimezone(UTC)
    holdout_start = datetime.fromisoformat(
        str(protocol["prospective_holdout"]["start"])
    ).astimezone(UTC)
    _validate_dates(start_date, end_date, holdout_start=holdout_start, as_of=now)
    audit = _read_verified_audit(timestamp_audit, settings)
    root = prepare_tick_dataset(
        root=(
            settings.data_dir
            / "raw"
            / "mt5"
            / "xauusd"
            / "prospective_holdout_ticks"
        ),
        dataset_id=str(protocol["protocol_id"]),
        request={
            "source": "xauusd_generation2_outcome_sealed_prospective_ticks",
            "protocol_id": protocol["protocol_id"],
            "protocol_manifest_sha256": _sha256(_manifest_path(protocol_path)),
            "holdout_start": holdout_start.isoformat(),
            "broker_name": settings.broker_name,
            "broker_server": settings.broker_server,
            "broker_symbol": settings.broker_symbol,
            "account_type": settings.account_type,
            "broker_pricing_type": settings.broker_pricing_type.value,
            "tick_time_rule": "BROKER_SEASONAL_OFFSET",
            "timestamp_audit": str(timestamp_audit),
            "timestamp_audit_content_sha256": audit["content_sha256"],
            "chunk_unit": "UTC_CALENDAR_DAY",
            "date_range_is_appendable": True,
            "outcome_labels_allowed": False,
            "model_scoring_allowed": False,
            "holdout_outcomes_opened": False,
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
        current = start_date
        while current <= end_date:
            chunk_start = datetime.combine(current, datetime.min.time(), tzinfo=UTC)
            chunk_end = chunk_start + timedelta(days=1)
            chunk_id = current.isoformat()
            manifest_path = root / "chunks" / chunk_id / "manifest.json"
            if current.weekday() >= 5:
                results.append({"chunk_id": chunk_id, "status": "SKIPPED_WEEKEND"})
            elif manifest_path.exists():
                quality = verify_existing_chunk(manifest_path)
                results.append(
                    _result(chunk_id, "SKIPPED_EXISTING", quality, manifest_path)
                )
            else:
                try:
                    ticks = active.get_ticks_range(
                        settings.broker_symbol, chunk_start, chunk_end
                    )
                    if not ticks:
                        raise MT5HistoryUnavailableError("MT5 returned no ticks")
                    quality = summarize_ticks(ticks)
                    written = write_tick_chunk(
                        dataset_root=root,
                        chunk_id=chunk_id,
                        ticks=ticks,
                        quality=quality,
                        requested_start=chunk_start,
                        requested_end=chunk_end,
                    )
                    results.append(_result(chunk_id, "WRITTEN", quality, written))
                except MT5HistoryUnavailableError as exc:
                    results.append(
                        {"chunk_id": chunk_id, "status": "UNAVAILABLE", "error": str(exc)}
                    )
                except (LookupError, MT5GatewayError, OSError, TypeError, ValueError) as exc:
                    results.append(
                        {"chunk_id": chunk_id, "status": "FAILED", "error": str(exc)}
                    )
            current += timedelta(days=1)
    finally:
        if owned and hasattr(active, "close"):
            active.close()  # type: ignore[attr-defined]

    status = build_prospective_tick_status(
        settings,
        protocol_path=protocol_path,
        persist=True,
    )
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_prospective_tick_collection_invocation",
        "protocol_id": protocol["protocol_id"],
        "requested_from_date": start_date.isoformat(),
        "requested_to_date": end_date.isoformat(),
        "results": results,
        "summary": {
            state: sum(row["status"] == state for row in results)
            for state in (
                "WRITTEN",
                "SKIPPED_EXISTING",
                "SKIPPED_WEEKEND",
                "UNAVAILABLE",
                "FAILED",
            )
        },
        "operational_status": status,
        "outcome_labels_created": False,
        "models_scored": False,
        "holdout_outcomes_opened": False,
        "orders_enabled": False,
    }
    _write_current_json(root / "last_collection_report.json", report)
    return report


def build_prospective_tick_status(
    settings: Settings,
    *,
    protocol_path: Path,
    persist: bool = False,
) -> dict[str, Any]:
    """Verify saved chunks and expose operational quality without reading labels."""

    _validate_settings(settings)
    protocol = load_multifidelity_protocol(protocol_path)
    _validate_protocol_settings(protocol, settings)
    holdout_start = datetime.fromisoformat(
        str(protocol["prospective_holdout"]["start"])
    ).astimezone(UTC)
    root = (
        settings.data_dir
        / "raw"
        / "mt5"
        / "xauusd"
        / "prospective_holdout_ticks"
        / str(protocol["protocol_id"])
    )
    days: list[dict[str, Any]] = []
    if root.exists():
        _validate_collection_request(root, protocol_path=protocol_path)
        for manifest_path in sorted((root / "chunks").glob("*/manifest.json")):
            chunk_date = date.fromisoformat(manifest_path.parent.name)
            if chunk_date < holdout_start.date():
                raise ValueError("prospective tick chunk predates locked HOLDOUT")
            quality = verify_existing_chunk(manifest_path)
            state, reasons = _quality_state(quality, chunk_date)
            days.append(
                {
                    "date": chunk_date.isoformat(),
                    "quality_state": state,
                    "quality_reasons": reasons,
                    "tick_count": quality.tick_count,
                    "duplicate_tick_count": quality.duplicate_tick_count,
                    "out_of_order_tick_count": quality.out_of_order_tick_count,
                    "max_gap_seconds": quality.max_gap_seconds,
                    "p50_spread_price": quality.p50_spread_price,
                    "p90_spread_price": quality.p90_spread_price,
                    "p99_spread_price": quality.p99_spread_price,
                    "max_spread_price": quality.max_spread_price,
                }
            )
    completed = sum(row["quality_state"] == "OK" for row in days)
    blocked = sum(row["quality_state"] != "OK" for row in days)
    latest = date.fromisoformat(days[-1]["date"]) if days else None
    elapsed = (latest - holdout_start.date()).days + 1 if latest else 0
    minimum_days = int(protocol["prospective_holdout"]["minimum_completed_trading_days"])
    minimum_calendar = int(protocol["prospective_holdout"]["minimum_calendar_days"])
    status = {
        "schema_version": 1,
        "source": "xauusd_generation2_prospective_tick_operational_status",
        "protocol_id": protocol["protocol_id"],
        "holdout_start": holdout_start.isoformat(),
        "completed_quality_ok_trading_days": completed,
        "blocked_trading_days": blocked,
        "calendar_days_through_latest_chunk": elapsed,
        "minimum_completed_trading_days": minimum_days,
        "minimum_calendar_days": minimum_calendar,
        "minimum_collection_gate_reached": (
            completed >= minimum_days and elapsed >= minimum_calendar and blocked == 0
        ),
        "days": days,
        "outcome_labels_created": False,
        "models_scored": False,
        "strategy_metrics_exposed": False,
        "holdout_outcomes_opened": False,
        "orders_enabled": False,
    }
    if persist and root.exists():
        _write_current_json(root / "operational_status.json", status)
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    collect = subparsers.add_parser("collect")
    collect.add_argument("--env-file", default=".env")
    collect.add_argument("--protocol", type=Path, required=True)
    collect.add_argument("--timestamp-audit", type=Path, required=True)
    collect.add_argument("--from-date", type=date.fromisoformat, required=True)
    collect.add_argument("--to-date", type=date.fromisoformat, required=True)
    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--env-file", default=".env")
    status_parser.add_argument("--protocol", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        settings = load_settings(args.env_file)
        if args.command == "collect":
            report = collect_prospective_ticks(
                settings,
                protocol_path=args.protocol,
                timestamp_audit=args.timestamp_audit,
                start_date=args.from_date,
                end_date=args.to_date,
            )
            summary = report["summary"]
            print(
                "prospective tick collection "
                + " ".join(f"{key.lower()}={value}" for key, value in summary.items())
            )
            status = report["operational_status"]
        else:
            status = build_prospective_tick_status(
                settings, protocol_path=args.protocol
            )
        print(
            f"quality_ok_days={status['completed_quality_ok_trading_days']} "
            f"blocked_days={status['blocked_trading_days']} "
            f"calendar_days={status['calendar_days_through_latest_chunk']} "
            f"minimum_gate={status['minimum_collection_gate_reached']}"
        )
        print("outcomes_opened=False labels=False models_scored=False orders=False")
    except (FileNotFoundError, LookupError, MT5GatewayError, OSError, TypeError, ValueError) as exc:
        print(f"prospective tick collection failed safely: {exc}", file=sys.stderr)
        return 2
    return 0


def _validate_protocol_settings(protocol: Mapping[str, Any], settings: Settings) -> None:
    expected = {
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "broker_symbol": settings.broker_symbol,
        "account_pricing_type": settings.broker_pricing_type.value,
    }
    for name, value in expected.items():
        if protocol.get(name) != value:
            raise ValueError(f"prospective protocol {name} differs from local settings")
    if protocol.get("prospective_holdout", {}).get("opened") is not False:
        raise ValueError("prospective protocol HOLDOUT is already open")


def _validate_dates(
    start_date: date,
    end_date: date,
    *,
    holdout_start: datetime,
    as_of: datetime,
) -> None:
    if start_date > end_date:
        raise ValueError("from-date must not be after to-date")
    if start_date < holdout_start.date():
        raise ValueError("collection date predates locked prospective HOLDOUT")
    if end_date >= as_of.date():
        raise ValueError("prospective collection accepts completed UTC days only")


def _quality_state(quality: TickChunkQuality, chunk_date: date) -> tuple[str, list[str]]:
    reasons: list[str] = []
    start = datetime.combine(chunk_date, datetime.min.time(), tzinfo=UTC)
    end = start + timedelta(days=1)
    first = datetime.fromisoformat(quality.first_tick_time)
    last = datetime.fromisoformat(quality.last_tick_time)
    if quality.out_of_order_tick_count:
        reasons.append("OUT_OF_ORDER_TICKS")
    if not start <= first < end or not start <= last < end:
        reasons.append("TICK_OUTSIDE_UTC_DAY")
    return ("OK" if not reasons else "BLOCKED"), reasons


def _result(
    chunk_id: str,
    status: str,
    quality: TickChunkQuality,
    manifest_path: Path,
) -> dict[str, Any]:
    state, reasons = _quality_state(quality, date.fromisoformat(chunk_id))
    return {
        "chunk_id": chunk_id,
        "status": status,
        "quality_state": state,
        "quality_reasons": reasons,
        "ticks": quality.tick_count,
        "manifest": str(manifest_path),
    }


def _validate_collection_request(root: Path, *, protocol_path: Path) -> None:
    request = json.loads((root / "request.json").read_text(encoding="utf-8"))
    expected_hash = request.pop("content_sha256", None)
    actual_hash = hashlib.sha256(
        json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if expected_hash != actual_hash:
        raise ValueError("prospective tick collection request hash mismatch")
    if request.get("source") != "xauusd_generation2_outcome_sealed_prospective_ticks":
        raise ValueError("unsupported prospective tick collection source")
    if request.get("protocol_manifest_sha256") != _sha256(
        _manifest_path(protocol_path)
    ):
        raise ValueError("prospective tick collection protocol hash mismatch")
    if any(
        request.get(name) is not False
        for name in (
            "outcome_labels_allowed",
            "model_scoring_allowed",
            "holdout_outcomes_opened",
            "orders_enabled",
        )
    ):
        raise ValueError("prospective tick collection safety flags are invalid")


def _manifest_path(path: Path) -> Path:
    return path / "manifest.json" if path.is_dir() else path


def _write_current_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(dict(payload), indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
