"""Paired C3 isolation, unchanged control, provenance and artifact tests."""

import copy
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from threadpoolctl import threadpool_limits

import test_market_prediction_research as prior_tests
import test_market_prediction_recency as recency_tests
from trading_app.decision_episodes import context_research as c3
from trading_app.decision_episodes import forecast_research as original
from trading_app.decision_episodes.context_audit import audit_context, OUTPUT as AUDIT_ROOT
from trading_app.decision_episodes.context_dataset import build_context_dataset
from trading_app.decision_episodes.forecast_models import Encoder, MODEL_SETTINGS, fit_model, fit_checked
from trading_app.services.market_prediction_context_research import main


def context_parts(fold_id):
    parts, available, schema, momentum, efficiency, rule = recency_tests.fake_parts(fold_id)
    parts = [{**p, 'X': np.column_stack((p['X'], np.ones((len(p['y']), 34))))} for p in parts]
    return parts, available, schema+copy.deepcopy(c3.CONTEXT_SCHEMA), momentum, efficiency, rule


class ComparisonMathTests(TestCase):
    def test_exact_budget_and_unchanged_gates(self):
        self.assertEqual(c3.CONFIGURATIONS, ['TREE_GRAPH', 'TREE_GRAPH_CONTEXT'])
        self.assertEqual(len(c3.CONTEXT_SCHEMA), 34)
        self.assertEqual(len(c3.BASELINES), 5)
        for key in ('model_settings', 'gate', 'fold_ids', 'max_fit_rows', 'horizons', 'primary_horizon'):
            self.assertEqual(c3.SPEC[key], original.SPEC[key])
        self.assertEqual(c3.SPEC['nominal_cells'], 63)
        self.assertEqual(c3.SPEC['nominal_estimator_fits'], 90)

    def test_context_exposed_only_for_with_and_schema_not_mutated(self):
        schema = prior_tests.SCHEMA+copy.deepcopy(c3.CONTEXT_SCHEMA)
        before = copy.deepcopy(schema)
        without = c3.configuration_schema(schema, 'TREE_GRAPH')
        with_context = c3.configuration_schema(schema, 'TREE_GRAPH_CONTEXT')
        self.assertEqual(without, schema)
        self.assertEqual(with_context[:4], schema[:4])
        self.assertTrue(all(c['group'] == 'GRAPH' for c in with_context[4:]))
        self.assertEqual(schema, before)

    def test_unknown_configuration_and_incomplete_schema_rejected(self):
        schema = prior_tests.SCHEMA+c3.CONTEXT_SCHEMA
        for s, n in ((schema, 'TREE_SETUP'), (schema[:-1], 'TREE_GRAPH')):
            with self.assertRaises(ValueError):
                c3.configuration_schema(s, n)

    def test_encoder_control_ignores_context_and_both_ignore_setup(self):
        X = np.random.default_rng(4).normal(size=(250, 38))
        schema = prior_tests.SCHEMA+c3.CONTEXT_SCHEMA
        a = Encoder().fit(X, c3.configuration_schema(schema, 'TREE_GRAPH'), 'GRAPH')
        b = Encoder().fit(X[:, :4], prior_tests.SCHEMA, 'GRAPH')
        self.assertEqual(a.rules, b.rules)
        np.testing.assert_array_equal(a.transform(X), b.transform(X[:, :4]))
        w = Encoder().fit(X, c3.configuration_schema(schema, 'TREE_GRAPH_CONTEXT'), 'GRAPH')
        self.assertTrue(any(r[1] >= 4 for r in w.rules))
        self.assertTrue(all(r[1] != 3 for r in a.rules+w.rules))

    def test_future_context_values_do_not_change_encoder(self):
        X = np.random.default_rng(5).normal(size=(100, 38))
        schema = c3.configuration_schema(prior_tests.SCHEMA+c3.CONTEXT_SCHEMA, 'TREE_GRAPH_CONTEXT')
        encoder = Encoder().fit(X, schema, 'GRAPH')
        before = copy.deepcopy(encoder.rules)
        X[:, 4:] = 1e9
        self.assertTrue(np.isfinite(encoder.transform(X)).all())
        self.assertEqual(encoder.rules, before)

    def test_real_estimator_with_context_fits_only_fit_and_cal(self):
        X = np.random.default_rng(6).normal(size=(300, 38))
        y = np.column_stack((X[:, 4], abs(X[:, 4])+1, abs(X[:, 5])+1))
        schema = c3.configuration_schema(prior_tests.SCHEMA+c3.CONTEXT_SCHEMA, 'TREE_GRAPH_CONTEXT')
        calls = []
        def counted(m, x, target):
            calls.append(len(x))
            fit_checked(m, x, target)
        settings = {**MODEL_SETTINGS, 'tree_max_iter': 3, 'tree_min_samples_leaf': 10}
        with threadpool_limits(limits=2):
            model = fit_model('TREE', 'GRAPH', schema, X[:180], y[:180], np.ones(180),
                              X[180:240], y[180:240], np.ones(60), counted, settings)
            q, p = model.predict(X[240:], np.ones(60))
        self.assertEqual(calls, [180, 180, 180, 180, 60])
        self.assertEqual(q.shape, (60, 3, 3))
        self.assertTrue((np.diff(q, axis=2) >= 0).all())
        self.assertTrue(((p > 0) & (p < 1)).all())

    def test_paired_delta_hand_calculation(self):
        y = np.array([[1, 2, 1], [-1, 1, 2.]])
        q = np.zeros((2, 3, 3))
        q[:, :, 0], q[:, :, 2] = -3, 3
        a = {'y': y, 'q': q, 'p': np.full(2, .5), 'time': np.array([1700000000, 1700000300])}
        improved = {**a, 'q': q.copy(), 'p': np.array([.75, .25])}
        improved['q'][:, 0, 1] = y[:, 0]*.5
        d = c3.paired_delta(improved, a)
        self.assertEqual(d['endpoint_mae_improvement_fraction'], .5)
        self.assertEqual(d['brier_improvement_fraction'], .75)
        self.assertEqual(d['accuracy_change_percentage_points'], 50)
        self.assertEqual(d['weekly_endpoint_error_improvement']['mean'], .5)

    def test_unpaired_comparison_rejected(self):
        a = {'time': np.arange(3), 'y': np.ones((3, 3))}
        with self.assertRaises(ValueError):
            c3.paired_delta(a, {**a, 'time': a['time']+1})

    def test_zero_error_or_absent_direction_has_no_fractional_gain(self):
        a = {'time': np.arange(3), 'y': np.zeros((3, 3)), 'q': np.zeros((3, 3, 3)), 'p': np.ones(3)*.5}
        d = c3.paired_delta(a, a)
        for key in ('endpoint_mae_improvement_fraction', 'brier_improvement_fraction', 'accuracy_change_percentage_points',
                    'balanced_accuracy_change_percentage_points', 'mean_pinball_improvement_fraction'):
            self.assertIsNone(d[key])


class ComparisonArtifactTests(TestCase):
    @classmethod
    def setUpClass(cls):
        prior_tests.ResearchArtifactTests.setUpClass()
        cls.root = prior_tests.ResearchArtifactTests.root
        cls.dataset = prior_tests.ResearchArtifactTests.dataset
        audit_context(workspace=cls.root, dataset=cls.dataset, audit_id='c1')
        cls.context = build_context_dataset(workspace=cls.root, dataset=cls.dataset, audit=cls.root/AUDIT_ROOT/'c1', dataset_id='c2')
        with patch.object(original, 'load_data', return_value={}), \
             patch.object(original, 'cell_inputs', side_effect=lambda d, f, h: recency_tests.fake_parts(f)), \
             patch.object(original, 'fit_model', return_value=prior_tests.SyntheticModel()):
            original.run_research(workspace=cls.root, dataset=cls.dataset, research_id='prior', progress=lambda _: None)
        cls.previous = cls.root/original.OUTPUT/'prior'

    @classmethod
    def tearDownClass(cls):
        prior_tests.ResearchArtifactTests.tearDownClass()

    def args(self, name):
        return dict(workspace=self.root, dataset=self.dataset, context=self.context, previous=self.previous, research_id=name)

    def lock(self, name):
        return c3.lock_comparison(self.root, self.dataset, self.context, self.previous, name)

    def test_real_sidecar_join_preserves_original_arrays(self):
        data = original.load_data(self.dataset)
        before = data['X'].copy()
        joined = c3.append_context(data, self.context)
        np.testing.assert_array_equal(joined['X'][:, :before.shape[1]], before)
        self.assertEqual(joined['X'].shape, (25, before.shape[1]+34))
        for key in ('y', 'valid', 'roles', 'reference', 'times'):
            self.assertIs(joined[key], data[key])
        self.assertEqual(len(data['manifest']['contract']['features']), before.shape[1])

    def test_sidecar_timestamp_mismatch_rejected(self):
        data = original.load_data(self.dataset)
        data['times'] = data['times']+300
        with self.assertRaisesRegex(ValueError, 'timestamps differ'):
            c3.append_context(data, self.context)

    def test_sidecar_row_count_mismatch_rejected(self):
        data = original.load_data(self.dataset)
        data['X'] = data['X'][:-1]
        with self.assertRaisesRegex(ValueError, 'row count differs'):
            c3.append_context(data, self.context)

    def test_sidecar_partition_mismatch_rejected(self):
        data = original.load_data(self.dataset)
        for r in data['manifest']['files']:
            if r.get('table') == 'features':
                r['path'] = '1900-01.features.npz'
        with self.assertRaisesRegex(ValueError, 'partition inventory'):
            c3.append_context(data, self.context)

    def test_lock_idempotent(self):
        self.assertEqual(self.lock('lock'), self.lock('lock'))

    def test_changed_request_cannot_reuse_id(self):
        root, *_ = self.lock('changed')
        r = json.loads((root/'request.json').read_text())
        r['versions']['numpy'] = 'changed'
        (root/'request.json').write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError, 'frozen C3 request differs'):
            self.lock('changed')

    def test_reserved_inputs_rejected_before_inspection(self):
        with patch.object(original, 'inspect_forecast_dataset') as inspect:
            for which in ('dataset', 'context', 'previous'):
                args = self.args('reserved')
                args[which] = self.root/'data/p2'
                with self.assertRaises(ValueError):
                    c3.lock_comparison(**args)
            inspect.assert_not_called()

    def test_sidecar_parent_binding_rejected(self):
        reader = c3.read_metadata
        def changed(path):
            r, *rest = reader(path)
            if path == self.context/'manifest.json':
                r['binding']['parent']['sha256'] = 'wrong'
            return (r, *rest)
        with patch.object(c3, 'read_metadata', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'different parent'):
                self.lock('wrong-parent')

    def test_original_version_change_rejected(self):
        reader = c3.read_metadata
        def changed(path):
            r, *rest = reader(path)
            if path == self.previous/'request.json':
                r['versions']['numpy'] = 'wrong'
            return (r, *rest)
        with patch.object(c3, 'read_metadata', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'versions changed'):
                self.lock('wrong-version')

    def test_concurrent_run_preserves_other_lock(self):
        root, *_ = self.lock('busy')
        (root/'running.lock').write_text('other process')
        with self.assertRaises(FileExistsError):
            c3.run_comparison(**self.args('busy'))
        self.assertEqual((root/'running.lock').read_text(), 'other process')

    def test_budget_exhaustion_is_not_rejection(self):
        root, *_ = self.lock('budget')
        original.atomic_json(root/'state.json', dict(fit_attempts=0, completed_fits=0, elapsed_seconds=9999.))
        with self.assertRaises(TimeoutError):
            c3.run_comparison(**self.args('budget'))
        self.assertEqual(json.loads((root/'state.json').read_text())['status'], 'INCOMPLETE_NO_SELECTION')
        self.assertFalse((root/'manifest.json').exists())
        self.assertFalse((root/'running.lock').exists())

    def synthetic_run(self, name):
        with patch.object(original, 'load_data', return_value={}), \
             patch.object(c3, 'append_context', return_value={}), \
             patch.object(original, 'cell_inputs', side_effect=lambda d, f, h: context_parts(f)), \
             patch.object(c3, 'fit_model', return_value=prior_tests.SyntheticModel()) as fit:
            r = c3.run_comparison(**self.args(name), progress=lambda _: None)
        return r, fit.call_count

    def test_complete_comparison_resume_no_refit_and_inspect_no_unpickle(self):
        r, calls = self.synthetic_run('complete')
        self.assertEqual(calls, 18)
        self.assertEqual(r['conclusion'], 'CONTEXT_HYPOTHESIS_CLOSED_NO_SUPPORTED_MODEL')
        self.assertIsNone(r['nominee'])
        self.assertFalse(r['test_opened'])
        self.assertFalse(r['orders_enabled'])
        self.assertTrue(r['ml_training_performed'])
        self.assertEqual(r['control_reproduction']['60']['q_max_abs_difference'], 0)
        root = self.root/c3.OUTPUT/'complete'
        self.assertEqual(len(list((root/'cells').iterdir())), 63)
        with patch.object(c3, 'fit_model', side_effect=AssertionError('refit')), \
             patch('joblib.load', side_effect=AssertionError('unpickle')):
            self.assertEqual(c3.run_comparison(**self.args('complete')), r)
            self.assertEqual(c3.inspect_comparison(root), r)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(['inspect', '--research', str(root)]), 0)
            self.assertIn('NOT final test', out.getvalue())
        # Completed cell payloads are integrity checked, not blindly trusted.
        payload = root/'cells/f01-h15-TREE_GRAPH/predictions.npz'
        with payload.open('ab') as handle:
            handle.write(b'corrupt')
        with self.assertRaises(ValueError):
            c3.inspect_comparison(root)

    def test_report_tampering_detected(self):
        self.synthetic_run('report-corruption')
        root = self.root/c3.OUTPUT/'report-corruption'
        (root/'report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            c3.inspect_comparison(root)

    def test_nonreproduced_control_stops_without_final_report(self):
        load = original.load_predictions
        def changed(root, name, horizon):
            a = load(root, name, horizon)
            if root == self.previous:
                a['q'] = a['q']+1
            return a
        with patch.object(original, 'load_predictions', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'control failed to reproduce'):
                self.synthetic_run('bad-control')
        root = self.root/c3.OUTPUT/'bad-control'
        self.assertFalse((root/'manifest.json').exists())
        self.assertEqual(json.loads((root/'state.json').read_text())['status'], 'INCOMPLETE_NO_SELECTION')
        # With the fixture restored, all cells are verified/reused; no fits repeat.
        _, calls = self.synthetic_run('bad-control')
        self.assertEqual(calls, 0)

    def test_cli_absent_artifact_fails_safely(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(['inspect', '--research', str(self.root/'absent')]), 1)
