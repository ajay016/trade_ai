"""Derive immutable ICMarkets session-aligned XAUUSD H4/D1 bars."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

from trading_app.config import HistoryOffsetMode, Settings, load_settings
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
)
from trading_app.data_storage.session_bars import sha256_file, write_session_bar_dataset
from trading_app.research.session_resampling import resample_icmarkets_session_bars
from trading_app.schemas import MarketBar


def derive_session_bars(
    settings: Settings,
    *,
    source_dataset: Path,
    native_audit: Path,
    derivation_id: str,
    maximum_missing_trading_minutes: int = 5,
) -> Path:
    """Build H4/D1 using broker-local boundaries proven by a native audit."""

    _validate_settings(settings)
    source_request_path = source_dataset / "request.json"
    if not source_request_path.is_file():
        raise ValueError(f"source request does not exist: {source_request_path}")
    source_request = json.loads(source_request_path.read_text(encoding="utf-8"))
    _validate_source(settings, source_request)
    source_hash = sha256_file(source_request_path)
    audit = _load_valid_audit(native_audit, settings, source_hash)
    manifests = discover_m1_chunk_manifests(source_dataset)
    source_manifest_hashes = {str(path): sha256_file(path) for path in manifests}
    results = tuple(
        resample_icmarkets_session_bars(
            _iter_verified_m1(manifests),
            timeframe,
            maximum_missing_trading_minutes=maximum_missing_trading_minutes,
        )
        for timeframe in ("H4", "D1")
    )
    request = {
        "source": "icmarkets_session_bars_from_native_m1",
        "derivation_id": derivation_id,
        "source_dataset": source_dataset,
        "source_request_sha256": source_hash,
        "source_chunk_manifest_sha256": source_manifest_hashes,
        "native_audit": native_audit,
        "native_audit_sha256": sha256_file(native_audit),
        "native_audit_id": audit["audit_id"],
        "broker_name": settings.broker_name,
        "broker_server": settings.broker_server,
        "broker_symbol": settings.broker_symbol,
        "timeframes": ["H4", "D1"],
        "alignment": "ICMARKETS_BROKER_MIDNIGHT_US_DST",
        "daily_scheduled_closed_interval": "BROKER_LOCAL_00:00-01:00",
        "maximum_missing_trading_minutes": maximum_missing_trading_minutes,
        "incomplete_bar_policy": "DROP_AND_REPORT",
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    output_root = (
        settings.data_dir / "normalized" / "mt5" / "xauusd" / "session_bar_history"
    )
    return write_session_bar_dataset(
        output_root=output_root,
        derivation_id=derivation_id,
        request=request,
        results=results,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Derive ICMarkets session-aligned XAUUSD H4/D1 from verified M1."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--native-audit", type=Path, required=True)
    parser.add_argument("--derivation-id", required=True)
    parser.add_argument("--maximum-missing-trading-minutes", type=int, default=5)
    args = parser.parse_args(argv)
    try:
        manifest_path = derive_session_bars(
            load_settings(args.env_file),
            source_dataset=args.source,
            native_audit=args.native_audit,
            derivation_id=args.derivation_id,
            maximum_missing_trading_minutes=args.maximum_missing_trading_minutes,
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"session-bar derivation failed safely: {exc}", file=sys.stderr)
        return 2
    print(_format_results(manifest["results"]))
    print(f"wrote session-bar dataset {manifest_path.parent}")
    return 0


def _iter_verified_m1(manifests: tuple[Path, ...]) -> Iterable[MarketBar]:
    for manifest in manifests:
        _, rows = load_verified_m1_chunk(manifest)
        yield from rows


def _validate_settings(settings: Settings) -> None:
    if settings.account_type != "demo" or settings.canonical_symbol != "XAUUSD":
        raise ValueError("session derivation requires demo XAUUSD settings")
    if settings.broker_name != "ICMarkets" or settings.broker_symbol != "XAUUSD":
        raise ValueError("session derivation currently supports ICMarkets XAUUSD only")
    if settings.mt5_history_offset_mode != HistoryOffsetMode.ICMARKETS_US_DST:
        raise ValueError("session derivation requires ICMARKETS_US_DST offset mode")


def _validate_source(settings: Settings, request: dict[str, Any]) -> None:
    for field, expected in (
        ("broker_name", settings.broker_name),
        ("broker_server", settings.broker_server),
        ("broker_symbol", settings.broker_symbol),
        ("account_type", settings.account_type),
        ("canonical_symbol", settings.canonical_symbol),
        ("timeframe", "M1"),
        ("history_time_offset_mode", "ICMARKETS_US_DST"),
    ):
        if request.get(field) != expected:
            raise ValueError(f"source dataset {field} does not match active settings")


def _load_valid_audit(
    path: Path,
    settings: Settings,
    source_request_hash: str,
) -> dict[str, Any]:
    if not path.is_file():
        raise ValueError(f"native audit does not exist: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    for field, expected in (
        ("source", "mt5_native_bar_audit"),
        ("source_request_sha256", source_request_hash),
        ("broker_name", settings.broker_name),
        ("broker_server", settings.broker_server),
        ("broker_symbol", settings.broker_symbol),
    ):
        if payload.get(field) != expected:
            raise ValueError(f"native audit {field} does not match this derivation")
    states = {
        str(row.get("timeframe")): str(row.get("state"))
        for row in payload.get("comparisons", [])
    }
    if states.get("H4") != "OK" or states.get("D1") != "OK":
        raise ValueError("native audit must contain OK H4 and D1 comparisons")
    if payload.get("orders_enabled") is not False:
        raise ValueError("native audit safety flag is invalid")
    return payload


def _format_results(rows: list[dict[str, Any]]) -> str:
    lines = ["timeframe  complete  rejected  missing_rule  edge_rule"]
    lines.append("---------  --------  --------  ------------  ---------")
    for row in rows:
        lines.append(
            f"{row['timeframe']:<9}  "
            f"{row['complete_bar_count']:<8}  "
            f"{row['rejected_bar_count']:<8}  "
            f"{row['rejected_missing_minutes']:<12}  "
            f"{row['rejected_edge_coverage']}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
