"""Lock cross-asset raw collection rules from the verified MT5 probe."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from trading_app.data_storage.cross_asset_availability import (
    load_cross_asset_availability,
)
from trading_app.data_storage.cross_asset_collection_protocols import (
    write_cross_asset_collection_protocol,
)
from trading_app.research.cross_asset_collection_protocol import (
    build_cross_asset_collection_protocol,
)

Clock = Callable[[], datetime]
DEFAULT_AVAILABILITY = Path(
    "data/research/xauusd/cross_asset_availability/"
    "icmarkets-xauusd-cross-asset-availability-20260803-02"
)
DEFAULT_OUTPUT_ROOT = Path(
    "data/research_protocols/xauusd/cross_asset_collection"
)


def lock_cross_asset_collection_protocol(
    *,
    protocol_id: str,
    availability_path: Path = DEFAULT_AVAILABILITY,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
    clock: Clock | None = None,
) -> Path:
    """Verify metadata-only lineage and write the frozen collection contract."""

    root = availability_path if availability_path.is_dir() else availability_path.parent
    manifest = load_cross_asset_availability(root)
    report = _load(root / "report.json")
    candidates = [
        json.loads(line)
        for line in (root / "candidates.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not all(isinstance(row, dict) for row in candidates):
        raise ValueError("cross-asset candidate rows must be JSON objects")
    inventory = _availability_inventory(root, manifest, report)
    protocol = build_cross_asset_collection_protocol(
        protocol_id=protocol_id,
        created_at=(clock or (lambda: datetime.now(tz=UTC)))(),
        availability_inventory=inventory,
        candidates=candidates,
    )
    return write_cross_asset_collection_protocol(
        output_root=output_root, protocol=protocol
    )


def _availability_inventory(
    root: Path, manifest: Mapping[str, Any], report: Mapping[str, Any]
) -> dict[str, Any]:
    # Bind every metadata file. The protocol can never be silently rebuilt from
    # a different symbol probe while retaining the same human-readable ID.
    return {
        "path": str(root),
        "probe_id": manifest["probe_id"],
        "manifest_sha256": _sha256(root / "manifest.json"),
        "request_sha256": _sha256(root / "request.json"),
        "candidates_sha256": _sha256(root / "candidates.jsonl"),
        "report_sha256": _sha256(root / "report.json"),
        "status": report["status"],
        "catalog_symbol_count": int(report["catalog_symbol_count"]),
        "available_categories": list(report["available_categories"]),
        "probe_failures": list(report["probe_failures"]),
        "price_values_persisted": manifest["price_values_persisted"],
        "ml_training_performed": manifest["ml_training_performed"],
        "orders_enabled": manifest["orders_enabled"],
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument("--availability", type=Path, default=DEFAULT_AVAILABILITY)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = lock_cross_asset_collection_protocol(
            protocol_id=args.protocol_id,
            availability_path=args.availability,
            output_root=args.output_root,
        )
        protocol = _load(manifest.parent / "protocol.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"cross-asset protocol lock failed safely: {error}", file=sys.stderr)
        return 2
    required = ",".join(
        str(row["broker_symbol"]) for row in protocol["sources"]["required"]
    )
    auxiliary = ",".join(
        str(row["broker_symbol"]) for row in protocol["sources"]["auxiliary"]
    )
    print(
        f"locked cross-asset collection protocol id={protocol['protocol_id']} "
        f"status={protocol['status']}"
    )
    print(f"required={required} auxiliary={auxiliary}")
    print(
        "native=M1 derive=M5,M15,H1 "
        "roll_audit_required=True training=False pnl=False orders=False"
    )
    print(f"wrote cross-asset protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
