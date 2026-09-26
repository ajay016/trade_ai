from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from trading_app.p2.market_bar_extension import collect, summarize, OUTPUT

DTYPE = [('time', '<i8'), ('open', '<f8'), ('high', '<f8'), ('low', '<f8'),
         ('close', '<f8'), ('tick_volume', '<u8'), ('spread', '<i4'), ('real_volume', '<u8')]
NOW = datetime(2026, 9, 27, tzinfo=UTC)


class Fake:
    def __init__(self, rows): self.rows, self.closed, self.calls = rows, False, 0
    def initialize(self): pass
    def specification(self): return {}
    def read_bars(self, start, end): self.calls += 1; return self.rows
    def close(self): self.closed = True


class BarExtensionTests(unittest.TestCase):
    def rows(self):
        return np.array([(int((NOW-timedelta(minutes=2)).timestamp()), 4000, 4002, 3998, 4001, 10, 20, 0)], dtype=DTYPE)

    def test_save_has_provenance_and_receipt_separate_from_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Fake(self.rows()); root = Path(directory)
            result = collect(root, source, now=NOW)
            self.assertEqual(result['state'], 'SAVED_UNVALIDATED')
            self.assertFalse(result['training_ready'])
            self.assertTrue(source.closed)
            self.assertEqual(source.calls, 1)
            self.assertEqual(result['orders_sent'], 0)
            self.assertIn('received_at', result)
            with np.load(root / OUTPUT / 'bars.npz', allow_pickle=False) as saved:
                np.testing.assert_equal(saved['bars'], self.rows())
            with self.assertRaisesRegex(ValueError, 'ALREADY_ATTEMPTED'):
                collect(root, source, now=NOW)

    def test_missing_result_is_failure_not_empty_success(self):
        with tempfile.TemporaryDirectory() as directory:
            result = collect(Path(directory), Fake(None), now=NOW)
            self.assertEqual(result['state'], 'FAILED')
            self.assertEqual(result['error'], 'P2_M1_EXTENSION_QUERY_FAILED')

    def test_empty_history_not_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            result = collect(Path(directory), Fake(np.array([], dtype=DTYPE)), now=NOW)
            self.assertEqual(result['state'], 'NO_ROWS_RETURNED')
            self.assertIsNone(result['quality']['first_raw_epoch'])

    def test_schema_rejected(self):
        with self.assertRaisesRegex(ValueError, 'SCHEMA_OR_BOUND'):
            summarize(np.array([1]), NOW-timedelta(days=1), NOW)

    def test_bad_geometry_duplicates_and_range_are_measured(self):
        rows = np.repeat(self.rows(), 2)
        rows['low'][0] = 5000
        result = summarize(rows, NOW, NOW+timedelta(days=1))
        self.assertEqual(result['invalid_rows'], 1)
        self.assertEqual(result['duplicate_or_regressing_times'], 1)
        self.assertEqual(result['out_of_requested_range'], 2)

    def test_failure_does_not_expose_exception_content(self):
        class Broken(Fake):
            def initialize(self): raise ValueError('SECRET_ACCOUNT')
        with tempfile.TemporaryDirectory() as directory:
            source = Broken(None)
            result = collect(Path(directory), source, now=NOW)
            self.assertNotIn('SECRET', json.dumps(result))
            self.assertTrue(source.closed)

    def test_explicit_retry_preserves_dates_and_error_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = collect(root, Fake(None), now=NOW)
            second = collect(root, Fake(self.rows()), now=NOW+timedelta(days=1), retry_failed=True)
            self.assertEqual(first['requested_from'], second['requested_from'])
            self.assertEqual(first['requested_until_exclusive'], second['requested_until_exclusive'])
            self.assertEqual(len(second['failed_attempts']), 1)
            with self.assertRaisesRegex(ValueError, 'ALREADY_ATTEMPTED'):
                collect(root, Fake(self.rows()), retry_failed=True)


if __name__ == '__main__': unittest.main()
