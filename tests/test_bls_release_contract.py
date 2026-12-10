"""Tests for frozen BLS value meanings and fake-HTTP release parsing."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_releases import load_macro_release_batch
from trading_app.event_data.bls import BlsScheduleError
from trading_app.event_data.bls_release import (
    BlsReleaseGateway,
    BlsReleaseSummaryAdapter,
    bls_measurement_contract_sha256,
    bls_xauusd_measurement_contracts,
)
from trading_app.event_data.schemas import MacroRelease, MacroReleaseState
from trading_app.services.bls_release_contract_selftest import (
    _cpi_html,
    _employment_html,
    _ppi_html,
    _schedule,
    run_bls_release_contract_selftest,
)


class BlsReleaseContractTests(TestCase):
    def test_contract_freezes_four_measurements_per_family(self) -> None:
        contracts = bls_xauusd_measurement_contracts()
        counts = Counter(item.event_family for item in contracts)

        self.assertEqual(len(contracts), 12)
        self.assertEqual(
            counts,
            {
                "CPI": 4,
                "PPI": 4,
                "EMPLOYMENT_SITUATION": 4,
            },
        )
        self.assertEqual(
            len({item.measurement_id for item in contracts}),
            len(contracts),
        )
        self.assertEqual(len(bls_measurement_contract_sha256()), 64)
        self.assertTrue(
            all(
                "MUST_NOT_OVERWRITE_THE_FIRST_RELEASE"
                in item.revision_policy
                for item in contracts
            )
        )

    def test_gateway_owns_arrival_and_retains_only_metadata(self) -> None:
        received = datetime(2026, 7, 14, 12, 30, 2, tzinfo=UTC)
        message = BlsReleaseGateway(
            event_family="CPI",
            transport=lambda _url, _timeout: _cpi_html(),
            clock=lambda: received,
        ).collect()[0]

        self.assertEqual(message.system_received_at, received)
        self.assertFalse(message.to_storage_dict()["payload_stored"])
        self.assertEqual(message.source_id, "BLS_OFFICIAL")
        with self.assertRaises(ValueError):
            BlsReleaseGateway(event_family="RETAIL_SALES")

    def test_parses_all_three_families_with_signed_values_and_units(self) -> None:
        scenarios = (
            (
                "CPI",
                datetime(2026, 7, 14, 12, 30, tzinfo=UTC),
                _cpi_html(),
                {
                    "CPI_ALL_ITEMS_MOM_SA": -0.4,
                    "CPI_ALL_ITEMS_YOY_NSA": 3.5,
                    "CPI_CORE_MOM_SA": 0.0,
                    "CPI_CORE_YOY_NSA": 2.6,
                },
            ),
            (
                "PPI",
                datetime(2026, 7, 15, 12, 30, tzinfo=UTC),
                _ppi_html(),
                {
                    "PPI_FINAL_DEMAND_MOM_SA": -0.3,
                    "PPI_FINAL_DEMAND_YOY_NSA": 5.5,
                    "PPI_CORE_MOM_SA": 0.1,
                    "PPI_CORE_YOY_NSA": 5.1,
                },
            ),
            (
                "EMPLOYMENT_SITUATION",
                datetime(2026, 7, 2, 12, 30, tzinfo=UTC),
                _employment_html(),
                {
                    "PAYROLLS_CHANGE_SA": 57.0,
                    "UNEMPLOYMENT_RATE_SA": 4.2,
                    "AVERAGE_HOURLY_EARNINGS_MOM_SA": 0.3,
                    "AVERAGE_HOURLY_EARNINGS_YOY_SA": 3.5,
                },
            ),
        )
        for family, scheduled, payload, expected in scenarios:
            with self.subTest(family=family):
                received = scheduled + timedelta(seconds=2)
                message = BlsReleaseGateway(
                    event_family=family,
                    transport=lambda _url, _timeout, body=payload: body,
                    clock=lambda arrival=received: arrival,
                ).collect()[0]
                parsed = BlsReleaseSummaryAdapter().parse_with_quality(
                    message,
                    schedule=_schedule(family, scheduled),
                    processed_at=received + timedelta(seconds=1),
                )
                actual = {
                    item.measurement_id: item.actual_first_release
                    for item in parsed.releases
                }
                self.assertEqual(actual, expected)
                self.assertEqual(parsed.period, "2026-06")
                self.assertTrue(
                    all(
                        item.state is MacroReleaseState.RELEASED
                        for item in parsed.releases
                    )
                )
                self.assertTrue(
                    all(
                        item.release_version_kind
                        == "FIRST_RELEASE_SNAPSHOT"
                        for item in parsed.releases
                    )
                )
                self.assertTrue(
                    all(
                        item.consensus_as_known is None
                        for item in parsed.releases
                    )
                )

    def test_missing_measurement_fails_entire_release(self) -> None:
        scheduled = datetime(2026, 7, 14, 12, 30, tzinfo=UTC)
        received = scheduled + timedelta(seconds=2)
        payload = _cpi_html().replace(
            b"The all items less food and energy index rose 2.6 percent "
            b"over the year.",
            b"",
        )
        message = BlsReleaseGateway(
            event_family="CPI",
            transport=lambda _url, _timeout: payload,
            clock=lambda: received,
        ).collect()[0]

        with self.assertRaisesRegex(
            BlsScheduleError, "contract measurement"
        ):
            BlsReleaseSummaryAdapter().parse_many(
                message,
                schedule=_schedule("CPI", scheduled),
                processed_at=received,
            )

    def test_publication_mismatch_and_cancelled_schedule_fail_closed(self) -> None:
        scheduled = datetime(2026, 7, 14, 12, 30, tzinfo=UTC)
        received = scheduled + timedelta(seconds=2)
        message = BlsReleaseGateway(
            event_family="CPI",
            transport=lambda _url, _timeout: _cpi_html(),
            clock=lambda: received,
        ).collect()[0]
        wrong_time = _schedule(
            "CPI",
            scheduled + timedelta(days=1),
        )
        with self.assertRaisesRegex(
            BlsScheduleError, "does not match frozen schedule"
        ):
            BlsReleaseSummaryAdapter().parse_many(
                message,
                schedule=wrong_time,
                processed_at=received,
            )

        cancelled_data = _schedule("CPI", scheduled).to_dict()
        cancelled_data["state"] = "CANCELLED"
        cancelled = MacroRelease.from_dict(cancelled_data)
        with self.assertRaisesRegex(BlsScheduleError, "active scheduled"):
            BlsReleaseSummaryAdapter().parse_many(
                message,
                schedule=cancelled,
                processed_at=received,
            )

        late_message = BlsReleaseGateway(
            event_family="CPI",
            transport=lambda _url, _timeout: _cpi_html(),
            clock=lambda: scheduled + timedelta(hours=1),
        ).collect()[0]
        with self.assertRaisesRegex(
            BlsScheduleError, "first-release window"
        ):
            BlsReleaseSummaryAdapter().parse_many(
                late_message,
                schedule=_schedule("CPI", scheduled),
                processed_at=late_message.system_received_at,
            )

    def test_selftest_persists_complete_hash_bound_nontrading_contract(self) -> None:
        with TemporaryDirectory() as name:
            manifest_path = run_bls_release_contract_selftest(
                collection_id="bls-release-contract-01",
                output_root=Path(name),
            )
            raw, releases, manifest = load_macro_release_batch(
                manifest_path.parent
            )
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(
                    encoding="utf-8"
                )
            )
            quality = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(
                    encoding="utf-8"
                )
            )

            self.assertEqual(len(raw), 3)
            self.assertEqual(len(releases), 12)
            self.assertEqual(
                request["measurement_contract_sha256"],
                bls_measurement_contract_sha256(),
            )
            self.assertTrue(
                quality["collector_quality"]["all_families_complete"]
            )
            self.assertEqual(quality["actual_value_count"], 12)
            self.assertEqual(quality["consensus_value_count"], 0)
            self.assertFalse(manifest["real_provider_connected"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])

    def test_measurement_metadata_is_all_or_none(self) -> None:
        scheduled = datetime(2026, 7, 14, 12, 30, tzinfo=UTC)
        received = scheduled + timedelta(seconds=2)
        message = BlsReleaseGateway(
            event_family="CPI",
            transport=lambda _url, _timeout: _cpi_html(),
            clock=lambda: received,
        ).collect()[0]
        release = BlsReleaseSummaryAdapter().parse_many(
            message,
            schedule=_schedule("CPI", scheduled),
            processed_at=received,
        )[0]
        damaged = release.to_dict()
        damaged["series_id"] = None
        with self.assertRaisesRegex(
            ValueError, "measurement release metadata"
        ):
            MacroRelease.from_dict(damaged)
