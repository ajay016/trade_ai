"""Causal pattern math and offline feature-family isolation, without MT5."""

import copy
import io
import json
from contextlib import redirect_stderr
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes.chart_features import Bar, utc
from trading_app.decision_episodes.concept_features import ConceptState, ConceptStream, FIELDS, SCHEMA
from trading_app.decision_episodes.concept_research import configuration_schema, CONFIGURATIONS
from trading_app.services.market_prediction_concepts import main
from test_market_prediction_context import chart_rows
import test_market_prediction_research as old_tests
import test_market_prediction_recency as recency_tests
from trading_app.decision_episodes import concept_research as research
from trading_app.decision_episodes.context_audit import audit_context, OUTPUT as AUDIT_ROOT
from trading_app.decision_episodes.concept_artifacts import publish_directory
from unittest.mock import Mock


def candle(i, o=100., h=101., l=99., c=100., volume=10):
    start = utc('2024-01-01T00:00:00+00:00')+timedelta(minutes=5*i)
    return Bar(start, start+timedelta(minutes=5), o, h, l, c, .1, volume)


def values(s):
    return dict(zip((k for fields in FIELDS.values() for k in fields), s.result))


def warm():
    s = ConceptState(5)
    for i in range(40):
        s.push(candle(i))
    return s


class FeatureTests(TestCase):
    def test_publish_retries_only_permission_and_never_overwrites(self):
        src, dst = Mock(), Mock()
        dst.exists.return_value = False
        src.rename.side_effect = [PermissionError('sharing'), None]
        with patch('trading_app.decision_episodes.concept_artifacts.time.sleep') as sleep:
            publish_directory(src, dst, attempts=3)
            self.assertEqual(src.rename.call_count, 2)
            sleep.assert_called_once()
        dst.exists.return_value = True
        with self.assertRaises(FileExistsError):
            publish_directory(src, dst)

    def test_publish_failure_bounded_and_other_errors_not_retried(self):
        src, dst = Mock(), Mock()
        dst.exists.return_value = False
        src.rename.side_effect = PermissionError('persistent')
        with self.assertRaises(PermissionError), patch('trading_app.decision_episodes.concept_artifacts.time.sleep'):
            publish_directory(src, dst, attempts=3)
        self.assertEqual(src.rename.call_count, 3)
        src.rename.reset_mock()
        src.rename.side_effect = OSError('disk error')
        with self.assertRaises(OSError):
            publish_directory(src, dst)
        self.assertEqual(src.rename.call_count, 1)

    def test_schema_unique_and_fixed(self):
        self.assertEqual(len(SCHEMA), 129)
        self.assertEqual(len({s['name'] for s in SCHEMA}), len(SCHEMA))

    def test_sweeps_both_directions(self):
        for low, high, key in ((98., 101., 'bull_reclaim'), (99., 102., 'bear_reclaim')):
            s = warm()
            s.push(candle(40, h=high, l=low))
            v = values(s)
            self.assertEqual(v[key], 1.)
            self.assertEqual(v['near_prior_high_bars'], 20.)
            self.assertAlmostEqual(v['low_breach_atr' if key == 'bull_reclaim' else 'high_breach_atr'], .5)

    def test_breach_without_reclaim_not_sweep(self):
        s = warm()
        s.push(candle(40, h=104., c=103.))
        self.assertEqual(values(s)['bear_reclaim'], 0.)

    def test_fvg_confirmation_and_fill(self):
        s = warm()
        s.push(candle(40, o=103., h=105., l=102., c=104.))
        v = values(s)
        self.assertEqual(v['fvg_bull_present'], 1.)
        self.assertAlmostEqual(v['fvg_bull_width_atr'], .5)
        s.push(candle(41, o=104., h=105., l=100., c=104.))
        self.assertEqual(values(s)['fvg_bull_present'], 0.)

    def test_ob_confirmation_uses_previous_opposite(self):
        s = warm()
        s.push(candle(40, o=100.5, c=99.5))
        self.assertEqual(values(s)['ob_bull_present'], 0.)
        s.push(candle(41, o=100., h=104., l=99.9, c=103.))
        self.assertEqual(values(s)['ob_bull_present'], 1.)
        self.assertEqual(s.zones['ob_bull'][:2], (99., 101.))
        s.push(candle(42, o=100., h=101., l=97., c=98.))
        self.assertEqual(values(s)['ob_bull_present'], 0.)

    def test_bearish_zone_mirrors(self):
        s = warm()
        s.push(candle(40, o=99.5, c=100.5))
        s.push(candle(41, o=100., h=100.1, l=96., c=97.))
        self.assertEqual(values(s)['ob_bear_present'], 1.)
        s.push(candle(42, o=97., h=98., l=96., c=97.))
        self.assertEqual(values(s)['fvg_bear_present'], 1.)

    def test_old_zones_expire_without_future_rewrites(self):
        s = warm()
        s.zones['ob_bull'] = (90., 91., s.count)
        for i in range(40, 60):
            s.push(candle(i))
        self.assertEqual(values(s)['ob_bull_present'], 1.)
        s.push(candle(60))
        self.assertEqual(values(s)['ob_bull_present'], 0.)

    def test_extraneous_outcome_fields_cannot_change_features(self):
        a, b = ConceptStream(), ConceptStream()
        for row in chart_rows(120):
            altered = {**row, 'future_price': 999999, 'label': 'BUY', 'profit': 999999}
            np.testing.assert_allclose(a.push(row), b.push(altered), equal_nan=True)

    def test_no_fvg_or_sweep_across_gap(self):
        s = warm()
        s.push(candle(45, o=104., h=105., l=103., c=104.))
        v = values(s)
        self.assertEqual(v['fvg_bull_present'], 0.)
        self.assertTrue(np.isnan(v['bull_reclaim']))
        self.assertEqual(v['last_gap_minutes'], 25.)

    def test_flat_indicators(self):
        v = values(warm())
        for k in ('macd_atr', 'histogram_atr', 'adx', 'plus_di', 'minus_di'):
            self.assertAlmostEqual(v[k], 0.)
        self.assertEqual(v['stochastic_k'], 50.)
        self.assertEqual(v['stochastic_d'], 50.)

    def test_monotonic_adx_and_stochastic(self):
        s = ConceptState(5)
        for i in range(60):
            s.push(candle(i, o=100+i, h=102+i, l=99+i, c=101+i))
        self.assertAlmostEqual(values(s)['adx'], 100.)
        self.assertGreater(values(s)['plus_di'], 0.)
        self.assertEqual(values(s)['minus_di'], 0.)
        self.assertAlmostEqual(values(s)['stochastic_k'], 100*15/16)

    def test_engulf_inside_outside(self):
        s = warm()
        s.push(candle(40, o=100.5, c=99.5))
        s.push(candle(41, o=99.4, c=100.6))
        self.assertEqual(values(s)['bull_engulf'], 1.)
        s.push(candle(42, h=100.8, l=99.2))
        self.assertEqual(values(s)['inside'], 1.)

    def test_tick_proxy_not_volume_or_future(self):
        s = warm()
        s.push(candle(40, volume=20))
        self.assertEqual(values(s)['tick_activity_ratio'], 2.)
        self.assertEqual(values(s)['tick_weighted_mean_distance_atr'], 0.)

    def test_zero_volume_and_warmup_missing(self):
        s = ConceptState(5)
        s.push(candle(0, volume=0))
        self.assertTrue(np.isnan(values(s)['macd_atr']))
        for i in range(1, 40):
            s.push(candle(i, volume=0))
        self.assertTrue(np.isnan(values(s)['tick_activity_ratio']))

    def test_future_changes_do_not_repaint(self):
        def run(rows):
            s = ConceptStream()
            return np.array([s.push(r) for r in rows])
        a, b = run(chart_rows(300)), run(chart_rows(300, perturb_from=240))
        np.testing.assert_allclose(a[:48], b[:48], equal_nan=True)
        self.assertFalse(np.allclose(a[48:], b[48:], equal_nan=True))

    def test_future_duplicate_and_changed_candle_rejected(self):
        rows = chart_rows(80)
        s = ConceptStream()
        s.push(rows[0])
        with self.assertRaises(ValueError):
            s.push(rows[0])
        bad = copy.deepcopy(rows[1])
        bad['values']['M5']['input_end'] = '2025-01-01T00:00:00+00:00'
        with self.assertRaises(ValueError):
            s.push(bad)

    def test_missing_frame_has_no_stale_values(self):
        row = chart_rows(60)[-1]
        row['values']['H1'] = {'values': None, 'missing_reason': 'NO_COMPLETE_EXPECTED_BUCKET'}
        a = ConceptStream().push(row)
        self.assertTrue(np.isnan(a[-43:]).all())

    def test_family_allowlists_and_common_metadata(self):
        schema = [{'name': 'old', 'group': 'GRAPH', 'categories': None}, *SCHEMA]
        for name in CONFIGURATIONS:
            used = configuration_schema(schema, name)
            selected = [a for a, b in zip(SCHEMA, used[1:]) if b['group'] == 'GRAPH']
            expected = 0 if name == 'GRAPH' else 9
            if name in FIELDS:
                expected += len(FIELDS[name])*3
            if name == 'ALL':
                expected = 129
            self.assertEqual(len(selected), expected)
        self.assertEqual(schema[-1]['group'], 'METADATA')

    def test_cli_missing_report_fails_safely(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(['inspect', '--research', 'not-an-artifact']), 1)


class ArtifactTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # An isolated fixture class avoids changing another test suite's state.
        cls.fixture = type('Fixture', (old_tests.ResearchArtifactTests,), {})
        cls.fixture.setUpClass()
        cls.root, cls.dataset = cls.fixture.root, cls.fixture.dataset
        audit_context(workspace=cls.root, dataset=cls.dataset, audit_id='concept-audit')
        cls.audit = cls.root/AUDIT_ROOT/'concept-audit'

    @classmethod
    def tearDownClass(cls):
        cls.fixture.tearDownClass()

    def args(self, name):
        return dict(workspace=self.root, dataset=self.dataset, audit=self.audit, research_id=name, progress=lambda _: None)

    def test_complete_fake_orchestration_inspection_and_tamper(self):
        def parts(data, fold, horizon):
            rows, available, schema, momentum, efficiency, rule = recency_tests.fake_parts(fold)
            rows = [{**p, 'X': np.column_stack((p['X'], np.ones((len(p['y']), len(SCHEMA)))))} for p in rows]
            return rows, available, schema+SCHEMA, momentum, efficiency, rule
        with patch.object(research.original, 'cell_inputs', side_effect=parts), \
             patch.object(research, 'fit_model', return_value=old_tests.SyntheticModel()):
            report = research.run(**self.args('fake-complete'))
        self.assertEqual(report['fit_accounting']['completed_fits'], 0)  # mocked, never claim real training!
        target = self.root/research.OUTPUT/'fake-complete'
        self.assertEqual(len(list((target/'cells').iterdir())), 108)
        self.assertEqual(research.inspect(target)['status'], 'COMPARISON_COMPLETE')
        with patch.object(research.original, 'load_data', side_effect=AssertionError('no reloading')):
            self.assertEqual(research.run(**self.args('fake-complete'))['status'], 'COMPARISON_COMPLETE')
        f = json.loads((target/'feature_manifest.json').read_text())['files'][0]['path']
        with (target/f).open('ab') as handle:
            handle.write(b'tamper')
        with self.assertRaisesRegex(ValueError, 'shard hash'):
            research.inspect(target)

    def test_insufficient_real_rows_preserve_incomplete_artifact(self):
        with self.assertRaisesRegex(ValueError, 'insufficient'):
            research.run(**self.args('too-small'))
        target = self.root/research.OUTPUT/'too-small'
        self.assertEqual(json.loads((target/'state.json').read_text())['status'], 'INCOMPLETE_NO_SELECTION')
        self.assertFalse((target/'manifest.json').exists())
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            research.run(**self.args('too-small'))

    def test_reserved_source_and_id_escape_rejected(self):
        for changes in ({'dataset': self.root/'data/p2'}, {'research_id': '../escape'}):
            with self.assertRaises(ValueError):
                research.run(**{**self.args('reserved'), **changes})
