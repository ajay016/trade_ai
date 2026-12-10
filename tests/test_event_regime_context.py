"""Tests for deterministic BLS/FOMC schedule-only event regimes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_releases import write_macro_release_batch
from trading_app.event_data.regimes import (
    EventRegime,
    build_scheduled_event_windows,
    classify_event_regime,
    default_xauusd_event_policies,
)
from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    PayloadRetention,
    RawEventMessage,
)
from trading_app.services.event_regime_context import (
    EventRegimeContextError,
    evaluate_event_regime,
    load_effective_event_schedule,
)


class EventRegimeCoreTests(TestCase):
    def test_default_policies_are_explicit_and_not_directional(self) -> None:
        policies = default_xauusd_event_policies()

        self.assertEqual(
            set(policies),
            {"CPI", "PPI", "EMPLOYMENT_SITUATION", "FOMC_STATEMENT"},
        )
        self.assertEqual(policies["CPI"].pre_event_seconds, 900)
        self.assertEqual(policies["CPI"].event_window_seconds, 300)
        self.assertEqual(policies["CPI"].post_event_seconds, 1800)
        self.assertEqual(policies["FOMC_STATEMENT"].pre_event_seconds, 1800)
        self.assertEqual(policies["FOMC_STATEMENT"].event_window_seconds, 900)
        self.assertEqual(policies["FOMC_STATEMENT"].post_event_seconds, 3600)

    def test_half_open_boundaries_cover_all_four_states(self) -> None:
        release, _ = _schedule_release(
            source_id="BLS_OFFICIAL",
            family="CPI",
            event_id="BLS:CPI-01",
            scheduled_at=datetime(2026, 8, 12, 12, 30, tzinfo=UTC),
            observed_at=datetime(2026, 8, 1, 12, tzinfo=UTC),
        )
        window = build_scheduled_event_windows((release,))[0]
        cases = (
            (window.pre_event_starts_at - timedelta(microseconds=1), "NORMAL"),
            (window.pre_event_starts_at, "PRE_EVENT_LOCKOUT"),
            (window.scheduled_at, "EVENT_WINDOW"),
            (window.event_window_ends_at, "POST_EVENT_STABILIZATION"),
            (window.post_event_ends_at, "NORMAL"),
        )

        for at, expected in cases:
            with self.subTest(at=at):
                context = classify_event_regime(at, (window,))
                self.assertEqual(context.regime.value, expected)
                self.assertEqual(
                    context.blocks_new_entries,
                    expected != "NORMAL",
                )

    def test_overlap_uses_most_restrictive_state_and_keeps_both_events(self) -> None:
        observed = datetime(2026, 7, 1, 12, tzinfo=UTC)
        cpi, _ = _schedule_release(
            source_id="BLS_OFFICIAL",
            family="CPI",
            event_id="BLS:CPI-OVERLAP",
            scheduled_at=datetime(2026, 8, 12, 12, 30, tzinfo=UTC),
            observed_at=observed,
        )
        fomc, _ = _schedule_release(
            source_id="FEDERAL_RESERVE_OFFICIAL",
            family="FOMC_STATEMENT",
            event_id="FED:FOMC:OVERLAP",
            scheduled_at=datetime(2026, 8, 12, 12, 45, tzinfo=UTC),
            observed_at=observed,
        )
        windows = build_scheduled_event_windows((cpi, fomc))

        context = classify_event_regime(
            datetime(2026, 8, 12, 12, 31, tzinfo=UTC),
            windows,
        )

        self.assertEqual(context.regime, EventRegime.EVENT_WINDOW)
        self.assertEqual(
            [item.regime for item in context.active_events],
            [EventRegime.EVENT_WINDOW, EventRegime.PRE_EVENT_LOCKOUT],
        )
        self.assertEqual(len(context.active_events), 2)


class EventRegimeServiceTests(TestCase):
    def test_combines_real_bls_and_fomc_schedules_without_prices(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            bls = _write_batch(
                root,
                "bls-01",
                (
                    _schedule_release(
                        source_id="BLS_OFFICIAL",
                        family="CPI",
                        event_id="BLS:CPI-01",
                        scheduled_at=datetime(
                            2026, 8, 12, 12, 30, tzinfo=UTC
                        ),
                        observed_at=datetime(
                            2026, 7, 17, 8, tzinfo=UTC
                        ),
                    ),
                ),
            )
            fomc = _write_batch(
                root,
                "fomc-01",
                (
                    _schedule_release(
                        source_id="FEDERAL_RESERVE_OFFICIAL",
                        family="FOMC_STATEMENT",
                        event_id="FED:FOMC:20260729:STATEMENT",
                        scheduled_at=datetime(
                            2026, 7, 29, 18, tzinfo=UTC
                        ),
                        observed_at=datetime(
                            2026, 7, 19, 8, tzinfo=UTC
                        ),
                    ),
                ),
            )

            report = evaluate_event_regime(
                schedule_batches=(bls, fomc),
                at=datetime(2026, 7, 29, 17, 45, tzinfo=UTC),
            )

            context = report["context"]
            self.assertEqual(context["regime"], "PRE_EVENT_LOCKOUT")
            self.assertTrue(context["blocks_new_entries"])
            self.assertEqual(
                context["active_events"][0]["event_id"],
                "FED:FOMC:20260729:STATEMENT",
            )
            self.assertTrue(
                context["active_events"][0]["tentative_time"]
            )
            self.assertFalse(report["network_called"])
            self.assertFalse(report["price_data_opened"])
            self.assertFalse(report["direction_prediction_performed"])
            self.assertFalse(report["ml_training_performed"])
            self.assertFalse(report["orders_enabled"])
            self.assertEqual(len(report["schedule_batches"]), 2)
            self.assertEqual(report["effective_schedule_rows"], 2)

    def test_later_known_schedule_version_replaces_prior_version(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            old = _write_batch(
                root,
                "old-01",
                (
                    _schedule_release(
                        source_id="BLS_OFFICIAL",
                        family="PPI",
                        event_id="BLS:PPI-01",
                        scheduled_at=datetime(
                            2026, 8, 13, 12, 30, tzinfo=UTC
                        ),
                        observed_at=datetime(
                            2026, 7, 17, 8, tzinfo=UTC
                        ),
                    ),
                ),
            )
            new = _write_batch(
                root,
                "new-01",
                (
                    _schedule_release(
                        source_id="BLS_OFFICIAL",
                        family="PPI",
                        event_id="BLS:PPI-01",
                        scheduled_at=datetime(
                            2026, 8, 13, 13, 30, tzinfo=UTC
                        ),
                        observed_at=datetime(
                            2026, 8, 1, 8, tzinfo=UTC
                        ),
                    ),
                ),
            )

            releases, provenance = load_effective_event_schedule(
                schedule_batches=(old, new),
                known_at=datetime(2026, 8, 2, tzinfo=UTC),
            )

            self.assertEqual(
                releases[0].scheduled_at,
                datetime(2026, 8, 13, 13, 30, tzinfo=UTC),
            )
            self.assertEqual(len(provenance), 2)

    def test_rejects_schedule_snapshot_not_known_at_classification_time(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            future = _write_batch(
                root,
                "future-01",
                (
                    _schedule_release(
                        source_id="BLS_OFFICIAL",
                        family="CPI",
                        event_id="BLS:CPI-FUTURE",
                        scheduled_at=datetime(
                            2026, 8, 12, 12, 30, tzinfo=UTC
                        ),
                        observed_at=datetime(
                            2026, 7, 20, 12, tzinfo=UTC
                        ),
                    ),
                ),
            )

            with self.assertRaisesRegex(
                EventRegimeContextError,
                "not known",
            ):
                evaluate_event_regime(
                    schedule_batches=(future,),
                    at=datetime(2026, 7, 19, 12, tzinfo=UTC),
                )

    def test_cancelled_event_is_not_a_lockout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            batch = _write_batch(
                root,
                "cancelled-01",
                (
                    _schedule_release(
                        source_id="BLS_OFFICIAL",
                        family="EMPLOYMENT_SITUATION",
                        event_id="BLS:JOBS-CANCELLED",
                        scheduled_at=datetime(
                            2026, 8, 7, 12, 30, tzinfo=UTC
                        ),
                        observed_at=datetime(
                            2026, 7, 17, 8, tzinfo=UTC
                        ),
                        state=MacroReleaseState.CANCELLED,
                    ),
                ),
            )

            report = evaluate_event_regime(
                schedule_batches=(batch,),
                at=datetime(2026, 8, 7, 12, 30, tzinfo=UTC),
            )

            self.assertEqual(report["context"]["regime"], "NORMAL")
            self.assertFalse(report["context"]["blocks_new_entries"])
            self.assertEqual(report["cancelled_schedule_rows"], 1)

    def test_fake_provider_batch_cannot_authorize_context(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            batch = _write_batch(
                root,
                "fake-01",
                (
                    _schedule_release(
                        source_id="BLS_OFFICIAL",
                        family="CPI",
                        event_id="BLS:CPI-FAKE",
                        scheduled_at=datetime(
                            2026, 8, 12, 12, 30, tzinfo=UTC
                        ),
                        observed_at=datetime(
                            2026, 7, 17, 8, tzinfo=UTC
                        ),
                    ),
                ),
                real_provider_connected=False,
            )

            with self.assertRaisesRegex(
                EventRegimeContextError,
                "real-provider",
            ):
                evaluate_event_regime(
                    schedule_batches=(batch,),
                    at=datetime(2026, 8, 12, 12, 30, tzinfo=UTC),
                )


def _schedule_release(
    *,
    source_id: str,
    family: str,
    event_id: str,
    scheduled_at: datetime,
    observed_at: datetime,
    state: MacroReleaseState = MacroReleaseState.SCHEDULED,
) -> tuple[MacroRelease, RawEventMessage]:
    provider = "BLS" if source_id == "BLS_OFFICIAL" else "Federal Reserve"
    source_url = (
        "https://www.bls.gov/schedule/news_release/bls.ics"
        if source_id == "BLS_OFFICIAL"
        else "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
    )
    payload = f"{event_id}|{scheduled_at.isoformat()}".encode("utf-8")
    message = RawEventMessage(
        provider=provider,
        source_id=source_id,
        source_message_id=f"{event_id}-message",
        source_url=source_url,
        content_type="text/calendar",
        payload=payload,
        system_received_at=observed_at,
        retention=PayloadRetention.METADATA_ONLY,
    )
    unit = (
        "SCHEDULE_ONLY"
        if source_id == "BLS_OFFICIAL"
        else "TENTATIVE_STANDARD_1400_ET"
    )
    release = MacroRelease(
        event_id=event_id,
        provider=provider,
        source_id=source_id,
        source_message_id=message.source_message_id,
        event_name=family,
        event_family=family,
        country="US",
        unit=unit,
        period="SCHEDULE_TEST",
        state=state,
        scheduled_at=scheduled_at,
        schedule_observed_at=observed_at,
        source_published_at=None,
        system_received_at=observed_at,
        processed_at=observed_at,
        actual_first_release=None,
        consensus_as_known=None,
        consensus_provider=None,
        consensus_observed_at=None,
        previous_as_known=None,
        revised_previous=None,
        official_change_from_previous=None,
        consensus_surprise_normalized=None,
        source_url=source_url,
        source_payload_sha256=message.payload_sha256,
        revision_id=f"schedule-{event_id}-{scheduled_at.isoformat()}",
    )
    return release, message


def _write_batch(
    root: Path,
    collection_id: str,
    rows: tuple[tuple[MacroRelease, RawEventMessage], ...],
    *,
    real_provider_connected: bool = True,
) -> Path:
    manifest = write_macro_release_batch(
        output_root=root / "schedules",
        collection_id=collection_id,
        request={
            "real_provider_connected": real_provider_connected,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "pnl_calculated": False,
            "orders_enabled": False,
        },
        messages=(message for _, message in rows),
        releases=(release for release, _ in rows),
    )
    return manifest.parent
