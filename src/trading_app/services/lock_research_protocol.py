"""CLI for locking a prospective XAUUSD research protocol."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from trading_app.config import load_settings
from trading_app.research.protocol import (
    build_prospective_protocol,
    write_locked_protocol,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Freeze fixed-rule assumptions before collecting unseen holdout data."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--walk-forward-report", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument("--holdout-run-prefix", required=True)
    parser.add_argument("--minimum-holdout-runs", type=int, required=True)
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        payload = build_prospective_protocol(
            args.walk_forward_report,
            protocol_id=args.protocol_id,
            holdout_run_prefix=args.holdout_run_prefix,
            minimum_holdout_runs=args.minimum_holdout_runs,
        )
        output_path = write_locked_protocol(settings.data_dir, payload)
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"research protocol lock failed safely: {exc}", file=sys.stderr)
        return 2

    print(
        "locked prospective protocol "
        f"id={payload['protocol_id']} "
        f"baseline={payload['selected_fixed_baseline']} "
        f"development_cutoff={payload['development_data_cutoff']} "
        f"holdout_prefix={payload['holdout_run_prefix']} "
        f"minimum_holdout_runs={payload['minimum_holdout_runs']} "
        f"ml_training_allowed={payload['ml_training_allowed']} "
        f"output={output_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
