"""Tests for Federal Reserve FOMC schedule and statement metadata."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.macro_releases import load_macro_release_batch
from trading_app.event_data.fomc import (
    FOMC_CALENDAR_URL,
    FomcCalendarAdapter,
    FomcCalendarGateway,
    FomcEventError,
    FomcMonetaryPolicyRssGateway,
    FomcStatementRssAdapter,
)
from trading_app.services.fomc_event_collect import (
    collect_fomc_schedule,
    collect_fomc_statement_feed,
)


class FomcEventTests(TestCase):
    def test_gateways_own_arrival_and_retain_metadata_only(self) -> None:
        received = datetime(2026, 7, 19, 8, tzinfo=UTC)
        calls: list[tuple[str, float]] = []

        def transport(url: str, timeout: float) -> bytes:
            calls.append((url, timeout))
            return _calendar_html()

        message = FomcCalendarGateway(
            transport=transport,
            clock=lambda: received,
            timeout_seconds=7,
        ).collect()[0]

        self.assertEqual(message.system_received_at, received)
        self.assertEqual(message.source_url, FOMC_CALENDAR_URL)
        self.assertEqual(message.retention.value, "METADATA_ONLY")
        self.assertFalse(message.to_storage_dict()["payload_stored"])
        self.assertEqual(calls, [(FOMC_CALENDAR_URL, 7)])

    def test_calendar_parses_regular_meetings_and_marks_time_tentative(self) -> None:
        received = datetime(2026, 7, 19, 8, tzinfo=UTC)
        message = FomcCalendarGateway(
            transport=lambda _url, _timeout: _calendar_html(),
            clock=lambda: received,
        ).collect()[0]

        parsed = FomcCalendarAdapter().parse_with_quality(
            message,
            processed_at=received,
        )

        self.assertEqual(parsed.meeting_count, 4)
        self.assertEqual(parsed.sep_meeting_count, 2)
        self.assertEqual(parsed.notation_vote_count, 1)
        self.assertEqual(parsed.statement_link_count, 1)
        meetings = {item.event_id: item for item in parsed.releases}
        july = meetings["FED:FOMC:20260729:STATEMENT"]
        cross_month = meetings["FED:FOMC:20240501:STATEMENT"]
        self.assertEqual(july.scheduled_at.hour, 18)  # 14:00 EDT
        self.assertEqual(july.unit, "TENTATIVE_STANDARD_1400_ET")
        self.assertEqual(
            cross_month.period,
            "MEETING_2024-04-30_2024-05-01",
        )
        self.assertIsNone(july.actual_first_release)
        self.assertIsNone(july.consensus_as_known)
        self.assertIn(
            "FED:FOMC:20260617:STATEMENT",
            parsed.statement_links,
        )

    def test_calendar_rejects_conflicting_duplicate_meeting(self) -> None:
        received = datetime(2026, 7, 19, 8, tzinfo=UTC)
        payload = _calendar_html().replace(
            b"</section>",
            _meeting("July", "27-29").encode("utf-8") + b"</section>",
            1,
        )
        message = FomcCalendarGateway(
            transport=lambda _url, _timeout: payload,
            clock=lambda: received,
        ).collect()[0]

        with self.assertRaisesRegex(FomcEventError, "conflicting duplicate"):
            FomcCalendarAdapter().parse_many(
                message,
                processed_at=received,
            )

    def test_rss_selects_only_statement_metadata_and_preserves_pubdate(self) -> None:
        received = datetime(2026, 7, 19, 8, tzinfo=UTC)
        message = FomcMonetaryPolicyRssGateway(
            transport=lambda _url, _timeout: _rss_xml(),
            clock=lambda: received,
        ).collect()[0]

        parsed = FomcStatementRssAdapter().parse_with_quality(
            message,
            processed_at=received,
        )

        self.assertEqual(parsed.total_item_count, 3)
        self.assertEqual(parsed.statement_item_count, 1)
        self.assertEqual(parsed.ignored_item_count, 2)
        release = parsed.releases[0]
        self.assertEqual(release.event_id, "FED:FOMC:20260617:STATEMENT")
        self.assertEqual(
            release.source_published_at,
            datetime(2026, 6, 17, 18, tzinfo=UTC),
        )
        self.assertEqual(release.system_received_at, received)
        self.assertEqual(release.unit, "STATEMENT_METADATA_ONLY")
        self.assertIsNone(release.actual_first_release)
        self.assertIsNone(release.consensus_as_known)

    def test_rss_rejects_wrong_host_and_future_publication(self) -> None:
        received = datetime(2026, 6, 17, 17, 59, tzinfo=UTC)
        for payload, error in (
            (
                _rss_xml().replace(
                    b"https://www.federalreserve.gov/newsevents/pressreleases/"
                    b"monetary20260617a.htm",
                    b"https://example.test/newsevents/pressreleases/"
                    b"monetary20260617a.htm",
                ),
                "official HTTPS",
            ),
            (_rss_xml(), "cannot follow local receipt"),
        ):
            with self.subTest(error=error):
                message = FomcMonetaryPolicyRssGateway(
                    transport=lambda _url, _timeout, body=payload: body,
                    clock=lambda: received,
                ).collect()[0]
                with self.assertRaisesRegex(FomcEventError, error):
                    FomcStatementRssAdapter().parse_many(
                        message,
                        processed_at=received,
                    )

    def test_services_write_immutable_nontrading_batches(self) -> None:
        received = datetime(2026, 7, 19, 8, tzinfo=UTC)
        with TemporaryDirectory() as name:
            root = Path(name)
            schedule_manifest = collect_fomc_schedule(
                collection_id="fomc-schedule-01",
                output_root=root / "schedules",
                transport=lambda _url, _timeout: _calendar_html(),
                clock=lambda: received,
            )
            feed_manifest = collect_fomc_statement_feed(
                collection_id="fomc-feed-01",
                output_root=root / "feeds",
                transport=lambda _url, _timeout: _rss_xml(),
                clock=lambda: received,
            )

            for manifest_path, expected_rows in (
                (schedule_manifest, 4),
                (feed_manifest, 1),
            ):
                raw, releases, manifest = load_macro_release_batch(
                    manifest_path.parent
                )
                request = json.loads(
                    (manifest_path.parent / "request.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(len(raw), 1)
                self.assertEqual(len(releases), expected_rows)
                self.assertTrue(manifest["real_provider_connected"])
                self.assertFalse(manifest["ml_training_performed"])
                self.assertFalse(manifest["orders_enabled"])
                self.assertFalse(request["statement_text_extracted"])
                self.assertFalse(request["direction_or_sentiment_inferred"])

            with self.assertRaises(FileExistsError):
                collect_fomc_schedule(
                    collection_id="fomc-schedule-01",
                    output_root=root / "schedules",
                    transport=lambda _url, _timeout: _calendar_html(),
                    clock=lambda: received,
                )


def _calendar_html() -> bytes:
    return (
        """
        <html><body>
        <h4><a id="2026">2026 FOMC Meetings</a></h4>
        <section>
        """
        + _meeting(
            "June",
            "16-17*",
            statement_href=(
                "/newsevents/pressreleases/monetary20260617a.htm"
            ),
        )
        + _meeting("July", "28-29")
        + _meeting("September", "15-16*")
        + _meeting("August", "22 (notation vote)")
        + """
        </section>
        <h4><a id="2024">2024 FOMC Meetings</a></h4>
        <section>
        """
        + _meeting("Apr/May", "30-1")
        + """
        </section>
        </body></html>
        """
    ).encode("utf-8")


def _meeting(
    month: str,
    dates: str,
    *,
    statement_href: str | None = None,
) -> str:
    statement = (
        f'<a href="{statement_href}">HTML</a>'
        if statement_href is not None
        else ""
    )
    return f"""
    <div class="row fomc-meeting">
      <div class="fomc-meeting__month"><strong>{month}</strong></div>
      <div class="fomc-meeting__date">{dates}</div>
      <div><strong>Statement:</strong>{statement}</div>
    </div>
    """


def _rss_xml() -> bytes:
    return b"""<?xml version="1.0" encoding="utf-8"?>
    <rss version="2.0"><channel>
      <title>FRB: Press Release - Monetary Policy</title>
      <item>
        <title>Federal Reserve issues FOMC statement</title>
        <link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260617a.htm</link>
        <guid>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260617a.htm</guid>
        <description>Federal Reserve issues FOMC statement</description>
        <category>Monetary Policy</category>
        <pubDate>Wed, 17 Jun 2026 18:00:00 GMT</pubDate>
      </item>
      <item>
        <title>Federal Reserve Board and Federal Open Market Committee release economic projections from the June meeting</title>
        <link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260617b.htm</link>
        <guid>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260617b.htm</guid>
        <description>Projection materials</description>
        <category>Monetary Policy</category>
        <pubDate>Wed, 17 Jun 2026 18:00:00 GMT</pubDate>
      </item>
      <item>
        <title>Minutes of the Federal Open Market Committee, April 28-29, 2026</title>
        <link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260520a.htm</link>
        <guid>https://www.federalreserve.gov/newsevents/pressreleases/monetary20260520a.htm</guid>
        <description>Minutes</description>
        <category>Monetary Policy</category>
        <pubDate>Wed, 20 May 2026 18:00:00 GMT</pubDate>
      </item>
    </channel></rss>
    """
