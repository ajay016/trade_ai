"""Prediction-only assembly, chronology and leakage regression tests."""

import copy
import gzip
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes.chart_dataset import build_chart_dataset, file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.forecast_dataset import (
    CONTRACT, OUTPUT, admit, build_forecast_dataset, checked_rows, compile_folds,
    inspect_forecast_dataset, targets,
)
from trading_app.decision_episodes.forecast_features import SCHEMA, chart_inputs, setup_inputs
from trading_app.decision_episodes.outcome_dataset import build_outcome_dataset
from trading_app.decision_episodes.setup_dataset import build_setup_dataset
from trading_app.services.market_prediction_dataset import main
from test_decision_episode_chart import build_fixture


def read_first(root, suffix):
    with gzip.open(next(root.glob('*' + suffix)), 'rt') as handle:
        return json.loads(next(handle))


class PredictionDatasetTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.protocol_path, cls.protocol = build_fixture(cls.root)
        kw = dict(workspace=cls.root, protocol_path=cls.protocol_path)
        cls.chart = build_chart_dataset(**kw, dataset_id='chart')
        cls.setup = build_setup_dataset(**kw, dataset_id='setup')
        cls.label = build_outcome_dataset(**kw, dataset_id='label')
        cls.chart_row = read_first(cls.chart, '.features.jsonl.gz')
        cls.label_row = read_first(cls.label, '.price_paths.jsonl.gz')
        cls.setup_row = read_first(cls.setup, '.setups.jsonl.gz')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def build(self, name=None, **overrides):
        kw = dict(workspace=self.root, protocol_path=self.protocol_path, chart_path=self.chart,
                  setup_path=self.setup, label_path=self.label, dataset_id=name or self._testMethodName)
        kw.update(overrides)
        return build_forecast_dataset(**kw)

    def test_real_fixture_build_separate_arrays_and_counts(self):
        out = self.build()
        result = inspect_forecast_dataset(out, verify_shards=True)
        self.assertEqual(result['report']['counts']['checkpoints'], 25)
        self.assertEqual(result['report']['counts']['setup_snapshots_read'], 39)
        with np.load(next(out.glob('*.features.npz')), allow_pickle=False) as f:
            self.assertEqual(set(f.files), {'X', 'time_utc_s'})
            self.assertEqual(f['X'].shape, (25, len(SCHEMA)))
            self.assertTrue(np.isnan(f['X']).any())
        with np.load(next(out.glob('*.targets.npz')), allow_pickle=False) as f:
            self.assertEqual(f['y'].shape, (25, 3, 3))
            self.assertFalse(f['valid'][:, 2].any())
        self.assertFalse(result['report']['ml_training_performed'])
        self.assertFalse(result['report']['final_test_assigned'])

    def test_only_prediction_payloads_read(self):
        original = Path.open
        def guard(p, mode='r', *args, **kwargs):
            if 'r' in mode:
                self.assertNotIn('p2', p.parts)
                self.assertNotIn('tick_history', p.parts)
                self.assertNotIn('bar_history', p.parts)
                self.assertFalse(any(p.name.endswith('.' + t + '.jsonl.gz') for t in ('paths', 'geometry', 'wait', 'supervision')))
            return original(p, mode, *args, **kwargs)
        with patch.object(Path, 'open', guard):
            self.build()

    def test_id_refuses_overwrite(self):
        out = self.build()
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertTrue((out/'manifest.json').exists())

    def test_unsafe_input_and_output_paths(self):
        with self.assertRaises(ValueError):
            self.build('../bad')
        with self.assertRaises(ValueError):
            self.build(chart_path=self.root/'data/p2')

    def test_low_disk_leaves_no_output(self):
        with patch('trading_app.decision_episodes.forecast_dataset.shutil.disk_usage') as disk:
            disk.return_value.free = 0
            with self.assertRaises(OSError):
                self.build()
        self.assertFalse((self.root/OUTPUT/self._testMethodName).exists())

    def test_cli_inspect(self):
        out = self.build()
        with redirect_stdout(io.StringIO()) as text:
            self.assertEqual(main(['inspect', '--dataset', str(out), '--verify-shards', '--examples']), 0)
        self.assertIn('training=False', text.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(['inspect', '--dataset', str(out/'missing')]), 1)

    def test_corrupt_output_rejected(self):
        out = self.build()
        file = next(out.glob('*.features.npz'))
        raw = bytearray(file.read_bytes())
        raw[-1] ^= 1
        file.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            inspect_forecast_dataset(out, verify_shards=True)

    def test_join_mismatch_is_atomic(self):
        from trading_app.decision_episodes import forecast_dataset as module
        original = module.checked_rows
        def shortened(root, manifest, suffix):
            rows = original(root, manifest, suffix)
            try:
                if suffix == '.price_paths.jsonl.gz':
                    next(rows)
                yield from rows
            finally:
                rows.close()
        with patch.object(module, 'checked_rows', shortened):
            with self.assertRaisesRegex(ValueError, 'join mismatch'):
                self.build()
        self.assertFalse((self.root/OUTPUT/self._testMethodName).exists())
        self.assertFalse(list((self.root/OUTPUT).glob('.partial-*')))

    def test_source_protocol_mismatch(self):
        from trading_app.decision_episodes import forecast_dataset as module
        evidence = module.inspect_setup_dataset(self.setup)
        evidence['manifest']['protocol_sha256'] = '0'*64
        with patch.object(module, 'inspect_setup_dataset', return_value=evidence):
            with self.assertRaisesRegex(ValueError, 'binding mismatch'):
                self.build()

    def test_limited_labels_rejected(self):
        from trading_app.decision_episodes import forecast_dataset as module
        evidence = module.inspect_outcome_dataset(self.label)
        evidence['manifest']['coverage'] = 'LIMITED_SMOKE_NOT_FULL_DATASET'
        with patch.object(module, 'inspect_outcome_dataset', return_value=evidence):
            with self.assertRaisesRegex(ValueError, 'limited'):
                self.build()

    def test_manual_target_price_units(self):
        row = copy.deepcopy(self.label_row)
        ref = self.chart_row['values']['M1']['values']['close']
        now = utc(row['checkpoint_utc'])
        for r in row['outcomes']:
            r.update(reference_price=ref, censor_reason=None, label_end=(now+timedelta(minutes=r['horizon_minutes'])).isoformat(),
                     values={'endpoint_price_ticks': -50.00000000001, 'up_ticks': 20, 'down_ticks': 75})
        y, valid, direction, reasons, _ = targets(row, self.chart_row, .01)
        np.testing.assert_allclose(y, [[-.5, .2, .75]]*3)
        self.assertEqual(valid, [True]*3)
        self.assertEqual(direction, [-1]*3)

    def test_flat_is_not_tiny_positive_direction(self):
        row = copy.deepcopy(self.label_row)
        for r in row['outcomes']:
            if r['values']:
                r['values']['endpoint_price_ticks'] = 1e-10
        _, _, direction, _, _ = targets(row, self.chart_row, .01)
        self.assertEqual(direction[:2], [0, 0])

    def test_reference_mismatch(self):
        row = copy.deepcopy(self.label_row)
        row['outcomes'][3]['reference_price'] += 1
        with self.assertRaisesRegex(ValueError, 'reference'):
            targets(row, self.chart_row, .01)

    def test_label_censor_does_not_invent_zero(self):
        y, valid, direction, reasons, _ = targets(self.label_row, self.chart_row, .01)
        self.assertFalse(valid[-1])
        self.assertTrue(np.isnan(y[-1]).all())
        self.assertEqual(direction[-1], 9)

    def test_nonfinite_labels_fail(self):
        for bad in (float('inf'), float('nan')):
            row = copy.deepcopy(self.label_row)
            row['outcomes'][3]['values']['endpoint_price_ticks'] = bad
            with self.assertRaisesRegex(ValueError, 'nonfinite'):
                targets(row, self.chart_row, .01)

    def test_complete_end_and_horizon_inventory(self):
        row = copy.deepcopy(self.label_row)
        row['outcomes'][3]['label_end'] = row['checkpoint_utc']
        with self.assertRaisesRegex(ValueError, 'ends early'):
            targets(row, self.chart_row, .01)
        row['outcomes'].append(row['outcomes'][0])
        with self.assertRaisesRegex(ValueError, 'horizon inventory'):
            targets(row, self.chart_row, .01)

    def test_reserved_label_role_rejected(self):
        row = copy.deepcopy(self.label_row)
        row['role'] = 'TEST'
        with self.assertRaisesRegex(ValueError, 'non-development'):
            targets(row, self.chart_row, .01)

    def test_chart_stale_and_future_frames_rejected(self):
        for delta in (-5, 5):
            row = copy.deepcopy(self.chart_row)
            s = row['values']['M5']
            s['input_end'] = s['available_at'] = (utc(s['input_end'])+timedelta(minutes=delta)).isoformat()
            with self.assertRaisesRegex(ValueError, 'future or stale'):
                chart_inputs(row)

    def test_pivot_confirmation_leakage_rejected(self):
        row = copy.deepcopy(self.chart_row)
        row['values']['M1']['values']['k2_high_confirmed_at'] = '2026-01-01T00:00:00+00:00'
        with self.assertRaisesRegex(ValueError, 'future pivot'):
            chart_inputs(row)

    def test_feature_whitelist_ignores_injected_future_values(self):
        row = copy.deepcopy(self.chart_row)
        before = chart_inputs(row)[0]
        row['values']['M1']['values']['future_profit'] = 100000
        row['future_label'] = 'UP'
        np.testing.assert_equal(before, chart_inputs(row)[0])

    def test_nonfinite_feature_rejected(self):
        row = copy.deepcopy(self.chart_row)
        row['values']['M1']['values']['return_1'] = float('inf')
        with self.assertRaisesRegex(ValueError, 'nonfinite feature'):
            chart_inputs(row)

    def test_censored_target_cannot_contain_a_future_value(self):
        row = copy.deepcopy(self.label_row)
        row['outcomes'][3]['censor_reason'] = 'SOURCE_END'
        with self.assertRaisesRegex(ValueError, 'censored label'):
            targets(row, self.chart_row, .01)

    def test_endpoint_must_fit_observed_extrema(self):
        row = copy.deepcopy(self.label_row)
        row['outcomes'][3]['values']['endpoint_price_ticks'] = 1e9
        with self.assertRaisesRegex(ValueError, 'outside observed range'):
            targets(row, self.chart_row, .01)

    def test_future_setup_origin_rejected(self):
        row = copy.deepcopy(self.setup_row)
        row['setups'][0]['origin_at'] = '2026-01-01T00:00:00+00:00'
        with self.assertRaisesRegex(ValueError, 'future setup origin'):
            setup_inputs({'M5': row}, utc(row['available_at']))

    def test_built_contract_rejects_false_holdout_claim(self):
        out = self.build()
        p = out/'manifest.json'
        m = json.loads(p.read_text())
        m['holdout_opened'] = True
        p.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'unsafe forecast flags'):
            inspect_forecast_dataset(out)

    def test_source_cutoff_checked_before_exposing_values(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            p = root/'2026-07.features.jsonl.gz'
            row = copy.deepcopy(self.chart_row)
            row['checkpoint_utc'] = '2026-07-03T00:05:00+00:00'
            with gzip.open(p, 'wt') as h:
                h.write(json.dumps(row)+'\n')
            m = {'files': [{'path': p.name, 'rows': 1, 'sha256': file_hash(p)}]}
            with self.assertRaisesRegex(ValueError, 'development checkpoint boundaries'):
                next(checked_rows(root, m, '.features.jsonl.gz'))

    def test_exact_cutoff_checkpoint_has_only_censored_answers(self):
        from trading_app.decision_episodes.chart_dataset import _identity
        row, chart = copy.deepcopy(self.label_row), copy.deepcopy(self.chart_row)
        stamp = '2026-07-03T00:00:00+00:00'
        row['checkpoint_utc'] = chart['checkpoint_utc'] = stamp
        row['checkpoint_id'] = chart['checkpoint_id'] = _identity(stamp)
        for r in row['outcomes']:
            r.update(values=None, censor_reason='SOURCE_END', label_end=stamp)
        _, valid, _, _, _ = targets(row, chart, .01)
        self.assertEqual(valid, [False]*3)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            p = root/'2026-07.features.jsonl.gz'
            with gzip.open(p, 'wt') as h:
                h.write(json.dumps(chart)+'\n')
            m = {'files': [{'path': p.name, 'rows': 1, 'sha256': file_hash(p)}]}
            self.assertEqual(len(list(checked_rows(root, m, '.features.jsonl.gz'))), 1)

    def test_no_complete_target_beyond_cutoff(self):
        row, chart = copy.deepcopy(self.label_row), copy.deepcopy(self.chart_row)
        row['checkpoint_utc'] = chart['checkpoint_utc'] = '2026-07-02T23:55:00+00:00'
        r = row['outcomes'][3]
        r['label_end'] = '2026-07-03T00:10:00+00:00'
        with self.assertRaisesRegex(ValueError, 'crosses development cutoff'):
            targets(row, chart, .01)

    def test_setup_asof_does_not_fill_missing_buckets(self):
        time = utc(self.setup_row['available_at'])
        _, missing = setup_inputs({'M5': self.setup_row}, time+timedelta(minutes=5))
        self.assertIn('M5', missing)

    def test_setup_never_uses_future_snapshot(self):
        time = utc(self.setup_row['available_at'])
        values, missing = setup_inputs({'M5': self.setup_row}, time-timedelta(minutes=5))
        self.assertTrue(np.isnan(values).all())
        self.assertIn('M5', missing)

    def test_setup_duplicates_rejected(self):
        row = copy.deepcopy(self.setup_row)
        row['setups'].append(row['setups'][0])
        with self.assertRaisesRegex(ValueError, 'inventory'):
            setup_inputs({'M5': row}, utc(row['available_at']))

    def test_schema_groups_unique_and_no_outcome_columns(self):
        names = [x['name'] for x in SCHEMA]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual({x['group'] for x in SCHEMA}, {'BASIC', 'GRAPH', 'SETUP'})
        self.assertFalse(any('target' in n or 'outcome' in n or 'profit' in n for n in names))
        self.assertEqual(CONTRACT['primary_horizon_minutes'], 60)

    def test_synthetic_shard_hash_and_chronology(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            p = root/'2024-01.features.jsonl.gz'
            with gzip.open(p, 'wt') as h:
                for _ in range(2):
                    h.write(json.dumps(self.chart_row)+'\n')
            m = {'files': [{'path': p.name, 'rows': 2, 'sha256': file_hash(p)}]}
            with self.assertRaisesRegex(ValueError, 'duplicate checkpoint'):
                list(checked_rows(root, m, '.features.jsonl.gz'))
            m['files'][0]['sha256'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                list(checked_rows(root, m, '.features.jsonl.gz'))


class ForecastAdmissionTests(TestCase):
    def setUp(self):
        self.raw = [{'fold_id': 1, 'FIT': ['2024-01-01T00:00:00+00:00', '2024-01-10T00:00:00+00:00'],
                     'CALIBRATION': ['2024-01-12T00:00:00+00:00', '2024-01-15T00:00:00+00:00'],
                     'VALIDATION': ['2024-01-17T00:00:00+00:00', '2024-01-20T00:00:00+00:00']}]
        self.folds = compile_folds(self.raw)

    def test_strict_maximum_horizon_boundary(self):
        self.assertEqual(admit(utc('2024-01-09T19:55:00+00:00'), self.folds), [1])
        self.assertEqual(admit(utc('2024-01-09T20:00:00+00:00'), self.folds), [0])

    def test_embargo_and_role_membership(self):
        self.assertEqual(admit(utc('2024-01-11T12:00:00+00:00'), self.folds), [0])
        self.assertEqual(admit(utc('2024-01-12T00:00:00+00:00'), self.folds), [2])
        self.assertEqual(admit(utc('2024-01-17T00:00:00+00:00'), self.folds), [3])

    def test_partial_month_before_fit_excluded(self):
        self.assertEqual(admit(utc('2023-12-31T23:55:00+00:00'), self.folds), [0])
