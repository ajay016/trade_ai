import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from trading_app.p2.market_features import compute_features, alignment, tick_minutes, load_array, NAMES, build, render

DTYPE=[('time','i8'),('open','f8'),('high','f8'),('low','f8'),('close','f8')]
TICKS=[('time_msc','i8'),('bid','f8'),('ask','f8')]


def bars(n=150):
    a=np.zeros(n,dtype=DTYPE)
    a['time']=np.arange(n)*60+1704067200
    a['close']=100+np.arange(n)
    a['open']=a['close']-.25; a['high']=a['close']+1; a['low']=a['close']-1
    return a


class MarketFeaturesTests(unittest.TestCase):
    def test_known_linear_series_math_and_warmup(self):
        x,resets=compute_features(bars())
        self.assertEqual(resets,0)
        self.assertEqual(np.isfinite(x).all(axis=1).sum(),90)
        self.assertTrue(np.isnan(x[13,0]))
        self.assertEqual(x[14,0],2)
        self.assertAlmostEqual(x[60,NAMES.index('sma20_distance_atr')],4.75)
        self.assertAlmostEqual(x[60,NAMES.index('ema20_distance_atr')],4.75)
        self.assertAlmostEqual(x[60,NAMES.index('sma60_slope_atr')],.5)
        self.assertEqual(x[60,NAMES.index('rsi14')],100)

    def test_future_mutation_cannot_change_prefix(self):
        a=bars(); before,_=compute_features(a)
        a['close'][100:]+=200; a['high'][100:]+=200
        after,_=compute_features(a)
        np.testing.assert_equal(before[:100],after[:100])

    def test_prefix_build_matches_full_build(self):
        full,_=compute_features(bars()); prefix,_=compute_features(bars()[:75])
        np.testing.assert_equal(full[:75],prefix)

    def test_gaps_reset_all_history(self):
        a=bars();a['time'][75:]+=60
        x,resets=compute_features(a)
        self.assertEqual(resets,1)
        isolated,_=compute_features(a[75:])
        np.testing.assert_equal(x[75:],isolated)
        self.assertTrue(np.isnan(x[75]).all())

    def test_flat_price_no_infinite_normalized_values(self):
        a=bars()
        for key in ('open','high','low','close'): a[key]=100
        x,_=compute_features(a)
        self.assertFalse(np.isinf(x).any())
        self.assertEqual(x[60,11],50)
        self.assertTrue(np.isnan(x[60,3]))

    def test_tick_ohlc_bid_not_mid_ask_and_page_edges_excluded(self):
        a=np.array([(i*60000+j*1000,100+i+j,102+i+j) for i in range(4) for j in (0,10,59)],dtype=TICKS)
        times,ohlc=tick_minutes(a)
        np.testing.assert_equal(times,[60,120])
        np.testing.assert_equal(ohlc[0],[101,160,101,160])

    def test_ambiguous_duplicate_open_tick_minute_excluded(self):
        a=np.array([(0,10,11),(60000,10,11),(60000,11,12),(119000,12,13),(120000,10,11)],dtype=TICKS)
        times,_=tick_minutes(a)
        self.assertEqual(len(times),0)

    def test_tick_regression_rejected(self):
        with self.assertRaisesRegex(ValueError,'TICK_ORDER'):
            tick_minutes(np.array([(10,1,2),(9,1,2)],dtype=TICKS))

    def test_unique_shift_detected_without_claiming_absolute_utc(self):
        a=bars(1200)
        for i in range(3):a['time'][i*400:(i+1)*400]+=i*86400
        times=a['time'].copy(); a['time']+=7200
        ohlc=np.column_stack([a[k] for k in ('open','high','low','close')])
        result=alignment(a,[(times,ohlc)],[0,60,120,180],.001)
        self.assertEqual(result['status'],'SAMPLED_RELATIVE_ALIGNMENT')
        self.assertEqual(result['best']['offset_minutes'],120)
        self.assertFalse(result['absolute_utc_verified'])
        self.assertFalse(result['full_year_alignment_verified'])

    def test_insufficient_dates_or_rows_remain_unresolved(self):
        a=bars();p=np.column_stack([a[k] for k in ('open','high','low','close')])
        self.assertEqual(alignment(a,[(a['time'],p)],[0,60],.001)['status'],'UNRESOLVED')

    def test_hash_mismatch_refused_before_decoding(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'x.npz';np.savez_compressed(p,bars=bars())
            with self.assertRaisesRegex(ValueError,'HASH_MISMATCH'):load_array(p,'bad','bars')
            loaded=load_array(p,hashlib.sha256(p.read_bytes()).hexdigest(),'bars')
            np.testing.assert_equal(loaded,bars())

    def test_report_explains_limits_and_escapes_evidence(self):
        report=dict(rows=2,complete_feature_rows=1,history_resets=0,
                    missing_by_feature={'<unsafe>':1}, alignment={'best':None,'status':'UNRESOLVED'})
        html=render(report)
        self.assertNotIn('<unsafe>',html)
        self.assertIn('not an independent trade',html)

    def test_wrong_broker_is_rejected_before_source_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'docs').mkdir()
            protocol=Path(__file__).resolve().parents[1]/'docs/p2_market_features_protocol.json'
            (root/'docs/p2_market_features_protocol.json').write_bytes(protocol.read_bytes())
            source=root/'data/p2/market/exness_m1_extension_v1';source.mkdir(parents=True)
            (source/'manifest.json').write_text(json.dumps({'source':'OTHER_BROKER','state':'SAVED_UNVALIDATED'}))
            with self.assertRaisesRegex(ValueError,'BAR_SOURCE_MISMATCH'):build(root)


if __name__=='__main__':unittest.main()
