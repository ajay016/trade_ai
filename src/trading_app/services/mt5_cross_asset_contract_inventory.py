"""Inventory IC Markets context futures contracts without reading prices."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from trading_app.config import Settings, load_settings
from trading_app.data_storage.cross_asset_collection_protocols import (
    load_cross_asset_collection_protocol,
)
from trading_app.data_storage.cross_asset_contract_inventories import (
    write_contract_inventory,
)
from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.mt5_gateway.real import MT5GatewayError
from trading_app.research.cross_asset_contract_inventory import (
    build_contract_inventory,
)
from trading_app.schemas import MT5DemoIdentity
from trading_app.services.mt5_cross_asset_m1 import DEFAULT_PROTOCOL, _validate_settings
from trading_app.services.mt5_cross_asset_probe import _verify_broker_identity
from trading_app.services.mt5_recorder import build_real_xauusd_gateway

Clock = Callable[[], datetime]
_FLAGS = {
    "mt5_connected": True,
    "symbol_catalog_opened": True,
    "bar_history_opened": False,
    "price_values_persisted": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "orders_enabled": False,
}


def inventory_mt5_cross_asset_contracts(
    settings: Settings,
    *,
    inventory_id: str,
    protocol_path: Path = DEFAULT_PROTOCOL,
    gateway: MT5MarketDataGateway | None = None,
    output_root: Path | None = None,
    clock: Clock | None = None,
) -> Path:
    """Persist catalog-only contract-chain evidence for the locked protocol."""

    _validate_settings(settings)
    observed_at = (clock or _utc_now)()
    if observed_at.tzinfo is None or observed_at.utcoffset() is None:
        raise ValueError("contract inventory clock must be timezone-aware")
    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    protocol = load_cross_asset_collection_protocol(protocol_root)
    start = datetime.fromisoformat(protocol["chronology"]["requested_development_start"])
    end = datetime.fromisoformat(protocol["chronology"]["development_end_exclusive"])
    minimum_overlap = int(protocol["futures_roll"]["minimum_overlap_trading_days"])
    active = gateway if gateway is not None else build_real_xauusd_gateway(settings)
    owned = gateway is None
    try:
        _initialize(active)
        identity = active.get_demo_identity()
        _verify_broker_identity(settings, identity)
        catalog = active.list_symbol_metadata()
    finally:
        if owned:
            _close(active)

    contracts, summary = build_contract_inventory(
        catalog,
        requested_start=start,
        requested_end=end,
        minimum_overlap_days=minimum_overlap,
    )
    identity_record = _identity_record(identity)
    request = {
        "schema_version": 1,
        "source": "mt5_cross_asset_contract_inventory",
        "inventory_id": inventory_id,
        "observed_at": observed_at.isoformat(),
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol["protocol_sha256"],
        "protocol_manifest_sha256": _sha256(protocol_root / "manifest.json"),
        "requested_start": start.isoformat(),
        "requested_end": end.isoformat(),
        "minimum_overlap_days_metadata_screen": minimum_overlap,
        "configured_broker_name": settings.broker_name,
        "configured_broker_server": settings.broker_server,
        "connected_demo_identity": identity_record,
        "context_for": "XAUUSD",
        "context_symbols_are_tradeable": False,
        **_FLAGS,
    }
    report = {
        "schema_version": 1,
        "source": "mt5_cross_asset_contract_inventory",
        "inventory_id": inventory_id,
        "observed_at": observed_at.isoformat(),
        "protocol_id": protocol["protocol_id"],
        "connected_demo_identity": identity_record,
        **summary,
        **_FLAGS,
    }
    root = output_root or (
        settings.data_dir / "research" / "xauusd" / "cross_asset_contract_inventory"
    )
    return write_contract_inventory(
        output_root=root,
        inventory_id=inventory_id,
        request=request,
        contracts=contracts,
        report=report,
    )


def _identity_record(value: MT5DemoIdentity) -> dict[str, Any]:
    return {
        "observed_at": value.observed_at.isoformat(),
        "server": value.server,
        "company": value.company,
        "currency": value.currency,
        "trade_mode": value.trade_mode,
        "account_login_persisted": False,
        "account_name_persisted": False,
    }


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


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--inventory-id", required=True)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = load_settings(args.env_file)
        manifest = inventory_mt5_cross_asset_contracts(
            settings,
            inventory_id=args.inventory_id,
            protocol_path=args.protocol,
        )
        report = json.loads((manifest.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, MT5GatewayError, OSError, TypeError, ValueError) as error:
        print(f"cross-asset contract inventory failed safely: {error}", file=sys.stderr)
        return 2
    print(
        f"contract inventory status={report['status']} "
        f"candidates={report['futures_contract_candidate_count']} "
        f"ready={report['metadata_chain_ready_for_history_probe']}"
    )
    for family in report["families"]:
        print(
            f"  root={family['contract_root']} status={family['status']} "
            f"aliases={family['catalog_alias_count']} "
            f"overlapping={family['complete_overlapping_contract_count']}"
        )
    print(f"missing_locked={','.join(report['missing_locked_symbols']) or '-'}")
    print("prices=False targets=False outcomes=False training=False pnl=False orders=False")
    print(f"wrote cross-asset contract inventory {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
