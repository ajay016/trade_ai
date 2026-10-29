"""C2 observed-candle math, causality, immutable assembly and source isolation."""

import copy
import io
from contextlib import redirect_stderr, redirect_stdout
from datetime import timedelta
from math import sin
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import context_dataset as ds
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.chart_features import Bar, ChartState, GraphFeatureStream, utc
from trading_app.decision_episodes.observed_context import ContextStream, ObservedContext, FIELDS, METADATA, SCHEMA
from trading_app.services.market_prediction_context import main
import test_chart_context_audit as source_tests


def bar(index, minutes=60, price=None):
    start = utc('2024-01-01T00:00:00+00:00')+timedelta(minutes=index*minutes)
    price = 2000+index*.2+sin(index) if price is None else price
    return Bar(start, start+timedelta(minutes=minutes), price, price+1, price-.5, price+.1, .1, 10)


def numbers(state, when):
    return dict(zip((*FIELDS, *METADATA), state.values(when)))


def chart_rows(n=240, perturb_from=None):
    stream, rows = GraphFeatureStream(.01), []
    for i in range(n):
        b = bar(i, 1)
        if perturb_from is not None and i >= perturb_from:
            b = bar(i, 1, b.open+500)
        result = stream.push(b)
        if result:
            rows.append(dict(checkpoint_utc=b.end.isoformat(), available_at=b.end.isoformat(), values=result))
    return rows


class MathTests(TestCase):
    def test_contiguous_parity_all_ten_fields_both_frames(self):
        for minutes in (30, 60):
            old, new = ChartState(.01), ObservedContext(minutes, .01)
            for i in range(150):
                b = bar(i, minutes)
                old.push(b)
                new.push(b)
                expected = [np.nan if old.snapshot()['values'][f] is None else old.snapshot()['values'][f] for f in FIELDS]
                np.testing.assert_allclose(new.values(b.end)[:10], expected, atol=1e-12, rtol=1e-12, equal_nan=True)

    def test_gaps_keep_observed_warmup_but_old_resets(self):
        old, new = ChartState(.01), ObservedContext(60, .01)
        indices = [d*24+h for d in range(4) for h in range(23)]
        for i in indices:
            b = bar(i)
            old.push(b)
            new.push(b)
        result = numbers(new, b.end)
        self.assertIsNone(old.snapshot()['values']['ema60_distance_V'])
        self.assertTrue(np.isfinite(result['ema60_distance_V']))
        self.assertTrue(np.isfinite(result['return_60']))
        self.assertEqual(new.total, 92)
        self.assertEqual(new.gaps, 3)
        self.assertEqual(result['bars_retained'], 61)
        self.assertEqual(result['span_minutes'], 61*60+result['missing_minutes'])
        self.assertEqual(result['cumulative_gap_count'], 3)

    def test_gap_metadata_hand_calculation(self):
        s = ObservedContext(60, .01)
        for i in (0, 1, 5):
            s.push(bar(i))
        v = numbers(s, bar(5).end+timedelta(minutes=10))
        self.assertEqual(v['span_minutes'], 360)
        self.assertEqual(v['missing_minutes'], 180)
        self.assertEqual(v['max_gap_minutes'], 180)
        self.assertEqual(v['gap_count'], 1)
        self.assertEqual(v['bucket_age_minutes'], 10)

    def test_observed_return_uses_real_closes_not_filled_prices(self):
        s = ObservedContext(60, .01)
        bars = [bar(i*2, price=100+i) for i in range(61)]
        for b in bars:
            s.push(b)
        v = numbers(s, bars[-1].end)
        self.assertAlmostEqual(v['return_60'], (160.1-100.1)/100.1)
        self.assertAlmostEqual(v['return_20'], (160.1-140.1)/140.1)
        self.assertEqual(v['span_minutes'], 121*60)
        self.assertEqual(v['missing_minutes'], 60*60)
        self.assertEqual(s.total, 61)

    def test_true_range_includes_observed_jump(self):
        s = ObservedContext(60, .01)
        for i in range(20):
            s.push(bar(i, price=100))
        s.push(bar(25, price=110))
        self.assertAlmostEqual(numbers(s, bar(25).end)['atr20'], (19*1.5+10.9)/20)

    def test_flat_prices_keep_undefined_efficiency_missing(self):
        s = ObservedContext(60, .01)
        for i in range(65):
            s.push(bar(i, price=100))
        v = numbers(s, bar(64).end)
        self.assertTrue(np.isnan(v['efficiency_60']))
        self.assertEqual(v['rsi14'], 50)
        self.assertEqual(v['return_60'], 0)

    def test_zero_range_compression_missing_scale_still_finite(self):
        s = ObservedContext(60, .01)
        for i in range(65):
            b = bar(i)
            s.push(Bar(b.start, b.end, 100, 100, 100, 100, 0, 0))
        v = numbers(s, b.end)
        self.assertTrue(np.isnan(v['compression20_60']))
        self.assertEqual(v['ema60_distance_V'], 0)

    def test_duplicate_and_partial_bucket_rejected(self):
        s = ObservedContext(60, .01)
        s.push(bar(0))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            s.push(bar(0))
        with self.assertRaisesRegex(ValueError, 'aligned'):
            s.push(bar(1, 30))

    def test_unsupported_frame_and_tick_rejected(self):
        for n, tick in ((15, .01), (60, 0), (60, float('nan'))):
            with self.assertRaises(ValueError):
                ObservedContext(n, tick)

    def test_stale_and_future_publication_rejected(self):
        s = ObservedContext(60, .01)
        s.push(bar(0))
        for t in (bar(1).end, bar(0).start):
            with self.assertRaisesRegex(ValueError, 'stale or future'):
                s.values(t)

    def test_month_boundary_does_not_clear_state(self):
        s = ObservedContext(60, .01)
        for i in range(30*24, 33*24):
            s.push(bar(i))
        self.assertEqual(s.total, 72)
        self.assertEqual(s.gaps, 0)
        self.assertTrue(np.isfinite(numbers(s, bar(33*24-1).end)['return_60']))


class StreamTests(TestCase):
    def test_schema_is_bounded_and_distinct(self):
        self.assertEqual(len(SCHEMA), 34)
        self.assertEqual(len(set(c['name'] for c in SCHEMA)), 34)
        self.assertTrue(all(c['name'].startswith(('OBS_M30.', 'OBS_H1.')) for c in SCHEMA))
        self.assertFalse(any('target' in c['name'] for c in SCHEMA))

    def test_repeated_m5_snapshots_do_not_advance_indicators(self):
        rows, s = chart_rows(), ContextStream(.01)
        for row in rows:
            s.push(row)
        self.assertEqual(s.states['H1'].total, 4)
        self.assertEqual(s.states['M30'].total, 8)

    def test_prefix_causality_under_future_price_change(self):
        rows = chart_rows(1800)
        altered = chart_rows(1800, perturb_from=1260)
        # Rebuild complete snapshots from altered future M1 candles, not by
        # corrupting repeated snapshots of an already completed earlier bar.
        a, b = ContextStream(.01), ContextStream(.01)
        before = np.array([a.push(r) for r in rows])
        after = np.array([b.push(r) for r in altered])
        np.testing.assert_array_equal(before[:252], after[:252])
        self.assertFalse(np.array_equal(before[-1], after[-1], equal_nan=True))

    def test_unknown_future_fields_not_used(self):
        rows = chart_rows(60)
        a, b = ContextStream(.01), ContextStream(.01)
        for row in rows:
            altered = {**row, 'future_profit': 1e99, 'targets': [1e99]}
            np.testing.assert_array_equal(a.push(row), b.push(altered))

    def test_missing_current_bucket_hides_context_without_erasing_memory(self):
        rows, s = chart_rows(60), ContextStream(.01)
        for r in rows:
            s.push(r)
        row = copy.deepcopy(rows[-1])
        row['checkpoint_utc'] = row['available_at'] = '2024-01-01T02:00:00+00:00'
        for f in ('M30', 'H1'):
            row['values'][f] = {'values': None, 'missing_reason': 'NO_COMPLETE_EXPECTED_BUCKET'}
        self.assertTrue(np.isnan(s.push(row)).all())
        self.assertEqual(s.states['H1'].total, 1)

    def test_same_bucket_cannot_change(self):
        rows, s = chart_rows(65), ContextStream(.01)
        for r in rows[:-1]:
            s.push(r)
        bad = copy.deepcopy(rows[-1])
        bad['values']['H1']['values']['high'] += 1
        with self.assertRaisesRegex(ValueError, 'bucket changed'):
            s.push(bad)

    def test_duplicate_checkpoint_rejected(self):
        s, row = ContextStream(.01), chart_rows(5)[0]
        s.push(row)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            s.push(row)

    def test_future_frame_rejected(self):
        row = chart_rows(60)[-1]
        row['values']['H1']['input_end'] = '2024-01-01T02:00:00+00:00'
        with self.assertRaisesRegex(ValueError, 'future or stale'):
            ContextStream(.01).push(row)


class DatasetTests(TestCase):
    def setUp(self):
        self.fixture = source_tests.IntegrationTests('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root, self.parent = self.fixture.root, self.fixture.data
        self.fixture.run_audit()
        self.audit = self.root/'data/research/xauusd/chart_context_audit/test'

    def build(self, name='context'):
        return ds.build_context_dataset(workspace=self.root, dataset=self.parent, audit=self.audit, dataset_id=name)

    def test_build_and_verify_preserves_parent(self):
        before = {p.name: file_hash(p) for p in self.parent.iterdir()}
        out = self.build()
        r = ds.inspect_context_dataset(out, verify_shards=True)
        self.assertEqual(r['checkpoints'], 25)
        self.assertEqual(r['columns'], 34)
        self.assertEqual(before, {p.name: file_hash(p) for p in self.parent.iterdir()})
        with np.load(next(out.glob('*.context.npz')), allow_pickle=False) as a:
            np.testing.assert_array_equal(a['time_utc_s'], self.fixture.times)
            self.assertEqual(a['X_context'].shape, (25, 34))
        self.assertFalse(r['target_payloads_opened'])
        self.assertFalse(r['original_features_modified'])

    def test_no_target_admission_or_raw_access(self):
        old_open, old_load = Path.open, np.load
        def guard(p, mode='r', *args, **kwargs):
            if 'r' in mode:
                self.assertFalse(any(x in str(p) for x in ('DO_NOT_OPEN', '.targets.', '.admission.', 'data/p2', 'bar_history')))
            return old_open(p, mode, *args, **kwargs)
        def np_guard(p, *args, **kwargs):
            self.assertTrue(str(p).endswith(('.features.npz', '.context.npz')))
            return old_load(p, *args, **kwargs)
        with patch.object(Path, 'open', guard), patch.object(np, 'load', np_guard):
            self.build()

    def test_inspect_does_not_reopen_inputs(self):
        out = self.build()
        with patch.object(ds, 'bind_inputs', side_effect=AssertionError), patch.object(ds, 'checked_rows', side_effect=AssertionError):
            ds.inspect_context_dataset(out, verify_shards=True)

    def test_overwrite_forbidden(self):
        self.build()
        with self.assertRaises(FileExistsError):
            self.build()

    def test_parent_changed_since_audit_rejected(self):
        self.fixture.manifest['extra'] = 'changed'
        self.fixture.save_manifest()
        with self.assertRaisesRegex(ValueError, 'different dataset'):
            self.build()

    def test_source_corruption_prevents_publication(self):
        p = self.fixture.path
        p.write_bytes(p.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            self.build()
        self.assertFalse((self.root/ds.OUTPUT/'context').exists())
        self.assertEqual(list((self.root/ds.OUTPUT).glob('.partial-*')), [])

    def test_reserved_input_and_unsafe_id_rejected(self):
        with self.assertRaises(ValueError):
            self.build('../bad')
        with self.assertRaises(ValueError):
            ds.build_context_dataset(workspace=self.root, dataset=self.root/'data/p2', audit=self.audit, dataset_id='test')

    def test_low_disk_prevents_publication(self):
        with patch.object(ds.shutil, 'disk_usage') as disk:
            disk.return_value.free = 0
            with self.assertRaises(OSError):
                self.build()

    def test_shard_hash_corruption_detected(self):
        out = self.build()
        p = next(out.glob('*.context.npz'))
        raw = bytearray(p.read_bytes())
        raw[-1] ^= 1
        p.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            ds.inspect_context_dataset(out, verify_shards=True)

    def test_cli_inspect_and_safe_failure(self):
        out = self.build()
        with redirect_stdout(io.StringIO()) as text:
            self.assertEqual(main(['inspect', '--dataset', str(out), '--verify-shards']), 0)
        self.assertIn('additional_columns=34', text.getvalue())
        with redirect_stderr(io.StringIO()) as text:
            self.assertEqual(main(['inspect', '--dataset', str(out/'missing')]), 1)
        self.assertIn('failed safely', text.getvalue())

    def test_report_tampering_rejected(self):
        out = self.build()
        report = read_metadata(out/'report.json')[0]
        report['ml_training_performed'] = True
        _write_json(out/'report.json', report)
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            ds.inspect_context_dataset(out)
