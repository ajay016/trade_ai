"""Lock/inspect P1's offline graph-first development builder; never access MT5/P2."""

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from trading_app.decision_episodes.artifacts import (
    bind_capacity_evidence, load_protocol, write_protocol,
)
from trading_app.decision_episodes.protocol import build_protocol, validate_id

OUTPUT_ROOT = Path("data/research_protocols/xauusd/decision_episode_build")


def lock_build_protocol(*, workspace: Path, capacity_audit: Path, protocol_id: str) -> Path:
    workspace = workspace.resolve()
    validate_id(protocol_id)
    output_root = workspace / OUTPUT_ROOT
    if (output_root / protocol_id).exists():
        raise FileExistsError("protocol ID already exists; use the inspect command")
    binding = bind_capacity_evidence(audit=workspace / capacity_audit, workspace=workspace)
    protocol = build_protocol(protocol_id=protocol_id, binding=binding,
                              created_at=datetime.now(UTC))
    return write_protocol(output_root=output_root, protocol=protocol)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    lock = sub.add_parser("lock", help="bind passed capacity metadata and freeze the builder")
    lock.add_argument("--capacity-audit", type=Path, required=True)
    lock.add_argument("--protocol-id", required=True)
    inspect = sub.add_parser("inspect", help="verify and summarize an existing protocol")
    inspect.add_argument("--protocol", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "lock":
            path = lock_build_protocol(workspace=Path.cwd(), capacity_audit=args.capacity_audit,
                                       protocol_id=args.protocol_id)
        else:
            path = args.protocol
        protocol = load_protocol(path)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"P1 build protocol failed safely: {error}", file=sys.stderr)
        return 1
    print(f"status={protocol['status']} id={protocol['protocol_id']}")
    print(f"folds={len(protocol['folds'])} horizons=2,5,10,15,30,60,240 sides=LONG,SHORT")
    print("prices=False targets=False training=False sealed_outcomes=False mt5=False p2=False orders=False")
    print(f"sha256={protocol['protocol_sha256']}")
    print("next=BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET")
    print(f"protocol={path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
