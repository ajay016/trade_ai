from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import test_p2_exness as fixtures
from trading_app.p2.shadow.exness_history import read_batch, summarize, write_batch, load_batch
from trading_app.p2.shadow.quote_capture import LocalMT5Source
from trading_app.services.p2_exness_check import inspect_terminal


class ExnessHistoryTests(TestCase):
    def setUp(self):
        fixture = fixtures.ExnessTests(); fixture.setUp()
        self.clock, self.module, self.settings = fixture.clock, fixture.module, fixture.settings
        self.source = LocalMT5Source(self.settings, module=self.module, clock=self.clock.now)
        self.start = self.clock.now()-timedelta(days=1)

    def test_batch_is_historical_with_actual_receipt_and_verified_roundtrip(self):
        page = read_batch(self.source, self.start)
        self.assertEqual(page['received_at'], self.clock.now().isoformat())
        self.assertNotEqual(page['rows'][0]['event_at'], page['received_at'])
        self.assertEqual(page['broker_symbol'], 'XAUUSDm')
        self.assertEqual(page['provenance'], 'HISTORICAL_BACKFILL')
        with TemporaryDirectory() as temp:
            path = Path(temp)/'batch.json'; write_batch(path, page)
            self.assertEqual(load_batch(path), page)
            path.write_text(path.read_text().replace('3000', '9999'))
            with self.assertRaisesRegex(ValueError, 'HASH_MISMATCH'): load_batch(path)

    def test_later_available_date_does_not_claim_requested_day_coverage(self):
        page = read_batch(self.source, self.start)
        page['rows'][0]['event_at'] = (self.start+timedelta(hours=4)).isoformat()
        result = summarize(page)
        self.assertEqual(result['rows_in_probe_minute'], 0)
        self.assertFalse(result['continuous_coverage_verified'])

    def test_invalid_bounds_before_native_call(self):
        for count in (0, 20001, True):
            with self.assertRaisesRegex(ValueError, 'BOUNDS'): read_batch(self.source, self.start, count)
        with self.assertRaisesRegex(ValueError, 'FUTURE'): read_batch(self.source, self.clock.now())
        self.assertEqual(self.module.history_calls, [])

    def test_request_failure_and_oversized_return_are_not_success(self):
        self.module.copy_ticks_from = lambda *args:None
        with self.assertRaisesRegex(ValueError, 'REQUEST_FAILED'): read_batch(self.source, self.start)
        self.module.copy_ticks_from = lambda *args:[None, None]
        with self.assertRaisesRegex(ValueError, 'PAGE_LIMIT'): read_batch(self.source, self.start, 1)

    def test_conflicting_ticks_and_invalid_prices_stay_visible(self):
        page = read_batch(self.source, self.start)
        other = deepcopy(page['rows'][0]); other['bid'] = '3002'; page['rows'].append(other)
        result = summarize(page)
        self.assertIn('CONFLICTING_SAME_TIMESTAMP', result['issues'])
        self.assertIn('INVALID_QUOTE_OR_CHRONOLOGY', result['issues'])
        self.assertEqual(result['rows_returned'], 2)

    def test_saved_count_probe_reports_exact_returned_range(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)/'data/p2/market/exness_probes/test'
            directory.mkdir(parents=True)
            result = inspect_terminal(self.module, self.settings, clock=self.clock.now,
                                      history_days=(1,), history_dir=directory)
            self.assertEqual(result['status'], 'P2_EXNESS_CHECK_OK')
            probe = result['history_probes'][0]
            self.assertIsNone(probe['end_utc'])
            self.assertEqual(probe['rows_in_probe_minute'], 1)
            self.assertFalse(probe['continuous_coverage_verified'])
            self.assertEqual(len(load_batch(directory/'d01.json')['rows']), 1)

    def test_invalid_probe_selection_never_connects(self):
        self.module.initialize = lambda **kwargs:self.fail('must not connect')
        for days in ((-1,), (1,1), (1,2,3,4)):
            result = inspect_terminal(self.module, self.settings, history_days=days)
            self.assertEqual(result['error'], 'P2_HISTORY_PROBE_BOUNDS')
