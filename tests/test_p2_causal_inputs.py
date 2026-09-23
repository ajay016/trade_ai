from copy import deepcopy
from datetime import UTC, datetime
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from trading_app.p2.causal_inputs import (FeatureStream, MINUTE, OUTPUT, build, inspect,
    milliseconds, minute_bars, readiness, source_bars)
from trading_app.p2.independent_history import DTYPE, RELATIVE
from trading_app.p2.ml_preparation import digest

BASE = Path(__file__).resolve().parents[1]
PLAN = json.loads((BASE/'docs/p2_ml_protocol_v2.json').read_text())
START = milliseconds(PLAN['split']['train'][0])


def bar(i, price=None, start=START):
    price = 100+i if price is None else price
    return dict(close_msc=start+i*MINUTE, received_at='2026-09-23T00:00:00+00:00',
                valid=True, reasons=[], ambiguous_tick_pairs=0, bid_high=price+.1,
                bid_low=price-.1, bid_close=price, mid_close=price+.1, spread_close=.2)


class FeatureTests(unittest.TestCase):
    def test_atr_returns_and_previous_extreme_exclude_future(self):
        engine = FeatureStream(PLAN)
        for i in range(1,121): row=engine.push(bar(i))
        self.assertTrue(row['candidate'])
        self.assertAlmostEqual(row['features']['mid_return_60m'], 220.1/160.1-1)
        self.assertAlmostEqual(row['features']['atr14'], 1.1)
        self.assertAlmostEqual(row['features']['breakout_distance_atr14'], .9/1.1)
        self.assertIsNone(row['position_features']); self.assertIsNone(row['label'])

    def test_prefix_invariance(self):
        a=FeatureStream(PLAN); b=FeatureStream(PLAN)
        left=[a.push(bar(i)) for i in range(1,130)]
        right=[b.push(bar(i)) for i in range(1,130)]
        for i in range(130,200): b.push(bar(i,price=100000))
        self.assertEqual(left,right)

    def test_missing_or_invalid_minute_resets_warmup(self):
        e=FeatureStream(PLAN)
        for i in range(1,80): e.push(bar(i))
        self.assertEqual(e.push(bar(81))['status'],'WARMUP')
        broken=bar(82); broken.update(valid=False,reasons=['QUOTE_GAP'])
        self.assertEqual(e.push(broken)['status'],'INVALID_BAR')
        self.assertEqual(e.push(bar(83))['status'],'WARMUP')

    def test_candidates_nonoverlapping_and_no_action_retained(self):
        e=FeatureStream(PLAN)
        rows=[e.push(bar(i)) for i in range(1,501)]
        times=[milliseconds(r['available_at']) for r in rows if r['candidate']]
        self.assertTrue(all(b-a>=120*MINUTE for a,b in zip(times,times[1:])))
        self.assertIn('SPLIT_EMBARGO',[r['status'] for r in rows])
        e=FeatureStream(PLAN)
        for i in range(1,130): row=e.push(bar(i,100))
        self.assertEqual(row['status'],'NO_ACTION')

    def test_sell_is_independent_and_equal_extreme_is_not_breakout(self):
        e=FeatureStream(PLAN)
        for i in range(1,130): row=e.push(bar(i,500-i))
        self.assertEqual(row['side'],'SELL')
        equal=bar(130,371.1)
        # Last 20 high is 390.1; touching it must not trigger BUY.
        equal.update(bid_close=390.1,bid_high=390.1,mid_close=390.2)
        self.assertIsNone(e.push(equal)['side'])

    def test_split_resets_and_horizon_does_not_cross(self):
        e=FeatureStream(PLAN); end=milliseconds(PLAN['split']['train'][1])
        for i in range(1,131): row=e.push(bar(i,start=end-140*MINUTE))
        self.assertEqual(row['status'],'HORIZON_CROSSES_SPLIT')
        self.assertEqual(e.push(bar(0,start=end))['status'],'BOUNDARY_WARMUP')
        self.assertEqual(e.push(bar(1,start=end))['status'],'WARMUP')

    def test_minute_aggregation_is_half_open_and_marks_close_conflict(self):
        a=np.array([(START+100,1,2),(START+59000,2,3),
                    (START+59000,3,4),(START+MINUTE,8,9)],dtype=DTYPE)
        values=list(minute_bars(a,'2026-09-23T00:00:00Z'))
        self.assertEqual(len(values),2)
        self.assertEqual(values[0]['bid_high'],3)
        self.assertIn('AMBIGUOUS_CLOSE',values[0]['reasons'])
        self.assertEqual(values[0]['close_msc'],START+MINUTE)

    def test_internal_ambiguity_does_not_invent_close_order(self):
        rows=[(START+i*1000,100.,100.2) for i in range(60)]
        rows.insert(2,(START+1000,101.,101.2))
        result=list(minute_bars(np.array(rows,dtype=DTYPE),'2026-09-23T00:00:00Z'))[0]
        self.assertTrue(result['valid'])
        self.assertEqual(result['ambiguous_tick_pairs'],1)
        self.assertEqual(result['bid_high'],101.)

    def test_nonfinite_price_and_regressing_source_fail(self):
        a=np.array([(START,float('nan'),2)],dtype=DTYPE)
        self.assertIn('INVALID_PRICE',list(minute_bars(a,'later'))[0]['reasons'])
        a=np.array([(START+1,1,2),(START,1,2)],dtype=DTYPE)
        with self.assertRaisesRegex(ValueError,'REGRESSING'):
            list(minute_bars(a,'later'))

    def test_large_tick_counts_cannot_satisfy_decision_minimums(self):
        counts={k:{'rows':10000000,'ORIGINAL_CANDIDATE':2} for k in ('train','validation','test')}
        report=readiness(counts,PLAN)
        self.assertEqual(report['status'],'NOT_READY')
        self.assertEqual(report['resolved_training_examples'],0)
        self.assertEqual(sum('UPPER_BOUND' in r for r in report['missing_evidence']),3)


class FileTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        old=json.loads((BASE/'docs/p2_ml_protocol.json').read_text())
        self.write('docs/p2_ml_protocol.json',old)
        self.write('data/p2/reports/ml_preparation/protocol.json',{'protocol':old,'digest':digest(old)})
        self.write('docs/p2_ml_protocol_v2.json',PLAN)
        rows=[(START+i*1000,100+i/10000,100.2+i/10000) for i in range(360*60)]
        output=BytesIO(); np.savez_compressed(output,ticks=np.array(rows,dtype=DTYPE));raw=output.getvalue()
        folder=self.root/RELATIVE;folder.mkdir(parents=True)
        (folder/'p0000.npz').write_bytes(raw)
        self.manifest={'state':'QUERY_COMPLETE','protocol_digest':digest(old),'rows':len(rows),'pages':[{
            'file':'p0000.npz','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'rows':len(rows),'requested_from_utc':'2026-06-19T00:00:00+00:00',
            'requested_until_utc_exclusive':'2026-06-19T06:00:00+00:00',
            'received_at':'2026-09-23T00:00:00+00:00'}]}
        self.write(RELATIVE+'/manifest.json',self.manifest)

    def write(self,name,data):
        path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(data));return path

    def test_real_build_inspection_no_outcomes_no_source_mutation(self):
        source=self.root/RELATIVE/'manifest.json';before=source.read_bytes()
        report=build(self.root)
        self.assertEqual(report['input_rows'],360)
        self.assertEqual(report['labels_created'],0)
        self.assertEqual(source.read_bytes(),before)
        self.assertEqual(inspect(self.root)['report'],report)
        self.assertEqual(build(self.root),report)
        with gzip.open(self.root/OUTPUT/'train.inputs.jsonl.gz','rt') as f:
            self.assertTrue(all(json.loads(line)['label'] is None for line in f))

    def test_source_corruption_refuses_publishing_complete_dataset(self):
        p=self.root/RELATIVE/'p0000.npz';raw=bytearray(p.read_bytes());raw[-1]^=1;p.write_bytes(raw)
        with self.assertRaisesRegex(ValueError,'HASH_MISMATCH'):build(self.root)
        self.assertFalse((self.root/OUTPUT/'manifest.json').exists())
        with self.assertRaisesRegex(ValueError,'PARTIAL_BUILD'):build(self.root)

    def test_changed_protocol_or_output_cannot_be_silently_reused(self):
        build(self.root)
        p=self.root/OUTPUT/'train.inputs.jsonl.gz';raw=bytearray(p.read_bytes());raw[-1]^=1;p.write_bytes(raw)
        with self.assertRaisesRegex(ValueError,'OUTPUT_HASH'):inspect(self.root)

    def test_changed_protocol_refused_without_mutating_v1(self):
        original=(self.root/'docs/p2_ml_protocol.json').read_bytes()
        build(self.root)
        altered=deepcopy(PLAN);altered['readiness']['min_train_resolved_decisions']=1
        self.write('docs/p2_ml_protocol_v2.json',altered)
        with self.assertRaisesRegex(ValueError,'PROTOCOL_BINDING'):build(self.root)
        self.assertEqual((self.root/'docs/p2_ml_protocol.json').read_bytes(),original)

    def test_source_page_name_and_interval_validation(self):
        self.manifest['pages'][0]['file']='../outside.npz'
        with self.assertRaisesRegex(ValueError,'PAGE_NAME'):list(source_bars(self.root,self.manifest))
        self.manifest['pages'][0]['file']='p0000.npz'
        self.manifest['pages'][0]['requested_from_utc']='2026-06-19T00:00:01Z'
        with self.assertRaisesRegex(ValueError,'PAGE_INTERVAL'):list(source_bars(self.root,self.manifest))


if __name__=='__main__':
    unittest.main()
