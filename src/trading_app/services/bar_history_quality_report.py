"""CLI for the hash-verified derived intraday bar dataset quality gate."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from trading_app.data_storage.derived_quality import (
    DerivedDatasetQuality,
    audit_derived_bar_dataset,
    write_derived_quality_report,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit hashes, alignment, chronology, and completeness by timeframe."
    )
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = audit_derived_bar_dataset(args.input)
        path = write_derived_quality_report(args.input, report)
    except (OSError, ValueError) as exc:
        print(f"derived bar quality audit failed safely: {exc}", file=sys.stderr)
        return 2
    print(format_quality_table(report))
    print(
        "derived bar quality summary "
        f"state={report.quality_state} "
        f"source_chunks={report.source_chunk_count} "
        f"derived_chunks={report.derived_chunk_count} "
        f"missing_chunks={report.missing_derived_chunk_count} "
        f"report={path}"
    )
    return 0 if report.quality_state == "OK" else 2


def format_quality_table(report: DerivedDatasetQuality) -> str:
    headers = (
        "timeframe",
        "bars",
        "incomplete",
        "complete_pct",
        "duplicates",
        "out_order",
        "misaligned",
        "source_bad",
        "manifest_bad",
        "state",
    )
    rows = []
    for value in report.timeframes:
        ratio = (
            f"{value.complete_bucket_ratio * 100:.4f}"
            if value.complete_bucket_ratio is not None
            else "-"
        )
        rows.append(
            (
                value.timeframe,
                str(value.bar_count),
                str(value.incomplete_bucket_count),
                ratio,
                str(value.duplicate_start_count),
                str(value.out_of_order_count),
                str(value.misaligned_start_count),
                str(value.source_count_mismatch_count),
                str(value.manifest_count_mismatch_count),
                value.quality_state,
            )
        )
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        for index in range(len(headers))
    ]
    lines = [
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(headers)),
        "  ".join("-" * width for width in widths),
    ]
    lines.extend(
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in rows
    )
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
