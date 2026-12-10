"""Collect official FOMC schedule or statement metadata into immutable batches."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from trading_app.data_storage.macro_releases import write_macro_release_batch
from trading_app.event_data.fomc import (
    FOMC_CALENDAR_URL,
    FOMC_MONETARY_POLICY_RSS_URL,
    Clock,
    FomcCalendarAdapter,
    FomcCalendarGateway,
    FomcEventError,
    FomcMonetaryPolicyRssGateway,
    FomcStatementRssAdapter,
    Transport,
)

_FALSE_FLAGS = {
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


def collect_fomc_schedule(
    *,
    collection_id: str,
    output_root: Path = Path("data/raw/events/fomc_schedule"),
    timeout_seconds: float = 30.0,
    transport: Transport | None = None,
    clock: Clock | None = None,
) -> Path:
    """Collect meeting dates with a visibly tentative 2 p.m. ET lockout time."""

    trusted_clock = clock or (lambda: datetime.now(UTC))
    message = FomcCalendarGateway(
        transport=transport,
        clock=trusted_clock,
        timeout_seconds=timeout_seconds,
    ).collect()[0]
    parsed = FomcCalendarAdapter().parse_with_quality(
        message,
        processed_at=trusted_clock(),
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_fomc_schedule_collection",
        "collection_id": collection_id,
        "canonical_symbol": "XAUUSD",
        "source_id": "FEDERAL_RESERVE_OFFICIAL",
        "source_url": FOMC_CALENDAR_URL,
        "selected_event_family": "FOMC_STATEMENT",
        "future_statement_time_policy": (
            "TENTATIVE_STANDARD_1400_US_EASTERN_NOT_CONFIRMED_BY_CALENDAR"
        ),
        "payload_retention": "METADATA_ONLY",
        "arrival_timestamp_owner": "LOCAL_COLLECTOR_CLOCK",
        "paid_api_used": False,
        "credentials_used": False,
        "real_provider_connected": True,
        "statement_text_extracted": False,
        "direction_or_sentiment_inferred": False,
        **_FALSE_FLAGS,
    }
    return write_macro_release_batch(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        messages=(message,),
        releases=parsed.releases,
        collector_quality=parsed.quality_dict(),
    )


def collect_fomc_statement_feed(
    *,
    collection_id: str,
    output_root: Path = Path("data/raw/events/fomc_statement_feed"),
    timeout_seconds: float = 30.0,
    transport: Transport | None = None,
    clock: Clock | None = None,
) -> Path:
    """Collect RSS publication metadata without claiming historical arrival."""

    trusted_clock = clock or (lambda: datetime.now(UTC))
    message = FomcMonetaryPolicyRssGateway(
        transport=transport,
        clock=trusted_clock,
        timeout_seconds=timeout_seconds,
    ).collect()[0]
    parsed = FomcStatementRssAdapter().parse_with_quality(
        message,
        processed_at=trusted_clock(),
    )
    if not parsed.releases:
        raise FomcEventError("Federal Reserve RSS has no FOMC statements")
    request = {
        "schema_version": 1,
        "source": "xauusd_fomc_statement_metadata_collection",
        "collection_id": collection_id,
        "canonical_symbol": "XAUUSD",
        "source_id": "FEDERAL_RESERVE_OFFICIAL",
        "source_url": FOMC_MONETARY_POLICY_RSS_URL,
        "selected_event_family": "FOMC_STATEMENT",
        "payload_retention": "METADATA_ONLY",
        "arrival_timestamp_owner": "LOCAL_COLLECTOR_CLOCK",
        "historical_arrival_policy": (
            "OFFICIAL_PUBLICATION_TIME_PRESERVED_BUT_LOCAL_RECEIPT_IS_"
            "CURRENT_COLLECTION_TIME"
        ),
        "paid_api_used": False,
        "credentials_used": False,
        "real_provider_connected": True,
        "statement_text_extracted": False,
        "direction_or_sentiment_inferred": False,
        **_FALSE_FLAGS,
    }
    return write_macro_release_batch(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        messages=(message,),
        releases=parsed.releases,
        collector_quality=parsed.quality_dict(),
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command, default_root, help_text in (
        (
            "schedule",
            Path("data/raw/events/fomc_schedule"),
            "Collect official meeting dates and tentative lockout times.",
        ),
        (
            "feed",
            Path("data/raw/events/fomc_statement_feed"),
            "Collect official FOMC statement publication metadata.",
        ),
    ):
        child = subparsers.add_parser(command, help=help_text)
        child.add_argument("--collection-id", required=True)
        child.add_argument("--output-root", type=Path, default=default_root)
        child.add_argument("--timeout-seconds", type=float, default=30.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "schedule":
            manifest_path = collect_fomc_schedule(
                collection_id=args.collection_id,
                output_root=args.output_root,
                timeout_seconds=args.timeout_seconds,
            )
        else:
            manifest_path = collect_fomc_statement_feed(
                collection_id=args.collection_id,
                output_root=args.output_root,
                timeout_seconds=args.timeout_seconds,
            )
        report = json.loads(
            (manifest_path.parent / "quality_report.json").read_text(
                encoding="utf-8"
            )
        )
    except (
        FileExistsError,
        FomcEventError,
        KeyError,
        OSError,
        ValueError,
    ) as error:
        print(f"FOMC collection failed safely: {error}", file=sys.stderr)
        return 1

    quality = report["collector_quality"]
    if args.command == "schedule":
        print(
            f"meetings={quality['meeting_count']} "
            f"sep={quality['sep_meeting_count']} "
            f"notation_votes_ignored={quality['notation_vote_count']} "
            f"statement_links={quality['statement_link_count']}"
        )
        print(
            "future_time=tentative_standard_1400_ET "
            "official_exact_future_time=False"
        )
    else:
        print(
            f"rss_items={quality['total_item_count']} "
            f"statements={quality['statement_item_count']} "
            f"ignored={quality['ignored_item_count']} "
            f"latest={quality['latest_statement_at']}"
        )
        print(
            "statement_text=False direction=False sentiment=False "
            "historical_local_arrival_reconstructed=False"
        )
    print(
        "real_provider=True payload_stored=False outcomes=False holdout=False "
        "training=False pnl=False orders=False"
    )
    print(f"wrote FOMC {args.command} batch {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
