"""Tests for the zero-paid event-information feasibility gate."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.event_data_feasibility import (
    load_event_data_feasibility,
)
from trading_app.data_storage.macro_snapshots import write_macro_snapshot
from trading_app.event_data.schemas import (
    EventSourceDefinition,
    FieldAvailability,
    xauusd_event_field_contract,
    xauusd_official_event_sources,
)
from trading_app.macro_data.schemas import AvailabilityBasis, MacroObservation
from trading_app.services.event_data_feasibility_audit import (
    main,
    run_event_data_feasibility_audit,
)


class EventDataFeasibilityTests(TestCase):
    def test_contract_blocks_consensus_and_requires_prospective_arrival(self) -> None:
        fields = {
            item.field_name: item for item in xauusd_event_field_contract()
        }
        self.assertIs(
            fields["scheduled_at"].availability,
            FieldAvailability.HISTORICAL_RECONSTRUCTABLE,
        )
        self.assertIs(
            fields["system_received_at"].availability,
            FieldAvailability.PROSPECTIVE_COLLECTION_REQUIRED,
        )
        self.assertIs(
            fields["consensus_as_known"].availability,
            FieldAvailability.BLOCKED_ZERO_PAID,
        )

    def test_source_schema_rejects_non_https_and_consensus_claims(self) -> None:
        source = xauusd_official_event_sources(date(2026, 7, 17))[0]
        values = source.to_dict()
        values["event_families"] = tuple(values["event_families"])
        values["reviewed_on"] = date.fromisoformat(str(values["reviewed_on"]))
        for key in ("schedule_url", "consensus_available"):
            changed = dict(values)
            changed[key] = (
                "http://example.test/calendar"
                if key == "schedule_url"
                else True
            )
            with self.subTest(key=key), self.assertRaises(ValueError):
                EventSourceDefinition(**changed)

    def test_realistic_audit_verifies_macro_and_stays_nontrading(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            macro = _write_macro(root)
            manifest_path = run_event_data_feasibility_audit(
                audit_id="event-audit-01",
                reviewed_on=date(2026, 7, 17),
                macro_snapshot=macro,
                output_root=root / "audits",
            )
            request, report = load_event_data_feasibility(manifest_path.parent)
            self.assertEqual(
                report["interpretation"]["status"],
                "ZERO_PAID_EVENT_COLLECTION_FEASIBLE_WITH_LIMITS",
            )
            self.assertTrue(report["existing_macro_evidence"]["vintage_aware"])
            self.assertFalse(
                report["existing_macro_evidence"]["event_schedule_capability"]
            )
            self.assertEqual(
                report["feasibility"]["historical_consensus_surprise"],
                "BLOCKED_ZERO_PAID",
            )
            for key in (
                "network_requests_performed",
                "source_payloads_downloaded",
                "holdout_opened",
                "prospective_outcomes_opened",
                "ml_training_performed",
                "pnl_calculated",
                "orders_enabled",
            ):
                self.assertFalse(request[key])
                self.assertFalse(report[key])
            with self.assertRaises(FileExistsError):
                run_event_data_feasibility_audit(
                    audit_id="event-audit-01",
                    reviewed_on=date(2026, 7, 17),
                    macro_snapshot=macro,
                    output_root=root / "audits",
                )

    def test_tampered_report_is_rejected(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = run_event_data_feasibility_audit(
                audit_id="event-audit-01",
                reviewed_on=date(2026, 7, 17),
                macro_snapshot=None,
                output_root=root,
            )
            report_path = manifest.parent / "report.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["orders_enabled"] = True
            report_path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_event_data_feasibility(manifest.parent)

    def test_cli_writes_auditable_result(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            exit_code = main(
                [
                    "--audit-id",
                    "event-cli-01",
                    "--reviewed-on",
                    "2026-07-17",
                    "--without-macro-snapshot",
                    "--output-root",
                    str(root),
                ]
            )
            self.assertEqual(exit_code, 0)
            self.assertTrue((root / "event-cli-01" / "manifest.json").exists())


def _write_macro(root: Path) -> Path:
    observation = MacroObservation(
        series_id="DGS10",
        observation_date=date(2026, 7, 1),
        value=4.2,
        retrieved_at=datetime(2026, 7, 3, tzinfo=UTC),
        available_at=datetime(2026, 7, 2, tzinfo=UTC),
        availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
        revision_identity="DGS10:2026-07-01:2026-07-01",
        source_url="https://api.stlouisfed.org/fred/series/observations",
        vintage_date=date(2026, 7, 1),
        vintage_end_date=date(2026, 7, 3),
    )
    manifest = write_macro_snapshot(
        output_root=root / "macro",
        collection_id="macro-01",
        request={
            "source": "official_fred_alfred_api_v1",
            "orders_enabled": False,
            "ml_training_performed": False,
        },
        observations=(observation,),
    )
    return manifest.parent
