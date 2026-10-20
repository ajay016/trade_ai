from copy import deepcopy
from datetime import datetime, UTC, timedelta
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from trading_app.p2 import exit_extension as m, prospective_market as market
from trading_app.services.p2_exit_extension import ReadOnlyMT5, demo_health, download
from test_p2_prospective_market import Fake


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for name in (m.PROTOCOL,'docs/p2_exit_activity_protocol.json'):
            p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(Path(name).read_bytes())
        folder=self.root/m.exit_ties.OUTPUT;folder.mkdir(parents=True)
        stages=[dict(split=s,phase=p,decision_rows=10,independent_episodes=n,
            resolved_episodes=n,minimum_resolved_episodes=f,shortfall=max(0,f-n))
            for s,f in [('train',10),('validation',5),('evaluation',10)]
            for p,n in [('PRE_TP1',f),('POST_TP1',5 if s=='evaluation' else f)]]
        self.old=dict(window_start='2026-10-03T18:10:00+00:00',window_end='2026-10-13T18:10:00+00:00',
            partition_boundaries_utc=['2026-10-03T18:10:00+00:00','2026-10-09T00:00:00+00:00',
                                     '2026-10-12T00:00:00+00:00','2026-10-13T18:10:00+00:00'],
            stages=stages,outputs={'episodes.jsonl':market.digest(b'')},limits=[])
        (folder/'report.json').write_text(json.dumps(self.old));(folder/'binding.json').write_text('{}')
        (folder/'episodes.jsonl').write_bytes(b'')
        m.register(self.root)
        self.now=datetime(2026,10,21,tzinfo=UTC)

    def collect(self,source=None,**kwargs):
        return m.collect(self.root,source or Fake(),now=self.now,receipt_clock=lambda:self.now,**kwargs)

    def test_registration_fixed_idempotent_isolated(self):
        a=m.inspect(self.root);self.assertEqual(a,m.register(self.root))
        self.assertEqual(a['next_from'],'2026-10-13T18:10:00+00:00')
        self.assertFalse((self.root/market.OUTPUT).exists())
        self.assertEqual(json.loads((self.root/m.exit_ties.OUTPUT/'report.json').read_bytes()),self.old)

    def test_pages_resume_and_retain_receipts(self):
        a=self.collect(max_pages=1);b=self.collect(max_pages=1)
        self.assertEqual(len(b['pages']),2);self.assertEqual(b['rows'],600)
        self.assertEqual(b['pages'][1]['start'],a['next_from'])
        self.assertEqual(b['pages'][0]['ticks_received_at'],self.now.isoformat())

    def test_row_budget_before_commit(self):
        source=m.BudgetSource(Fake(),dict(rows=0,bytes=0),dict(max_rows=1,max_bytes=1000000))
        start=datetime.fromisoformat(m.protocol(self.root)['start'])
        with self.assertRaisesRegex(ValueError,'LIMIT_REACHED'):source.read(start,start+timedelta(minutes=5))

    def test_byte_budget_before_commit(self):
        source=m.BudgetSource(Fake(),dict(rows=0,bytes=0),dict(max_rows=5000000,max_bytes=1))
        start=datetime.fromisoformat(m.protocol(self.root)['start']);end=start+timedelta(minutes=5)
        source.read(start,end)
        with self.assertRaisesRegex(ValueError,'LIMIT_REACHED'):source.read_bars(start-timedelta(minutes=180),end)

    def test_budget_state_preserves_cursor(self):
        with patch.object(m.BudgetSource,'read',side_effect=ValueError('P2_EXIT_EXTENSION_LIMIT_REACHED')):
            r=self.collect()
        self.assertEqual(r['state'],'BUDGET_REACHED');self.assertEqual(r['pages'],[])
        f=Fake();self.assertEqual(self.collect(f),r);self.assertFalse(f.started)

    def test_broker_change_stops_without_replacing_committed_page(self):
        a=self.collect(max_pages=1);f=Fake();f.identity='different'
        b=self.collect(f,max_pages=1)
        self.assertEqual(b['last_error'],'P2_PROSPECTIVE_BROKER_CHANGED')
        self.assertEqual(a['pages'],b['pages'])

    def test_future_pages_do_not_connect(self):
        f=Fake();r=m.collect(self.root,f,now=datetime(2026,10,1,tzinfo=UTC))
        self.assertFalse(f.started);self.assertEqual(r['state'],'WAITING_FOR_CLOSED_PAGE')

    def test_prior_mutation_rejected(self):
        (self.root/m.exit_ties.OUTPUT/'episodes.jsonl').write_text('changed')
        with self.assertRaisesRegex(ValueError,'PRIOR_CHANGED'):m.inspect(self.root)

    def test_protocol_changes_rejected(self):
        p=self.root/m.PROTOCOL;data=json.loads(p.read_bytes());data['max_rows']+=1;p.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,'PROTOCOL'):m.inspect(self.root)

    def test_corrupt_page_rejected(self):
        self.collect(max_pages=1)
        (m.workspace(self.root)/market.OUTPUT/'p00000.npz').write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError,'PAGE_CHANGED'):m.inspect(self.root)

    def test_incomplete_cannot_publish_final_result(self):
        with self.assertRaisesRegex(ValueError,'COLLECTION_INCOMPLETE'):m.build(self.root)

    def test_failed_read_keeps_checkpoint_and_closes_only_source(self):
        a=self.collect(max_pages=1);f=Fake()
        f.read=lambda *_: (_ for _ in ()).throw(RuntimeError('private-detail'))
        b=self.collect(f)
        self.assertTrue(f.closed);self.assertEqual(b['pages'],a['pages'])
        self.assertEqual(b['next_from'],a['next_from'])
        self.assertNotIn('private-detail',json.dumps(b))

    def test_successful_assembly_keeps_extension_in_evaluation_only(self):
        self.collect(max_pages=1)
        manifest=m.inspect(self.root);manifest.update(state='WINDOW_QUERIED',next_from=m.protocol(self.root)['end'])
        start=int(datetime.fromisoformat(m.protocol(self.root)['start']).timestamp())
        row=dict(episode='extension-example',decision_epoch=start+7200,warmup_epoch=start,side=1,atr=2.)
        at=(row['decision_epoch']+60)*1000
        feature=dict(episode=row['episode'],decision_id='one',phase='POST_TP1',
            decision_at_msc=at,last_quote_at_msc=at,feature_bar_closed_epoch=at//1000)
        label=dict(episode=row['episode'],decision_id='one',status='GROSS_PROXY_RESOLVED',
                   choice='CLOSE',close_minus_hold_atr=1.,outcome_end_msc=at+60000)
        real_loader=m.dataset.load_pages
        def loaded(*args):
            bars,ticks,receipts,samples,revs=real_loader(*args)
            receipts[at//1000-60]=self.now.isoformat()
            return bars,ticks,receipts,samples,revs
        with patch.object(m,'inspect',return_value=manifest),patch.object(m.dataset,'load_pages',side_effect=loaded),\
                patch.object(m.dataset,'select_registered',return_value=([row],{})),\
                patch.object(m.market_features,'alignment',return_value={'status':'SAMPLED_RELATIVE_ALIGNMENT','best':{'offset_minutes':0}}),\
                patch.object(m.exit_ties,'episode_rows',return_value=([feature],[label],{})):
            r=m.build(self.root)
        self.assertEqual(r['stages'][:4],self.old['stages'][:4])
        self.assertEqual(r['stages'][-1]['resolved_episodes'],6)
        self.assertEqual(r['stages'][-1]['shortfall'],4)
        self.assertEqual(r['resolved_labels'],1);self.assertFalse(r['training_ready'])

    def test_merge_preserves_training_validation_and_original(self):
        old=deepcopy(self.old);extra=deepcopy(old)
        for r in extra['stages']:r.update(resolved_episodes=5,independent_episodes=5)
        merged=m.merge_capacity(old,extra)
        self.assertEqual(merged[:4],old['stages'][:4]);self.assertEqual(old,self.old)
        self.assertEqual(merged[-1]['resolved_episodes'],10);self.assertEqual(merged[-1]['shortfall'],0)

    def test_empty_bounded_result_is_inconclusive_not_training_ready(self):
        manifest=m.inspect(self.root);manifest['state']='BUDGET_REACHED'
        with patch.object(m,'inspect',return_value=manifest):r=m.build(self.root)
        self.assertEqual(r['status'],'INCONCLUSIVE');self.assertFalse(r['training_ready'])
        self.assertEqual(r['orders_sent'],0);self.assertEqual(r['training_fits'],0)
        self.assertEqual(r['stages'][-1]['shortfall'],5)

    def test_native_allowlist_blocks_orders_login_and_symbol_changes(self):
        source=ReadOnlyMT5(SimpleNamespace(account_info=lambda:'demo'))
        self.assertEqual(source.account_info(),'demo')
        for name in ('order_send','order_check','login','symbol_select'):
            with self.assertRaisesRegex(ValueError,'FORBIDDEN'):getattr(source,name)

    def test_unhealthy_controller_pauses_only_research(self):
        module='trading_app.services.p2_demo_run'
        with patch(module+'.paths',return_value={'report':'unused'}),patch(module+'.read_status',return_value={
                'state':'CONNECTED_IDLE','last_error':None,'heartbeat_age_seconds':31}):
            with self.assertRaisesRegex(ValueError,'HEARTBEAT_STALE'):demo_health(self.root)

    def test_timeout_terminates_only_owned_worker(self):
        from unittest.mock import MagicMock
        process=MagicMock();process.is_alive.side_effect=[True,True,False]
        context=MagicMock();context.Process.return_value=process
        with patch('trading_app.services.p2_exit_extension.multiprocessing.get_context',return_value=context):
            with self.assertRaisesRegex(ValueError,'WORKER_TIMEOUT'):download(self.root,'fake',1)
        process.terminate.assert_called_once();process.kill.assert_not_called()


if __name__=='__main__':unittest.main()
