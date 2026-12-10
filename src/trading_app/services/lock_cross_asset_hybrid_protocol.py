"""Lock a zero-paid hybrid context source decision from verified evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from trading_app.data_storage.cross_asset_availability import (
    load_cross_asset_availability,
)
from trading_app.data_storage.cross_asset_contract_inventories import (
    load_contract_inventory,
)
from trading_app.data_storage.cross_asset_hybrid_protocols import (
    write_hybrid_context_protocol,
)
from trading_app.research.cross_asset_hybrid_protocol import (
    build_hybrid_context_protocol,
)

Clock = Callable[[], datetime]
DEFAULT_INVENTORY = Path(
    "data/research/xauusd/cross_asset_contract_inventory/"
    "icmarkets-xauusd-contract-inventory-20260806-01"
)
DEFAULT_AVAILABILITY = Path(
    "data/research/xauusd/cross_asset_availability/"
    "icmarkets-xauusd-cross-asset-availability-20260803-02"
)
DEFAULT_FRED = Path(
    "data/raw/macro/fred_vintages/fred-xauusd-vintages-20260703-01"
)


def lock_cross_asset_hybrid_protocol(
    *,
    protocol_id: str,
    inventory_path: Path = DEFAULT_INVENTORY,
    availability_path: Path = DEFAULT_AVAILABILITY,
    fred_snapshot_path: Path = DEFAULT_FRED,
    output_root: Path = Path("data/research_protocols/xauusd/cross_asset_hybrid"),
    clock: Clock | None = None,
) -> Path:
    """Bind rejected futures evidence to safe FRED and MT5 replacements."""

    created_at = (clock or _utc_now)()
    inventory_root = inventory_path if inventory_path.is_dir() else inventory_path.parent
    availability_root = (
        availability_path if availability_path.is_dir() else availability_path.parent
    )
    load_contract_inventory(inventory_root)
    load_cross_asset_availability(availability_root)
    inventory_report = _load(inventory_root / "report.json")
    availability_report = _load(availability_root / "report.json")
    candidates = [
        json.loads(line)
        for line in (availability_root / "candidates.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    fred_evidence = _load_fred_evidence(fred_snapshot_path)
    protocol = build_hybrid_context_protocol(
        protocol_id=protocol_id,
        created_at=created_at,
        contract_inventory={
            "inventory_id": inventory_report["inventory_id"],
            "status": inventory_report["status"],
            "missing_locked_symbols": inventory_report["missing_locked_symbols"],
            "actual_bar_history_verified": inventory_report[
                "actual_bar_history_verified"
            ],
            "manifest_sha256": _sha256(inventory_root / "manifest.json"),
            "report_sha256": _sha256(inventory_root / "report.json"),
        },
        mt5_availability={
            "probe_id": availability_report["probe_id"],
            "status": availability_report["status"],
            "manifest_sha256": _sha256(availability_root / "manifest.json"),
            "report_sha256": _sha256(availability_root / "report.json"),
            "candidates_sha256": _sha256(availability_root / "candidates.jsonl"),
        },
        mt5_candidates=candidates,
        fred_snapshot=fred_evidence,
    )
    return write_hybrid_context_protocol(output_root=output_root, protocol=protocol)


def _load_fred_evidence(root: Path) -> dict[str, Any]:
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "point_in_time_macro_snapshot":
        raise ValueError("unsupported FRED snapshot source")
    if manifest.get("orders_enabled") is not False:
        raise ValueError("FRED snapshot order flag is unsafe")
    if manifest.get("ml_training_performed") is not False:
        raise ValueError("FRED snapshot training flag is unsafe")
    for name in ("request", "observations", "quality_report"):
        record = manifest.get("files", {}).get(name, {})
        relative = Path(str(record.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts or relative.name != relative.as_posix():
            raise ValueError(f"unsafe FRED snapshot path: {name}")
        if _sha256(root / relative) != record.get("sha256"):
            raise ValueError(f"FRED snapshot hash mismatch: {name}")
    request = _load(root / str(manifest["files"]["request"]["path"]))
    quality = _load(root / str(manifest["files"]["quality_report"]["path"]))
    if request.get("api_key_persisted") is not False:
        raise ValueError("FRED API key persistence flag is unsafe")
    if request.get("paid_api_used") is not False:
        raise ValueError("hybrid protocol requires zero-paid FRED evidence")
    if quality.get("observation_count") != manifest.get("observation_count"):
        raise ValueError("FRED snapshot quality count mismatch")
    return {
        "collection_id": manifest["collection_id"],
        "manifest_sha256": _sha256(root / "manifest.json"),
        "observation_file_sha256": manifest["files"]["observations"]["sha256"],
        "quality_report_sha256": manifest["files"]["quality_report"]["sha256"],
        "observation_count": quality["observation_count"],
        "series_counts": quality["series_counts"],
        "first_observation_dates": quality["first_observation_dates"],
        "last_observation_dates": quality["last_observation_dates"],
        "availability_bases": quality["availability_bases"],
        "api_key_persisted": request["api_key_persisted"],
        "paid_api_used": request["paid_api_used"],
        "observation_values_opened": False,
    }


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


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
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--availability", type=Path, default=DEFAULT_AVAILABILITY)
    parser.add_argument("--fred-snapshot", type=Path, default=DEFAULT_FRED)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/cross_asset_hybrid"),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = lock_cross_asset_hybrid_protocol(
            protocol_id=args.protocol_id,
            inventory_path=args.inventory,
            availability_path=args.availability,
            fred_snapshot_path=args.fred_snapshot,
            output_root=args.output_root,
        )
        protocol = _load(manifest.parent / "protocol.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid context protocol failed safely: {error}", file=sys.stderr)
        return 2
    print(f"hybrid protocol status={protocol['status']}")
    print("required=FRED:DTWEXBGS,FRED:DGS10,MT5:XAGUSD,MT5:US500")
    print("excluded_history=DXY_U6,UST10Y_U6,UST30Y_U6")
    print("prices=False targets=False outcomes=False training=False pnl=False orders=False")
    print(f"wrote hybrid context protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
