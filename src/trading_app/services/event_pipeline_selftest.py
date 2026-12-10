"""Run the fake-only point-in-time event ingestion pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from trading_app.data_storage.macro_releases import (
    write_macro_release_batch,
)
from trading_app.event_data.fake import (
    FakeEventGateway,
    FakeMacroReleaseAdapter,
    FakeProviderPayload,
)

_FALSE_FLAGS = {
    "real_provider_connected": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


def run_event_pipeline_selftest(
    *,
    collection_id: str,
    output_root: Path = Path("data/selftests/xauusd/event_pipeline"),
) -> Path:
    """Exercise schedule and release versions without any external connection."""

    scheduled = datetime(2026, 7, 20, 12, 30, tzinfo=UTC)
    arrivals: Iterator[datetime] = iter(
        (
            datetime(2026, 7, 17, 9, 0, tzinfo=UTC),
            scheduled + timedelta(seconds=2),
        )
    )
    gateway = FakeEventGateway(
        payloads=(
            FakeProviderPayload(
                source_message_id="fake-cpi-schedule-v1",
                source_url="https://example.test/fake/cpi/schedule",
                values={
                    **_base_values(scheduled),
                    "state": "SCHEDULED",
                    "revision_id": "schedule-v1",
                    # This hostile field proves the gateway envelope owns arrival.
                    "system_received_at": "2099-01-01T00:00:00+00:00",
                },
            ),
            FakeProviderPayload(
                source_message_id="fake-cpi-release-v1",
                source_url="https://example.test/fake/cpi/release",
                values={
                    **_base_values(scheduled),
                    "state": "RELEASED",
                    "source_published_at": scheduled.isoformat(),
                    "actual_first_release": 3.1,
                    "previous_as_known": 3.0,
                    "official_change_from_previous": 0.1,
                    "revision_id": "release-v1",
                    "system_received_at": "2099-01-01T00:00:00+00:00",
                },
            ),
        ),
        clock=lambda: next(arrivals),
    )
    messages = gateway.collect()
    adapter = FakeMacroReleaseAdapter()
    releases = tuple(
        adapter.parse(
            message,
            processed_at=message.system_received_at + timedelta(seconds=1),
        )
        for message in messages
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_fake_event_pipeline_selftest",
        "collection_id": collection_id,
        "canonical_symbol": "XAUUSD",
        "gateway": "FakeEventGateway",
        "adapter": "FakeMacroReleaseAdapter",
        "consensus_policy": "NULL_NO_PROVIDER",
        "payload_retention": "FULL_PAYLOAD_ALLOWED_SYNTHETIC_ONLY",
        **_FALSE_FLAGS,
    }
    return write_macro_release_batch(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        messages=messages,
        releases=releases,
    )


def _base_values(scheduled: datetime) -> dict[str, object]:
    return {
        "event_id": "US-CPI-2026-06",
        "event_name": "Consumer Price Index",
        "event_family": "CPI",
        "country": "US",
        "unit": "PERCENT_YEAR_OVER_YEAR",
        "period": "2026-06",
        "scheduled_at": scheduled.isoformat(),
        "consensus_as_known": None,
        "consensus_provider": None,
        "consensus_observed_at": None,
        "revised_previous": None,
        "consensus_surprise_normalized": None,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/selftests/xauusd/event_pipeline"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = run_event_pipeline_selftest(
            collection_id=args.collection_id,
            output_root=args.output_root,
        )
        report = json.loads(
            (manifest_path.parent / "quality_report.json").read_text(
                encoding="utf-8"
            )
        )
    except (OSError, ValueError, FileExistsError, KeyError) as error:
        print(f"event pipeline self-test failed safely: {error}", file=sys.stderr)
        return 1
    print(
        f"raw_messages={report['raw_message_count']} "
        f"normalized_releases={report['normalized_release_count']} "
        f"states={report['state_counts']} consensus={report['consensus_value_count']}"
    )
    print(
        "real_provider=False holdout=False prospective_outcomes=False "
        "training=False pnl=False orders=False"
    )
    print(f"wrote fake event pipeline {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
