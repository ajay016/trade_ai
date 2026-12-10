"""Tests for the real-interface, fake-transport BLS schedule collector."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from urllib.error import URLError

from trading_app.data_storage.macro_releases import load_macro_release_batch
from trading_app.event_data.bls import (
    BlsIcsGateway,
    BlsIcsScheduleAdapter,
    BlsScheduleError,
)
from trading_app.event_data.schemas import MacroReleaseState
from trading_app.services.bls_schedule_collect import collect_bls_schedule


class BlsScheduleTests(TestCase):
    def test_gateway_stamps_arrival_and_retains_metadata_only(self) -> None:
        received = datetime(2026, 7, 17, 10, tzinfo=UTC)
        called: list[tuple[str, float]] = []

        def transport(url: str, timeout: float) -> bytes:
            called.append((url, timeout))
            return _calendar(_event("cpi-1", "Consumer Price Index"))

        message = BlsIcsGateway(
            transport=transport,
            clock=lambda: received,
            timeout_seconds=7.0,
        ).collect()[0]

        self.assertEqual(message.system_received_at, received)
        self.assertEqual(message.retention.value, "METADATA_ONLY")
        self.assertEqual(called[0][1], 7.0)
        self.assertFalse(message.to_storage_dict()["payload_stored"])

    def test_adapter_filters_events_and_converts_bls_eastern_to_utc(self) -> None:
        received = datetime(2026, 7, 10, 12, tzinfo=UTC)
        payload = _calendar(
            _event(
                "cpi-1",
                "Consumer Price Index",
                start="20260714T083000Z",
                description="Consumer Price Index - June 2026",
            ),
            _event(
                "ppi-1",
                "Producer Price Index",
                start="20270114T083000",
                start_declaration="DTSTART;TZID=America/New_York",
            ),
            _event("jobs-1", "Employment Situation"),
            _event("jolts-1", "Job Openings and Labor Turnover Survey"),
        )
        message = BlsIcsGateway(
            transport=lambda _url, _timeout: payload,
            clock=lambda: received,
        ).collect()[0]

        result = BlsIcsScheduleAdapter().parse_with_quality(
            message,
            processed_at=received,
        )

        self.assertEqual(len(result.releases), 3)
        self.assertEqual(result.ignored_vevents, 1)
        cpi = next(item for item in result.releases if item.event_family == "CPI")
        ppi = next(item for item in result.releases if item.event_family == "PPI")
        self.assertEqual(cpi.scheduled_at.hour, 12)  # 08:30 EDT
        self.assertEqual(cpi.scheduled_at.minute, 30)
        self.assertEqual(ppi.scheduled_at.hour, 13)  # 08:30 EST
        self.assertEqual(cpi.period, "JUNE_2026")
        self.assertIsNone(cpi.actual_first_release)
        self.assertIsNone(cpi.consensus_as_known)

    def test_identical_duplicates_are_counted_but_conflicts_fail_closed(self) -> None:
        received = datetime(2026, 7, 10, 12, tzinfo=UTC)
        event = _event("cpi-1", "Consumer Price Index")
        message = BlsIcsGateway(
            transport=lambda _url, _timeout: _calendar(event, event),
            clock=lambda: received,
        ).collect()[0]
        parsed = BlsIcsScheduleAdapter().parse_with_quality(
            message,
            processed_at=received,
        )
        self.assertEqual(len(parsed.releases), 1)
        self.assertEqual(parsed.identical_duplicate_vevents, 1)

        conflict = BlsIcsGateway(
            transport=lambda _url, _timeout: _calendar(
                event,
                _event(
                    "cpi-1",
                    "Consumer Price Index",
                    start="20260715T083000Z",
                ),
            ),
            clock=lambda: received,
        ).collect()[0]
        with self.assertRaisesRegex(
            BlsScheduleError, "conflicting duplicate UID"
        ):
            BlsIcsScheduleAdapter().parse_with_quality(
                conflict,
                processed_at=received,
            )

    def test_cancelled_and_malformed_selected_events_are_handled_safely(self) -> None:
        received = datetime(2026, 7, 10, 12, tzinfo=UTC)
        cancelled = BlsIcsGateway(
            transport=lambda _url, _timeout: _calendar(
                _event(
                    "jobs-1",
                    "Employment Situation",
                    status="CANCELLED",
                )
            ),
            clock=lambda: received,
        ).collect()[0]
        release = BlsIcsScheduleAdapter().parse_many(
            cancelled,
            processed_at=received,
        )[0]
        self.assertIs(release.state, MacroReleaseState.CANCELLED)

        malformed = _calendar(
            "\r\n".join(
                (
                    "BEGIN:VEVENT",
                    "UID:cpi-1",
                    "SUMMARY:Consumer Price Index",
                    "STATUS:CONFIRMED",
                    "END:VEVENT",
                )
            )
        )
        message = BlsIcsGateway(
            transport=lambda _url, _timeout: malformed,
            clock=lambda: received,
        ).collect()[0]
        with self.assertRaisesRegex(BlsScheduleError, "DTSTART"):
            BlsIcsScheduleAdapter().parse_many(
                message,
                processed_at=received,
            )

    def test_service_preserves_prior_batch_and_reports_reschedule(self) -> None:
        observed = datetime(2026, 7, 10, 12, tzinfo=UTC)
        with TemporaryDirectory() as name:
            root = Path(name)
            first = collect_bls_schedule(
                collection_id="bls-01",
                output_root=root,
                transport=lambda _url, _timeout: _calendar(
                    _event("cpi-1", "Consumer Price Index")
                ),
                clock=lambda: observed,
            ).parent
            second = collect_bls_schedule(
                collection_id="bls-02",
                output_root=root,
                previous_batch=first,
                transport=lambda _url, _timeout: _calendar(
                    _event(
                        "cpi-1",
                        "Consumer Price Index",
                        start="20260715T083000Z",
                    )
                ),
                clock=lambda: observed,
            ).parent

            raw, releases, manifest = load_macro_release_batch(second)
            quality = json.loads(
                (second / "quality_report.json").read_text(encoding="utf-8")
            )
            changes = quality["collector_quality"][
                "schedule_comparison"
            ]["counts"]
            self.assertTrue(first.exists())
            self.assertEqual(changes["rescheduled"], 1)
            self.assertEqual(len(raw), 1)
            self.assertEqual(len(releases), 1)
            self.assertTrue(manifest["real_provider_connected"])
            self.assertFalse(manifest["orders_enabled"])

    def test_download_failure_and_non_calendar_response_fail_closed(self) -> None:
        def unavailable(_url: str, _timeout: float) -> bytes:
            raise URLError("offline")

        with self.assertRaisesRegex(BlsScheduleError, "download failed"):
            BlsIcsGateway(transport=unavailable).collect()

        received = datetime(2026, 7, 10, 12, tzinfo=UTC)
        message = BlsIcsGateway(
            transport=lambda _url, _timeout: b"<html>Access denied</html>",
            clock=lambda: received,
        ).collect()[0]
        with self.assertRaisesRegex(BlsScheduleError, "not an ICS"):
            BlsIcsScheduleAdapter().parse_many(
                message,
                processed_at=received,
            )


def _calendar(*events: str) -> bytes:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//U.S. Bureau of Labor Statistics//Release Calendar//EN",
        *events,
        "END:VCALENDAR",
        "",
    ]
    return "\r\n".join(lines).encode("utf-8")


def _event(
    uid: str,
    summary: str,
    *,
    start: str = "20260714T083000Z",
    start_declaration: str = "DTSTART;VALUE=DATE",
    description: str | None = None,
    status: str = "CONFIRMED",
) -> str:
    return "\r\n".join(
        (
            "BEGIN:VEVENT",
            f"UID:{uid}",
            "SEQUENCE:1",
            "LAST-MODIFIED:20260701T120000Z",
            f"{start_declaration}:{start}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description or summary}",
            f"STATUS:{status}",
            "END:VEVENT",
        )
    )
