import unittest
import numpy as np

from trading_app.p2.market_outcomes import (
    select_setups,price_labels,tick_path,partition,splits,TICK_DTYPE,
)


def bars(n=400):
    a=np.zeros(n,dtype=[('time','i8'),('open','f8'),('high','f8'),('low','f8'),('close','f8')])
    a['time']=np.arange(n)*60;a['close']=100+np.arange(n)
    a['open']=a['close']-.1;a['high']=a['close']+.2;a['low']=a['close']-.2
    return a


def ticks(n=7204):
    a=np.zeros(n,dtype=TICK_DTYPE);a['time_msc']=np.arange(n)*1000
    a['bid']=100;a['ask']=100.2
    return a


ROW=dict(side=1,atr=1.,decision_epoch=0,feature_row=0)


class OutcomeTests(unittest.TestCase):
    def test_selection_nonoverlap_without_using_outcome(self):
        a=bars();values=np.ones((len(a),15));bound={'train':(0,86400)}
        rows,counts=select_setups(a,values,bound)
        self.assertEqual([r['feature_row'] for r in rows],[60,180,300])
        self.assertEqual(sum(counts.values()),len(a))
        b=a.copy();b['close'][200:]+=100
        other,_=select_setups(b,values,bound)
        self.assertEqual(rows[:2],other[:2])

    def test_gap_and_missing_features_not_selected(self):
        a=bars(120);a['time'][60:]+=60;values=np.ones((120,15))
        result,_=select_setups(a,values,{'train':(0,86400)})
        self.assertEqual(result,[])

    def test_price_label_known_arithmetic_both_sides(self):
        a=bars();row=dict(ROW,feature_row=60,atr=2.)
        result=price_labels(a,row)
        self.assertEqual(result['15']['signed_move_atr'],7.5)
        self.assertEqual(price_labels(a,dict(row,side=-1))['15']['positive'],0)

    def test_missing_horizon_censored_not_negative(self):
        a=bars();a['time'][70:]+=60
        result=price_labels(a,dict(ROW,feature_row=60))
        self.assertIsNone(result['15']['positive'])
        self.assertEqual(result['5']['status'],'PRICE_ONLY')

    def test_split_boundary_and_recursive_warmup_purge(self):
        bound={'train':(0,10000),'validation':(10000,30000)}
        self.assertEqual(partition(0,2800,bound),'PURGED')
        self.assertEqual(partition(9999,15000,bound),'PURGED')
        self.assertEqual(partition(13600,15000,bound),'validation')

    def test_calendar_partition_fixed_without_outcomes(self):
        result=splits('2026-01-01T00:00:00+00:00','2026-04-01T00:00:00+00:00')
        self.assertEqual(result['train'][1]-result['train'][0],54*86400)

    def test_no_ticks_not_a_losing_trade(self):
        result=tick_path(np.empty(0,dtype=TICK_DTYPE),ROW)
        self.assertEqual(result['status'],'NO_TICK_COVERAGE');self.assertEqual(result['legs'],[])

    def test_buy_entry_uses_ask_and_adverse_slippage(self):
        result=tick_path(ticks(),ROW)
        self.assertAlmostEqual(result['entry_price'],100.3)
        self.assertEqual([l['outcome'] for l in result['legs']],['HORIZON','HORIZON'])

    def test_short_trigger_uses_ask_not_bid(self):
        a=ticks();a['bid'][10]=97;a['ask'][10]=100.2
        result=tick_path(a,dict(ROW,side=-1))
        self.assertAlmostEqual(result['entry_price'],99.9)
        self.assertEqual(result['legs'][0]['outcome'],'HORIZON')

    def test_original_stop_before_targets_counts_both_sl(self):
        a=ticks();a['bid'][10]=98.;a['ask'][10]=98.2
        a['bid'][20]=103.;a['ask'][20]=103.2
        result=tick_path(a,ROW)
        self.assertEqual([l['outcome'] for l in result['legs']],['SL','SL'])
        self.assertIsNone(result['runner'])

    def test_tp1_then_sl_and_reactive_price_not_tp1_price(self):
        a=ticks();a['bid'][10]=101.4;a['ask'][10]=101.6
        a['bid'][20]=98.;a['ask'][20]=98.2
        result=tick_path(a,ROW)
        self.assertEqual([l['outcome'] for l in result['legs']],['TP','SL'])
        self.assertAlmostEqual(result['runner']['close_price'],99.9)
        self.assertIsNone(result['net_label'])

    def test_server_exit_at_reactive_time_wins(self):
        a=ticks();a['bid'][10]=101.4;a['ask'][10]=101.6
        a['bid'][11]=103.;a['ask'][11]=103.2
        result=tick_path(a,ROW)
        self.assertEqual(result['runner']['status'],'SERVER_EXIT_BEFORE_REACTIVE_CLOSE')

    def test_gap_preserves_resolved_tp1_but_censors_runner(self):
        a=ticks();a['bid'][10]=101.4;a['ask'][10]=101.6
        a=np.concatenate((a[:15],a[31:]))
        result=tick_path(a,ROW)
        self.assertEqual([l['outcome'] for l in result['legs']],['TP','UNKNOWN'])
        self.assertIsNone(result['runner']['gross_advantage_atr'])

    def test_ambiguous_entry_and_future_conflict_censored(self):
        a=ticks();extra=a[1:2].copy();extra['bid']=99
        b=np.concatenate((a[:2],extra,a[2:]))
        self.assertEqual(tick_path(b,ROW)['status'],'AMBIGUOUS_ENTRY_QUOTE')
        extra=a[20:21].copy();extra['bid']=98
        b=np.concatenate((a[:21],extra,a[21:]))
        self.assertEqual(tick_path(b,ROW)['legs'][0]['outcome'],'UNKNOWN')

    def test_missing_entry_and_tail_are_unknown(self):
        self.assertEqual(tick_path(ticks()[4:],ROW)['status'],'NO_ENTRY_QUOTE')
        self.assertEqual(tick_path(ticks(7000),ROW)['legs'][0]['outcome'],'UNKNOWN')

    def test_regressing_time_rejected(self):
        a=ticks();a['time_msc'][20]=0
        self.assertEqual(tick_path(a,ROW)['status'],'CENSORED_TIMESTAMP_ORDER')


if __name__=='__main__':unittest.main()
