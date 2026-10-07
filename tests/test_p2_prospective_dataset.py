from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from test_p2_prospective_market import Fake, NOW, TICKS, BARS
from trading_app.p2 import prospective_market as collector
from trading_app.p2 import prospective_dataset as m

ALIGNED = dict(status='SAMPLED_RELATIVE_ALIGNMENT',best={'offset_minutes':0})


class Market(Fake):
    def __init__(self,start): super().__init__(); self.start=start.timestamp(); self.empty=None
    def price(self,stamp):
        offset=stamp-self.start
        return 4000. if offset<60 else 4003. if offset<600 else 4006. if offset<1800 else 4010.
    def read(self,a,b):
        if self.empty is not None and a.timestamp()==self.empty:return np.array([],dtype=TICKS)
        return np.array([(s*1000,self.price(s),self.price(s)+.2)
            for s in range(int(a.timestamp()),int(b.timestamp()))],dtype=TICKS)
    def read_bars(self,a,b):
        return np.array([(s,self.price(s),self.price(s)+1,self.price(s)-1,self.price(s),1,20,0)
            for s in range(int(a.timestamp()),int(b.timestamp()),60)],dtype=BARS)


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        (self.root/'docs').mkdir();(self.root/m.PROTOCOL).write_bytes(Path(m.PROTOCOL).read_bytes())
        r=collector.register(self.root,now=NOW);self.start=datetime.fromisoformat(r['next_from'])
        self.source=Market(self.start);self.now=self.start+timedelta(hours=4)
    def collect(self,pages=12):
        return collector.collect(self.root,self.source,max_pages=pages,now=self.now,receipt_clock=lambda:self.now)
    def ready(self):
        self.collect();self.collect();return self.collect(3)
    def build(self):
        # Path tests isolate assembly from the separately tested statistical gate;
        # these fabricated candles do not establish actual broker clock alignment.
        with patch.object(m.market_features,'alignment',return_value=ALIGNED):return m.build(self.root)
    def rows(self,r,name):
        return [json.loads(s) for s in (self.root/m.OUTPUT/'snapshots'/r['snapshot']/(name+'.jsonl')).read_text().splitlines()]

    def test_empty_source_report_and_cache(self):
        r=m.build(self.root);self.assertEqual(r['status'],'WAITING_FOR_SOURCE_DATA')
        with patch.object(m,'assemble',side_effect=AssertionError('cached')):self.assertEqual(m.build(self.root),r)

    def test_mature_pre_post_outputs_separate_and_receipts_honest(self):
        self.ready();r=self.build();f=self.rows(r,'decisions');y=self.rows(r,'outcomes')
        self.assertGreater(r['resolved_labels'],0);self.assertEqual(set(r['phases']),{'PRE_TP1','POST_TP1'})
        self.assertEqual([x['decision_id'] for x in f],[x['decision_id'] for x in y])
        self.assertTrue(all('choice' not in x and not x['live_receipt_parity'] for x in f))
        self.assertTrue(all(x['decision_at_msc']>=self.start.timestamp()*1000 for x in f))
        self.assertTrue(all(x['feature_bar_closed_epoch']*1000<=x['decision_at_msc'] for x in f))
        self.assertEqual(r['training_fits'],0)

    def test_pending_horizon_does_not_label_early_winner(self):
        self.collect();r=self.build()
        self.assertEqual(r['decisions'],0);self.assertGreater(r['episode_statuses']['PENDING_HORIZON'],0)

    def test_alignment_blocks_even_mature_paths(self):
        self.ready()
        with patch.object(m.market_features,'alignment',return_value=dict(status='UNRESOLVED',best=None)):r=m.build(self.root)
        self.assertEqual(r['status'],'WAITING_FOR_RELATIVE_ALIGNMENT');self.assertEqual(r['decisions'],0)

    def test_cross_page_gap_censors_without_inventing_loss(self):
        self.source.empty=self.start.timestamp()+300;self.ready();r=self.build();y=self.rows(r,'outcomes')
        self.assertTrue(y);self.assertTrue(all(x['choice'] is None for x in y));self.assertEqual(r['resolved_labels'],0)

    def test_append_preserves_older_snapshot_and_selected_setup(self):
        self.collect();a=self.build();old=self.rows(a,'episodes')
        self.collect();self.collect(3);b=self.build()
        self.assertNotEqual(a['snapshot'],b['snapshot']);self.assertEqual(self.rows(a,'episodes'),old)
        self.assertEqual(old[0]['episode'],self.rows(b,'episodes')[0]['episode'])

    def test_prefix_shrink_refused(self):
        self.ready();self.build();path=self.root/collector.OUTPUT/'manifest.json'
        r=json.loads(path.read_bytes());r['pages']=r['pages'][:12]
        r.update(rows=sum(p['tick_rows'] for p in r['pages']),bytes=sum(p['bytes'] for p in r['pages']),next_from=r['pages'][-1]['end'])
        path.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError,'PREFIX_CHANGED'):self.build()

    def test_page_tamper_refused(self):
        self.collect(1);(self.root/collector.OUTPUT/'p00000.npz').write_bytes(b'broken')
        with self.assertRaisesRegex(ValueError,'PAGE_CHANGED'):self.build()

    def test_later_warmup_revisions_ignored(self):
        r=self.collect(1);original=self.source.read_bars
        def revised(a,b):
            v=original(a,b);v['close'][0]=4000.5;return v
        self.source.read_bars=revised;r=self.collect(1)
        bars,_,_,_,revisions=m.load_pages(self.root,r)
        stamp=int(self.start.timestamp())-175*60
        self.assertEqual(float(bars[bars['time']==stamp]['close'][0]),4000.)
        self.assertEqual(revisions,1)

    def test_later_warmup_cannot_repair_missing_candle(self):
        original=self.source.read_bars;stamp=int(self.start.timestamp())-175*60
        self.source.read_bars=lambda a,b:original(a,b)[original(a,b)['time']!=stamp]
        self.collect(1);self.source.read_bars=original;r=self.collect(1)
        bars,*_=m.load_pages(self.root,r);self.assertNotIn(stamp,bars['time'])

    def test_setup_selection_ignores_future_and_warmup_reservations(self):
        r=self.ready();bars,*_=m.load_pages(self.root,r);v,_=m.market_features.compute_features(bars)
        start=int(self.start.timestamp());end=start+864000
        a,_=m.select_registered(bars,v,start,end)
        vv=v.copy();vv[bars['time']>start+3600]=np.nan
        b,_=m.select_registered(bars,vv,start,end)
        self.assertEqual(a[0],b[0]);self.assertGreaterEqual(a[0]['decision_epoch'],start)

    def test_cached_output_tamper_refused(self):
        r=m.build(self.root);p=self.root/m.OUTPUT/'snapshots'/r['snapshot']/'decisions.jsonl';p.write_text('tamper')
        with self.assertRaisesRegex(ValueError,'OUTPUT_CHANGED'):m.build(self.root)


if __name__=='__main__':unittest.main()
