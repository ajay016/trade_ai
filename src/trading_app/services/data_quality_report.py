"""Command-line data-quality report for saved MT5 JSONL observations."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from trading_app.broker_scorecard.report import (
    filter_records_by_received_time,
    filter_records_by_run_id,
    has_real_broker_labels,
    load_mt5_spread_records,
)
from trading_app.config import load_settings
from trading_app.data_storage.quality import MT5DataQualityReport, summarize_mt5_record_quality


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Report data-quality checks for saved read-only XAUUSD MT5 observations."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file to load; defaults to .env")
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="JSONL file or directory to inspect; defaults to data/raw/mt5/xauusd",
    )
    parser.add_argument(
        "--exclude-unlabeled",
        action="store_true",
        help="exclude rows with placeholder or missing broker labels",
    )
    parser.add_argument(
        "--from",
        dest="start_time",
        default=None,
        help="inclusive received_at start time, e.g. 2026-06-26T18:00:00+00:00",
    )
    parser.add_argument(
        "--to",
        dest="end_time",
        default=None,
        help="inclusive received_at end time, e.g. 2026-06-26T20:00:00+00:00",
    )
    parser.add_argument(
        "--expected-interval-seconds",
        type=int,
        default=60,
        help="expected collection interval in seconds; defaults to 60",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="only include rows matching this collection_run_id",
    )
    parser.add_argument(
        "--by-run",
        action="store_true",
        help="group summaries by collection_run_id as well as broker/server/symbol",
    )
    parser.add_argument(
        "--gap-tolerance-multiplier",
        type=Decimal,
        default=Decimal("1.5"),
        help="gap threshold multiplier over expected interval; defaults to 1.5",
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        input_path = args.input or settings.data_dir / "raw" / "mt5" / "xauusd"
        records = load_mt5_spread_records(input_path)
        if args.exclude_unlabeled:
            records = [record for record in records if has_real_broker_labels(record)]
        records = filter_records_by_received_time(
            records,
            start=_parse_optional_datetime(args.start_time),
            end=_parse_optional_datetime(args.end_time),
        )
        records = filter_records_by_run_id(records, run_id=args.run_id)
        reports = summarize_mt5_record_quality(
            records,
            expected_interval_seconds=args.expected_interval_seconds,
            gap_tolerance_multiplier=args.gap_tolerance_multiplier,
            group_by_run=args.by_run,
        )
    except (OSError, ValueError) as exc:
        print(f"data quality report failed safely: {exc}", file=sys.stderr)
        return 2

    print(format_quality_table(reports))
    return 0


def format_quality_table(reports: list[MT5DataQualityReport]) -> str:
    """Format data-quality summaries as a plain text table."""

    if not reports:
        return "No MT5 observations found for data-quality report."

    rows = [
        {
            **(
                {"run_id": _short_run_id(report.collection_run_id)}
                if any(item.collection_run_id is not None for item in reports)
                else {}
            ),
            "broker": report.broker_name,
            "server": report.broker_server,
            "symbol": report.broker_symbol,
            "n": str(report.count),
            "expected": str(report.expected_samples),
            "missing_est": str(report.missing_samples_estimate),
            "first": _fmt_dt(report.first_received_at),
            "last": _fmt_dt(report.last_received_at),
            "max_gap_s": _fmt_decimal(report.max_gap_seconds),
            "avg_gap_s": _fmt_decimal(report.avg_gap_seconds),
            "gap_count": str(report.gap_count),
            "dupes": str(report.duplicate_received_at_count),
            "max_tick_age_ms": _fmt_optional(report.max_tick_age_ms),
            "max_abs_src_offset_ms": _fmt_optional(report.max_abs_source_time_offset_ms),
            "spread_min": _fmt_decimal(report.min_spread_price),
            "spread_max": _fmt_decimal(report.max_spread_price),
            "timestamp_status": _fmt_counts(report.timestamp_status_counts),
        }
        for report in reports
    ]
    return _format_table(rows)


def _format_table(rows: list[dict[str, str]]) -> str:
    headers = list(rows[0])
    widths = {
        header: max(len(header), *(len(row[header]) for row in rows))
        for header in headers
    }
    header_line = "  ".join(header.ljust(widths[header]) for header in headers)
    separator = "  ".join("-" * widths[header] for header in headers)
    body = [
        "  ".join(row[header].ljust(widths[header]) for header in headers)
        for row in rows
    ]
    return "\n".join([header_line, separator, *body])


def _parse_optional_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("time filters must include a timezone offset")
    return parsed


def _fmt_dt(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _fmt_decimal(value: Decimal) -> str:
    normalized = value.quantize(Decimal("0.001")).normalize()
    return format(normalized, "f")


def _fmt_optional(value: Any) -> str:
    if value is None:
        return "-"
    return str(value)


def _fmt_counts(counts: Any) -> str:
    return ",".join(f"{name}:{count}" for name, count in counts.items())


def _short_run_id(value: str | None) -> str:
    if value is None:
        return "-"
    if len(value) <= 32:
        return value
    return value[:29] + "..."


if __name__ == "__main__":
    raise SystemExit(main())
