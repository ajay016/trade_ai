from copy import deepcopy
from datetime import UTC,datetime,timedelta
import json
from pathlib import Path
from unittest import TestCase

from trading_app.p2 import exit_capacity as m


class CapacityTests(TestCase):
    def setUp(self):
        self.start=datetime(2026,10,4,tzinfo=UTC)
        self.plan={'start':self.start.isoformat(),'end':(self.start+timedelta(days=10)).isoformat()}
        self.report={'source_window_complete':True,'alignment':{
            'status':'SAMPLED_RELATIVE_ALIGNMENT','best':{'offset_minutes':0}}}
        self.protocol=json.loads(Path(m.PROTOCOL).read_text())
        self.e=[];self.d=[];self.y=[]

    def episode(self,hours,phase='PRE_TP1',resolved=True,rows=1):
        at=int((self.start+timedelta(hours=hours)).timestamp());ep=f'episode:{at}'
        self.e.append({'episode':ep,'decision_epoch':at,'status':'ASSEMBLED'})
        for i in range(rows):
            t=(at+60*(i+1))*1000;key=f'{ep}:{i}'
            self.d.append({'episode':ep,'decision_id':key,'phase':phase,'decision_at_msc':t,
                'last_quote_at_msc':t,'feature_bar_closed_epoch':t//1000,
                'provenance':'REGISTERED_WINDOW_RECONSTRUCTION_NOT_LIVE_DECISIONS','live_receipt_parity':False})
            self.y.append({'episode':ep,'decision_id':key,
                'status':'GROSS_PROXY_RESOLVED' if resolved else 'CENSORED_BRANCH',
                'close_minus_hold_atr':1. if resolved else None,
                'outcome_end_msc':(at+600)*1000 if resolved else None})

    def audit(self):
        return m.audit(self.plan,self.report,self.e,self.d,self.y,self.protocol)

    def test_repeated_rows_never_count_as_independent_samples(self):
        self.episode(2,rows=5)
        row=self.audit()['stages'][0]
        self.assertEqual(row['decision_rows'],5)
        self.assertEqual(row['resolved_episodes'],1)
        self.assertEqual(row['shortfall'],9)

    def test_split_and_conclusion_do_not_depend_on_profit_sign(self):
        self.episode(2);self.episode(150);self.episode(200)
        first=self.audit()
        for y in self.y:y['close_minus_hold_atr']=-900.
        second=self.audit()
        for k in ('stages','status','reasons','split_episode_counts'):self.assertEqual(first[k],second[k])
        self.assertEqual(first['split_episode_counts'],{'train':1,'validation':1,'evaluation':1})

    def test_boundary_horizon_and_embargo_are_purged(self):
        for hour in (143,144.5,191,192.5):self.episode(hour)
        r=self.audit();self.assertEqual(r['split_episode_counts'],{'PURGED':4})
        self.assertEqual(r['exclusions']['PURGED_DECISION_ROWS'],4)

    def test_censored_is_unknown_not_resolved_or_loss(self):
        self.episode(2,resolved=False)
        row=self.audit()['stages'][0]
        self.assertEqual(row['censored_rows'],1);self.assertEqual(row['resolved_episodes'],0)

    def test_empty_and_pending_population_is_reported(self):
        self.e=[{'episode':'pending','decision_epoch':int(self.start.timestamp())+3600,
                 'status':'PENDING_HORIZON'}]
        r=self.audit();self.assertEqual(r['selected_episodes'],1);self.assertEqual(r['decision_rows'],0)
        self.assertEqual(r['episode_statuses'],{'PENDING_HORIZON':1})
        self.assertEqual(r['status'],'NOT_READY')

    def test_capacity_never_promotes_trains_or_sends(self):
        self.protocol['minimum_resolved_episodes_per_stage']=dict.fromkeys(m.SPLITS,1)
        for hour in (2,150,200):
            self.episode(hour);self.episode(hour+3,phase='POST_TP1')
        r=self.audit()
        self.assertEqual(r['status'],'EXPLORATORY_CAPACITY_AVAILABLE')
        self.assertFalse(r['training_ready']);self.assertFalse(r['execution_eligible'])
        self.assertEqual(r['training_fits'],0);self.assertEqual(r['orders_sent'],0)
        self.report['source_window_complete']=False
        self.assertIn('REGISTERED_WINDOW_NOT_FULLY_QUERIED',self.audit()['reasons'])
        self.report['alignment']['best']['offset_minutes']=60
        self.assertIn('RELATIVE_ALIGNMENT_UNRESOLVED',self.audit()['reasons'])

    def test_future_features_quotes_and_outcomes_rejected(self):
        self.episode(2)
        for field in ('last_quote_at_msc','feature_bar_closed_epoch'):
            original=self.d[0][field]
            self.d[0][field]=original+100000
            with self.assertRaisesRegex(ValueError,'CAUSALITY'):self.audit()
            self.d[0][field]=original
        self.y[0]['outcome_end_msc']+=86400000
        with self.assertRaisesRegex(ValueError,'OUTCOME_HORIZON'):self.audit()

    def test_duplicates_orphan_and_cross_episode_labels_fail(self):
        self.episode(2)
        self.y.append(deepcopy(self.y[0]))
        with self.assertRaisesRegex(ValueError,'DUPLICATE_LABEL'):self.audit()
        self.y.pop();self.y[0]['episode']='other'
        with self.assertRaisesRegex(ValueError,'LABEL_JOIN'):self.audit()
        self.y[0]['episode']=self.e[0]['episode'];self.d=[]
        with self.assertRaisesRegex(ValueError,'ORPHAN_LABEL'):self.audit()

    def test_label_availability_must_agree_with_status(self):
        self.episode(2);self.y[0]['close_minus_hold_atr']=None
        with self.assertRaisesRegex(ValueError,'LABEL_AVAILABILITY'):self.audit()

    def test_real_snapshot_hashes_read_only_and_changed_source_rejected(self):
        from test_p2_prospective_dataset import DatasetTests
        from trading_app.p2 import prospective_dataset as dataset
        f=DatasetTests();f.setUp();self.addCleanup(f.doCleanups)
        f.ready();report=f.build()
        (f.root/m.PROTOCOL).write_bytes(Path(m.PROTOCOL).read_bytes())
        snapshot=f.root/dataset.OUTPUT/'snapshots'/report['snapshot']
        before={p:p.read_bytes() for p in snapshot.iterdir() if p.is_file()}
        result=m.build(f.root)
        self.assertEqual(result['snapshot'],report['snapshot'])
        self.assertEqual(sum(r['queried_pages'] for r in result['source_coverage']),27)
        self.assertTrue((f.root/m.OUTPUT/'index.html').exists())
        for p,raw in before.items():self.assertEqual(p.read_bytes(),raw)
        (snapshot/'decisions.jsonl').write_text('{}\n')
        with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):m.build(f.root)

    def test_html_escapes_untrusted_fields(self):
        r=self.audit();r['status']='<script>unsafe</script>'
        html=m.render(r);self.assertNotIn('<script>',html);self.assertIn('&lt;script&gt;',html)
