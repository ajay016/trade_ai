"""CLI for locking the XAUUSD position-lifecycle research specification."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from trading_app.data_storage.lifecycle_protocols import (
    write_position_lifecycle_protocol,
)
from trading_app.research.position_lifecycle_protocol import (
    PositionLifecycleProtocolConfig,
    build_position_lifecycle_protocol,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lock leakage-safe XAUUSD HOLD/CLOSE dataset rules without training."
    )
    parser.add_argument("--geometry-audit", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/position_lifecycle"),
    )
    parser.add_argument("--entry-interval-minutes", type=int, default=60)
    parser.add_argument("--decision-interval-minutes", type=int, default=5)
    parser.add_argument("--maximum-holding-minutes", type=int, default=240)
    args = parser.parse_args(argv)
    try:
        config = PositionLifecycleProtocolConfig(
            entry_interval_minutes=args.entry_interval_minutes,
            decision_interval_minutes=args.decision_interval_minutes,
            maximum_holding_minutes=args.maximum_holding_minutes,
        )
        protocol = build_position_lifecycle_protocol(
            args.geometry_audit,
            protocol_id=args.protocol_id,
            config=config,
        )
        manifest_path = write_position_lifecycle_protocol(
            output_root=args.output_root,
            protocol=protocol,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"position-lifecycle protocol failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        "locked position-lifecycle protocol "
        f"entries={protocol['entry_cohort']['interval_minutes']}m "
        f"decisions={protocol['position_state']['decision_interval_minutes']}m "
        f"max_hold={protocol['position_state']['maximum_holding_minutes']}m "
        f"holdout_opened={protocol['holdout_file_opened']}"
    )
    print(
        "labels="
        + ",".join(protocol["label_specification"]["labels"])
        + " ml_training=False orders=False"
    )
    print(f"wrote position-lifecycle protocol {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
