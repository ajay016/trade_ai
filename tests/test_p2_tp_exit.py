"""TP1 decision causal timing and full-cohort accounting, no live APIs."""
from copy import deepcopy
from unittest import TestCase
import numpy as np
import test_p2_day_audit as f
from trading_app.services.p2_vip_funded import prepare
from trading_app.p2.shadow.tp_exit import Context,features,choose,both_at_tp1,reactive,paired_summary,summarize,readiness
from trading_app.services.p2_tp_exit import render

class NoContext:
    def at(self,ms,direction):
        return dict(atr14=None,signed_return_5m=None,context_status='MISSING_OR_GAPPED_COMPLETED_BARS')

class ExitTests(TestCase):
    def setUp(self):
        self.base=f.DayAuditTests();self.base.setUp()
    def case(self,rows,signal=None):
        ticks=f.quotes(rows);op=prepare([signal or f.signal()],ticks,self.base.settings,self.base.facts,0)['original'][0]
        feat=features(op,ticks,NoContext()) if op['legs'] else None
        return ticks,op,feat
    def close(self,t,op,feat,rule='CLOSE_ALL_AT_TP1',delay=1):
        return reactive(op,feat,t,np.ascontiguousarray(t['time_msc'],dtype=float),rule=rule,reaction_seconds=delay)
    def test_stop_before_tp1_stays_a_loss_for_every_exit(self):
        t,o,x=self.case([(0,2999.8,3000),(1,2988,2988.2),(2,3010,3010.2)])
        self.assertIsNone(x);self.assertEqual(self.close(t,o,x)['legs'],o['legs'])
        self.assertEqual(both_at_tp1(o)['legs'][1]['outcome'],'SL')
    def test_tp1_then_sl_reactive_close_saves_second_allocation(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,3004,3004.2),(3,2988,2988.2)])
        a=self.close(t,o,x)
        self.assertEqual(a['legs'][1]['outcome'],'CLOSE_AFTER_TP1')
        self.assertAlmostEqual(a['legs'][1]['exit_price'],3003.9)
        self.assertGreater(paired_summary([o],[a])['difference'],0)
    def test_precommitted_tp1_and_reactive_close_have_different_prices(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,3003,3003.2),(3,3010,3010.2)])
        self.assertGreater(both_at_tp1(o)['legs'][1]['pnl'],self.close(t,o,x)['legs'][1]['pnl'])
    def test_server_tp2_before_reaction_is_not_overwritten(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,3010,3010.2),(3,3002,3002.2)])
        a=self.close(t,o,x);self.assertEqual(a['exit_decision'],'SERVER_EXIT_BEFORE_REACTION')
        self.assertEqual(a['legs'][1],o['legs'][1])
    def test_server_stop_before_reaction_is_not_saved_retroactively(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,2988,2988.2),(3,3006,3006.2)])
        a=self.close(t,o,x);self.assertEqual(a['legs'][1]['outcome'],'SL')
    def test_missing_reaction_quote_is_unknown_not_profitable_fallback(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3005,3005.2),(10,3007,3007.2),(11,3010,3010.2)])
        a=self.close(t,o,x)
        self.assertIsNone(a['legs'][1]['pnl']);self.assertEqual(paired_summary([o],[a])['paired_resolved'],0)
        self.assertEqual(summarize([o],[a],f.BASE)['unresolved_pairs'],1)
    def test_sell_close_uses_ask_and_adverse_slippage(self):
        t,o,x=self.case([(0,3000,3000.2),(1,2994.8,2995),(2,2995.8,2996),(3,2989.8,2990)],f.signal(side='SELL'))
        a=self.close(t,o,x);self.assertAlmostEqual(a['legs'][1]['exit_price'],2996.1)
    def test_missing_features_do_not_become_zero_momentum(self):
        self.assertFalse(choose('FAR_AND_WEAK',dict(remaining_tp2_atr=None,signed_return_5m=None)))
    def test_far_rule_uses_no_outcome_or_future_feature(self):
        feature=dict(tp_ratio=4.1,pair_risk=100,remaining_tp2_atr=5,signed_return_5m=-.01)
        self.assertTrue(choose('FAR_TP2',feature));self.assertTrue(choose('FAR_AND_WIDE',feature));self.assertTrue(choose('FAR_AND_WEAK',feature))
        feature['tp_ratio']=3.9;self.assertFalse(choose('FAR_TP2',feature))
    def test_future_price_change_does_not_change_tp1_features(self):
        prefix=[(0,2999.8,3000),(1,3005,3005.2)]
        _,_,a=self.case(prefix+[(2,3010,3010.2)])
        _,_,b=self.case(prefix+[(2,2988,2988.2)])
        self.assertEqual(a,b)
    def test_completed_bar_features_ignore_future_incomplete_minute(self):
        rows=[(i,3000+i*.001,3000.2+i*.001) for i in range(901)]
        ticks=f.quotes(rows);cut=f.BASE+900000
        before=Context(ticks).at(cut,1)
        changed=ticks.copy();changed[-1]['bid']=5000;changed[-1]['ask']=5001
        after=Context(changed).at(cut,1)
        self.assertEqual(before,after);self.assertEqual(before['last_bar_close_ms'],cut)
        self.assertEqual(before['context_status'],'AVAILABLE')
    def test_context_gap_is_not_filled_forward(self):
        rows=[(i,3000+i*.001,3000.2+i*.001) for i in range(901) if not 400<=i<=420]
        self.assertNotEqual(Context(f.quotes(rows)).at(f.BASE+900000,1)['context_status'],'AVAILABLE')
    def test_unresolved_original_can_have_resolved_tp1_alternative(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,3006,3006.2)])
        a=both_at_tp1(o)
        self.assertEqual(summarize([o],[a],f.BASE)['closed_pairs'],1)
        self.assertEqual(paired_summary([o],[a])['paired_resolved'],0)
    def test_pair_identity_mismatch_is_error(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3010,3010.2)])
        a=deepcopy(o);a['signal']=99
        with self.assertRaises(ValueError):paired_summary([o],[a])
    def test_readiness_does_not_claim_unseen_validation(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,3006,3006.2),(3,3010,3010.2)])
        r=readiness([o],[x],[self.close(t,o,x)])
        self.assertEqual(r['training_fits'],0);self.assertEqual(r['status'],'NOT_READY')
        self.assertIn('NO_UNTOUCHED_EVALUATION_PERIOD',r['blockers'])
    def test_simultaneous_tp1_tp2_is_not_a_remaining_decision(self):
        t,o,x=self.case([(0,2999.8,3000),(1,3010,3010.2)])
        self.assertEqual(readiness([o],[x],[self.close(t,o,x)])['tp1_decisions'],0)
    def test_html_escapes_text_and_labels_full_cohort(self):
        r=dict(signals=513,messages=4008,from_utc='<script>',until_utc='end',delays={},groups={},path_diagnostics={},ml_readiness={},limits=[])
        html=render(r);self.assertNotIn('<script>',html);self.assertIn('NO account-loss cutoff',html)
