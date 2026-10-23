"""Synthetic collection and single-use future evaluation; no native MT5 calls."""
from copy import deepcopy
from datetime import datetime,UTC,timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from trading_app.p2 import exit_holdout as m
from trading_app.services import p2_exit_holdout as cli
from test_p2_prospective_market import Fake


class HoldoutTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.start=datetime(2026,10,24,tzinfo=UTC);self.end=self.start+timedelta(days=14)
        self.plan=dict(version='exit-holdout-v2',start=self.start.isoformat(),end=self.end.isoformat(),
            page_seconds=300,warmup_minutes=180,max_pages=4032,max_rows=m.market.MAX_ROWS,
            max_bytes=m.market.MAX_BYTES,max_wall_seconds=1800,orders_enabled=False)
        self.protocol=json.loads(Path('docs/p2_exit_experiment_protocol.json').read_bytes())
        self.binding={'fixture':'frozen','market_identity':Fake().market_identity()}
        self.models={p:dict(family='RIDGE',mean=[0.]*25,scale=[1.]*25,coef=[0.]*25,intercept=1.) for p in ('PRE_TP1','POST_TP1')}
        p=patch.object(m,'frozen',side_effect=lambda _: (self.plan,self.binding,self.protocol,self.models));p.start();self.addCleanup(p.stop)
        m.register(self.root,now=self.start-timedelta(days=1))

    def collect(self,source=None,now=None):
        now=now or self.start+timedelta(hours=1)
        return m.collect(self.root,source or Fake(),max_pages=1,now=now,receipt_clock=lambda:now)

    def finish(self):
        # A one-page synthetic plan is sufficient to test the collector boundary.
        self.plan['end']=(self.start+timedelta(minutes=5)).isoformat()
        folder=m.workspace(self.root)/m.market.OUTPUT
        m.atomic_json(folder/'plan.json',self.plan)
        state=json.loads((folder/'manifest.json').read_bytes())
        state['plan_sha256']=m.market.digest((folder/'plan.json').read_bytes())
        m.atomic_json(folder/'manifest.json',state)
        self.collect();return self.start+timedelta(hours=1)

    def test_registration_isolated_idempotent(self):
        before=m.inspect(self.root);after=m.register(self.root,now=self.end)
        self.assertEqual(before,after);self.assertFalse((self.root/m.market.OUTPUT).exists())
        self.assertEqual(before['collection']['pages'],0)

    def test_late_new_registration_refused(self):
        with TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'REGISTRATION_TOO_LATE'):m.register(Path(td),now=self.start)

    def test_future_collection_no_connection(self):
        source=Fake();r=self.collect(source,self.start)
        self.assertFalse(source.started);self.assertEqual(r['collection']['state'],'WAITING_FOR_CLOSED_PAGE')

    def test_cli_future_collection_no_child(self):
        with patch.object(cli.market,'clock',return_value=self.start),patch.object(cli.multiprocessing,'get_context',side_effect=AssertionError('child')):
            r=cli.download(self.root,'unused',1)
        self.assertEqual(r['collection']['pages'],0)

    def test_collection_resume_no_duplicate_pages(self):
        a=self.collect();b=self.collect()
        self.assertEqual(a['collection']['pages'],1);self.assertEqual(b['collection']['pages'],2)
        self.assertEqual(b['collection']['rows'],600)

    def test_read_failure_keeps_cursor_and_retries(self):
        source=Fake()
        with patch.object(source,'read',side_effect=RuntimeError('network')):a=self.collect(source)
        self.assertEqual(a['collection']['pages'],0);self.assertEqual(a['collection']['state'],'RETRYABLE_FAILURE')
        self.assertEqual(self.collect()['collection']['pages'],1)

    def test_page_tamper_rejected(self):
        self.collect();(m.workspace(self.root)/m.market.OUTPUT/'p00000.npz').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'PAGE_CHANGED'):m.inspect(self.root)

    def test_wrong_market_rejected_before_first_page(self):
        f=Fake();f.identity='another broker'
        r=self.collect(f)
        self.assertEqual(r['collection']['last_error'],'P2_EXIT_HOLDOUT_WRONG_MARKET')
        self.assertEqual(r['collection']['pages'],0)

    def test_real_assembly_on_flat_synthetic_market_is_inconclusive(self):
        now=self.finish();r=m.evaluate(self.root,now=now)
        self.assertEqual(r['status'],'INCONCLUSIVE');self.assertEqual(r['decision_rows'],0)

    def test_model_binding_change_rejected(self):
        self.binding['fixture']='changed'
        with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):m.inspect(self.root)

    def test_evaluation_before_end_does_not_consume(self):
        with self.assertRaisesRegex(ValueError,'WINDOW_NOT_FINISHED'):m.evaluate(self.root,now=self.start)
        self.assertFalse((m.workspace(self.root)/'evaluation.json').exists())

    def test_incomplete_collection_does_not_consume(self):
        with self.assertRaisesRegex(ValueError,'COLLECTION_NOT_FINISHED'):m.evaluate(self.root,now=self.end)
        self.assertFalse((m.workspace(self.root)/'evaluation.json').exists())

    def test_empty_labels_inconclusive_and_cached(self):
        now=self.finish();quality={'alignment':{'status':'NO_DATA'}}
        with patch.object(m,'assemble',return_value=([],[],quality)) as assemble:r=m.evaluate(self.root,now=now)
        self.assertEqual(assemble.call_count,1);self.assertEqual(r['status'],'INCONCLUSIVE')
        with patch.object(m,'assemble',side_effect=AssertionError('second look')):
            self.assertEqual(r,m.evaluate(self.root,now=now))
        self.assertFalse(r['execution_eligible']);self.assertEqual(r['training_fits'],0)

    def test_evaluation_failure_consumed(self):
        now=self.finish()
        with patch.object(m,'assemble',side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError):m.evaluate(self.root,now=now)
        with self.assertRaisesRegex(ValueError,'EVALUATION_CONSUMED'):m.evaluate(self.root,now=now)

    def test_collection_after_evaluation_blocked(self):
        now=self.finish()
        with patch.object(m,'assemble',return_value=([],[],{'alignment':{'status':'NO_DATA'}})):m.evaluate(self.root,now=now)
        with self.assertRaisesRegex(ValueError,'EVALUATION_ALREADY_STARTED'):self.collect()

    def test_result_tamper_rejected(self):
        now=self.finish()
        with patch.object(m,'assemble',return_value=([],[],{'alignment':{'status':'NO_DATA'}})):m.evaluate(self.root,now=now)
        (m.workspace(self.root)/'result.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'RESULT_CHANGED'):m.evaluate(self.root,now=now)

    def grid(self):
        return [dict(scope=s,close_penalty_atr=p,shared_resolved=10,shared_fraction=.8,
            policies={'SELECTED_ML':{'dates':10}},
            ml_minus_baseline={b:dict(lower95=.01,p10=0.) for b in m.exit_training.BASELINES})
            for s in (*m.exit_training.PHASES,'COMBINED') for p in (0,.05,.1)]

    def test_gross_pass_still_deployment_blocked(self):
        r=m.verdict(self.grid(),True,True,self.protocol)
        self.assertEqual(r['status'],'GROSS_CRITERIA_MET_DEPLOYMENT_BLOCKED')

    def test_fail_any_scope_baseline_cost_or_downside(self):
        for key,value in [('lower95',0.),('p10',-.251)]:
            grid=self.grid();grid[-1]['ml_minus_baseline']['HOLD_REFERENCE'][key]=value
            self.assertEqual(m.verdict(grid,True,True,self.protocol)['status'],'NO_PROMOTION')

    def test_insufficient_samples_dates_or_coverage(self):
        for key,value in [('shared_resolved',9),('shared_fraction',.79)]:
            grid=self.grid();grid[0][key]=value
            self.assertEqual(m.verdict(grid,True,True,self.protocol)['status'],'INCONCLUSIVE')
        grid=self.grid();grid[0]['policies']['SELECTED_ML']['dates']=9
        self.assertEqual(m.verdict(grid,True,True,self.protocol)['status'],'INCONCLUSIVE')

    def test_bad_alignment_or_budget_is_inconclusive(self):
        for complete,aligned in [(False,True),(True,False)]:
            self.assertEqual(m.verdict(self.grid(),complete,aligned,self.protocol)['status'],'INCONCLUSIVE')

    def test_native_trade_api_not_available(self):
        native=cli.ReadOnlyMT5(object())
        for name in ('order_send','order_check','login','positions_get'):
            with self.assertRaisesRegex(ValueError,'OPERATION_FORBIDDEN'):getattr(native,name)

    def test_batch_bound(self):
        for n in (0,337):
            with self.assertRaisesRegex(ValueError,'BATCH_BUDGET'):cli.download(self.root,'unused',n)

    def test_runtime_state_untouched(self):
        p=self.root/'data/p2/demo/state.json';p.parent.mkdir(parents=True);p.write_text('running')
        self.collect();self.assertEqual(p.read_text(),'running')


if __name__=='__main__':unittest.main()
