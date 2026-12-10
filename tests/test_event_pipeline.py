"""Tests for normalized macro releases and fake-first event ingestion."""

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
from trading_app.event_data.fake import (
    FakeEventGateway,
    FakeMacroReleaseAdapter,
    FakeProviderPayload,
)
from trading_app.event_data.interface import EventDataGateway, MacroReleaseAdapter
from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    PayloadRetention,
)
from trading_app.services.event_pipeline_selftest import (
    run_event_pipeline_selftest,
)


class EventPipelineTests(TestCase):
    def test_fake_gateway_owns_arrival_and_adapter_ignores_payload_time(self) -> None:
        received = datetime(2026, 7, 17, 12, tzinfo=UTC)
        gateway: EventDataGateway = FakeEventGateway(
            payloads=(
                FakeProviderPayload(
                    source_message_id="message-1",
                    source_url="https://example.test/release",
                    values={
                        **_values(received),
                        "system_received_at": "2099-01-01T00:00:00+00:00",
                    },
                ),
            ),
            clock=lambda: received,
        )
        message = gateway.collect()[0]
        adapter: MacroReleaseAdapter = FakeMacroReleaseAdapter()
        release = adapter.parse(
            message,
            processed_at=received + timedelta(seconds=1),
        )
        self.assertEqual(release.system_received_at, received)
        self.assertEqual(release.source_payload_sha256, message.payload_sha256)
        self.assertIsNone(release.consensus_as_known)

    def test_schema_rejects_future_arrival_consensus_and_wrong_change(self) -> None:
        received = datetime(2026, 7, 17, 12, tzinfo=UTC)
        base = _release(received).to_dict()
        cases = {
            "source_published_at": (received + timedelta(seconds=1)).isoformat(),
            "consensus_as_known": 3.2,
            "official_change_from_previous": 99.0,
        }
        for key, value in cases.items():
            changed = dict(base)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                MacroRelease.from_dict(changed)

    def test_batch_is_hash_bound_immutable_and_retention_aware(self) -> None:
        received = datetime(2026, 7, 17, 12, tzinfo=UTC)
        gateway = FakeEventGateway(
            payloads=(
                FakeProviderPayload(
                    source_message_id="message-1",
                    source_url="https://example.test/release",
                    values=_values(received),
                ),
            ),
            clock=lambda: received,
            retention=PayloadRetention.METADATA_ONLY,
        )
        message = gateway.collect()[0]
        release = FakeMacroReleaseAdapter().parse(
            message,
            processed_at=received + timedelta(seconds=1),
        )
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_macro_release_batch(
                output_root=root,
                collection_id="batch-01",
                request=_request(),
                messages=(message,),
                releases=(release,),
            )
            raw, loaded, saved = load_macro_release_batch(manifest.parent)
            self.assertFalse(raw[0]["payload_stored"])
            self.assertNotIn("payload_text", raw[0])
            self.assertEqual(loaded[0].event_id, release.event_id)
            self.assertFalse(saved["orders_enabled"])
            with self.assertRaises(FileExistsError):
                write_macro_release_batch(
                    output_root=root,
                    collection_id="batch-01",
                    request=_request(),
                    messages=(message,),
                    releases=(release,),
                )

    def test_selftest_writes_schedule_and_release_without_real_provider(self) -> None:
        with TemporaryDirectory() as name:
            manifest = run_event_pipeline_selftest(
                collection_id="pipeline-01",
                output_root=Path(name),
            )
            raw, releases, saved = load_macro_release_batch(manifest.parent)
            quality = json.loads(
                (manifest.parent / "quality_report.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(len(raw), 2)
            self.assertEqual(
                [item.state for item in releases],
                [MacroReleaseState.SCHEDULED, MacroReleaseState.RELEASED],
            )
            self.assertEqual(quality["consensus_value_count"], 0)
            self.assertFalse(saved["real_provider_connected"])
            self.assertFalse(saved["ml_training_performed"])
            self.assertFalse(saved["orders_enabled"])


def _values(at: datetime) -> dict[str, object]:
    return {
        "event_id": "US-CPI-2026-06",
        "event_name": "Consumer Price Index",
        "event_family": "CPI",
        "country": "US",
        "unit": "PERCENT_YEAR_OVER_YEAR",
        "period": "2026-06",
        "state": "RELEASED",
        "scheduled_at": at.isoformat(),
        "source_published_at": at.isoformat(),
        "actual_first_release": 3.1,
        "consensus_as_known": None,
        "consensus_provider": None,
        "consensus_observed_at": None,
        "previous_as_known": 3.0,
        "revised_previous": None,
        "official_change_from_previous": 0.1,
        "consensus_surprise_normalized": None,
        "revision_id": "release-v1",
    }


def _release(at: datetime) -> MacroRelease:
    gateway = FakeEventGateway(
        payloads=(
            FakeProviderPayload(
                source_message_id="message-1",
                source_url="https://example.test/release",
                values=_values(at),
            ),
        ),
        clock=lambda: at,
    )
    message = gateway.collect()[0]
    return FakeMacroReleaseAdapter().parse(
        message,
        processed_at=at + timedelta(seconds=1),
    )


def _request() -> dict[str, object]:
    return {
        "real_provider_connected": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
