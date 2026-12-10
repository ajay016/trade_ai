"""Discover IC Markets context symbols and probe native history read-only."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from trading_app.config import Settings, load_settings
from trading_app.data_storage.cross_asset_availability import (
    write_cross_asset_availability,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError
from trading_app.research.cross_asset_availability import (
    availability_record,
    classify_cross_asset_symbols,
    summarize_cross_asset_availability,
)
from trading_app.schemas import CanonicalSymbol, MT5DemoIdentity
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

Clock = Callable[[], datetime]
TIMEFRAMES = ("M1", "M5", "M15", "H1")
_FLAGS = {
    "mt5_connected": True,
    "symbol_catalog_opened": True,
    "bar_history_metadata_opened": True,
    "price_values_persisted": False,
    "source_feature_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def probe_mt5_cross_asset_availability(
    settings: Settings,
    *,
    probe_id: str,
    maximum_bars: int = 100_000,
    maximum_aliases_per_category: int = 3,
    gateway: MT5MarketDataGateway | None = None,
    output_root: Path | None = None,
    clock: Clock | None = None,
) -> Path:
    """Persist symbol and history metadata; never persist prices or outcomes."""

    _validate_settings(settings, maximum_bars)
    observed_at = (clock or _utc_now)()
    if observed_at.tzinfo is None or observed_at.utcoffset() is None:
        raise ValueError("cross-asset probe clock must be timezone-aware")
    active = gateway if gateway is not None else build_real_xauusd_gateway(settings)
    owned = gateway is None
    try:
        _initialize(active)
        identity = active.get_demo_identity()
        _verify_broker_identity(settings, identity)
        catalog = active.list_symbol_metadata()
        candidates = classify_cross_asset_symbols(
            catalog,
            maximum_aliases_per_category=maximum_aliases_per_category,
        )
        for candidate in candidates:
            if candidate["selected_for_history_probe"] is not True:
                continue
            for timeframe in TIMEFRAMES:
                try:
                    availability = active.probe_bar_availability(
                        str(candidate["broker_symbol"]), timeframe, maximum_bars
                    )
                    row = availability_record(availability)
                except (LookupError, MT5GatewayError, OSError, ValueError) as error:
                    # One unavailable alias/timeframe must not erase the rest of
                    # the broker feasibility evidence.
                    row = {
                        "observed_at": observed_at.isoformat(),
                        "broker_symbol": str(candidate["broker_symbol"]),
                        "timeframe": timeframe,
                        "state": "FAILED",
                        "bar_count": 0,
                        "first_bar_time": None,
                        "last_bar_time": None,
                        "requested_max_bars": maximum_bars,
                        "cap_reached": False,
                        "error": str(error),
                    }
                candidate["history_availability"].append(row)
    finally:
        if owned:
            _close(active)

    report_summary = summarize_cross_asset_availability(
        catalog_count=len(catalog), candidates=candidates
    )
    identity_record = _identity_record(identity)
    request = {
        "schema_version": 1,
        "source": "mt5_cross_asset_availability",
        "probe_id": probe_id,
        "observed_at": observed_at.isoformat(),
        "configured_broker_name": settings.broker_name,
        "configured_broker_server": settings.broker_server,
        "account_type": settings.account_type,
        "canonical_trading_symbol": settings.canonical_symbol,
        "context_only": True,
        "timeframes": list(TIMEFRAMES),
        "maximum_bars_per_symbol_timeframe": maximum_bars,
        "maximum_aliases_per_category": maximum_aliases_per_category,
        "history_time_offset_hours": settings.mt5_history_time_offset_hours,
        "history_time_offset_mode": settings.mt5_history_offset_mode.value,
        "connected_demo_identity": identity_record,
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "mt5_cross_asset_availability",
        "probe_id": probe_id,
        "observed_at": observed_at.isoformat(),
        "connected_demo_identity": identity_record,
        **report_summary,
        **_FLAGS,
    }
    root = output_root or (
        settings.data_dir / "research" / "xauusd" / "cross_asset_availability"
    )
    return write_cross_asset_availability(
        output_root=root,
        probe_id=probe_id,
        request=request,
        candidates=candidates,
        report=report,
    )


def _validate_settings(settings: Settings, maximum_bars: int) -> None:
    if settings.account_type.lower() != "demo":
        raise ValueError("cross-asset MT5 probe is demo-only")
    if settings.canonical_symbol != CanonicalSymbol.XAUUSD.value:
        raise ValueError("cross-asset MT5 probe keeps XAUUSD as the only trading symbol")
    if not settings.broker_name or not settings.broker_server:
        raise ValueError("broker name and server are required")
    if _normalized(settings.broker_name) != "icmarkets":
        raise ValueError("this first cross-asset probe is locked to ICMarkets")
    if not 1 <= maximum_bars <= 1_000_000:
        raise ValueError("maximum-bars must be between 1 and 1000000")


def _verify_broker_identity(settings: Settings, identity: MT5DemoIdentity) -> None:
    expected = _normalized(settings.broker_name or "")
    actual = _normalized(f"{identity.server or ''}{identity.company or ''}")
    # We deliberately do not persist or compare the MT5 login/account number.
    # Company/server is enough to stop an accidental Exness-vs-ICMarkets mix-up.
    if not actual or expected not in actual:
        raise ValueError(
            "connected MT5 terminal does not match configured broker "
            f"{settings.broker_name!r}; observed server/company="
            f"{identity.server!r}/{identity.company!r}"
        )


def _identity_record(identity: MT5DemoIdentity) -> dict[str, Any]:
    return {
        "observed_at": identity.observed_at.isoformat(),
        "server": identity.server,
        "company": identity.company,
        "currency": identity.currency,
        "trade_mode": identity.trade_mode,
        "account_login_persisted": False,
        "account_name_persisted": False,
    }


def _normalized(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _initialize(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "initialize"):
        gateway.initialize()  # type: ignore[attr-defined]


def _close(gateway: MT5MarketDataGateway) -> None:
    if hasattr(gateway, "close"):
        gateway.close()  # type: ignore[attr-defined]


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--probe-id", required=True)
    parser.add_argument("--max-bars", type=int, default=100_000)
    parser.add_argument("--max-aliases-per-category", type=int, default=3)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = load_settings(args.env_file)
        manifest = probe_mt5_cross_asset_availability(
            settings,
            probe_id=args.probe_id,
            maximum_bars=args.max_bars,
            maximum_aliases_per_category=args.max_aliases_per_category,
        )
        import json

        report = json.loads((manifest.parent / "report.json").read_text(encoding="utf-8"))
        candidates = [
            json.loads(line)
            for line in (manifest.parent / "candidates.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
    except (FileExistsError, MT5GatewayError, OSError, TypeError, ValueError) as error:
        print(f"MT5 cross-asset probe failed safely: {error}", file=sys.stderr)
        return 2

    print(
        "cross-asset availability "
        f"status={report['status']} catalog={report['catalog_symbol_count']} "
        f"aliases={report['candidate_alias_count']} "
        f"probed={report['history_probed_symbol_count']}"
    )
    for candidate in candidates:
        if candidate["selected_for_history_probe"] is not True:
            continue
        states = ",".join(
            f"{item['timeframe']}:{item['state']}:{item['bar_count']}"
            for item in candidate["history_availability"]
        )
        print(
            f"  category={candidate['category']} symbol={candidate['broker_symbol']} "
            f"history={states or '-'}"
        )
    print(
        f"available_categories={','.join(report['available_categories']) or '-'} "
        f"missing_categories={','.join(report['missing_categories']) or '-'}"
    )
    print(f"wrote cross-asset availability {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
