"""CLI for collecting protocol-enforced prospective XAUUSD sessions."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from trading_app.config import load_settings
from trading_app.mt5_gateway.real import MT5GatewayError
from trading_app.research.holdout import run_protocol_holdout_collection
from trading_app.research.protocol import load_and_verify_protocol


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Collect completed unseen sessions under a locked protocol."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--from-date", required=True)
    parser.add_argument("--to-date", required=True)
    args = parser.parse_args(argv)

    try:
        protocol = load_and_verify_protocol(args.protocol)
        summary = run_protocol_holdout_collection(
            load_settings(env_file=args.env_file),
            protocol,
            start_date=date.fromisoformat(args.from_date),
            end_date=date.fromisoformat(args.to_date),
        )
    except (MT5GatewayError, OSError, ValueError) as exc:
        print(f"prospective holdout collection failed safely: {exc}", file=sys.stderr)
        return 2

    for window in summary.windows:
        print(
            "holdout window "
            f"date={window.session_date} "
            f"run_id={window.run_id} "
            f"status={window.status.value} "
            f"manifest={window.manifest_path or '-'} "
            f"error={window.error or '-'}"
        )
    print(
        "holdout collection summary "
        f"written={summary.written} "
        f"skipped_existing={summary.skipped_existing} "
        f"skipped_weekend={summary.skipped_weekend} "
        f"failed={summary.failed}"
    )
    return 0 if summary.failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
