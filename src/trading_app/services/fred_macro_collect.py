"""Collect an immutable read-only snapshot of approved FRED macro series."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Sequence

from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.macro_data.fred import FredCsvGateway
from trading_app.macro_data.interface import MacroDataGateway
from trading_app.macro_data.schemas import APPROVED_FRED_SERIES, MacroObservation

DEFAULT_SERIES = ("DTWEXBGS", "DGS2", "DGS10", "DFII10")


def collect_fred_macro_snapshot(
    *,
    gateway: MacroDataGateway,
    output_root: Path,
    collection_id: str,
    start_date: date,
    end_date: date,
    series_ids: Sequence[str] = DEFAULT_SERIES,
    retrieved_at: datetime | None = None,
) -> Path:
    """Fetch only allowlisted series and store one retrieval-time snapshot."""

    if start_date > end_date:
        raise ValueError("macro start date must not be after end date")
    if not series_ids:
        raise ValueError("at least one macro series is required")
    unknown = sorted(set(series_ids) - set(APPROVED_FRED_SERIES))
    if unknown:
        raise ValueError(f"macro series are not approved: {unknown}")
    retrieved_at = (retrieved_at or datetime.now(UTC)).astimezone(UTC)
    observations: list[MacroObservation] = []
    for series_id in series_ids:
        values = gateway.fetch_series(
            series_id,
            start_date=start_date,
            end_date=end_date,
            retrieved_at=retrieved_at,
        )
        if not values:
            raise ValueError(f"macro provider returned no observations for {series_id}")
        observations.extend(values)
    request = {
        "source": "official_fred_graph_csv",
        "provider": "Federal Reserve Bank of St. Louis FRED",
        "collection_id": collection_id,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "series_ids": list(series_ids),
        "series_metadata": {
            series_id: {
                "title": APPROVED_FRED_SERIES[series_id].title,
                "source_organization": APPROVED_FRED_SERIES[series_id].source_organization,
                "release_name": APPROVED_FRED_SERIES[series_id].release_name,
                "frequency": APPROVED_FRED_SERIES[series_id].frequency,
                "units": APPROVED_FRED_SERIES[series_id].units,
            }
            for series_id in series_ids
        },
        "retrieved_at": retrieved_at.isoformat(),
        "availability_policy": (
            "LATEST_VINTAGE_CSV_VALUES_BECOME_AVAILABLE_AT_RETRIEVAL_TIME"
        ),
        "api_key_used": False,
        "paid_api_used": False,
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    return write_macro_snapshot(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        observations=observations,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-date", type=date.fromisoformat, required=True)
    parser.add_argument("--to-date", type=date.fromisoformat, required=True)
    parser.add_argument("--collection-id", required=True)
    parser.add_argument(
        "--series",
        default=",".join(DEFAULT_SERIES),
        help="Comma-separated approved FRED IDs",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/raw/macro/fred"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    series_ids = tuple(item.strip().upper() for item in args.series.split(",") if item.strip())
    try:
        manifest_path = collect_fred_macro_snapshot(
            gateway=FredCsvGateway(),
            output_root=args.output_root,
            collection_id=args.collection_id,
            start_date=args.from_date,
            end_date=args.to_date,
            series_ids=series_ids,
        )
    except (OSError, ValueError, FileExistsError) as error:
        print(f"FRED macro collection failed safely: {error}", file=sys.stderr)
        return 1
    print(
        f"wrote FRED macro snapshot {manifest_path.parent} "
        f"series={len(series_ids)} availability=retrieval_time_conservative"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
