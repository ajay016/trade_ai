"""S2 offline architecture, training isolation, matched sampling and persistence."""

import copy
import io
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
import importlib.util

import numpy as np
from threadpoolctl import threadpool_limits

from trading_app.decision_episodes import sequence_models as models, sequence_research as research
from trading_app.decision_episodes.artifacts import read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.context_dataset import build_context_dataset
from trading_app.decision_episodes.sequence_dataset import build_sequence_dataset, load_sequence_dataset
from trading_app.services.market_prediction_sequence_research import main
import test_chart_context_audit as fixtures
import test_market_prediction_context as windows_fixture
import test_market_prediction_sequences as sequence_fixture

HAS_TORCH = importlib.util.find_spec('torch') is not None


@skipUnless(HAS_TORCH, 'optional CPU Torch dependency not installed')
class NeuralTests(TestCase):
    def test_parameter_count_output_shape_and_repeatability(self):
        torch = models.torch_runtime()
        a, b = models.make_tcn(1729).eval(), models.make_tcn(1729).eval()
        self.assertEqual(sum(p.numel() for p in a.parameters()), 70988)
        x = [torch.zeros(2, n, 7) for n in (96, 48)]
        self.assertEqual(tuple(a(x).shape), (2, 3, 4))
        torch.testing.assert_close(a(x), b(x), rtol=0, atol=0)

    def test_convolutions_do_not_see_future_steps(self):
        torch = models.torch_runtime()
        model = models.make_tcn(1729).eval()
        x = torch.randn(2, 7, 96)
        y = x.clone()
        y[:, :, 30:] += 100
        with torch.no_grad():
            torch.testing.assert_close(model.branches[0](x)[:, :, :30], model.branches[0](y)[:, :, :30], rtol=0, atol=0)

    def test_wholly_missing_branch_has_zero_embedding(self):
        torch = models.torch_runtime()
        model = models.make_tcn(1).eval()
        a = [torch.randn(3, n, 7) for n in (96, 48)]
        for x in a:
            x[:, :, 6] = 0
        b = [x*100 for x in a]
        with torch.no_grad():
            torch.testing.assert_close(model(a), model(b), rtol=0, atol=0)

    def test_invalid_horizons_and_flat_direction_have_zero_gradient(self):
        torch = models.torch_runtime()
        pred = torch.zeros(2, 3, 4, requires_grad=True)
        target = torch.zeros(2, 3, 3)
        target[:, 1:] = float('nan')
        valid = torch.tensor([[True, False, False]]*2)
        loss = models.masked_loss(pred, target, valid)
        loss.backward()
        self.assertTrue(torch.isfinite(loss))
        self.assertEqual(pred.grad[:, 1:].abs().sum(), 0)
        self.assertEqual(pred.grad[:, :, 3].abs().sum(), 0)

    def test_real_backprop_learns_synthetic_constant_not_market_accuracy(self):
        torch = models.torch_runtime()
        model = models.make_tcn(19)
        x = [torch.zeros(8, n, 7) for n in (96, 48)]
        for a in x:
            a[:, :, 6] = 1
        target = torch.ones(8, 3, 3)*.2
        valid = torch.ones(8, 3, dtype=torch.bool)
        opt = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=.01)
        model.eval()
        before = models.masked_loss(model(x), target, valid).item()
        model.train()
        for _ in range(12):
            opt.zero_grad()
            loss = models.masked_loss(model(x), target, valid)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
            opt.step()
        model.eval()
        self.assertLess(models.masked_loss(model(x), target, valid).item(), before)

    def test_training_only_receives_selected_fit_rows(self):
        data = sequence_fixture.compact(windows_fixture.chart_rows(120))
        n = len(data['time_utc_s'])
        y = np.ones((n, 3, 3))
        valid = np.ones((n, 3), dtype=bool)
        ids = np.arange(8)
        other = y.copy()
        other[8:] = 9999
        kwargs = dict(budget=lambda: None, progress=lambda e, v: None, epochs=1)
        a, _ = models.train_tcn(data, ids, np.ones(n), y, valid, 4, **kwargs)
        b, _ = models.train_tcn(data, ids, np.ones(n), other, valid, 4, **kwargs)
        for key in a.state_dict():
            models.torch_runtime().testing.assert_close(a.state_dict()[key], b.state_dict()[key], rtol=0, atol=0)
        result = models.predict_tcn(a, data, np.arange(8, n), np.ones(n))
        self.assertTrue(np.isfinite(result).all())
        self.assertTrue(((result[:, :, 3] >= 0) & (result[:, :, 3] <= 1)).all())

    def test_training_budget_checked_before_batch(self):
        with self.assertRaises(TimeoutError):
            models.train_tcn({}, np.arange(1), np.ones(1), np.ones((1, 3, 3)), np.ones((1, 3), bool), 1,
                             budget=lambda: (_ for _ in ()).throw(TimeoutError()), progress=lambda *a: None, epochs=1)


class LinearAndSamplingTests(TestCase):
    def test_zero_error_reference_does_not_divide_by_zero_or_claim_skill(self):
        r = research.checked_gate({}, {'perfect': {'mae': [0], 'mean_pinball': 0, 'brier': .1}}, [], {})
        self.assertFalse(r['supported_for_separate_final_test_planning'])

    def test_linear_no_clipping_fit_transform_and_calibration(self):
        rng = np.random.default_rng(17)
        X = rng.normal(size=(200, 20))
        X[:, 0] = 0
        y = np.column_stack((X[:, 2], np.abs(X[:, 2])+1, np.ones(200)))
        with threadpool_limits(limits=2):
            model = models.LinearSequence().fit(X[:100], y[:100], np.ones(100))
            self.assertFalse(model.columns[0])
            mean = model.mean.copy()
            self.assertGreater(np.abs(model.transform(X[100:]*100)).max(), 10)
            cp, prob = model.raw(X[100:150])
            cal = models.Calibration.fit(cp, prob, y[100:150], np.ones(50))
            vp, p = model.raw(X[150:])
            q, p = cal.predict(vp, p, np.ones(50))
        np.testing.assert_array_equal(mean, model.mean)
        self.assertTrue((np.diff(q, axis=2) >= 0).all())
        self.assertTrue((q[:, 1:] >= 0).all())
        self.assertTrue(((p > 0) & (p < 1)).all())

    def test_calibration_residuals_hand_calculated(self):
        point = np.zeros((3, 3))
        y = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4.]])
        c = models.Calibration.fit(point, np.full(3, .5), y, np.ones(3))
        np.testing.assert_allclose(c.residuals, np.quantile(y, [.1, .5, .9], axis=0).T)
        self.assertIsNone(c.classifier)

    def fixture(self):
        n = 23000
        roles = np.zeros((n, 1), np.int8)
        roles[:21000] = 1
        roles[21000:22000] = 2
        roles[22000:] = 3
        d = dict(roles=roles, valid=np.ones((n, 3), bool), manifest={'folds': [{'fold_id': 1}]})
        d['valid'][::11, 2] = False
        return d, dict(past_atr20=np.ones(n))

    def test_shared_pool_keeps_some_invalid_horizons_without_dropping_other_horizons(self):
        data, seq = self.fixture()
        ids, scale, rule = research.fold_inputs(data, seq, 1)
        self.assertEqual(len(ids[0]), 20000)
        self.assertTrue((~data['valid'][ids[0], 2]).any())
        self.assertEqual(len(ids[1]), 1000)
        self.assertEqual(len(ids[2]), 1000)
        self.assertEqual((ids[0][0], ids[0][-1]), (0, 20999))

    def test_scale_fit_only(self):
        d, seq = self.fixture()
        _, _, rule = research.fold_inputs(d, seq, 1)
        seq['past_atr20'][21000:] = 10000
        _, _, changed = research.fold_inputs(d, seq, 1)
        self.assertEqual(rule, changed)

    def test_short_fold_refused(self):
        d, seq = self.fixture()
        d['valid'][22000:, 2] = False
        with self.assertRaisesRegex(ValueError, 'insufficient'):
            research.fold_inputs(d, seq, 1)


@skipUnless(HAS_TORCH, 'optional CPU Torch dependency not installed')
class ArtifactTests(TestCase):
    def setUp(self):
        import test_market_prediction_research as original_tests
        fixture = type('BoundFixture', (original_tests.ResearchArtifactTests,), {})
        fixture.setUpClass()
        self.addCleanup(fixture.tearDownClass)
        self.root, self.dataset = fixture.root, fixture.dataset
        fixtures.audit.audit_context(workspace=self.root, dataset=self.dataset, audit_id='test')
        audit = self.root/fixtures.audit.OUTPUT/'test'
        self.context = build_context_dataset(workspace=self.root, dataset=self.dataset, audit=audit, dataset_id='context')
        self.sequence = build_sequence_dataset(workspace=self.root, dataset=self.dataset, audit=audit, dataset_id='sequences')
        self.kwargs = dict(workspace=self.root, dataset=self.dataset, context=self.context, sequences=self.sequence, research_id='research')
        self.out = self.root/research.OUTPUT/'research'

    def test_binding_lock_rejects_changed_parent(self):
        research.lock_experiment(**self.kwargs)
        m = read_metadata(self.context/'manifest.json')[0]
        m['binding']['parent']['sha256'] = 'changed'
        _write_json(self.context/'manifest.json', m)
        with self.assertRaises(ValueError):
            research.lock_experiment(**self.kwargs)

    def test_budget_preflight_stops_before_development_payloads(self):
        with patch.object(research, 'runtime_smoke', return_value={'projected_total_seconds': 99999, 'budget_feasible': False}), \
             patch.object(research.original, 'load_data', side_effect=AssertionError('must stay closed')):
            with self.assertRaises(TimeoutError):
                research.run_experiment(**self.kwargs, progress=lambda s: None)
        state = read_metadata(self.out/'state.json')[0]
        self.assertEqual(state['status'], 'INCOMPLETE_NO_SELECTION')
        self.assertEqual(state['neural_runs_started'], 0)
        self.assertFalse((self.out/'running.lock').exists())
        status = research.experiment_status(self.out)
        self.assertFalse(status['state']['development_target_payloads_opened'])
        self.assertFalse(status['state']['market_model_training_performed'])
        with self.assertRaisesRegex(ValueError, 'incomplete run preserved'):
            research.run_experiment(**self.kwargs)

    def test_wrong_root_refused(self):
        with self.assertRaises(ValueError):
            research.lock_experiment(**{**self.kwargs, 'dataset': self.root/'data/p2'})

    def test_cli_failed_inspection(self):
        with redirect_stderr(io.StringIO()) as out:
            self.assertEqual(main(['inspect', '--research', str(self.root)]), 1)
        self.assertIn('failed safely', out.getvalue())

    def test_complete_runner_bookkeeping_with_fake_estimators(self):
        # Exercise nine-seed/72-cell persistence with fake estimators. The neural
        # learning tests above exercise real gradients separately; this is NOT
        # a real market result and never leaves the temporary fixture directory.
        seq = load_sequence_dataset(self.sequence)
        n = len(seq['time_utc_s'])
        schema = [{'name': k, 'group': 'BASIC', 'categories': None} for k in ('M1.return_5', 'M5.efficiency_20')]
        data = dict(X=np.zeros((n, 2)), y=np.ones((n, 3, 3)), valid=np.ones((n, 3), bool),
                    times=seq['time_utc_s'], reference=seq['reference_bid'], manifest={'contract': {'features': schema}})
        def fake_train(*args, progress, **kwargs):
            for i in range(20): progress(i+1, .1)
            return models.make_tcn(1), [.1]*20
        def fake_predict(model, sequence, ids, scale, budget):
            return np.ones((len(ids), 3, 4))*.5
        with patch.object(research, 'runtime_smoke', return_value={'projected_total_seconds': 1, 'budget_feasible': True}), \
             patch.object(research.original, 'load_data', return_value=data), \
             patch.object(research, 'append_context', side_effect=lambda d, c: d), \
             patch.object(research, 'configuration_schema', side_effect=lambda s, n: s), \
             patch.object(research, 'fold_inputs', return_value=([np.arange(15), np.arange(15, 20), np.arange(20, n)], np.ones(n), {'median': 1, 'floor': 1})), \
             patch.object(research, 'train_tcn', side_effect=fake_train), \
             patch.object(research, 'predict_tcn', side_effect=fake_predict):
            # A module-level fitted type is needed for safe fixture joblib saving.
            import test_market_prediction_research as old_tests
            with patch.object(research, 'fit_model', return_value=old_tests.SyntheticModel()):
                report = research.run_experiment(**self.kwargs, progress=lambda s: None)
        self.assertEqual(report['fit_accounting']['neural_runs_completed'], 9)
        self.assertEqual(report['fit_accounting']['epochs_completed'], 180)
        self.assertEqual(len(list((self.out/'cells').iterdir())), 72)
        self.assertIsNone(report['nominee'])
        with patch.object(research.original, 'load_data', side_effect=AssertionError):
            self.assertEqual(research.inspect_experiment(self.out), report)
        (self.out/'report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'hash'):
            research.inspect_experiment(self.out)
