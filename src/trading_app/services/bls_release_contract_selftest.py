"""Exercise the BLS value contract with official-shaped fake HTTP pages."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from trading_app.data_storage.macro_releases import write_macro_release_batch
from trading_app.event_data.bls_release import (
    BlsReleaseGateway,
    BlsReleaseSummaryAdapter,
    bls_measurement_contract_sha256,
    bls_xauusd_measurement_contracts,
)
from trading_app.event_data.schemas import MacroRelease, MacroReleaseState

_FALSE_FLAGS = {
    "real_provider_connected": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


def run_bls_release_contract_selftest(
    *,
    collection_id: str,
    output_root: Path = Path(
        "data/selftests/xauusd/bls_release_contract"
    ),
) -> Path:
    """Parse all 12 frozen values without contacting BLS or opening outcomes."""

    scenarios = (
        (
            "CPI",
            datetime(2026, 7, 14, 12, 30, tzinfo=UTC),
            _cpi_html(),
        ),
        (
            "PPI",
            datetime(2026, 7, 15, 12, 30, tzinfo=UTC),
            _ppi_html(),
        ),
        (
            "EMPLOYMENT_SITUATION",
            datetime(2026, 7, 2, 12, 30, tzinfo=UTC),
            _employment_html(),
        ),
    )
    adapter = BlsReleaseSummaryAdapter()
    messages = []
    releases = []
    parser_quality = []
    for family, scheduled_at, payload in scenarios:
        received_at = scheduled_at + timedelta(seconds=2)
        gateway = BlsReleaseGateway(
            event_family=family,
            transport=lambda _url, _timeout, body=payload: body,
            clock=lambda arrival=received_at: arrival,
        )
        message = gateway.collect()[0]
        schedule = _schedule(family, scheduled_at)
        parsed = adapter.parse_with_quality(
            message,
            schedule=schedule,
            processed_at=received_at + timedelta(seconds=1),
        )
        messages.append(message)
        releases.extend(parsed.releases)
        parser_quality.append(parsed.quality_dict())

    contracts = bls_xauusd_measurement_contracts()
    request = {
        "schema_version": 1,
        "source": "xauusd_bls_release_contract_selftest",
        "collection_id": collection_id,
        "canonical_symbol": "XAUUSD",
        "measurement_contract_sha256": (
            bls_measurement_contract_sha256()
        ),
        "measurement_contracts": [item.to_dict() for item in contracts],
        "release_version_kind": "FIRST_RELEASE_SNAPSHOT",
        "consensus_policy": "NULL_NO_PROVIDER",
        "payload_retention": "METADATA_ONLY",
        "http_transport": "INJECTED_FAKE_ONLY",
        **_FALSE_FLAGS,
    }
    collector_quality = {
        "measurement_contract_count": len(contracts),
        "measurement_contract_sha256": bls_measurement_contract_sha256(),
        "family_parse_results": parser_quality,
        "all_families_complete": all(
            item["all_contract_measurements_present"]
            for item in parser_quality
        ),
        "first_release_values": len(releases),
        "revision_values": 0,
        "consensus_values": 0,
        "market_outcomes_opened": False,
    }
    return write_macro_release_batch(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        messages=messages,
        releases=releases,
        collector_quality=collector_quality,
    )


def _schedule(event_family: str, scheduled_at: datetime) -> MacroRelease:
    names = {
        "CPI": "Consumer Price Index",
        "PPI": "Producer Price Index",
        "EMPLOYMENT_SITUATION": "Employment Situation",
    }
    observed = datetime(2026, 6, 1, 12, tzinfo=UTC)
    return MacroRelease(
        event_id=f"BLS:synthetic-{event_family.lower()}-2026-06",
        provider="BLS",
        source_id="BLS_OFFICIAL",
        source_message_id=f"synthetic-schedule-{event_family.lower()}",
        event_name=names[event_family],
        event_family=event_family,
        country="US",
        unit="SCHEDULE_ONLY",
        period="NOT_PROVIDED_BY_BLS_ICS",
        state=MacroReleaseState.SCHEDULED,
        scheduled_at=scheduled_at,
        schedule_observed_at=observed,
        source_published_at=None,
        system_received_at=observed,
        processed_at=observed,
        actual_first_release=None,
        consensus_as_known=None,
        consensus_provider=None,
        consensus_observed_at=None,
        previous_as_known=None,
        revised_previous=None,
        official_change_from_previous=None,
        consensus_surprise_normalized=None,
        source_url="https://www.bls.gov/schedule/news_release/bls.ics",
        source_payload_sha256="0" * 64,
        revision_id="synthetic-schedule-v1",
    )


def _cpi_html() -> bytes:
    return _html(
        """
        Transmission of material in this release is embargoed until
        8:30 a.m. (ET) Tuesday, July 14, 2026
        CONSUMER PRICE INDEX - JUNE 2026
        The Consumer Price Index for All Urban Consumers (CPI-U) decreased
        0.4 percent on a seasonally adjusted basis in June.
        Over the last 12 months, the all items index increased 3.5 percent
        before seasonal adjustment.
        The index for all items less food and energy was unchanged in June.
        The all items less food and energy index rose 2.6 percent over the year.
        """
    )


def _ppi_html() -> bytes:
    return _html(
        """
        Transmission of material in this release is embargoed until
        8:30 a.m. (ET) Wednesday, July 15, 2026
        PRODUCER PRICE INDEXES - JUNE 2026
        The Producer Price Index for final demand fell 0.3 percent in June,
        seasonally adjusted.
        On an unadjusted basis, the index for final demand increased 5.5
        percent for the 12 months ended in June.
        The index for final demand less foods, energy, and trade services
        increased 0.1 percent in June.
        For the 12 months ended in June, prices for final demand less foods,
        energy, and trade services rose 5.1 percent.
        """
    )


def _employment_html() -> bytes:
    return _html(
        """
        Transmission of material in this news release is embargoed until
        8:30 a.m. (ET) Thursday, July 2, 2026
        THE EMPLOYMENT SITUATION - JUNE 2026
        Both total nonfarm payroll employment (+57,000) and the unemployment
        rate (4.2 percent) changed little in June.
        In June, average hourly earnings for all employees on private nonfarm
        payrolls rose by 13 cents, or 0.3 percent, to $37.64.
        Over the year, average hourly earnings have increased by 3.5 percent.
        """
    )


def _html(body: str) -> bytes:
    return f"<html><body><main>{body}</main></body></html>".encode("utf-8")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/selftests/xauusd/bls_release_contract"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = run_bls_release_contract_selftest(
            collection_id=args.collection_id,
            output_root=args.output_root,
        )
        report = json.loads(
            (manifest_path.parent / "quality_report.json").read_text(
                encoding="utf-8"
            )
        )
    except (FileExistsError, KeyError, OSError, ValueError) as error:
        print(
            f"BLS release contract self-test failed safely: {error}",
            file=sys.stderr,
        )
        return 1
    quality = report["collector_quality"]
    print(
        f"families={len(quality['family_parse_results'])} "
        f"contracts={quality['measurement_contract_count']} "
        f"first_release_values={quality['first_release_values']} "
        f"complete={quality['all_families_complete']}"
    )
    print(
        f"states={report['state_counts']} actuals={report['actual_value_count']} "
        f"consensus={report['consensus_value_count']} revisions=0"
    )
    print(
        "real_provider=False market_outcomes=False holdout=False "
        "prospective_outcomes=False training=False pnl=False orders=False"
    )
    print(f"wrote BLS release contract self-test {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
