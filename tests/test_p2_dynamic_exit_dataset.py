import unittest
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from trading_app.p2.dynamic_exit_dataset import episode_rows,availability_splits,build,PROTOCOL
from trading_app.p2.market_outcomes import TICK_DTYPE

ROW=dict(episode=1,decision_epoch=0,warmup_epoch=-3600,side=1,atr=1.)

def ticks():
    a=np.zeros(7204,dtype=TICK_DTYPE);a['time_msc']=np.arange(len(a))*1000
    a['bid']=100.;a['ask']=100.2;return a

def inputs():
    bars=np.zeros(130,dtype=[('time','i8')]);bars['time']=np.arange(-1,129)*60
    return bars,np.ones((len(bars),15))

def run(a,row=ROW,values=None):
    bars,v=inputs();return episode_rows(a,row,bars,values if values is not None else v,'train')

class DatasetTests(unittest.TestCase):
    def test_pre_tp1_close_before_future_stop(self):
        a=ticks();a['bid'][120:]=98;a['ask'][120:]=98.2
        f,y,_=run(a)
        self.assertEqual(len(f),1);self.assertEqual(f[0]['phase'],'PRE_TP1')
        self.assertEqual(f[0]['open_allocations'],2)
        self.assertAlmostEqual(y[0]['close_minus_hold_atr'],2.)

    def test_runner_entry_stop_after_actual_tp1(self):
        a=ticks();a['bid'][30:]=101.4;a['ask'][30:]=101.6
        a['bid'][90:]=100.2;a['ask'][90:]=100.4
        f,y,_=run(a)
        self.assertEqual(len(f),1);self.assertEqual(f[0]['phase'],'POST_TP1')
        self.assertEqual(f[0]['open_allocations'],1)
        self.assertEqual(f[0]['features']['entry_stop_active'],1)
        self.assertAlmostEqual(y[0]['close_minus_hold_atr'],1.2)

    def test_sell_uses_ask_for_exit(self):
        a=ticks();a['bid'][120:]=102.;a['ask'][120:]=102.2
        f,y,_=run(a,dict(ROW,side=-1))
        self.assertAlmostEqual(y[0]['close_minus_hold_atr'],2.)
        self.assertAlmostEqual(f[0]['features']['unrealized_atr'],-.3)

    def test_future_changes_cannot_change_earlier_features(self):
        a=ticks();b=a.copy();b['bid'][100:]=98;b['ask'][100:]=98.2
        fa,ya,_=run(a);fb,yb,_=run(b)
        self.assertEqual(fa[0],fb[0]);self.assertNotEqual(ya[0],yb[0])
        self.assertNotIn('choice',fa[0]);self.assertIsNone(ya[0]['net_label'])

    def test_future_feature_rows_cannot_change_earlier_features(self):
        _,values=inputs();changed=values.copy();changed[3:]=999
        self.assertEqual(run(ticks(),values=values)[0][0],run(ticks(),values=changed)[0][0])

    def test_server_exit_at_reactive_close_has_priority(self):
        a=ticks();a['bid'][62:]=102.5;a['ask'][62:]=102.7
        f,y,_=run(a)
        self.assertEqual(len(f),1);self.assertEqual(y[0]['choice'],'TIE')

    def test_future_gap_keeps_unknown_label_and_stops_later_decisions(self):
        a=ticks();a=np.concatenate([a[:100],a[110:]])
        f,y,q=run(a)
        self.assertEqual(len(f),1);self.assertIsNone(y[0]['choice'])
        self.assertIsNone(y[0]['close_minus_hold_atr']);self.assertIn('CENSORED_PREFIX',q)

    def test_equal_timestamp_conflict_censors(self):
        a=ticks();a['time_msc'][101]=a['time_msc'][100];a['bid'][101]=100.1
        f,y,_=run(a)
        self.assertEqual(len(f),1);self.assertIsNone(y[0]['choice'])

    def test_bad_entry_and_regression_emit_no_decisions(self):
        a=ticks();a['bid'][1]=float('nan');self.assertEqual(run(a)[0],[])
        a=ticks();a['time_msc'][5]=0;self.assertIn('TIMESTAMP_REGRESSION',run(a)[2])

    def test_missing_completed_features_emit_no_rows(self):
        bars,v=inputs();v[:]=np.nan
        self.assertEqual(run(ticks(),values=v)[0],[])

    def test_exits_at_decision_time_preempt_decision(self):
        a=ticks();a['bid'][61:]=98;a['ask'][61:]=98.2
        self.assertEqual(run(a)[0],[])

    def test_does_not_place_entry_stop_when_price_has_already_reversed(self):
        a=ticks();a['bid'][30]=101.4;a['ask'][30]=101.6
        f,y,_=run(a)
        self.assertEqual(f[0]['phase'],'POST_TP1')
        self.assertEqual(f[0]['features']['entry_stop_active'],0)

    def test_availability_partition_ignores_empty_pages(self):
        metadata=dict(pages=[dict(rows=0,requested_from_utc='2020-01-01T00:00:00+00:00',requested_until_utc_exclusive='2020-01-02T00:00:00+00:00'),
            dict(rows=10,requested_from_utc='2026-01-01T06:00:00+00:00',requested_until_utc_exclusive='2026-04-01T00:00:00+00:00')])
        result=availability_splits(metadata)
        self.assertEqual(result['train'][1]-result['train'][0],54*86400)
        self.assertEqual(result['train'][1],result['validation'][0])

    def test_all_rows_keep_group_split_and_features_available_at_decision(self):
        f,y,_=run(ticks())
        self.assertGreater(len(f),100)
        for row in f:
            self.assertEqual(row['episode'],1);self.assertEqual(row['split'],'train')
            self.assertLessEqual(row['feature_bar_closed_epoch']*1000,row['decision_at_msc'])
            self.assertLessEqual(row['last_quote_at_msc'],row['decision_at_msc'])
        self.assertTrue(all(row['choice']=='TIE' for row in y))

    def test_no_original_stop_after_runner_entry_stop_is_triggered(self):
        a=ticks();a['bid'][30:]=101.4;a['ask'][30:]=101.6
        a['bid'][90:]=100.2;a['ask'][90:]=100.4
        a['bid'][130:]=97;a['ask'][130:]=97.2
        self.assertEqual(run(a)[1][0]['outcome_end_msc'],90000)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.sources={}
        def put(name,value):
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(value if isinstance(value,bytes) else json.dumps(value).encode())
            self.sources[path]=path.read_bytes()
            return hashlib.sha256(path.read_bytes()).hexdigest()
        self.put=put
        put(PROTOCOL,(Path(__file__).resolve().parents[1]/PROTOCOL).read_bytes())
        base=1767571200  # January 5, inside the metadata-derived training partition.
        bars,values=inputs();bars['time']+=base;a=ticks();a['time_msc']+=base*1000
        def archive(name,**arrays):
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
            np.savez_compressed(path,**arrays);self.sources[path]=path.read_bytes()
            return hashlib.sha256(path.read_bytes()).hexdigest()
        bh=archive('data/p2/market/exness_m1_extension_v1/bars.npz',bars=bars)
        fh=archive('data/p2/reports/market_features/features.npz',values=values,source_open_epoch=bars['time'])
        th=archive('data/p2/market/independent_v1/p0000.npz',ticks=a)
        bm=put('data/p2/market/exness_m1_extension_v1/manifest.json',dict(sha256=bh))
        fm=put('data/p2/reports/market_features/report.json',dict(feature_sha256=fh,
            alignment=dict(status='SAMPLED_RELATIVE_ALIGNMENT',best=dict(offset_minutes=0))))
        tm=put('data/p2/market/independent_v1/manifest.json',dict(pages=[dict(rows=len(a),file='p0000.npz',sha256=th,
            requested_from_utc='2026-01-01T00:00:00+00:00',requested_until_utc_exclusive='2026-04-01T00:00:00+00:00')]))
        source=dict(ROW,decision_epoch=base,warmup_epoch=base-3600)
        eh=put('data/p2/reports/market_outcomes/episodes.jsonl',(json.dumps(source)+'\n').encode())
        put('data/p2/reports/market_outcomes/report.json',dict(episode_sha256=eh))
        put('data/p2/reports/market_outcomes/binding.json',dict(tick_manifest=tm,feature_report=fm,bar_manifest=bm))

    def test_build_hashes_repeatable_outputs_and_preserves_sources(self):
        first=build(self.root);second=build(self.root)
        self.assertEqual(first['outputs'],second['outputs'])
        self.assertEqual(first['training_fits'],0);self.assertEqual(first['orders_sent'],0)
        self.assertTrue(all(p.read_bytes()==content for p,content in self.sources.items()))
        folder=self.root/'data/p2/reports/dynamic_exit_dataset'
        features=[json.loads(x) for x in (folder/'decisions.jsonl').read_text().splitlines()]
        labels=[json.loads(x) for x in (folder/'outcomes.jsonl').read_text().splitlines()]
        self.assertEqual([x['decision_id'] for x in features],[x['decision_id'] for x in labels])
        self.assertTrue(all('choice' not in x and 'net_label' not in x for x in features))

    def test_changed_source_refuses_to_reuse_dataset(self):
        build(self.root)
        path=self.root/'data/p2/reports/market_outcomes/episodes.jsonl'
        path.write_bytes(path.read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):build(self.root)

    def test_changed_protocol_refuses_existing_output_binding(self):
        build(self.root);path=self.root/PROTOCOL
        p=json.loads(path.read_text());p['version']='changed';path.write_text(json.dumps(p))
        with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):build(self.root)

if __name__=='__main__':unittest.main()
