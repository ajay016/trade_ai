"""Offline forecast math, FIT/CAL isolation and immutable experiment checks."""

import copy
import io
import json
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np
from threadpoolctl import threadpool_limits

from trading_app.decision_episodes.forecast_models import (
    Encoder, MODEL_SETTINGS, baseline_forecasts, fit_checked, fit_model,
)
from trading_app.decision_episodes.forecast_metrics import conditions, development_gate, score, weekly_difference_ci
from trading_app.decision_episodes.forecast_research import (
    SPEC, cell_inputs, inspect_research, load_data, lock_request, read_cell, run_research, save_cell,
)
from trading_app.services.market_prediction_research import main


SCHEMA = [{'name': 'M1.atr20', 'group': 'BASIC', 'categories': None},
          {'name': 'M1.return_5', 'group': 'BASIC', 'categories': None},
          {'name': 'M5.efficiency_20', 'group': 'GRAPH', 'categories': None},
          {'name': 'setup', 'group': 'SETUP', 'categories': ['ABSENT', 'FORMING', 'TRIGGERED']}]


class SyntheticModel:
    encoder = SimpleNamespace(rules=[('test',)])

    def predict(self, X, scale):
        q = np.zeros((len(X), 3, 3))
        q[:, :, 0], q[:, :, 2] = -2, 2
        q[:, 1:, 0] = 0
        return q, np.full(len(X), .5)


class ForecastMathTests(TestCase):
    def setUp(self):
        rng = np.random.default_rng(19)
        self.X = rng.normal(size=(200, 4))
        self.X[:, 0] = np.abs(self.X[:, 0]) + 1
        self.X[:, 3] = rng.integers(0, 3, 200)
        endpoint = self.X[:, 1]*2 + rng.normal(0, .1, 200)
        self.y = np.column_stack((endpoint, np.maximum(0, endpoint)+1, np.maximum(0, -endpoint)+1))

    def test_encoder_drops_fit_missing_and_constant_columns(self):
        X = self.X.copy()
        X[:, 0] = 1
        X[:, 2] = np.nan
        e = Encoder().fit(X, SCHEMA, 'SETUP')
        self.assertFalse(any(rule[1] in (0, 2) for rule in e.rules))

    def test_encoder_unchanged_by_validation_values(self):
        e = Encoder().fit(self.X[:100], SCHEMA, 'SETUP')
        before = copy.deepcopy(e.rules)
        z = self.X[100:].copy()
        z[:, 1] = 1e8
        e.transform(z)
        self.assertEqual(before, e.rules)
        self.assertLessEqual(np.abs(e.transform(z)).max(), 10)

    def test_categories_are_nominal_and_future_unknown_safe(self):
        e = Encoder().fit(self.X, SCHEMA, 'SETUP')
        self.assertEqual(len([r for r in e.rules if r[0] == 'category']), 3)
        z = self.X[:1].copy()
        z[:, 3] = 10
        a = e.transform(z)
        self.assertTrue(all(a[0, i] == 0 for i, r in enumerate(e.rules) if r[0] == 'category'))

    def test_group_ablation(self):
        e = Encoder().fit(self.X, SCHEMA, 'BASIC')
        self.assertTrue(all(rule[1] in (0, 1) for rule in e.rules))

    def test_missing_imputed_from_fit_and_flagged(self):
        X = self.X.copy()
        X[:10, 1] = np.nan
        e = Encoder().fit(X, SCHEMA, 'BASIC')
        a = e.transform(X)
        self.assertTrue(np.isfinite(a).all())
        j = next(i for i, r in enumerate(e.rules) if r[0] == 'missing')
        self.assertTrue((a[:10, j] == 1).all())

    def fit(self, family):
        calls = []
        def counted(model, X, y):
            calls.append(len(X))
            fit_checked(model, X, y)
        settings = {**MODEL_SETTINGS, 'tree_max_iter': 3, 'tree_min_samples_leaf': 10}
        with threadpool_limits(limits=2):
            model = fit_model(family, 'SETUP', SCHEMA, self.X[:100], self.y[:100], np.ones(100),
                              self.X[100:150], self.y[100:150], np.ones(50), counted, settings)
            q, p = model.predict(self.X[150:], np.ones(50))
        return model, q, p, calls

    def test_linear_fits_and_calibration(self):
        model, q, p, calls = self.fit('LINEAR')
        self.assertEqual(calls, [100, 100, 50])
        self.assertEqual(q.shape, (50, 3, 3))
        self.assertTrue((np.diff(q, axis=2) >= 0).all())
        self.assertTrue(((p > 0) & (p < 1)).all())

    def test_tree_has_no_random_early_stopping_split(self):
        model, q, p, calls = self.fit('TREE')
        self.assertEqual(calls, [100, 100, 100, 100, 50])
        self.assertTrue(all(not r.early_stopping for r in model.regressors))
        self.assertFalse(model.classifier.early_stopping)

    def test_validation_prediction_does_not_refit(self):
        model, q, p, calls = self.fit('LINEAR')
        before = model.residual_quantiles.copy()
        with threadpool_limits(limits=2):
            model.predict(self.X[:5]*20, np.ones(5))
        np.testing.assert_array_equal(before, model.residual_quantiles)
        self.assertEqual(len(calls), 3)

    def test_uncertainty_scales_with_past_volatility(self):
        model, q, p, calls = self.fit('LINEAR')
        with threadpool_limits(limits=2):
            q2, _ = model.predict(self.X[150:], np.full(50, 2))
        np.testing.assert_allclose(q2, q*2)

    def test_baselines_hand_calculation(self):
        y = np.array([[-2, 1, 2], [0, 2, 1], [2, 3, 0]], dtype=float)
        b = baseline_forecasts(y, np.ones(3), np.array([2.0]), np.array([3.0]))
        np.testing.assert_allclose(b['EMPIRICAL'][0][0, :, 1], [0, 4, 2])
        self.assertEqual(b['ZERO'][0][0, 0, 1], 0)
        self.assertEqual(b['MOMENTUM'][0][0, 0, 1], 3)
        self.assertEqual(b['MOMENTUM'][1][0], .55)

    def test_scores_and_conditional_direction(self):
        y = np.array([[1, 2, 0], [-1, 0, 2], [0, 1, 1]], dtype=float)
        q = np.stack((y-1, y, y+1), axis=2)
        s = score(y, q, np.array([.8, .2, .5]))
        self.assertAlmostEqual(s['brier'], .04)
        self.assertEqual(s['flat_rows'], 1)
        self.assertEqual(s['nonflat_rows'], 2)
        self.assertEqual(s['balanced_accuracy'], 1)
        self.assertEqual(s['mae'], [0, 0, 0])
        self.assertEqual(s['coverage80'], [1, 1, 1])
        self.assertEqual(s['width80'], [2, 2, 2])

    def test_bad_forecast_inputs_rejected(self):
        y = self.y[:3]
        q = np.stack((y+1, y, y-1), axis=2)
        with self.assertRaises(ValueError):
            score(y, q, np.ones(3)*.5)
        with self.assertRaises(ValueError):
            score(y, np.ones((3, 3, 3))*np.nan, np.ones(3)*.5)

    def test_weekly_blocks_not_row_resampling(self):
        t = np.arange(1000)*300+1700000000
        result = weekly_difference_ci(t, np.ones(1000))
        self.assertLess(result['weeks'], 3)
        self.assertEqual(result['lower95'], 1)
        self.assertEqual(result['upper95'], 1)

    def test_market_conditions_use_fit_cutoffs(self):
        masks = conditions(np.array([0, 9*3600, 14*3600, 18*3600]), np.array([1, 2, 3, 100]),
                           np.array([.9, .1, np.nan, .8]), np.array([1, 2, 3]))
        self.assertTrue(masks['HIGH_VOL'][-1])
        self.assertTrue(masks['ASIA_00_08'][0])
        self.assertFalse(masks['PAST_TREND_EFF_GE_0_5'][2])

    def test_gate_requires_all_primary_checks(self):
        base = {'mae': [10, 1, 1], 'mean_pinball': 10, 'brier': .25}
        c = {'mae': [9, 1, 1], 'mean_pinball': 9, 'brier': .23, 'coverage80': [.8]*3, 'balanced_accuracy': .55}
        f = [{'candidate': c, 'baselines': {'ZERO': base}}]*3
        ci = {'weeks': 15, 'lower95': .1}
        self.assertTrue(development_gate(c, {'ZERO': base}, f, ci)['supported_for_separate_final_test_planning'])
        ci['lower95'] = -.1
        self.assertFalse(development_gate(c, {'ZERO': base}, f, ci)['supported_for_separate_final_test_planning'])

    def test_fixed_budget_and_six_configs(self):
        self.assertEqual(SPEC['fold_ids'], [1, 10, 20])
        self.assertEqual(len(SPEC['configurations']), 6)
        self.assertEqual(SPEC['primary_horizon'], 60)
        self.assertEqual(SPEC['max_fit_rows'], 20000)


class ResearchArtifactTests(TestCase):
    @classmethod
    def setUpClass(cls):
        from test_decision_episode_chart import build_fixture
        from trading_app.decision_episodes.chart_dataset import build_chart_dataset
        from trading_app.decision_episodes.setup_dataset import build_setup_dataset
        from trading_app.decision_episodes.outcome_dataset import build_outcome_dataset
        from trading_app.decision_episodes.forecast_dataset import build_forecast_dataset
        cls.tmp = TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        p, _ = build_fixture(cls.root)
        kw = dict(workspace=cls.root, protocol_path=p)
        chart = build_chart_dataset(**kw, dataset_id='chart')
        setups = build_setup_dataset(**kw, dataset_id='setups')
        labels = build_outcome_dataset(**kw, dataset_id='labels')
        cls.dataset = build_forecast_dataset(**kw, chart_path=chart, setup_path=setups, label_path=labels, dataset_id='prediction')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_load_bound_matrices(self):
        d = load_data(self.dataset)
        self.assertEqual(len(d['times']), 25)
        self.assertTrue((d['roles'][:, 0] == 1).all())

    def test_insufficient_data_fails_instead_of_model_claim(self):
        d = load_data(self.dataset)
        with self.assertRaisesRegex(ValueError, 'insufficient'):
            cell_inputs(d, 1, 60)

    def test_lock_idempotent_and_detects_changed_spec(self):
        root, _, req = lock_request(self.root, self.dataset, 'locked')
        self.assertEqual(req, lock_request(self.root, self.dataset, 'locked')[2])
        r = json.loads((root/'request.json').read_text())
        r['specification']['primary_horizon'] = 15
        (root/'request.json').write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError, 'frozen request'):
            lock_request(self.root, self.dataset, 'locked')

    def test_reserved_path_rejected_before_read(self):
        with self.assertRaises(ValueError):
            lock_request(self.root, self.root/'data/p2', 'forbidden')

    def test_run_failure_preserves_lock_and_state_evidence(self):
        with self.assertRaisesRegex(ValueError, 'insufficient'):
            run_research(workspace=self.root, dataset=self.dataset, research_id='small', progress=lambda _: None)
        root = self.root/'data/research/xauusd/market_prediction/small'
        self.assertTrue((root/'request.json').exists())
        self.assertFalse((root/'running.lock').exists())
        self.assertFalse((root/'report.json').exists())
        self.assertEqual(json.loads((root/'state.json').read_text())['status'], 'INCOMPLETE_NO_SELECTION')

    def test_concurrent_run_rejected(self):
        root, _, _ = lock_request(self.root, self.dataset, 'concurrent')
        (root/'running.lock').write_text('already running')
        with self.assertRaises(FileExistsError):
            run_research(workspace=self.root, dataset=self.dataset, research_id='concurrent')
        self.assertTrue((root/'running.lock').exists())

    def test_saved_cell_corruption_detected_without_unpickling(self):
        parent = self.root/'cells'
        parent.mkdir(exist_ok=True)
        y = np.ones((110, 3))
        q = np.stack((y-1, y, y+1), axis=2)
        save_cell(parent, 'test', 'abc', y, q, np.full(110, .5), np.arange(110)*300,
                  np.ones(110), np.ones(110), np.ones(200), {'configuration': 'ZERO'})
        self.assertEqual(read_cell(parent/'test')['overall']['rows'], 110)
        (parent/'test/predictions.npz').write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            read_cell(parent/'test')

    def test_cli_missing_artifact_is_safe_error(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(['inspect', '--research', str(self.root/'missing')]), 1)

    def test_complete_runner_resume_and_report_integrity(self):
        def inputs(data, fold_id, horizon):
            n = 200
            x = np.ones((n, 4))
            y = np.column_stack((np.where(np.arange(n)%2, 1., -1.), np.ones(n)*2, np.ones(n)*2))
            t = np.arange(n)*300+1700000000+fold_id*31*86400
            part = {'X': x, 'y': y, 'time': t, 'scale': np.ones(n), 'reference': np.ones(n)*2000}
            return [part, part, part], {'FIT': n, 'CALIBRATION': n, 'VALIDATION': n}, SCHEMA, np.zeros(n), np.zeros(n), {'median': 1, 'floor': .01}
        with patch('trading_app.decision_episodes.forecast_research.load_data', return_value={}), \
             patch('trading_app.decision_episodes.forecast_research.cell_inputs', side_effect=inputs), \
             patch('trading_app.decision_episodes.forecast_research.fit_model', return_value=SyntheticModel()) as fits:
            report = run_research(workspace=self.root, dataset=self.dataset, research_id='completed', progress=lambda _: None)
            self.assertEqual(fits.call_count, 54)
            self.assertIsNone(report['nominee'])
            self.assertEqual(report['status'], 'COMPARISON_COMPLETE')
            again = run_research(workspace=self.root, dataset=self.dataset, research_id='completed', progress=lambda _: None)
            self.assertEqual(fits.call_count, 54)
            self.assertEqual(again['scores'], report['scores'])
        root = self.root/'data/research/xauusd/market_prediction/completed'
        self.assertEqual(len(list((root/'cells').iterdir())), 81)
        self.assertFalse((root/'running.lock').exists())
        (root/'report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            inspect_research(root)
