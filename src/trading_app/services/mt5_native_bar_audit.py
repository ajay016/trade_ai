"""Read-only broker-native timeframe audit against saved XAUUSD M1 bars."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from trading_app.config import Settings, load_settings
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError
from trading_app.research.native_bar_comparison import (
    NATIVE_TIMEFRAME_MINUTES,
    NativeTimeframeComparison,
    compare_native_bars_to_m1,
)
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def run_native_bar_audit(
    settings: Settings,
    *,
    source_dataset: Path,
    start_date: date,
    end_date: date,
    audit_id: str,
    timeframes: tuple[str, ...] = ("H4", "D1"),
    gateway: MT5MarketDataGateway | None = None,
) -> Path:
    """Compare native bars with hash-verified M1 and write an immutable report."""

    start, end, normalized = _validate_request(
        settings,
        source_dataset=source_dataset,
        start_date=start_date,
        end_date=end_date,
        audit_id=audit_id,
        timeframes=timeframes,
    )
    source_request_path = source_dataset / "request.json"
    source_request = json.loads(source_request_path.read_text(encoding="utf-8"))
    _verify_source_identity(settings, source_request)
    padded_start = start - timedelta(days=1)
    padded_end = end + timedelta(days=1)
    m1 = _load_m1_range(source_dataset, padded_start, padded_end)
    if not m1:
        raise ValueError("source dataset has no M1 bars in the audit range")

    active = gateway or build_real_xauusd_gateway(settings)
    owned = gateway is None
    comparisons: list[NativeTimeframeComparison] = []
    try:
        if hasattr(active, "initialize"):
            active.initialize()  # type: ignore[attr-defined]
        active.get_symbol_specification(settings.broker_symbol)
        for timeframe in normalized:
            native = active.get_bars_range(
                settings.broker_symbol,
                timeframe,
                padded_start,
                padded_end,
            )
            comparisons.append(
                compare_native_bars_to_m1(
                    m1_bars=m1,
                    native_bars=native,
                    timeframe=timeframe,
                    requested_start=start,
                    requested_end=end,
                )
            )
    finally:
        if owned and hasattr(active, "close"):
            active.close()  # type: ignore[attr-defined]

    output = (
        settings.data_dir
        / "research"
        / "xauusd"
        / "native_bar_audits"
        / f"{audit_id}.json"
    )
    if output.exists():
        raise FileExistsError(f"native bar audit already exists: {output}")
    payload = {
        "schema_version": 1,
        "source": "mt5_native_bar_audit",
        "audit_id": audit_id,
        "created_at": datetime.now(tz=UTC),
        "source_dataset": str(source_dataset),
        "source_request_sha256": _sha256(source_request_path),
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "broker_symbol": settings.broker_symbol,
        "requested_start": start,
        "requested_end": end,
        "timeframes": list(normalized),
        "comparisons": comparisons,
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(_json_safe(payload), indent=2) + "\n", encoding="utf-8")
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare read-only MT5 native XAUUSD bars with saved M1 history."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--from-date", required=True)
    parser.add_argument("--to-date", required=True)
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--timeframes", default="H4,D1")
    args = parser.parse_args(argv)
    try:
        path = run_native_bar_audit(
            load_settings(args.env_file),
            source_dataset=args.source,
            start_date=date.fromisoformat(args.from_date),
            end_date=date.fromisoformat(args.to_date),
            audit_id=args.audit_id,
            timeframes=tuple(args.timeframes.split(",")),
        )
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (FileExistsError, LookupError, MT5GatewayError, OSError, ValueError) as exc:
        print(f"native bar audit failed safely: {exc}", file=sys.stderr)
        return 2
    print(_format_table(payload["comparisons"]))
    print(f"wrote native bar audit {path}")
    return 0


def _format_table(rows: list[dict[str, Any]]) -> str:
    headings = (
        "timeframe",
        "native",
        "compared",
        "ohlc_match",
        "m1_min",
        "m1_max",
        "utc_starts",
        "state",
    )
    values = [headings]
    for row in rows:
        compared = int(row["compared_bar_count"])
        matching = int(row["matching_ohlc_count"])
        values.append(
            (
                str(row["timeframe"]),
                str(row["native_bar_count"]),
                str(compared),
                f"{matching}/{compared}",
                str(row["minimum_source_m1_count"] or "-"),
                str(row["maximum_source_m1_count"] or "-"),
                ",".join(row["native_start_times_utc"]),
                str(row["state"]),
            )
        )
    widths = [max(len(row[index]) for row in values) for index in range(len(headings))]
    lines = ["  ".join(value.ljust(widths[index]) for index, value in enumerate(values[0]))]
    lines.append("  ".join("-" * width for width in widths))
    lines.extend(
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in values[1:]
    )
    return "\n".join(lines)


def _validate_request(
    settings: Settings,
    *,
    source_dataset: Path,
    start_date: date,
    end_date: date,
    audit_id: str,
    timeframes: tuple[str, ...],
) -> tuple[datetime, datetime, tuple[str, ...]]:
    if settings.account_type != "demo" or settings.canonical_symbol != "XAUUSD":
        raise ValueError("native audit requires demo XAUUSD settings")
    if not source_dataset.is_dir():
        raise ValueError(f"source dataset does not exist: {source_dataset}")
    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("audit ID contains unsupported characters")
    if start_date > end_date or (end_date - start_date).days > 31:
        raise ValueError("audit range must contain 1 to 32 calendar days")
    if end_date >= datetime.now(tz=UTC).date():
        raise ValueError("to-date must be a completed UTC date before today")
    normalized = tuple(dict.fromkeys(value.strip().upper() for value in timeframes))
    if not normalized or any(value not in NATIVE_TIMEFRAME_MINUTES for value in normalized):
        raise ValueError("unsupported or empty native timeframe list")
    start = datetime.combine(start_date, datetime.min.time(), tzinfo=UTC)
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    return start, end, normalized


def _verify_source_identity(settings: Settings, request: dict[str, Any]) -> None:
    expected = {
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "account_type": settings.account_type,
        "canonical_symbol": settings.canonical_symbol,
        "broker_symbol": settings.broker_symbol,
        "timeframe": "M1",
    }
    for key, value in expected.items():
        if request.get(key) != value:
            raise ValueError(f"source dataset {key} does not match active .env settings")


def _load_m1_range(root: Path, start: datetime, end: datetime) -> list[Any]:
    rows = []
    for manifest_path in discover_m1_chunk_manifests(root):
        _, chunk = load_verified_m1_chunk(manifest_path)
        rows.extend(row for row in chunk if start <= row.start_time.astimezone(UTC) < end)
    return rows


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if hasattr(value, "__dataclass_fields__"):
        result = asdict(value)
        if hasattr(value, "state"):
            result["state"] = value.state
        return _json_safe(result)
    return value


if __name__ == "__main__":
    raise SystemExit(main())
