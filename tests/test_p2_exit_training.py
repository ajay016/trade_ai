"""Offline fixed-budget model training and causal first-close comparisons."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from sklearn.tree import DecisionTreeRegressor
from trading_app.p2 import exit_training as m


def fixture():
    rows=[]; labels=[]
    for s,split in enumerate(('train','validation','development_evaluation')):
        for e in range(12 if s==0 else 6):
            for p,phase in enumerate(m.PHASES):
                at=(100000+s*2000000+e*86400+p*60)*1000
                key=f'{s}:{e}:{p}';y=0.5 if e%2 else -0.5
                rows.append(dict(decision_id=key,episode=f'{s}:{e}',split=split,phase=phase,
                    decision_at_msc=at,open_allocations=2 if p==0 else 1,
                    features={k:float(e%2) for k in m.FEATURES}))
                labels.append(dict(decision_id=key,episode=f'{s}:{e}',split=split,close_minus_hold_atr=y))
    protocol=json.loads(Path('docs/p2_exit_experiment_protocol.json').read_text())
    plan=[dict(fit_id=f'{p}:{i}',phase=p,model=c) for p in m.PHASES for i,c in enumerate(protocol['models'])]
    manifest=dict(outputs={'protocol.json':'frozen'},holdout={'state':'RESERVED_NOT_COLLECTED'})
    return manifest,{'test':'binding'},rows,labels,plan,protocol


class TrainingTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.data=fixture()
        self.mock=patch.object(m,'read_inputs',return_value=self.data);self.mock.start();self.addCleanup(self.mock.stop)

    def test_twelve_fits_sealed_and_cached_no_refit(self):
        with patch.object(m,'fit_one',wraps=m.fit_one) as fit:
            r,cached=m.build(self.root)
        self.assertEqual(fit.call_count,12);self.assertFalse(cached)
        self.assertEqual(r['status'],'BOUNDED_TRAINING_COMPLETE');self.assertFalse(r['execution_eligible'])
        self.assertEqual(r['orders_sent'],0);self.assertEqual(r['completed_fits'],12)
        with patch.object(m,'fit_one',side_effect=AssertionError('refit')):
            again,cached=m.build(self.root);status,_=m.build(self.root,status_only=True)
        self.assertTrue(cached);self.assertEqual(r,again);self.assertEqual(r,status)

    def test_failed_attempt_consumed_not_retried(self):
        with patch.object(m,'fit_one',side_effect=RuntimeError('fail')):
            with self.assertRaises(RuntimeError):m.build(self.root)
        r,_=m.build(self.root,status_only=True)
        self.assertEqual(r['training_attempts'],1)
        with patch.object(m,'fit_one',wraps=m.fit_one) as fit:r,_=m.build(self.root)
        self.assertEqual(fit.call_count,11);self.assertEqual(r['status'],'FAILED_FITS_NO_SELECTION')
        self.assertEqual(r['training_attempts'],12)

    def test_process_interrupt_consumes_started_slot(self):
        with patch.object(m,'fit_one',side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):m.build(self.root)
        ledger=json.loads((self.root/m.OUTPUT/'ledger.json').read_bytes())
        self.assertEqual(ledger['attempts']['PRE_TP1:0'],'STARTED')
        with patch.object(m,'fit_one',wraps=m.fit_one) as fit:r,_=m.build(self.root)
        self.assertEqual(fit.call_count,11);self.assertEqual(r['completed_fits'],11)

    def test_selection_persisted_before_development_scoring(self):
        original=m.compare
        def check(*args):
            ledger=json.loads((self.root/m.OUTPUT/'ledger.json').read_bytes())
            self.assertIn('selection.json',ledger['outputs'])
            return original(*args)
        with patch.object(m,'compare',side_effect=check):m.build(self.root)

    def test_scoring_failure_reuses_fits_and_seal(self):
        with patch.object(m,'compare',side_effect=RuntimeError('report failure')):
            with self.assertRaises(RuntimeError):m.build(self.root)
        seal=(self.root/m.OUTPUT/'selection.json').read_bytes()
        with patch.object(m,'fit_one',side_effect=AssertionError('refit')):r,_=m.build(self.root)
        self.assertEqual(seal,(self.root/m.OUTPUT/'selection.json').read_bytes())
        self.assertEqual(r['completed_fits'],12)

    def test_development_labels_cannot_select_models(self):
        a,_=m.build(self.root)
        changed=deepcopy(self.data)
        for row in changed[3]:
            if row['split']=='development_evaluation':row['close_minus_hold_atr']*= -100
        with TemporaryDirectory() as td, patch.object(m,'read_inputs',return_value=changed):b,_=m.build(Path(td))
        self.assertEqual(a['selected'],b['selected']);self.assertEqual(a['candidates'],b['candidates'])

    def test_validation_does_not_fit_scaler_or_model(self):
        m.build(self.root);a=json.loads((self.root/m.OUTPUT/'PRE_TP1_0.json').read_bytes())
        changed=deepcopy(self.data)
        for row in changed[2]:
            if row['split']=='validation':row['features']={k:1e8 for k in m.FEATURES}
        with TemporaryDirectory() as td,patch.object(m,'read_inputs',return_value=changed):
            m.build(Path(td));b=json.loads((Path(td)/m.OUTPUT/'PRE_TP1_0.json').read_bytes())
        self.assertEqual(a['model_state'],b['model_state']);self.assertEqual(a['train'],b['train'])

    def test_censored_train_rows_excluded(self):
        self.data[3][0]['close_minus_hold_atr']=None
        r,_=m.build(self.root)
        self.assertEqual(r['candidates'][0]['train']['rows'],11)

    def test_insufficient_training_does_not_consume_slot(self):
        for y in self.data[3][:8]:y['close_minus_hold_atr']=None
        with self.assertRaisesRegex(ValueError,'INSUFFICIENT_GROUPS'):m.build(self.root)
        ledger=json.loads((self.root/m.OUTPUT/'ledger.json').read_bytes());self.assertEqual(ledger['attempts'],{})

    def test_tampered_model_report_and_binding_refused(self):
        m.build(self.root);p=self.root/m.OUTPUT/'PRE_TP1_0.json';raw=p.read_bytes();p.write_bytes(raw+b' ')
        with self.assertRaisesRegex(ValueError,'OUTPUT_CHANGED'):m.build(self.root)
        p.write_bytes(raw);self.data[1]['test']='changed'
        with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):m.build(self.root)

    def test_status_before_start_does_not_train(self):
        with patch.object(m,'fit_one',side_effect=AssertionError('fit')):
            with self.assertRaisesRegex(ValueError,'NOT_STARTED'):m.build(self.root,status_only=True)

    def test_first_close_runner_half_and_cost_penalty(self):
        rows=self.data[2][:2];labels=self.data[3][:2]
        labels[0]['close_minus_hold_atr']=2.;labels[1]['close_minus_hold_atr']=100.
        records,summaries=m.compare(rows,labels,{0:1.,1:1.},[0,.1])
        combined=[s for s in summaries if s['split']=='train' and s['scope']=='COMBINED']
        self.assertEqual(combined[0]['policies']['SELECTED_ML']['mean'],2.)
        self.assertEqual(combined[1]['policies']['SELECTED_ML']['mean'],1.9)
        self.assertEqual(combined[1]['policies']['CLOSE_FIRST_POST_TP1']['mean'],49.95)
        self.assertEqual(combined[0]['policies']['HOLD_REFERENCE']['mean'],0.)

    def test_censored_selected_close_excluded_across_policies(self):
        rows=self.data[2][:2];labels=self.data[3][:2];labels[1]['close_minus_hold_atr']=None
        _,summaries=m.compare(rows,labels,{0:-1.,1:1.},[0])
        item=next(s for s in summaries if s['split']=='train' and s['scope']=='COMBINED')
        self.assertEqual(item['shared_resolved'],0)
        self.assertIsNone(item['policies']['HOLD_REFERENCE']['mean'])

    def test_tie_prefers_first_ridge(self):
        candidates=[dict(fit_id='PRE_TP1:0',phase='PRE_TP1',validation={'mae':1.}),
                    dict(fit_id='PRE_TP1:3',phase='PRE_TP1',validation={'mae':1.-1e-13})]
        self.assertEqual(m.choose(candidates,'PRE_TP1'),'PRE_TP1:0')

    def test_episode_weights_not_row_weights(self):
        np.testing.assert_equal(m.weights([{'episode':1},{'episode':1},{'episode':2}]),[.5,.5,1.])

    def test_json_tree_prediction_matches_sklearn(self):
        rows=self.data[2][:24];y=np.arange(len(rows))*.1
        config=dict(family='TREE',max_depth=3,min_samples_leaf=8,random_state=0)
        state=m.fit_one(config,rows,y)
        native=DecisionTreeRegressor(max_depth=3,min_samples_leaf=8,random_state=0).fit(m.matrix(rows),y,sample_weight=m.weights(rows))
        np.testing.assert_allclose(m.predict(state,rows),native.predict(m.matrix(rows)))

    def test_paired_cluster_intervals_deterministic(self):
        a=m.paired_summary([1.,2.,3.,4.],['a','a','b','c'])
        self.assertEqual(a,m.paired_summary([1.,2.,3.,4.],['a','a','b','c']))
        self.assertEqual(a['dates'],3);self.assertEqual(a['mean'],2.5)
        self.assertIsNone(m.paired_summary([1.],['a'])['lower95'])

    def test_runtime_files_untouched(self):
        p=self.root/'data/p2/demo/runtime.json';p.parent.mkdir(parents=True);p.write_text('live state')
        m.build(self.root);self.assertEqual(p.read_text(),'live state')


if __name__=='__main__':unittest.main()
