"""Collect selected official BLS release schedules into an immutable batch."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from trading_app.data_storage.macro_releases import (
    load_macro_release_batch,
    write_macro_release_batch,
)
from trading_app.event_data.bls import (
    BLS_ICS_URL,
    BlsIcsGateway,
    BlsIcsScheduleAdapter,
    BlsScheduleError,
    Clock,
    Transport,
    compare_bls_schedule_versions,
)

_FALSE_FLAGS = {
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


def collect_bls_schedule(
    *,
    collection_id: str,
    output_root: Path = Path("data/raw/events/bls_schedule"),
    previous_batch: Path | None = None,
    timeout_seconds: float = 30.0,
    transport: Transport | None = None,
    clock: Clock | None = None,
) -> Path:
    """Download, normalize, compare, and immutably store one calendar view."""

    trusted_clock = clock or (lambda: datetime.now(UTC))
    gateway = BlsIcsGateway(
        transport=transport,
        clock=trusted_clock,
        timeout_seconds=timeout_seconds,
    )
    message = gateway.collect()[0]
    processed_at = trusted_clock()
    parsed = BlsIcsScheduleAdapter().parse_with_quality(
        message,
        processed_at=processed_at,
    )

    previous_releases = None
    if previous_batch is not None:
        _, previous_releases, _ = load_macro_release_batch(previous_batch)
        if any(item.source_id != "BLS_OFFICIAL" for item in previous_releases):
            raise BlsScheduleError(
                "previous schedule batch is not entirely from BLS"
            )
    comparison = compare_bls_schedule_versions(
        parsed.releases,
        previous_releases,
    )
    collector_quality = {
        "parser": parsed.quality_dict(),
        "schedule_comparison": comparison,
        "selected_event_families": [
            "CPI",
            "PPI",
            "EMPLOYMENT_SITUATION",
        ],
        "calendar_timezone_policy": (
            "BLS_CALENDAR_EASTERN_CONVERTED_TO_UTC"
        ),
        "full_payload_retained": False,
        "actual_values_collected": False,
        "consensus_collected": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_bls_schedule_collection",
        "collection_id": collection_id,
        "canonical_symbol": "XAUUSD",
        "source_id": "BLS_OFFICIAL",
        "source_url": BLS_ICS_URL,
        "selected_event_families": [
            "CPI",
            "PPI",
            "EMPLOYMENT_SITUATION",
        ],
        "previous_batch": (
            str(previous_batch) if previous_batch is not None else None
        ),
        "timeout_seconds": timeout_seconds,
        "payload_retention": "METADATA_ONLY",
        "arrival_timestamp_owner": "LOCAL_COLLECTOR_CLOCK",
        "paid_api_used": False,
        "credentials_used": False,
        "real_provider_connected": True,
        **_FALSE_FLAGS,
    }
    return write_macro_release_batch(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        messages=(message,),
        releases=parsed.releases,
        collector_quality=collector_quality,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/raw/events/bls_schedule"),
    )
    parser.add_argument(
        "--previous-batch",
        type=Path,
        help=(
            "Optional earlier immutable BLS batch directory used only to "
            "classify schedule changes."
        ),
    )
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = collect_bls_schedule(
            collection_id=args.collection_id,
            output_root=args.output_root,
            previous_batch=args.previous_batch,
            timeout_seconds=args.timeout_seconds,
        )
        report = json.loads(
            (manifest_path.parent / "quality_report.json").read_text(
                encoding="utf-8"
            )
        )
    except (
        BlsScheduleError,
        FileExistsError,
        KeyError,
        OSError,
        ValueError,
    ) as error:
        print(f"BLS schedule collection failed safely: {error}", file=sys.stderr)
        return 1
    collector = report["collector_quality"]
    parser_quality = collector["parser"]
    changes = collector["schedule_comparison"]["counts"]
    print(
        f"selected={parser_quality['selected_vevents']} "
        f"ignored={parser_quality['ignored_vevents']} "
        f"duplicates={parser_quality['identical_duplicate_vevents']} "
        f"states={report['state_counts']}"
    )
    print(
        "schedule_changes "
        + " ".join(f"{name}={count}" for name, count in changes.items())
    )
    print(
        "real_provider=True payload_stored=False actuals=False "
        "consensus=False holdout=False training=False pnl=False orders=False"
    )
    print(f"wrote BLS schedule batch {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
