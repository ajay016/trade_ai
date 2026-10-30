"""S1: causal ordered candles, bounded batches, immutable feature-only assembly."""

import copy
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes import sequence_dataset as ds
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.sequence_windows import CandleIndex, FRAMES, EXPERIMENT, batch_windows
from trading_app.services.market_prediction_sequences import main
import test_chart_context_audit as fixtures
import test_market_prediction_context as math_fixtures


def compact(rows):
    stream = CandleIndex()
    values = [stream.push(row) for row in rows]
    return dict(time_utc_s=np.array([v[0] for v in values]),
                reference_bid=np.array([v[1] for v in values]),
                past_atr20=np.array([v[2] for v in values]),
                last_index=np.array([v[3] for v in values]),
                frame_present=np.array([v[4] for v in values]),
                banks={f: dict(end_utc_s=np.array([int(b.end.timestamp()) for b in bank]),
                               ohlc=np.array([[b.open, b.high, b.low, b.close] for b in bank]).reshape(-1, 4))
                       for f, bank in stream.banks.items()})


class WindowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = math_fixtures.chart_rows(60*52)
        cls.data = compact(cls.rows)

    def test_shapes_order_and_manual_prices(self):
        index = len(self.rows)-1
        result = batch_windows(self.data, [index], [2.])
        for frame, (_, length) in FRAMES.items():
            a = result[frame][0]
            self.assertEqual(a.shape, (length, 7))
            self.assertTrue((a[:, 6] == 1).all())
            np.testing.assert_allclose(a[:, :4],
                (self.data['banks'][frame]['ohlc'][-length:]-self.data['reference_bid'][index])/2,
                atol=1e-5, rtol=1e-6)
            self.assertTrue((np.diff(a[:, 4]) < 0).all())
            self.assertTrue((a[:, 5] == 0).all())

    def test_padding_is_zero_mask_not_candles(self):
        a = batch_windows(self.data, [0], [1.])
        self.assertTrue((a['M5'][0, :-1] == 0).all())
        self.assertEqual(a['M5'][0, -1, 6], 1)
        self.assertTrue((a['H1'] == 0).all())

    def test_future_price_change_does_not_change_earlier_windows(self):
        changed = compact(math_fixtures.chart_rows(600, perturb_from=300))
        ids = np.arange(60)
        for f in FRAMES:
            np.testing.assert_array_equal(batch_windows(changed, ids, np.ones(60))[f],
                                          batch_windows(self.data, ids, np.ones(60))[f])

    def test_gap_age_and_no_invented_prices(self):
        # Drop observed checkpoints as an explicit outage; retain earlier bank.
        d = compact(self.rows[:24]+self.rows[36:])
        a = batch_windows(d, [24], [1.])
        self.assertAlmostEqual(a['M5'][0, -1, 5], np.log1p(12), places=6)
        self.assertEqual(a['M5'][0, :, 6].sum(), 25)
        self.assertEqual(a['H1'][0, :, 6].sum(), 3)
        self.assertAlmostEqual(a['H1'][0, -1, 4], np.log1p(5/60), places=6)

    def test_missing_current_frame_suppresses_branch_but_keeps_history(self):
        rows = copy.deepcopy(self.rows[:37])
        for row in rows[24:36]:
            row['values']['H1'] = dict(values=None, missing_reason='NO_COMPLETE_EXPECTED_BUCKET')
        d = compact(rows)
        self.assertTrue((batch_windows(d, [24], [1.])['H1'] == 0).all())
        self.assertEqual(batch_windows(d, [36], [1.])['H1'][0, :, 6].sum(), 3)

    def test_repeated_hour_is_not_duplicated(self):
        d = compact(self.rows[:23])
        self.assertEqual(len(d['banks']['H1']['ohlc']), 1)
        self.assertEqual(d['last_index'][-1, 1], 0)

    def test_changed_completed_hour_rejected(self):
        # Deep-copy each row separately: the fixture deliberately shares the
        # same immutable H1 snapshot across checkpoints in that hour.
        rows = [copy.deepcopy(row) for row in self.rows[:13]]
        rows[-1]['values']['H1']['values']['high'] += 1
        with self.assertRaisesRegex(ValueError, 'same complete candle changed'):
            compact(rows)

    def test_duplicate_checkpoint_rejected(self):
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            compact([self.rows[0], self.rows[0]])

    def test_month_boundary_keeps_index_history(self):
        from datetime import timedelta
        from trading_app.decision_episodes.chart_features import utc
        rows = [copy.deepcopy(row) for row in self.rows]
        # Shift Jan 1-3 to Jan 31-Feb 2, preserving every causal interval.
        for row in rows:
            for key in ('checkpoint_utc', 'available_at'):
                row[key] = (utc(row[key])+timedelta(days=30)).isoformat()
            for snap in row['values'].values():
                for key in ('input_end', 'available_at'):
                    if snap.get(key) is not None:
                        snap[key] = (utc(snap[key])+timedelta(days=30)).isoformat()
        moved = compact(rows)
        np.testing.assert_array_equal(moved['last_index'], self.data['last_index'])
        self.assertEqual(batch_windows(moved, [len(rows)-1], [1.])['H1'][0, :, 6].sum(), 48)

    def test_future_or_stale_candle_rejected(self):
        for field in ('available_at', 'input_end'):
            row = copy.deepcopy(self.rows[0])
            row['values']['M5'][field] = self.rows[1]['checkpoint_utc']
            with self.assertRaisesRegex(ValueError, 'future/stale'):
                compact([row])

    def test_checkpoint_and_reference_contracts(self):
        for field, value in (('available_at', '2024-01-01T00:06:00+00:00'),
                             ('checkpoint_utc', '2026-07-03T00:05:00+00:00')):
            row = copy.deepcopy(self.rows[0])
            row[field] = value
            with self.assertRaises(ValueError):
                compact([row])
        for value in (0, float('inf'), float('nan')):
            row = copy.deepcopy(self.rows[0])
            row['values']['M1']['values']['close'] = value
            with self.assertRaisesRegex(ValueError, 'reference'):
                compact([row])

    def test_invalid_batch_rejected(self):
        for ids, scales in (([0], [0]), ([0], [np.nan]), ([-1], [1]),
                            ([len(self.rows)], [1]), ([0.5], [1]), ([0], [1, 2]),
                            (np.zeros(4097, dtype=int), np.ones(4097))):
            with self.assertRaises(ValueError):
                batch_windows(self.data, ids, scales)

    def test_future_index_rejected_even_when_tensor_called_directly(self):
        d = copy.deepcopy(self.data)
        d['last_index'][0, 0] = 5
        with self.assertRaisesRegex(ValueError, 'future candle'):
            batch_windows(d, [0], [1])

    def test_frozen_size_training_budget_and_no_validation_selection(self):
        spec = EXPERIMENT['tcn']
        first = (7*32*3+32)+(32*32*3+32)+(7*32+32)
        later = 5*2*(32*32*3+32)
        self.assertEqual(2*(first+later)+64*12+12, spec['parameter_count'])
        self.assertLess(spec['parameter_count'], spec['max_parameters'])
        self.assertEqual(spec['neural_training_runs'], len(spec['seeds'])*len(EXPERIMENT['fold_ids']))
        self.assertEqual(EXPERIMENT['max_fit_rows_per_fold'], 20000)
        self.assertEqual(EXPERIMENT['max_training_elapsed_seconds'], 7200)
        self.assertEqual(EXPERIMENT['revisions'], 0)
        self.assertEqual(spec['epochs'], 20)
        self.assertIn('no validation early stopping', spec['epoch_selection'])


class DatasetTests(TestCase):
    def setUp(self):
        fixture = fixtures.IntegrationTests('runTest')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        fixture.run_audit()
        self.root, self.parent = fixture.root, fixture.data
        self.audit = self.root/fixtures.audit.OUTPUT/'test'
        self.output = self.root/ds.OUTPUT/'sequence-test'

    def build(self):
        return ds.build_sequence_dataset(workspace=self.root, dataset=self.parent,
                                         audit=self.audit, dataset_id='sequence-test')

    def rewrite_payload(self, mutate):
        manifest = read_metadata(self.output/'manifest.json')[0]
        rec = manifest['files'][0]
        path = self.output/rec['path']
        with np.load(path, allow_pickle=False) as arrays:
            data = {k: arrays[k] for k in arrays.files}
        mutate(data)
        np.savez_compressed(path, **data)
        rec.update(bytes=path.stat().st_size, sha256=file_hash(path))
        _write_json(self.output/'manifest.json', manifest)

    def test_end_to_end_all_parent_rows_and_immutable_sources(self):
        before = file_hash(self.fixture.path)
        self.build()
        r = ds.inspect_sequence_dataset(self.output, verify_shards=True)
        d = ds.load_sequence_dataset(self.output)
        self.assertEqual(r['checkpoints'], 25)
        self.assertEqual(r['rows_dropped'], 0)
        self.assertEqual(file_hash(self.fixture.path), before)
        np.testing.assert_array_equal(d['time_utc_s'], self.fixture.times)
        self.assertEqual(r['unique_candles']['H1'], 2)
        self.assertEqual(r['frame_coverage']['H1']['full_window'], 0)
        self.assertFalse(r['ml_training_performed'])
        self.assertFalse(r['neural_dependency_imported'])

    def test_never_opens_outcomes_admission_or_p2(self):
        original = Path.open
        def guard(p, mode='r', *args, **kwargs):
            if 'r' in mode:
                self.assertFalse(any(s in str(p) for s in ('.targets.', '.admission.', 'DO_NOT_OPEN')))
            return original(p, mode, *args, **kwargs)
        with patch.object(Path, 'open', guard):
            self.build()

    def test_inspect_and_load_do_not_open_source(self):
        self.build()
        original = Path.open
        def guard(p, mode='r', *args, **kwargs):
            if 'r' in mode:
                self.assertTrue(p.resolve().is_relative_to(self.output.resolve()))
            return original(p, mode, *args, **kwargs)
        with patch.object(Path, 'open', guard):
            ds.load_sequence_dataset(self.output)

    def test_refuse_overwrite(self):
        self.build()
        with self.assertRaises(FileExistsError):
            self.build()

    def test_bad_id_and_p2_input_rejected(self):
        for data, name in ((self.parent, '../bad'), (self.root/'data/p2', 'ok')):
            with self.assertRaises(ValueError):
                ds.build_sequence_dataset(workspace=self.root, dataset=data, audit=self.audit, dataset_id=name)

    def test_parent_hash_change_rejected(self):
        self.fixture.path.write_bytes(self.fixture.path.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            self.build()
        self.assertFalse(self.output.exists())

    def test_manifest_change_rejected(self):
        m = read_metadata(self.parent/'manifest.json')[0]
        m['extra_change'] = True
        _write_json(self.parent/'manifest.json', m)
        with self.assertRaisesRegex(ValueError, 'different dataset'):
            self.build()

    def test_low_disk_no_publication(self):
        with patch.object(ds.shutil, 'disk_usage') as usage:
            usage.return_value.free = 0
            with self.assertRaises(OSError):
                self.build()
        self.assertFalse(self.output.exists())

    def test_interrupted_stream_no_complete_or_partial_artifact(self):
        def fail(*args, **kwargs):
            yield from ()
            raise RuntimeError('interrupted fixture')
        with patch.object(ds, 'checked_rows', fail):
            with self.assertRaises(RuntimeError):
                self.build()
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.iterdir()), [])

    def test_report_corruption_rejected(self):
        self.build()
        (self.output/'report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            ds.inspect_sequence_dataset(self.output)

    def test_shard_corruption_rejected(self):
        self.build()
        rec = read_metadata(self.output/'manifest.json')[0]['files'][0]
        p = self.output/rec['path']
        p.write_bytes(p.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            ds.inspect_sequence_dataset(self.output, verify_shards=True)

    def test_semantically_future_index_rejected_after_valid_hash(self):
        self.build()
        self.rewrite_payload(lambda d: d['last_index'].__setitem__((0, 0), 2))
        with self.assertRaisesRegex(ValueError, 'past-only'):
            ds.inspect_sequence_dataset(self.output, verify_shards=True)

    def test_semantically_wrong_mask_rejected_after_valid_hash(self):
        self.build()
        self.rewrite_payload(lambda d: d['frame_present'].__setitem__((0, 1), True))
        with self.assertRaisesRegex(ValueError, 'current-frame mask'):
            ds.inspect_sequence_dataset(self.output, verify_shards=True)

    def test_invalid_ohlc_rejected_after_valid_hash(self):
        self.build()
        self.rewrite_payload(lambda d: d['M5_ohlc'].__setitem__((0, 1), 1))
        with self.assertRaisesRegex(ValueError, 'candle bank'):
            ds.inspect_sequence_dataset(self.output, verify_shards=True)

    def test_contract_change_rejected(self):
        self.build()
        m = read_metadata(self.output/'manifest.json')[0]
        m['experiment']['tcn']['epochs'] = 21
        _write_json(self.output/'manifest.json', m)
        with self.assertRaisesRegex(ValueError, 'contract'):
            ds.inspect_sequence_dataset(self.output)

    def test_cli_inspect_and_failure(self):
        self.build()
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['inspect', '--dataset', str(self.output), '--verify-shards']), 0)
        self.assertIn('BUILT_NOT_TRAINED', out.getvalue())
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(['inspect', '--dataset', str(self.parent)]), 1)
        self.assertIn('failed safely', err.getvalue())

    def test_preflight_metadata_only(self):
        with patch.object(ds.importlib.metadata, 'version', side_effect=ds.importlib.metadata.PackageNotFoundError):
            result = ds.environment_preflight(self.root)
        self.assertEqual(result['status'], 'TORCH_NOT_INSTALLED')
        self.assertFalse(result['torch_import_tested'])
        self.assertFalse(result['neural_training_tested'])
