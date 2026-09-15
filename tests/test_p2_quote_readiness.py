from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase

from trading_app.p2.shadow.quote_capture import capture
from trading_app.p2.shadow.quote_readiness import inspect_readiness
from trading_app.services.p2_capture_selftest import FakeClock, FakeQuoteSource


class QuoteReadinessTests(TestCase):
    def collect(self, transform=lambda sample: sample):
        temp = TemporaryDirectory(); self.addCleanup(temp.cleanup)
        root = Path(temp.name); clock = FakeClock(); source = FakeQuoteSource(clock)
        poll = source.poll
        source.poll = lambda: transform(poll())
        result = capture(source, root, seconds=4, interval=1, stop=Event(),
                         clock=clock.now, monotonic=lambda: clock.seconds, sleep=clock.sleep)
        directory = root/result['run_id']
        before = (directory/'capture.jsonl').read_bytes()
        report = inspect_readiness(directory)
        self.assertEqual((directory/'capture.jsonl').read_bytes(), before)
        return report

    def test_clean_advancing_window_is_not_claimed_current_or_telegram_ready(self):
        report = self.collect()
        self.assertEqual(report['status'], 'P2_CAPTURE_WINDOW_READY')
        self.assertEqual(report['connection_counts'], {'UNKNOWN': 4})
        self.assertEqual(report['distinct_quotes'], 3)
        self.assertFalse(report['telegram_coverage_verified'])
        self.assertFalse(report['shadow_settings_verified'])
        self.assertIn('NOT_CURRENT_CONNECTION', report['scope'])

    def test_stale_age_includes_rejected_samples_without_inventing_connection(self):
        def stale(sample):
            sample['event_at'] = (FakeClock().now()-timedelta(seconds=600)).isoformat()
            return sample | {'quality': 'STALE_QUOTE'}
        report = self.collect(stale)
        self.assertEqual(report['quality_counts'], {'STALE_QUOTE': 4})
        self.assertEqual(report['source_age_seconds_min'], 600)
        self.assertEqual(report['source_age_seconds_max'], 603)
        self.assertFalse(report['quotes_exported'])
        self.assertIn('STALE_QUOTE', report['reasons'])

    def test_repeated_recent_snapshot_does_not_prove_feed_advancement(self):
        report = self.collect(lambda sample: sample | {'event_at': FakeClock().now().isoformat()})
        self.assertTrue(report['quotes_exported'])
        self.assertIn('SOURCE_ADVANCEMENT_NOT_ESTABLISHED', report['reasons'])
        self.assertEqual(report['status'], 'P2_CAPTURE_WINDOW_REQUIRES_REVIEW')
