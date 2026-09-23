from copy import deepcopy
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from trading_app.p2.independent_history import DTYPE, RELATIVE, claim, collect, inspect, page_quality, registered
from trading_app.p2.ml_preparation import digest

BASE = Path(__file__).resolve().parents[1]


class Source:
    def __init__(self, callback):
        self.callback = callback; self.calls = []; self.closed = False

    def initialize(self): pass
    def specification(self): return {'broker': 'Exness', 'commission_per_lot_per_side': None}
    def close(self): self.closed = True
    def read(self, start, end):
        self.calls.append((start, end))
        return self.callback(start, end)


def ticks(*rows):
    return np.array(list(rows), dtype=DTYPE)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.protocol = json.loads((BASE / 'docs/p2_ml_protocol.json').read_text())
        self.protocol['source'].update(from_utc='2026-09-21T00:00:00+00:00', until_utc_exclusive='2026-09-22T00:00:00+00:00')
        self.registration = {'protocol': self.protocol, 'digest': digest(self.protocol)}
        self.write('docs/p2_ml_protocol.json', self.protocol)
        self.write('data/p2/reports/ml_preparation/protocol.json', self.registration)
        self.start = datetime(2026, 9, 21, tzinfo=UTC)
        self.msc = int(self.start.timestamp()*1000)

    def write(self, name, value):
        p = self.root / name; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(value)); return p

    def run_job(self, source, registration=None, **kwargs):
        reg = registration or self.registration
        claim(self.root, reg)
        return collect(self.root / RELATIVE, reg, source, **kwargs)

    def test_fixed_calendar_pages_and_actual_receipts_hashes(self):
        source = Source(lambda a,b: ticks((int(a.timestamp()*1000)+10, 3000., 3000.2)))
        received = datetime(2026, 9, 23, tzinfo=UTC)
        report = self.run_job(source, clock=lambda: received)
        self.assertEqual(report['state'], 'QUERY_COMPLETE')
        self.assertEqual(report['rows'], 4)
        self.assertEqual(len(source.calls), 4)
        self.assertEqual(source.calls[0][0], self.start)
        self.assertEqual(source.calls[-1][1], self.start+timedelta(days=1))
        self.assertTrue(all(a[1] == b[0] for a,b in zip(source.calls,source.calls[1:])))
        self.assertTrue(all(p['received_at']==received.isoformat() for p in report['pages']))
        self.assertEqual(inspect(self.root)['verified_page_hashes'], 4)
        self.assertTrue(source.closed)
        self.assertEqual(report['readiness'], 'NOT_READY')

    def test_empty_history_not_claimed_complete_training_data(self):
        report = self.run_job(Source(lambda a,b: ticks()))
        self.assertEqual(report['quality']['empty_pages'], 4)
        self.assertEqual(report['readiness'], 'NOT_READY')
        self.assertIsNone(report['first_event_at'])

    def test_quality_preserves_duplicates_conflicts_invalid_and_regressions(self):
        rows = ticks((self.msc, 1, 2), (self.msc, 1, 2), (self.msc, 2, 3),
                     (self.msc+6000, 0, 1), (self.msc+5000, 3, 2),
                     (self.msc-1, 1, 2))
        kept, q = page_quality(rows, self.start, self.start+timedelta(hours=6))
        self.assertEqual(len(kept), 5)
        self.assertEqual(q['duplicate_rows'], 1)
        self.assertEqual(q['conflicting_same_timestamp'], 1)
        self.assertEqual(q['invalid_price_rows'], 2)
        self.assertEqual(q['regressing_timestamps'], 1)
        self.assertEqual(q['out_of_window_rows'], 1)
        self.assertEqual(q['gaps_over_5_seconds'], 1)

    def test_cross_page_gap_and_equal_timestamp_preserved(self):
        _, q = page_quality(ticks((self.msc+10000, 1, 2)), self.start,
            self.start+timedelta(hours=1), (self.msc, 1, 2))
        self.assertEqual(q['max_observed_gap_seconds'], 10)

    def test_inclusive_end_filtered(self):
        end = self.start+timedelta(hours=6)
        rows, q = page_quality(ticks((int(end.timestamp()*1000), 1, 2)), self.start, end)
        self.assertEqual(len(rows), 0); self.assertEqual(q['out_of_window_rows'], 1)

    def test_row_budget_does_not_store_partial_page(self):
        reg = deepcopy(self.registration); reg['protocol']['source']['acquisition_budget']['max_rows'] = 1
        source = Source(lambda a,b: ticks((int(a.timestamp()*1000),1,2), (int(a.timestamp()*1000)+1,1,2)))
        report = self.run_job(source, reg)
        self.assertEqual(report['rows'], 0)
        self.assertEqual(report['stop_reason'], 'ROW_LIMIT_PAGE_NOT_SAVED')

    def test_byte_budget(self):
        reg = deepcopy(self.registration); reg['protocol']['source']['acquisition_budget']['max_bytes'] = 10
        report = self.run_job(Source(lambda a,b: ticks()), reg)
        self.assertEqual(report['stop_reason'], 'BYTE_LIMIT_PAGE_NOT_SAVED')
        self.assertEqual(report['pages'], [])

    def test_time_budget_no_request_after_deadline(self):
        calls = iter([0, 3601])
        source = Source(lambda a,b: ticks())
        report = self.run_job(source, monotonic=lambda: next(calls))
        self.assertEqual(report['stop_reason'], 'TIME_LIMIT')
        self.assertEqual(source.calls, [])

    def test_failed_request_preserves_prior_checkpoint_and_is_not_retried(self):
        def read(a,b):
            if a > self.start: raise RuntimeError('private exception content')
            return ticks((self.msc,1,2))
        source = Source(read)
        report = self.run_job(source)
        self.assertEqual(report['state'], 'FAILED')
        self.assertEqual(report['rows'], 1)
        self.assertNotIn('private', json.dumps(report))
        self.assertEqual(len(source.calls), 2)
        self.assertEqual(inspect(self.root)['verified_page_hashes'], 1)

    def test_second_job_is_refused(self):
        claim(self.root, self.registration)
        with self.assertRaisesRegex(ValueError, 'ALREADY_ATTEMPTED'):
            claim(self.root, self.registration)

    def test_hash_corruption_detected(self):
        self.run_job(Source(lambda a,b: ticks()))
        page = self.root / RELATIVE / 'p0000.npz'
        raw = bytearray(page.read_bytes()); raw[-1] ^= 1; page.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, 'HASH_MISMATCH'):
            inspect(self.root)

    def test_manifest_path_traversal_refused(self):
        self.run_job(Source(lambda a,b: ticks()))
        path = self.root / RELATIVE / 'manifest.json'
        report = json.loads(path.read_text()); report['pages'][0]['file'] = '../secret'
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, 'PAGE_NAME_INVALID'):
            inspect(self.root)

    def test_protocol_changes_refused_before_job_claim(self):
        self.write('docs/p2_ml_protocol.json', {})
        with self.assertRaisesRegex(ValueError, 'PROTOCOL_MISMATCH'):
            registered(self.root)
        self.assertFalse((self.root / RELATIVE).exists())

    def test_broker_adapter_uses_inclusive_end_minus_one_millisecond(self):
        from trading_app.services.p2_independent_history import BrokerHistory
        from types import SimpleNamespace
        from unittest.mock import Mock
        adapter = BrokerHistory.__new__(BrokerHistory)
        m = Mock(); m.terminal_info.return_value = SimpleNamespace(connected=True)
        m.copy_ticks_range.return_value = ticks()
        adapter.source = SimpleNamespace(module=m, settings=SimpleNamespace(broker_symbol='XAUUSDm'), check_identity=Mock())
        end = self.start+timedelta(hours=6)
        adapter.read(self.start,end)
        self.assertEqual(m.copy_ticks_range.call_args.args[2], end-timedelta(milliseconds=1))
        self.assertEqual(adapter.source.check_identity.call_count, 2)
        m.order_send.assert_not_called()

    def test_supervisor_terminates_own_hung_worker_and_preserves_job_claim(self):
        from trading_app.services.p2_independent_history import download
        from unittest.mock import Mock
        process = Mock()
        alive = [True]
        process.is_alive.side_effect = lambda: alive[0]
        process.terminate.side_effect = lambda: alive.__setitem__(0, False)
        context = Mock(); context.Process.return_value = process
        with patch('trading_app.services.p2_independent_history.multiprocessing.get_context', return_value=context), \
             patch('trading_app.services.p2_independent_history.time.monotonic', side_effect=[0, 4000]):
            result = download(self.root, 'fake-terminal')
        self.assertEqual(result['state'], 'INTERRUPTED')
        self.assertEqual(result['stop_reason'], 'TIME_LIMIT')
        process.terminate.assert_called_once()
        process.kill.assert_not_called()
        with self.assertRaisesRegex(ValueError, 'ALREADY_ATTEMPTED'):
            claim(self.root, self.registration)


if __name__ == '__main__':
    unittest.main()
