"""Offline tests of the single recency revision, with no market/Telegram access."""

import copy
import io
import json
from contextlib import redirect_stderr
from datetime import UTC, datetime
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import test_market_prediction_research as prior_tests
from trading_app.decision_episodes import forecast_recency as recency
from trading_app.decision_episodes import forecast_research as original
from trading_app.services.market_prediction_recency import main


def fake_parts(fold_id):
    n = 210
    y = np.column_stack((np.where(np.arange(n) % 2, 1., -1.), np.ones(n)*2, np.ones(n)*2))
    t = np.arange(n)*300 + 1700000000 + fold_id*31*86400
    part = {'X': np.ones((n, 4)), 'y': y, 'time': t, 'scale': np.ones(n), 'reference': np.ones(n)*2000}
    return [part, part, part], {'FIT': n, 'CALIBRATION': n, 'VALIDATION': n}, prior_tests.SCHEMA, np.zeros(n), np.zeros(n), {'median': 1., 'floor': .01}


class WindowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        def stamp(s):
            return int(datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp())
        t = np.arange(stamp('2023-10-01'), stamp('2026-07-01'), 600)
        folds = [
            {'fold_id': 1, 'FIT': ['2023-10-01', '2024-09-30'], 'CALIBRATION': ['2024-10-02', '2024-10-31'], 'VALIDATION': ['2024-11-02', '2024-12-01']},
            {'fold_id': 10, 'FIT': ['2023-10-01', '2025-06-30'], 'CALIBRATION': ['2025-07-02', '2025-07-31'], 'VALIDATION': ['2025-08-02', '2025-09-01']},
            {'fold_id': 20, 'FIT': ['2023-10-01', '2026-04-30'], 'CALIBRATION': ['2026-05-02', '2026-05-31'], 'VALIDATION': ['2026-06-02', '2026-07-01']},
        ]
        roles = np.zeros((len(t), 3), dtype=np.int8)
        for fi, f in enumerate(folds):
            for code, role in enumerate(('FIT', 'CALIBRATION', 'VALIDATION'), 1):
                a, b = f[role]
                roles[(t >= stamp(a)) & (t + 240*60 < stamp(b)), fi] = code
            for role in ('FIT', 'CALIBRATION', 'VALIDATION'):
                f[role] = [v+'T00:00:00+00:00' for v in f[role]]
        X = np.ones((len(t), 4))
        X[:, 0] = np.linspace(1, 3, len(t))
        cls.data = {'times': t, 'roles': roles, 'X': X, 'y': np.ones((len(t), 3, 3)),
                    'valid': np.ones((len(t), 3), dtype=bool), 'reference': np.ones(len(t))*2000,
                    'manifest': {'folds': folds, 'contract': {'features': prior_tests.SCHEMA}}}

    def test_month_subtraction_clamps_leap_day(self):
        self.assertEqual(recency.subtract_months(datetime(2024, 8, 31, tzinfo=UTC), 6), datetime(2024, 2, 29, tzinfo=UTC))
        self.assertEqual(recency.subtract_months(datetime(2024, 2, 29, tzinfo=UTC), 12), datetime(2023, 2, 28, tzinfo=UTC))

    def test_unfrozen_window_rejected(self):
        with self.assertRaises(ValueError):
            recency.subtract_months(datetime.now(UTC), 3)

    def test_bounds_intersect_original_training_start(self):
        bounds = recency.window_bounds(self.data['manifest'])
        self.assertEqual(bounds['f01-M12'][0], '2023-10-01T00:00:00+00:00')
        self.assertEqual(bounds['f20-M06'], ['2025-10-30T00:00:00+00:00', '2026-04-30T00:00:00+00:00'])

    def test_only_fit_changes_and_source_not_mutated(self):
        before = self.data['roles'].copy()
        old = original.cell_inputs(self.data, 20, 60)[0]
        new = recency.recent_inputs(self.data, 20, 60, 6)[0]
        np.testing.assert_array_equal(before, self.data['roles'])
        for idx in (1, 2):
            np.testing.assert_array_equal(old[idx]['time'], new[idx]['time'])
            np.testing.assert_array_equal(old[idx]['y'], new[idx]['y'])
        self.assertGreater(new[0]['time'][0], old[0]['time'][0])

    def test_fit_cap_and_purged_end_preserved(self):
        result = recency.recent_inputs(self.data, 20, 240, 6)
        fit = result[0][0]
        self.assertEqual(len(fit['time']), 20000)
        end = int(datetime(2026, 4, 30, tzinfo=UTC).timestamp())
        self.assertLess(int(fit['time'][-1]) + 240*60, end)
        self.assertTrue((np.diff(fit['time']) > 0).all())

    def test_excluded_and_invalid_rows_not_admitted(self):
        d = {**self.data, 'valid': self.data['valid'].copy()}
        d['valid'][::3, 1] = False
        fit = recency.recent_inputs(d, 20, 60, 6)[0][0]
        ix = np.searchsorted(d['times'], fit['time'])
        self.assertTrue((d['roles'][ix, 2] == 1).all())
        self.assertTrue(d['valid'][ix, 1].all())

    def test_future_values_do_not_change_scale_rule(self):
        d = {**self.data, 'X': self.data['X'].copy()}
        before = recency.recent_inputs(d, 20, 60, 6)[5]
        d['X'][d['roles'][:, 2] == 3, 0] = 1e9
        self.assertEqual(before, recency.recent_inputs(d, 20, 60, 6)[5])

    def test_insufficient_recent_fit_rejected(self):
        d = {**self.data, 'roles': self.data['roles'].copy()}
        d['roles'][d['roles'][:, 2] == 1, 2] = 0
        with self.assertRaisesRegex(ValueError, 'insufficient FIT'):
            recency.recent_inputs(d, 20, 60, 6)


class ReferenceTests(TestCase):
    def test_cal_prior_hand_calculation_and_fair_probability(self):
        parts = copy.deepcopy(fake_parts(1)[0])
        parts[1] = {**parts[1], 'y': np.array([[1, 1, 1], [2, 2, 0], [-1, 0, 2], [0, 0, 0.]])}
        b = recency.recent_baselines(*parts, np.zeros(210))
        np.testing.assert_allclose(b['CAL_PRIOR'][1], 3/5)
        np.testing.assert_allclose(b['FAIR'][1], .5)
        np.testing.assert_array_equal(b['FAIR'][0], b['ZERO'][0])

    def test_validation_answers_do_not_set_baseline_probabilities(self):
        parts = copy.deepcopy(fake_parts(1)[0])
        before = recency.recent_baselines(*parts, np.zeros(210))
        parts[2] = {**parts[2], 'y': np.ones((210, 3))*1000}
        after = recency.recent_baselines(*parts, np.zeros(210))
        for key in recency.REFERENCES:
            for a, b in zip(before[key], after[key]):
                np.testing.assert_array_equal(a, b)

    def test_all_flat_calibration_falls_back_to_half(self):
        parts = copy.deepcopy(fake_parts(1)[0])
        parts[1] = {**parts[1], 'y': np.zeros((210, 3))}
        np.testing.assert_allclose(recency.recent_baselines(*parts, np.zeros(210))['CAL_PRIOR'][1], .5)

    def test_pairing_checks_answers_and_timestamps(self):
        a = {'time': np.arange(3), 'y': np.ones((3, 3))}
        with self.assertRaises(ValueError):
            recency.assert_paired(a, {**a, 'time': np.arange(3)+1})
        with self.assertRaises(ValueError):
            recency.assert_paired(a, {**a, 'y': np.zeros((3, 3))})

    def test_exact_four_configurations_and_unchanged_model_gate(self):
        self.assertEqual(len(recency.CONFIGURATIONS), 4)
        self.assertEqual(recency.SPEC['model_settings'], original.SPEC['model_settings'])
        self.assertEqual(recency.SPEC['gate'], original.SPEC['gate'])
        self.assertEqual(recency.SPEC['further_automatic_revisions'], 0)


class RevisionArtifactTests(TestCase):
    @classmethod
    def setUpClass(cls):
        prior_tests.ResearchArtifactTests.setUpClass()
        cls.root = prior_tests.ResearchArtifactTests.root
        cls.dataset = prior_tests.ResearchArtifactTests.dataset
        with patch.object(original, 'load_data', return_value={}), \
             patch.object(original, 'cell_inputs', side_effect=lambda d, f, h: fake_parts(f)), \
             patch.object(original, 'fit_model', return_value=prior_tests.SyntheticModel()):
            original.run_research(workspace=cls.root, dataset=cls.dataset, research_id='prior', progress=lambda _: None)
        cls.previous = cls.root / original.OUTPUT / 'prior'

    @classmethod
    def tearDownClass(cls):
        prior_tests.ResearchArtifactTests.tearDownClass()

    def test_lock_idempotent(self):
        a = recency.lock_revision(self.root, self.dataset, self.previous, 'lock')
        self.assertEqual(a, recency.lock_revision(self.root, self.dataset, self.previous, 'lock'))
        self.assertEqual(len(a[-1]['windows_utc']), 6)

    def test_changed_request_cannot_reuse_id(self):
        root, _, _, _ = recency.lock_revision(self.root, self.dataset, self.previous, 'changed')
        r = json.loads((root / 'request.json').read_text())
        r['versions']['numpy'] = 'changed'
        (root / 'request.json').write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError, 'frozen revision differs'):
            recency.lock_revision(self.root, self.dataset, self.previous, 'changed')

    def test_reserved_dataset_and_previous_rejected_before_inspection(self):
        with patch.object(original, 'inspect_research') as inspect:
            for dataset, previous in [(self.root/'data/p2', self.previous), (self.dataset, self.root/'data/p2')]:
                with self.assertRaises(ValueError):
                    recency.lock_revision(self.root, dataset, previous, 'bad')
            inspect.assert_not_called()

    def test_dataset_binding_rejected(self):
        original_reader = recency.read_metadata
        def changed(path):
            r, *rest = original_reader(path)
            if path == self.previous/'request.json':
                r['dataset_manifest_sha256'] = 'wrong'
            return (r, *rest)
        with patch.object(recency, 'read_metadata', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'different dataset'):
                recency.lock_revision(self.root, self.dataset, self.previous, 'wrong-source')

    def test_concurrent_run_not_taken_over(self):
        root, _, _, _ = recency.lock_revision(self.root, self.dataset, self.previous, 'busy')
        (root / 'running.lock').write_text('other process')
        with self.assertRaises(FileExistsError):
            recency.run_revision(workspace=self.root, dataset=self.dataset, previous=self.previous, research_id='busy')
        self.assertEqual((root/'running.lock').read_text(), 'other process')

    def test_budget_exhaustion_preserves_incomplete_not_rejection(self):
        root, _, _, _ = recency.lock_revision(self.root, self.dataset, self.previous, 'budget')
        original.atomic_json(root/'state.json', {'fit_attempts': 0, 'completed_fits': 0, 'elapsed_seconds': 9999.})
        data = {'manifest': original.inspect_forecast_dataset(self.dataset)['manifest']}
        with patch.object(original, 'load_data', return_value=data):
            with self.assertRaises(TimeoutError):
                recency.run_revision(workspace=self.root, dataset=self.dataset, previous=self.previous, research_id='budget')
        self.assertFalse((root/'manifest.json').exists())
        self.assertFalse((root/'running.lock').exists())
        self.assertEqual(json.loads((root/'state.json').read_text())['status'], 'INCOMPLETE_NO_SELECTION')

    def test_complete_synthetic_comparison_and_no_refit(self):
        data = {'manifest': original.inspect_forecast_dataset(self.dataset)['manifest']}
        def parts(d, f, h, m):
            return (*fake_parts(f), recency.window_bounds(data['manifest'])[f'f{f:02}-M{m:02}'])
        with patch.object(original, 'load_data', return_value=data), \
             patch.object(recency, 'recent_inputs', side_effect=parts), \
             patch.object(recency, 'fit_model', return_value=prior_tests.SyntheticModel()) as fits:
            r = recency.run_revision(workspace=self.root, dataset=self.dataset, previous=self.previous, research_id='complete', progress=lambda _: None)
            self.assertEqual(fits.call_count, 36)
            self.assertEqual(r['conclusion'], 'BOUNDED_FORECAST_FAMILY_CLOSED_NO_SUPPORTED_MODEL')
            self.assertEqual(len(r['primary_baseline_scores']), 13)
            again = recency.run_revision(workspace=self.root, dataset=self.dataset, previous=self.previous, research_id='complete', progress=lambda _: None)
            self.assertEqual(r, again)
            self.assertEqual(fits.call_count, 36)
        root = self.root / recency.OUTPUT / 'complete'
        self.assertEqual(len(list((root/'cells').iterdir())), 126)
        self.assertFalse((root/'running.lock').exists())
        (root/'report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            recency.inspect_revision(root)

    def test_cli_missing_report_fails_safely(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(['inspect', '--research', str(self.root/'absent')]), 1)
