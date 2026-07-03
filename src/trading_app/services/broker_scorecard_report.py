"""Command-line broker spread report from saved MT5 JSONL observations."""

from __future__ import annotations

import argparse
import sys
from dataclasses import fields
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from trading_app.broker_scorecard.report import (
    BrokerSpreadReport,
    filter_records_by_received_time,
    filter_records_by_run_id,
    has_real_broker_labels,
    load_mt5_spread_records,
    summarize_mt5_spread_records,
)
from trading_app.config import load_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarize saved read-only XAUUSD MT5 JSONL observations by broker."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file to load; defaults to .env")
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="JSONL file or directory to summarize; defaults to data/raw/mt5/xauusd",
    )
    parser.add_argument(
        "--details",
        action="store_true",
        help="also print symbol specification details per broker group",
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
        "--run-id",
        default=None,
        help="only include rows matching this collection_run_id",
    )
    parser.add_argument(
        "--by-run",
        action="store_true",
        help="group summaries by collection_run_id as well as broker/server/symbol",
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
        reports = summarize_mt5_spread_records(records, group_by_run=args.by_run)
    except (OSError, ValueError) as exc:
        print(f"broker scorecard report failed safely: {exc}", file=sys.stderr)
        return 2

    print(format_report_table(reports))
    if args.details:
        print()
        print(format_symbol_details(reports))
    return 0


def format_report_table(reports: list[BrokerSpreadReport]) -> str:
    """Format broker spread reports as a plain text table."""

    if not reports:
        return "No broker spread observations found."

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
            "first": _fmt_dt(report.first_received_at),
            "last": _fmt_dt(report.last_received_at),
            "min": _fmt_decimal(report.min_spread_price),
            "avg": _fmt_decimal(report.avg_spread_price),
            "p50": _fmt_decimal(report.median_spread_price),
            "p90": _fmt_decimal(report.p90_spread_price),
            "p95": _fmt_decimal(report.p95_spread_price),
            "max": _fmt_decimal(report.max_spread_price),
            "timestamp_status": _fmt_counts(report.timestamp_status_counts),
        }
        for report in reports
    ]
    return _format_table(rows)


def format_symbol_details(reports: list[BrokerSpreadReport]) -> str:
    """Format latest symbol specification details per broker group."""

    if not reports:
        return "No symbol details found."

    rows = [
        {
            "broker": report.broker_name,
            "symbol": report.broker_symbol,
            "digits": _fmt_optional(report.digits),
            "point": _fmt_optional(report.point),
            "tick_size": _fmt_optional(report.tick_size),
            "tick_value": _fmt_optional(report.tick_value),
            "contract": _fmt_optional(report.contract_size),
            "vol_min": _fmt_optional(report.volume_min),
            "vol_max": _fmt_optional(report.volume_max),
            "vol_step": _fmt_optional(report.volume_step),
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


def _fmt_dt(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _fmt_decimal(value: Decimal) -> str:
    normalized = value.quantize(Decimal("0.000001")).normalize()
    return format(normalized, "f")


def _fmt_optional(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, Decimal):
        return _fmt_decimal(value)
    return str(value)


def _fmt_counts(counts: Any) -> str:
    return ",".join(f"{name}:{count}" for name, count in counts.items())


def _short_run_id(value: str | None) -> str:
    if value is None:
        return "-"
    if len(value) <= 32:
        return value
    return value[:29] + "..."


def _parse_optional_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("time filters must include a timezone offset")
    return parsed


def _field_names() -> tuple[str, ...]:
    """Return report dataclass fields; useful for lightweight smoke checks."""

    return tuple(field.name for field in fields(BrokerSpreadReport))


if __name__ == "__main__":
    raise SystemExit(main())
