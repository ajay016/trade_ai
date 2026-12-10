"""Tests for bounded, prospective BLS first-release collection."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_releases import (
    load_macro_release_batch,
    write_macro_release_batch,
)
from trading_app.event_data.bls import BlsScheduleError
from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    PayloadRetention,
    RawEventMessage,
)
from trading_app.services.bls_release_contract_selftest import (
    _cpi_html,
    _ppi_html,
    _schedule,
)
from trading_app.services.prospective_bls_release_collect import (
    collect_prospective_bls_release,
    list_upcoming_bls_events,
    select_bls_schedule_event,
)


class _MutableClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def __call__(self) -> datetime:
        return self.value

    def sleep(self, seconds: float) -> None:
        self.value += timedelta(seconds=seconds)


class ProspectiveBlsReleaseCollectorTests(TestCase):
    def test_lists_only_active_future_events_in_chronological_order(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            now = datetime(2026, 7, 13, 12, tzinfo=UTC)
            ppi = _make_schedule(
                "PPI",
                datetime(2026, 7, 15, 12, 30, tzinfo=UTC),
            )
            cpi = _make_schedule(
                "CPI",
                datetime(2026, 7, 14, 12, 30, tzinfo=UTC),
            )
            cancelled_data = _make_schedule(
                "EMPLOYMENT_SITUATION",
                datetime(2026, 8, 7, 12, 30, tzinfo=UTC),
            ).to_dict()
            cancelled_data["state"] = "CANCELLED"
            cancelled = MacroRelease.from_dict(cancelled_data)
            batch = _write_schedule_batch(root, (ppi, cancelled, cpi))

            listed = list_upcoming_bls_events(
                schedule_batch=batch,
                now=now,
            )

            self.assertEqual(
                [item.event_family for item in listed],
                ["CPI", "PPI"],
            )
            self.assertEqual(
                select_bls_schedule_event(
                    schedule_batch=batch,
                    event_id=cpi.event_id,
                ),
                cpi,
            )
            with self.assertRaisesRegex(BlsScheduleError, "actively scheduled"):
                select_bls_schedule_event(
                    schedule_batch=batch,
                    event_id=cancelled.event_id,
                )

    def test_refuses_before_or_after_window_without_calling_network(self) -> None:
        scheduled = datetime(2026, 7, 14, 12, 30, tzinfo=UTC)
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule = _make_schedule("CPI", scheduled)
            batch = _write_schedule_batch(root, (schedule,))
            calls: list[str] = []

            def transport(url: str, _timeout: float) -> bytes:
                calls.append(url)
                return _cpi_html()

            with self.assertRaisesRegex(BlsScheduleError, "not reached"):
                collect_prospective_bls_release(
                    schedule_batch=batch,
                    event_id=schedule.event_id,
                    collection_id="early-01",
                    output_root=root / "releases",
                    transport=transport,
                    clock=lambda: scheduled - timedelta(seconds=1),
                )
            with self.assertRaisesRegex(BlsScheduleError, "expired"):
                collect_prospective_bls_release(
                    schedule_batch=batch,
                    event_id=schedule.event_id,
                    collection_id="late-01",
                    output_root=root / "releases",
                    transport=transport,
                    clock=lambda: scheduled + timedelta(seconds=301),
                )

            self.assertEqual(calls, [])
            self.assertFalse((root / "releases").exists())

    def test_retries_stale_page_then_persists_complete_release(self) -> None:
        scheduled = datetime(2026, 7, 14, 12, 30, tzinfo=UTC)
        stale = _cpi_html().replace(
            b"Tuesday, July 14, 2026",
            b"Wednesday, June 10, 2026",
        )
        responses = [stale, _cpi_html()]
        clock = _MutableClock(scheduled + timedelta(seconds=2))
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule = _make_schedule("CPI", scheduled)
            batch = _write_schedule_batch(root, (schedule,))

            def transport(_url: str, _timeout: float) -> bytes:
                return responses.pop(0)

            manifest_path = collect_prospective_bls_release(
                schedule_batch=batch,
                event_id=schedule.event_id,
                collection_id="cpi-first-release-01",
                output_root=root / "releases",
                poll_interval_seconds=1,
                transport=transport,
                clock=clock,
                sleep=clock.sleep,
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

            self.assertEqual(len(raw), 2)
            self.assertEqual(len(releases), 4)
            self.assertEqual(
                {item.parent_event_id for item in releases},
                {schedule.event_id},
            )
            self.assertEqual(quality["collector_quality"]["parser_failure_count"], 1)
            self.assertEqual(quality["collector_quality"]["network_attempt_count"], 2)
            self.assertTrue(
                quality["collector_quality"][
                    "all_four_contract_measurements_present"
                ]
            )
            self.assertEqual(quality["actual_value_count"], 4)
            self.assertEqual(quality["consensus_value_count"], 0)
            self.assertTrue(manifest["real_provider_connected"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            self.assertEqual(request["consensus_policy"], "NULL_NO_PROVIDER")

    def test_incomplete_page_until_deadline_writes_no_partial_artifact(self) -> None:
        scheduled = datetime(2026, 7, 14, 12, 30, tzinfo=UTC)
        incomplete = _cpi_html().replace(
            b"The all items less food and energy index rose 2.6 percent "
            b"over the year.",
            b"",
        )
        clock = _MutableClock(scheduled + timedelta(seconds=1))
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule = _make_schedule("CPI", scheduled)
            batch = _write_schedule_batch(root, (schedule,))

            with self.assertRaisesRegex(
                BlsScheduleError,
                "without a complete four-value release",
            ):
                collect_prospective_bls_release(
                    schedule_batch=batch,
                    event_id=schedule.event_id,
                    collection_id="partial-01",
                    output_root=root / "releases",
                    poll_interval_seconds=1,
                    window_seconds=3,
                    transport=lambda _url, _timeout: incomplete,
                    clock=clock,
                    sleep=clock.sleep,
                )

            self.assertFalse((root / "releases" / "partial-01").exists())

    def test_fake_schedule_batch_cannot_authorize_real_collection(self) -> None:
        scheduled = datetime(2026, 7, 15, 12, 30, tzinfo=UTC)
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule = _make_schedule("PPI", scheduled)
            batch = _write_schedule_batch(
                root,
                (schedule,),
                real_provider_connected=False,
            )

            with self.assertRaisesRegex(BlsScheduleError, "real-provider"):
                collect_prospective_bls_release(
                    schedule_batch=batch,
                    event_id=schedule.event_id,
                    collection_id="fake-schedule-01",
                    output_root=root / "releases",
                    transport=lambda _url, _timeout: _ppi_html(),
                    clock=lambda: scheduled + timedelta(seconds=1),
                )


def _make_schedule(
    family: str,
    scheduled_at: datetime,
) -> MacroRelease:
    raw = RawEventMessage(
        provider="BLS",
        source_id="BLS_OFFICIAL",
        source_message_id="schedule-message-01",
        source_url="https://www.bls.gov/schedule/news_release/bls.ics",
        content_type="text/calendar",
        payload=b"synthetic schedule provenance",
        system_received_at=datetime(2026, 7, 10, 12, tzinfo=UTC),
        retention=PayloadRetention.METADATA_ONLY,
    )
    value = _schedule(family, scheduled_at).to_dict()
    value.update(
        {
            "source_message_id": raw.source_message_id,
            "source_payload_sha256": raw.payload_sha256,
            "schedule_observed_at": raw.system_received_at.isoformat(),
            "system_received_at": raw.system_received_at.isoformat(),
            "processed_at": raw.system_received_at.isoformat(),
        }
    )
    return MacroRelease.from_dict(value)


def _write_schedule_batch(
    root: Path,
    releases: tuple[MacroRelease, ...],
    *,
    real_provider_connected: bool = True,
) -> Path:
    received = datetime(2026, 7, 10, 12, tzinfo=UTC)
    message = RawEventMessage(
        provider="BLS",
        source_id="BLS_OFFICIAL",
        source_message_id="schedule-message-01",
        source_url="https://www.bls.gov/schedule/news_release/bls.ics",
        content_type="text/calendar",
        payload=b"synthetic schedule provenance",
        system_received_at=received,
        retention=PayloadRetention.METADATA_ONLY,
    )
    manifest = write_macro_release_batch(
        output_root=root / "schedules",
        collection_id="schedule-01",
        request={
            "real_provider_connected": real_provider_connected,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "pnl_calculated": False,
            "orders_enabled": False,
        },
        messages=(message,),
        releases=releases,
    )
    return manifest.parent
