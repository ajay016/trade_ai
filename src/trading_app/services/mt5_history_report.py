"""Compare saved read-only MT5 historical collection manifests."""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from trading_app.config import load_settings
from trading_app.data_storage.history import HistoricalRunManifest, load_historical_manifests


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare saved XAUUSD MT5 history runs.")
    parser.add_argument("--env-file", default=".env", help="dotenv file; defaults to .env")
    parser.add_argument("--input", type=Path, default=None, help="manifest or history directory")
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        input_path = args.input or settings.data_dir / "raw" / "mt5" / "xauusd" / "history"
        manifests = load_historical_manifests(input_path)
    except (OSError, ValueError) as exc:
        print(f"MT5 history report failed safely: {exc}", file=sys.stderr)
        return 2

    print(format_history_table(manifests))
    return 0


def format_history_table(manifests: list[HistoricalRunManifest]) -> str:
    if not manifests:
        return "No MT5 historical manifests found."
    rows = []
    for manifest in sorted(manifests, key=lambda row: (row.requested_start, row.broker_name)):
        quality = manifest.quality
        rows.append(
            {
                "run_id": manifest.run_id,
                "broker": manifest.broker_name,
                "symbol": manifest.broker_symbol,
                "offset_h": (
                    str(manifest.history_time_offset_hours)
                    if manifest.history_time_offset_hours is not None
                    else "UNKNOWN"
                ),
                "from": manifest.requested_start.isoformat(timespec="minutes"),
                "to": manifest.requested_end.isoformat(timespec="minutes"),
                "ticks": str(quality.tick_count),
                "bars": f"{quality.bar_count}/{quality.expected_bar_count}",
                "missing": str(quality.missing_bar_estimate),
                "tick_gap_s": _fmt(quality.max_tick_gap_seconds),
                "bar_gaps": str(quality.bar_gap_count),
                "p50": _fmt(quality.p50_spread_price),
                "p90": _fmt(quality.p90_spread_price),
                "p99": _fmt(quality.p99_spread_price),
                "max": _fmt(quality.max_spread_price),
            }
        )
    return _format_table(rows)


def _format_table(rows: list[dict[str, str]]) -> str:
    headers = list(rows[0])
    widths = {
        header: max(len(header), *(len(row[header]) for row in rows)) for header in headers
    }
    lines = [
        "  ".join(header.ljust(widths[header]) for header in headers),
        "  ".join("-" * widths[header] for header in headers),
    ]
    lines.extend(
        "  ".join(row[header].ljust(widths[header]) for header in headers) for row in rows
    )
    return "\n".join(lines)


def _fmt(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.001")).normalize(), "f")


if __name__ == "__main__":
    raise SystemExit(main())
