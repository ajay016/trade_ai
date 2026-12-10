"""Lock historical BLS/FOMC reconstruction rules before downloading evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from trading_app.data_storage.historical_event_schedule_protocols import (
    write_historical_event_schedule_protocol,
)
from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    load_regime_adaptive_protocol,
)
from trading_app.research.historical_event_schedule_protocol import (
    build_historical_event_schedule_protocol,
)

DEFAULT_REGIME_PROTOCOL = Path(
    "data/research_protocols/xauusd/regime_adaptive/"
    "icmarkets-xauusd-regime-adaptive-v1-20260730-01"
)
DEFAULT_BLOCKED_ADAPTER = Path(
    "data/features/xauusd/regime_adaptive/"
    "icmarkets-xauusd-regime-adaptive-adapter-v1-20260801-01"
)


def lock_historical_event_schedule_protocol(
    *,
    regime_protocol_path: Path,
    blocked_adapter_path: Path,
    protocol_id: str,
    reviewed_at: datetime,
    output_root: Path = Path(
        "data/research_protocols/xauusd/historical_event_schedule"
    ),
) -> Path:
    """Verify the blocking evidence and persist no-download reconstruction rules."""

    if reviewed_at.tzinfo is None or reviewed_at.utcoffset() is None:
        raise ValueError("reviewed_at must be timezone-aware")
    regime_root = (
        regime_protocol_path
        if regime_protocol_path.is_dir()
        else regime_protocol_path.parent
    )
    adapter_root = (
        blocked_adapter_path
        if blocked_adapter_path.is_dir()
        else blocked_adapter_path.parent
    )
    regime_protocol = load_regime_adaptive_protocol(regime_root)
    adapter_manifest = load_regime_adaptive_dataset(adapter_root)
    request = _load(adapter_root / str(adapter_manifest["files"]["request"]["path"]))
    quality_path = adapter_root / str(
        adapter_manifest["files"]["quality_report"]["path"]
    )
    quality = _load(quality_path)
    if request.get("protocol_sha256") != regime_protocol["protocol_sha256"]:
        raise ValueError("blocked adapter is bound to a different regime protocol")
    if quality.get("interpretation", {}).get("status") != (
        "BLOCKED_EVENT_CONTEXT_UNKNOWN_FOR_ALL_DEVELOPMENT_ROWS"
    ):
        raise ValueError("adapter does not have the reviewed event-context block")
    usable = int(quality.get("usable_chronology_annotations", 0))
    unknown = int(quality.get("event_context_unknown_annotations", -1))
    if usable <= 0 or unknown != usable:
        raise ValueError("adapter event-context block counts are inconsistent")

    protocol = build_historical_event_schedule_protocol(
        protocol_id=protocol_id,
        reviewed_on=reviewed_at.astimezone(UTC).isoformat(),
        regime_protocol=str(regime_root),
        regime_protocol_manifest_sha256=_sha256(regime_root / "manifest.json"),
        regime_protocol_sha256=str(regime_protocol["protocol_sha256"]),
        blocked_adapter=str(adapter_root),
        blocked_adapter_manifest_sha256=_sha256(adapter_root / "manifest.json"),
        blocked_adapter_quality_sha256=_sha256(quality_path),
        source_first_time=str(regime_protocol["source_first_time"]),
        source_last_time=str(regime_protocol["source_last_time"]),
        usable_chronology_annotations=usable,
        event_context_unknown_annotations=unknown,
    )
    return write_historical_event_schedule_protocol(
        output_root=output_root,
        protocol=protocol,
    )


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError("--reviewed-at must include a UTC offset")
    return parsed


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument("--regime-protocol", type=Path, default=DEFAULT_REGIME_PROTOCOL)
    parser.add_argument("--blocked-adapter", type=Path, default=DEFAULT_BLOCKED_ADAPTER)
    parser.add_argument(
        "--reviewed-at",
        type=_parse_datetime,
        default=datetime.now(UTC),
        help="Aware review timestamp; defaults to the current UTC time.",
    )
    args = parser.parse_args(argv)
    try:
        manifest = lock_historical_event_schedule_protocol(
            regime_protocol_path=args.regime_protocol,
            blocked_adapter_path=args.blocked_adapter,
            protocol_id=args.protocol_id,
            reviewed_at=args.reviewed_at,
        )
        protocol = _load(manifest.parent / "protocol.json")
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"historical schedule protocol failed safely: {exc}", file=sys.stderr)
        return 2
    print(f"status={protocol['interpretation']['status']}")
    print(
        "fomc=STRICT_EVIDENCE_SOURCE_IDENTIFIED_READY_FOR_ADAPTER "
        "bls=CONDITIONAL_REQUIRES_MONTHLY_PAGE_EVIDENCE_AUDIT"
    )
    print(
        "strict_asof_can_authorize=True retrospective_mask_can_authorize=False "
        "unknown=NO_TRADE"
    )
    print(
        "network=False payloads=False prices=False outcomes=False test=False "
        "holdout=False prospective=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={protocol['interpretation']['next_action']}")
    print(f"wrote historical schedule protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
