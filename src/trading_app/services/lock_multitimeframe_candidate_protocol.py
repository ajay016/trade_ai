"""Lock the first XAUUSD 240-minute multi-timeframe candidate without evaluation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    write_multitimeframe_candidate_protocol,
)
from trading_app.research.multitimeframe_candidate_protocol import (
    MultiTimeframeCandidateConfig,
    build_multitimeframe_candidate_protocol,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regime-audit", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/research_protocols/xauusd/multitimeframe_candidates"),
    )
    args = parser.parse_args(argv)
    try:
        protocol = build_multitimeframe_candidate_protocol(
            args.regime_audit,
            protocol_id=args.protocol_id,
            config=MultiTimeframeCandidateConfig(),
        )
        manifest = write_multitimeframe_candidate_protocol(
            output_root=args.output_root, protocol=protocol
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"multi-timeframe candidate lock failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        "locked multi-timeframe candidate "
        f"side={protocol['candidate']['side']} "
        f"interval={protocol['candidate']['decision_interval_minutes']}m "
        f"max_hold={protocol['candidate']['exit_rule_for_first_evaluation']['maximum_holding_minutes']}m"
    )
    print(
        "holdout_opened=False prospective_opened=False training=False "
        "shadow=False orders=False"
    )
    print(f"wrote multi-timeframe candidate protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
