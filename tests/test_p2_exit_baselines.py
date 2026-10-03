import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from trading_app.p2 import exit_baselines as m
from trading_app.p2.ml_preparation import digest


def fixture():
    rows = []; labels = []; partitions = {}
    for s, split in enumerate(('train', 'validation', 'evaluation')):
        start = 100000 + s * 10000; partitions[split] = [start, start + 9999]
        for e in range(12 if s == 0 else 6):
            for p, phase in enumerate(m.PHASES):
                at = (start + e * 180 + p * 60) * 1000
                key = f'{s}-{e}-{p}'; y = .5 if e % 2 else -.5
                rows.append(dict(decision_id=key, episode=s * 100 + e, split=split,
                    phase=phase, decision_at_msc=at, last_quote_at_msc=at,
                    feature_bar_closed_epoch=at // 1000, provenance='HISTORICAL_RECONSTRUCTION',
                    open_allocations=2 if p == 0 else 1,
                    features={k: float(e % 2) for k in m.FEATURES}))
                labels.append(dict(decision_id=key, episode=s * 100 + e, split=split,
                    close_minus_hold_atr=y, outcome_end_msc=at + 1000,
                    status='GROSS_PROXY_RESOLVED', choice='CLOSE' if y > 0 else 'HOLD', net_label=None))
    return rows, labels, partitions


class ExitBaselinesTests(unittest.TestCase):
    def test_valid_source(self):
        m.validate(*fixture())

    def test_future_features_rejected(self):
        r, y, p = fixture(); r[0]['feature_bar_closed_epoch'] += 1
        with self.assertRaisesRegex(ValueError, 'CHRONOLOGY'): m.validate(r, y, p)

    def test_duplicate_and_mismatched_ids_rejected(self):
        for mismatch in (False, True):
            r, y, p = fixture()
            if mismatch: y[0]['decision_id'] = 'wrong'
            else: r[1]['decision_id'] = y[1]['decision_id'] = r[0]['decision_id']
            with self.assertRaisesRegex(ValueError, 'ID_MISMATCH'): m.validate(r, y, p)

    def test_group_split_rejected(self):
        r, y, p = fixture(); r[24]['episode'] = y[24]['episode'] = r[0]['episode']
        with self.assertRaisesRegex(ValueError, 'GROUP_LEAKAGE'): m.validate(r, y, p)

    def test_label_crossing_partition_rejected(self):
        r, y, p = fixture(); y[0]['outcome_end_msc'] = p['validation'][0] * 1000
        with self.assertRaisesRegex(ValueError, 'LABEL_SCHEMA'): m.validate(r, y, p)

    def test_unknown_not_zero(self):
        r, y, p = fixture()
        y[0].update(status='CENSORED_BRANCH', choice=None, outcome_end_msc=None, close_minus_hold_atr=None)
        m.validate(r, y, p)
        pred = {n: {i: 1. for i in range(len(r))} for n in ('RIDGE', 'TREE', 'SELECTED')}
        records, result = m.replay(r, y, pred)
        self.assertTrue(all(x['advantage_atr'] is None for x in records if x['episode'] == 0))
        self.assertEqual(result['train']['common_resolved'], 11)

    def test_equal_episode_weights(self):
        w = m.weights([{'episode': 1}, {'episode': 1}, {'episode': 2}])
        np.testing.assert_equal(w, [.5, .5, 1.])

    def test_first_close_only_and_runner_half_weight(self):
        r, y, _ = fixture(); r = r[:2]; y = y[:2]
        y[0]['close_minus_hold_atr'] = 2.; y[1]['close_minus_hold_atr'] = 100.
        pred = {n: {0: 1., 1: 1.} for n in ('RIDGE', 'TREE', 'SELECTED')}
        records, result = m.replay(r, y, pred)
        vals = {x['policy']: x['advantage_atr'] for x in records}
        self.assertEqual(vals['SELECTED'], 2.)
        self.assertEqual(vals['CLOSE_AFTER_TP1'], 50.)
        self.assertEqual(vals['HOLD'], 0.)
        self.assertEqual(result['train']['common_resolved'], 1)

    def test_evaluation_does_not_select_or_fit(self):
        r, y, _ = fixture(); a = m.fit_candidates(r, y)
        yy = copy.deepcopy(y)
        for row in yy:
            if row['split'] == 'evaluation': row['close_minus_hold_atr'] *= -100
        b = m.fit_candidates(r, yy)
        self.assertEqual(a[0], b[0]); self.assertEqual(a[2], b[2]); self.assertEqual(a[3], 4)

    def test_validation_features_do_not_fit_scaler(self):
        r, y, _ = fixture(); a = m.fit_candidates(r, y)
        rr = copy.deepcopy(r)
        for row in rr:
            if row['split'] == 'validation':
                row['features'] = {k: v + 1e6 for k, v in row['features'].items()}
        b = m.fit_candidates(rr, y)
        for name in ('RIDGE', 'TREE'):
            self.assertEqual([a[0][name][i] for i in range(24)], [b[0][name][i] for i in range(24)])

    def test_insufficient_groups_refused(self):
        r, y, _ = fixture()
        with self.assertRaisesRegex(ValueError, 'INSUFFICIENT_GROUPS'): m.fit_candidates(r[:4], y[:4])

    def make_source(self, root):
        r, y, partitions = fixture(); source = root / m.SOURCE; source.mkdir(parents=True)
        (root / 'docs').mkdir()
        protocol = json.loads(Path(m.PROTOCOL).read_text())
        (root / m.PROTOCOL).write_text(json.dumps(protocol))
        dp = dict(orders_enabled=False, training_enabled=False)
        (root / 'docs/p2_dynamic_exit_protocol.json').write_text(json.dumps(dp))
        (source / 'binding.json').write_text(json.dumps(dict(protocol=digest(dp))))
        hashes = {}
        for name, values in (('decisions', r), ('outcomes', y), ('episodes', [])):
            raw = ''.join(json.dumps(v) + '\n' for v in values).encode()
            (source / (name + '.jsonl')).write_bytes(raw); hashes[name] = m.sha(raw)
        (source / 'report.json').write_text(json.dumps(dict(status='DYNAMIC_EXIT_PROXY_DATASET_BUILT',
            protocol=protocol['dataset'], partitions=partitions, outputs=hashes)))

    def test_build_cache_and_changed_source_refusal(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); self.make_source(root)
            result, cached = m.build(root); self.assertFalse(cached); self.assertEqual(result['training_fits'], 4)
            with patch.object(m, 'fit_candidates', side_effect=AssertionError('must not refit')):
                again, cached = m.build(root)
            self.assertTrue(cached); self.assertEqual(result, again)
            p = root / m.SOURCE / 'decisions.jsonl'; p.write_bytes(p.read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'SOURCE_HASH'): m.build(root)

    def test_changed_outputs_and_incomplete_run_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); self.make_source(root); m.build(root)
            (root / m.OUTPUT / 'predictions.jsonl').write_text('tampered')
            with self.assertRaisesRegex(ValueError, 'OUTPUT_HASH'): m.build(root)
            (root / m.OUTPUT / 'report.json').write_text('{"status":"RUNNING"}')
            with self.assertRaisesRegex(ValueError, 'INCOMPLETE_RUN'): m.build(root)


if __name__ == '__main__': unittest.main()
