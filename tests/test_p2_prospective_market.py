from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from trading_app.p2 import prospective_market as m
from trading_app.services.p2_prospective_market import bounded_read, failure_summary, failure_code, main

BARS = [('time', '<i8'), ('open', '<f8'), ('high', '<f8'), ('low', '<f8'),
        ('close', '<f8'), ('tick_volume', '<u8'), ('spread', '<i4'), ('real_volume', '<u8')]
TICKS = [('time_msc', '<i8'), ('bid', '<f8'), ('ask', '<f8')]
NOW = datetime(2026, 10, 4, tzinfo=UTC)


class Fake:
    def __init__(self): self.calls = []; self.closed = False; self.started = False; self.identity = 'fake'
    def initialize(self): self.started = True
    def market_identity(self): return dict(broker='FAKE', symbol='XAUUSD', server_sha256=self.identity)
    def read(self, start, end):
        self.calls.append((start, end))
        return np.array([(i, 4000., 4000.2) for i in range(int(start.timestamp()*1000), int(end.timestamp()*1000), 1000)], dtype=TICKS)
    def read_bars(self, start, end):
        return np.array([(i, 4000., 4001., 3999., 4000., 1, 20, 0)
            for i in range(int(start.timestamp()), int(end.timestamp()), 60)], dtype=BARS)
    def close(self): self.closed = True


class ProspectiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.first = m.register(self.root, now=NOW)
        self.start = datetime.fromisoformat(self.first['next_from'])
        self.now = self.start + timedelta(minutes=11)

    def collect(self, source=None, **kwargs):
        return m.collect(self.root, source or Fake(), now=self.now, receipt_clock=lambda: self.now, **kwargs)

    def test_registration_is_future_and_idempotent(self):
        self.assertGreater(self.start, NOW)
        again = m.register(self.root, now=NOW+timedelta(days=3))
        self.assertEqual(again, self.first)

    def test_future_page_does_not_connect(self):
        source = Fake(); result = m.collect(self.root, source, now=NOW)
        self.assertEqual(result['state'], 'WAITING_FOR_CLOSED_PAGE'); self.assertFalse(source.started)

    def test_collect_resume_and_receipts(self):
        a = Fake(); one = self.collect(a, max_pages=1)
        self.assertTrue(a.closed); self.assertEqual(one['rows'], 300)
        self.assertEqual(one['pages'][0]['coverage'], 'CONTIGUOUS_OBSERVED_PAGE')
        self.assertEqual(one['pages'][0]['ticks_received_at'], self.now.isoformat())
        b = Fake(); two = self.collect(b, max_pages=1)
        self.assertEqual(two['rows'], 600); self.assertEqual(b.calls[0][0], a.calls[0][1])
        self.assertFalse(two['training_ready']); self.assertEqual(m.inspect(self.root), two)
        with np.load(self.root / m.OUTPUT / 'p00000.npz', allow_pickle=False) as archive:
            self.assertEqual(len(archive['ticks']), 300); self.assertEqual(len(archive['bars']), 185)

    def test_empty_quotes_not_complete(self):
        source = Fake(); source.read = lambda a,b: np.array([], dtype=TICKS)
        result = self.collect(source, max_pages=1)
        self.assertEqual(result['pages'][0]['coverage'], 'INCOMPLETE_OR_NO_QUOTES')

    def test_bad_quotes_and_missing_bars_preserved_flagged(self):
        source = Fake(); original = source.read
        def bad(a,b):
            rows = original(a,b)[::10]; rows['ask'][0] = 3999.; return rows
        source.read = bad; source.read_bars = lambda a,b: np.array([], dtype=BARS)
        result = self.collect(source, max_pages=1)
        p = result['pages'][0]
        self.assertEqual(p['coverage'], 'INCOMPLETE_OR_NO_QUOTES')
        self.assertEqual(p['quality']['invalid_price_rows'], 1)
        self.assertGreater(p['quality']['gaps_over_5_seconds'], 0)

    def test_failed_query_retries_same_cursor_without_secret(self):
        source = Fake()
        def broken(a,b): raise RuntimeError('secret-test-value')
        source.read = broken
        result = self.collect(source)
        self.assertEqual(result['next_from'], self.first['next_from'])
        self.assertNotIn('secret-test-value', json.dumps(result))
        self.assertEqual(result['last_error'], 'P2_PROSPECTIVE_READ_FAILED')
        retried = self.collect(max_pages=1)
        self.assertEqual(retried['rows'], 300); self.assertIsNone(retried['last_error'])

    def test_source_switch_refused(self):
        self.collect(max_pages=1); other = Fake(); other.identity = 'changed'
        result = self.collect(other, max_pages=1)
        self.assertEqual(result['last_error'], 'P2_PROSPECTIVE_BROKER_CHANGED')
        self.assertFalse(other.calls)

    def test_tamper_plan_or_page_refused(self):
        self.collect(max_pages=1); page = self.root / m.OUTPUT / 'p00000.npz'
        page.write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'PAGE_CHANGED'): m.inspect(self.root)
        plan = self.root / m.OUTPUT / 'plan.json'; plan.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'PLAN_CHANGED'): m.inspect(self.root)

    def test_orphan_uncommitted_page_replaced(self):
        (self.root / m.OUTPUT / 'p00000.npz').write_bytes(b'orphan')
        result = self.collect(max_pages=1)
        self.assertEqual(m.inspect(self.root), result)

    def test_budget_stops_before_commit(self):
        with patch.object(m, 'MAX_ROWS', 1):
            result = self.collect(max_pages=1)
        self.assertEqual(result['state'], 'BUDGET_REACHED'); self.assertFalse(result['pages'])

    def test_backwards_receipt_clock_refused(self):
        result = m.collect(self.root, Fake(), now=self.now, receipt_clock=lambda: NOW)
        self.assertEqual(result['last_error'], 'P2_PROSPECTIVE_RECEIPT_CLOCK_INVALID')
        self.assertFalse(result['pages'])

    def test_page_bound(self):
        with self.assertRaisesRegex(ValueError, 'PAGE_BUDGET'): self.collect(max_pages=13)

    def test_worker_timeout_preserves_cursor_and_records_cause(self):
        class Process:
            exitcode = None
            alive = True
            def start(self): pass
            def join(self, timeout): pass
            def is_alive(self): return self.alive
            def terminate(self): self.alive = False
        process = Process()
        context = SimpleNamespace(Process=lambda **kw: process)
        with patch('trading_app.services.p2_prospective_market.multiprocessing.get_context', return_value=context):
            with self.assertRaisesRegex(ValueError, 'WORKER_TIMEOUT'): bounded_read(self.root, 'unused', 1, timeout=.01)
        report = m.inspect(self.root)
        self.assertEqual(report['last_error'], 'P2_PROSPECTIVE_WORKER_TIMEOUT')
        self.assertEqual(report['next_from'], self.first['next_from'])
        self.assertFalse(process.alive)

    def test_failure_summary_exposes_saved_cause_not_exception_text(self):
        p = self.root / m.OUTPUT / 'manifest.json'; r = json.loads(p.read_bytes())
        r.update(state='RETRYABLE_FAILURE', last_error='P2_MT5_CONNECTION_FAILED')
        p.write_text(json.dumps(r))
        result = failure_summary(self.root, ValueError('secret-account-details'))
        self.assertEqual(result['last_error'], 'P2_MT5_CONNECTION_FAILED')
        self.assertIn('Open the configured MT5', result['next_action'])
        self.assertNotIn('secret-account', json.dumps(result))
        self.assertEqual(result['next_from'], self.first['next_from'])

    def test_cli_failure_prints_checkpoint_before_return(self):
        from contextlib import redirect_stdout
        from io import StringIO
        output = StringIO()
        with patch('trading_app.services.p2_prospective_market.Path.cwd', return_value=self.root), \
             patch('trading_app.services.p2_prospective_market.bounded_read', side_effect=ValueError('P2_PROSPECTIVE_WORKER_TIMEOUT')), redirect_stdout(output):
            result = main(['collect'])
        self.assertEqual(result, 2)
        report = json.loads(output.getvalue())
        self.assertEqual(report['pages'], 0)
        self.assertIn('retry', report['next_action'].lower())

    def test_failure_code_is_collector_specific(self):
        self.assertEqual(failure_code(ValueError('private data')), 'P2_PROSPECTIVE_READ_FAILED')
        self.assertEqual(failure_code(ValueError('P2_MT5_CONNECTION_FAILED: private data')), 'P2_MT5_CONNECTION_FAILED')

    def test_constructor_failure_is_saved_before_worker_exit(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from trading_app.services.p2_prospective_market import worker
        class Broken:
            def __init__(self, *args): raise ValueError('P2_CAPTURE_CONFIG_INVALID: private details')
        output = StringIO()
        with patch('trading_app.services.p2_market_bar_extension.BarSource', Broken), redirect_stdout(output):
            with self.assertRaises(SystemExit): worker(str(self.root), 'unused', 1)
        self.assertEqual(m.inspect(self.root)['last_error'], 'P2_CAPTURE_CONFIG_INVALID')
        self.assertNotIn('private details', output.getvalue())

    def test_bounded_catchup_stops_at_batch_limit(self):
        from contextlib import redirect_stdout
        from io import StringIO
        with patch('trading_app.services.p2_prospective_market.Path.cwd', return_value=self.root), \
             patch('trading_app.services.p2_prospective_market.bounded_read') as read, \
             patch('trading_app.services.p2_prospective_market.time.sleep') as sleep, redirect_stdout(StringIO()):
            self.assertEqual(main(['collect', '--batches', '3']), 0)
        self.assertEqual(read.call_count, 3);sleep.assert_not_called()

    def test_catchup_stops_when_caught_up(self):
        from contextlib import redirect_stdout
        from io import StringIO
        p = self.root / m.OUTPUT / 'manifest.json'; r = json.loads(p.read_bytes())
        r['state'] = 'WAITING_FOR_CLOSED_PAGE';p.write_text(json.dumps(r))
        with patch('trading_app.services.p2_prospective_market.Path.cwd', return_value=self.root), \
             patch('trading_app.services.p2_prospective_market.bounded_read') as read, redirect_stdout(StringIO()):
            self.assertEqual(main(['collect', '--batches', '3']), 0)
        self.assertEqual(read.call_count, 1)


if __name__ == '__main__': unittest.main()
