"""Lock hybrid source protocol v2 from immutable source-quality evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Sequence

from trading_app.data_storage.cross_asset_hybrid_protocols import (
    load_hybrid_context_protocol,
)
from trading_app.data_storage.hybrid_context_quality import (
    load_hybrid_quality_artifact,
)
from trading_app.data_storage.hybrid_fred_asof import load_hybrid_fred_asof_audit
from trading_app.data_storage.hybrid_source_protocols_v2 import (
    write_hybrid_source_protocol_v2,
)
from trading_app.research.hybrid_source_protocol_v2 import (
    build_hybrid_source_protocol_v2,
)
from trading_app.services.hybrid_fred_asof_audit import (
    DEFAULT_MT5_QUALITY,
    DEFAULT_PROTOCOL,
)

Clock = Callable[[], datetime]
DEFAULT_FRED_AUDIT = Path(
    "data/research/xauusd/hybrid_fred_asof/"
    "icmarkets-xauusd-hybrid-fred-asof-20260807-01"
)


def lock_hybrid_source_protocol_v2(
    *,
    protocol_id: str,
    v1_protocol_path: Path = DEFAULT_PROTOCOL,
    mt5_quality_path: Path = DEFAULT_MT5_QUALITY,
    fred_audit_path: Path = DEFAULT_FRED_AUDIT,
    output_root: Path = Path("data/research_protocols/xauusd/hybrid_source_v2"),
    clock: Clock | None = None,
) -> Path:
    """Bind the real v1 failure into a separate outcome-blind v2 contract."""

    v1_root = _root(v1_protocol_path)
    mt5_root = _root(mt5_quality_path)
    fred_root = _root(fred_audit_path)
    v1 = load_hybrid_context_protocol(v1_root)
    mt5 = load_hybrid_quality_artifact(mt5_root)
    fred = load_hybrid_fred_asof_audit(fred_root)
    hashes = {
        "v1_protocol_manifest_sha256": _sha256(v1_root / "manifest.json"),
        "mt5_quality_manifest_sha256": _sha256(mt5_root / "manifest.json"),
        "fred_v1_audit_manifest_sha256": _sha256(fred_root / "manifest.json"),
    }
    protocol = build_hybrid_source_protocol_v2(
        protocol_id=protocol_id,
        created_at=(clock or (lambda: datetime.now(UTC)))(),
        v1_protocol=v1,
        mt5_quality=mt5,
        fred_asof_audit=fred,
        evidence_hashes=hashes,
    )
    return write_hybrid_source_protocol_v2(output_root=output_root, protocol=protocol)


def _root(path: Path) -> Path:
    return path.parent if path.name in {"manifest.json", "report.json", "protocol.json"} else path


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
    parser.add_argument("--v1-protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--mt5-quality", type=Path, default=DEFAULT_MT5_QUALITY)
    parser.add_argument("--fred-audit", type=Path, default=DEFAULT_FRED_AUDIT)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/hybrid_source_v2"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = lock_hybrid_source_protocol_v2(
            protocol_id=args.protocol_id,
            v1_protocol_path=args.v1_protocol,
            mt5_quality_path=args.mt5_quality,
            fred_audit_path=args.fred_audit,
            output_root=args.output_root,
        )
        protocol = _load(manifest.parent / "protocol.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid source protocol v2 failed safely: {error}", file=sys.stderr)
        return 2
    print(f"hybrid v2 status={protocol['status']}")
    print(
        "required="
        + ",".join(
            f"{row['provider']}:{row['series_or_symbol']}"
            for row in protocol["sources"]["required"]
        )
    )
    print(
        f"dtw_role={protocol['dtwexbgs_contract']['role']} "
        f"max_age={protocol['dtwexbgs_contract']['maximum_eligible_age_days']} "
        f"stale_action={protocol['dtwexbgs_contract']['when_older_than_limit']}"
    )
    print("features=False targets=False outcomes=False training=False pnl=False orders=False")
    print(f"wrote hybrid source protocol v2 {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
