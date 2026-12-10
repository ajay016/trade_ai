"""Tests for exact-event, bounded prospective FOMC statement collection."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_releases import load_macro_release_batch
from trading_app.event_data.fomc import FomcEventError
from trading_app.services.fomc_event_collect import (
    collect_fomc_schedule,
    collect_fomc_statement_feed,
)
from trading_app.services.prospective_fomc_statement_collect import (
    collect_prospective_fomc_statement,
    fomc_statement_status,
    prepare_fomc_statement_window,
)


class _MutableClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def __call__(self) -> datetime:
        return self.value

    def sleep(self, seconds: float) -> None:
        self.value += timedelta(seconds=seconds)


class ProspectiveFomcStatementCollectorTests(TestCase):
    def test_status_hash_verifies_inputs_without_network(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule, baseline = _write_inputs(root)

            status = fomc_statement_status(
                schedule_batch=schedule,
                baseline_feed_batch=baseline,
                event_id=_TARGET_EVENT_ID,
                now=datetime(2026, 7, 19, 12, tzinfo=UTC),
            )

            self.assertEqual(status["state"], "WAITING")
            self.assertEqual(status["opens_at"], "2026-07-29T17:55:00+00:00")
            self.assertEqual(status["closes_at"], "2026-07-29T18:15:00+00:00")
            self.assertTrue(status["baseline_target_absent"])
            self.assertFalse(status["network_called"])
            self.assertFalse(status["ml_training_performed"])
            self.assertFalse(status["orders_enabled"])

    def test_refuses_outside_window_without_network_or_artifact(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule, baseline = _write_inputs(root)
            calls: list[str] = []

            def transport(url: str, _timeout: float) -> bytes:
                calls.append(url)
                return _rss_xml(include_target=True)

            for collection_id, current, error in (
                (
                    "early-01",
                    datetime(2026, 7, 29, 17, 54, 59, tzinfo=UTC),
                    "has not opened",
                ),
                (
                    "late-01",
                    datetime(2026, 7, 29, 18, 15, 1, tzinfo=UTC),
                    "expired",
                ),
            ):
                with self.subTest(collection_id=collection_id):
                    with self.assertRaisesRegex(FomcEventError, error):
                        collect_prospective_fomc_statement(
                            schedule_batch=schedule,
                            baseline_feed_batch=baseline,
                            event_id=_TARGET_EVENT_ID,
                            collection_id=collection_id,
                            output_root=root / "prospective",
                            transport=transport,
                            clock=lambda value=current: value,
                        )

            self.assertEqual(calls, [])
            self.assertFalse((root / "prospective").exists())

    def test_retries_old_feed_then_writes_only_exact_statement(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule, baseline = _write_inputs(root)
            responses = [_rss_xml(), _rss_xml(include_target=True)]
            clock = _MutableClock(
                datetime(2026, 7, 29, 18, 0, 1, tzinfo=UTC)
            )

            def transport(_url: str, _timeout: float) -> bytes:
                return responses.pop(0)

            manifest_path = collect_prospective_fomc_statement(
                schedule_batch=schedule,
                baseline_feed_batch=baseline,
                event_id=_TARGET_EVENT_ID,
                collection_id="fomc-target-01",
                output_root=root / "prospective",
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
            report = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(
                    encoding="utf-8"
                )
            )
            quality = report["collector_quality"]

            self.assertEqual(len(raw), 2)
            self.assertEqual(len(releases), 1)
            self.assertEqual(releases[0].event_id, _TARGET_EVENT_ID)
            self.assertEqual(
                releases[0].source_published_at,
                datetime(2026, 7, 29, 18, tzinfo=UTC),
            )
            self.assertEqual(
                releases[0].system_received_at,
                datetime(2026, 7, 29, 18, 0, 2, tzinfo=UTC),
            )
            self.assertEqual(quality["network_attempt_count"], 2)
            self.assertEqual(quality["target_missing_count"], 1)
            self.assertTrue(quality["baseline_target_absent"])
            self.assertIn(
                "NOT_PROVIDER_FIRST_APPEARANCE_GUARANTEE",
                request["arrival_claim"],
            )
            self.assertTrue(manifest["real_provider_connected"])
            self.assertFalse(manifest["prospective_outcomes_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])

    def test_target_already_in_baseline_blocks_collection(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule, _ = _write_inputs(root)
            baseline = collect_fomc_statement_feed(
                collection_id="baseline-with-target",
                output_root=root / "feeds",
                transport=lambda _url, _timeout: _rss_xml(
                    include_target=True
                ),
                clock=lambda: datetime(2026, 7, 29, 18, 1, tzinfo=UTC),
            ).parent
            calls: list[str] = []

            with self.assertRaisesRegex(FomcEventError, "already exists"):
                collect_prospective_fomc_statement(
                    schedule_batch=schedule,
                    baseline_feed_batch=baseline,
                    event_id=_TARGET_EVENT_ID,
                    collection_id="blocked-01",
                    output_root=root / "prospective",
                    transport=lambda url, _timeout: calls.append(url) or b"",
                    clock=lambda: datetime(
                        2026, 7, 29, 18, 0, 1, tzinfo=UTC
                    ),
                )

            self.assertEqual(calls, [])

    def test_missing_target_until_deadline_writes_no_partial_artifact(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule, baseline = _write_inputs(root)
            clock = _MutableClock(
                datetime(2026, 7, 29, 17, 59, 59, tzinfo=UTC)
            )

            with self.assertRaisesRegex(FomcEventError, "without the exact"):
                collect_prospective_fomc_statement(
                    schedule_batch=schedule,
                    baseline_feed_batch=baseline,
                    event_id=_TARGET_EVENT_ID,
                    collection_id="missing-01",
                    output_root=root / "prospective",
                    post_window_seconds=1,
                    poll_interval_seconds=1,
                    transport=lambda _url, _timeout: _rss_xml(),
                    clock=clock,
                    sleep=clock.sleep,
                )

            self.assertFalse(
                (root / "prospective" / "missing-01").exists()
            )

    def test_rejects_baseline_captured_after_window_opened(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule, _ = _write_inputs(root)
            late_baseline = collect_fomc_statement_feed(
                collection_id="late-baseline",
                output_root=root / "feeds",
                transport=lambda _url, _timeout: _rss_xml(),
                clock=lambda: datetime(2026, 7, 29, 17, 56, tzinfo=UTC),
            ).parent

            with self.assertRaisesRegex(FomcEventError, "before.*opens"):
                prepare_fomc_statement_window(
                    schedule_batch=schedule,
                    baseline_feed_batch=late_baseline,
                    event_id=_TARGET_EVENT_ID,
                )


_TARGET_EVENT_ID = "FED:FOMC:20260729:STATEMENT"


def _write_inputs(root: Path) -> tuple[Path, Path]:
    received = datetime(2026, 7, 19, 8, tzinfo=UTC)
    schedule = collect_fomc_schedule(
        collection_id="schedule-01",
        output_root=root / "schedules",
        transport=lambda _url, _timeout: _calendar_html(),
        clock=lambda: received,
    ).parent
    baseline = collect_fomc_statement_feed(
        collection_id="baseline-01",
        output_root=root / "feeds",
        transport=lambda _url, _timeout: _rss_xml(),
        clock=lambda: received,
    ).parent
    return schedule, baseline


def _calendar_html() -> bytes:
    return b"""
    <html><body>
      <h4><a id="2026">2026 FOMC Meetings</a></h4>
      <section>
        <div class="row fomc-meeting">
          <div class="fomc-meeting__month"><strong>June</strong></div>
          <div class="fomc-meeting__date">16-17</div>
        </div>
        <div class="row fomc-meeting">
          <div class="fomc-meeting__month"><strong>July</strong></div>
          <div class="fomc-meeting__date">28-29</div>
        </div>
      </section>
    </body></html>
    """


def _rss_xml(*, include_target: bool = False) -> bytes:
    target = """
      <item>
        <title>Federal Reserve issues FOMC statement</title>
        <link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260729a.htm</link>
        <guid>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260729a.htm</guid>
        <description>Federal Reserve issues FOMC statement</description>
        <category>Monetary Policy</category>
        <pubDate>Wed, 29 Jul 2026 18:00:00 GMT</pubDate>
      </item>
    """ if include_target else ""
    return f"""<?xml version="1.0" encoding="utf-8"?>
    <rss version="2.0"><channel>
      <title>FRB: Press Release - Monetary Policy</title>
      {target}
      <item>
        <title>Federal Reserve issues FOMC statement</title>
        <link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260617a.htm</link>
        <guid>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260617a.htm</guid>
        <description>Federal Reserve issues FOMC statement</description>
        <category>Monetary Policy</category>
        <pubDate>Wed, 17 Jun 2026 18:00:00 GMT</pubDate>
      </item>
    </channel></rss>
    """.encode("utf-8")
