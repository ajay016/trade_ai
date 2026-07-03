"""Collect leakage-safe historical FRED/ALFRED observation vintages."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Sequence

from trading_app.config import load_settings
from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.macro_data.fred_api import FredApiError, FredVintageGateway
from trading_app.macro_data.interface import MacroDataGateway
from trading_app.macro_data.schemas import APPROVED_FRED_SERIES, MacroObservation
from trading_app.services.fred_macro_collect import DEFAULT_SERIES


def collect_fred_vintage_snapshot(
    *,
    gateway: MacroDataGateway,
    output_root: Path,
    collection_id: str,
    start_date: date,
    end_date: date,
    realtime_start: date,
    realtime_end: date,
    series_ids: Sequence[str] = DEFAULT_SERIES,
    retrieved_at: datetime | None = None,
) -> Path:
    """Store historical versions without persisting provider credentials."""

    if start_date > end_date:
        raise ValueError("macro start date must not be after end date")
    if realtime_start > realtime_end:
        raise ValueError("FRED real-time start must not be after end")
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
            raise ValueError(f"FRED returned no vintages for {series_id}")
        observations.extend(values)
    request = {
        "source": "official_fred_alfred_api_v1",
        "provider": "Federal Reserve Bank of St. Louis FRED/ALFRED",
        "collection_id": collection_id,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "realtime_start": realtime_start.isoformat(),
        "realtime_end": realtime_end.isoformat(),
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
        "availability_policy": "FRED_REALTIME_START_PLUS_ONE_DAY_AT_0000_UTC",
        "api_output_type": 1,
        "api_key_used": True,
        "api_key_persisted": False,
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
    parser.add_argument("--realtime-through", type=date.fromisoformat, required=True)
    parser.add_argument("--collection-id", required=True)
    parser.add_argument(
        "--series",
        default=",".join(DEFAULT_SERIES),
        help="Comma-separated approved FRED IDs",
    )
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/raw/macro/fred_vintages"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    series_ids = tuple(item.strip().upper() for item in args.series.split(",") if item.strip())
    try:
        settings = load_settings(args.env_file)
        if settings.fred_api_key is None:
            raise ValueError("TRADE_AI_FRED_API_KEY is required in the local .env file")
        retrieved_at = datetime.now(UTC)
        gateway = FredVintageGateway(
            api_key=settings.fred_api_key,
            realtime_start=args.from_date,
            realtime_end=args.realtime_through,
        )
        manifest_path = collect_fred_vintage_snapshot(
            gateway=gateway,
            output_root=args.output_root,
            collection_id=args.collection_id,
            start_date=args.from_date,
            end_date=args.to_date,
            realtime_start=args.from_date,
            realtime_end=args.realtime_through,
            series_ids=series_ids,
            retrieved_at=retrieved_at,
        )
    except (OSError, ValueError, FileExistsError, FredApiError) as error:
        print(f"FRED vintage collection failed safely: {error}", file=sys.stderr)
        return 1
    print(
        f"wrote FRED vintage snapshot {manifest_path.parent} "
        f"series={len(series_ids)} availability=fred_realtime_next_day "
        "api_key_persisted=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
