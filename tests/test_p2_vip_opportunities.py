from unittest import TestCase
from copy import deepcopy
import test_p2_day_audit as f
from trading_app.p2.shadow.vip_opportunities import opportunity,portfolio,totals,classify

class OpportunityTests(TestCase):
    def setUp(self):
        self.base=f.DayAuditTests();self.base.setUp()
    def prepare(self,signals,rows,capped=True):
        ticks=f.quotes(rows)
        return ticks,[opportunity(s,n,ticks,self.base.settings,self.base.facts,delay=0,capped=capped) for n,s in enumerate(signals,1)]
    def test_every_later_signal_is_evaluated_after_large_losses(self):
        signals=[f.signal(second=i*2,entry=3000-i*30) for i in range(6)]
        rows=[]
        for i in range(6):rows.extend([(i*2,2999.8-i*30,3000-i*30),(i*2+1,2970-i*30,2970.2-i*30)])
        ticks,ops=self.prepare(signals,rows)
        result=portfolio(ops,ticks,'hold')
        self.assertEqual(result['entered_pairs'],6);self.assertLess(result['realized_leg_net'],-100)
    def test_sl_first_cannot_be_relabelled_by_later_targets(self):
        t,ops=self.prepare([f.signal()],[(0,2999.8,3000),(1,2988,2988.2),(2,3010,3010.2)])
        self.assertEqual(classify(ops[0]['legs']),'SL_BEFORE_TP1')
    def test_tp1_then_stop_is_distinct(self):
        t,ops=self.prepare([f.signal()],[(0,2999.8,3000),(1,3005,3005.2),(2,2988,2988.2)])
        self.assertEqual(classify(ops[0]['legs']),'TP1_THEN_SL')
    def test_hold_versus_all_and_shared_risk(self):
        t,ops=self.prepare([f.signal(),f.signal(second=1)],[(0,2999.8,3000),(1,2999.8,3000),(2,3010,3010.2)])
        self.assertEqual(portfolio(ops,t,'hold')['entered_pairs'],1)
        self.assertEqual(portfolio(ops,t,'all')['peak_simultaneous_pairs'],2)
        self.assertEqual(portfolio(ops,t,'two_shared_50')['entered_pairs'],2)
    def test_opposite_replacement_realizes_loss_and_cancels_old_exit(self):
        t,ops=self.prepare([f.signal(),f.signal(second=1,side='SELL',entry=2998)],[(0,2999.8,3000),(1,2998,2998.2),(2,2987.8,2988)])
        r=portfolio(ops,t,'opposite')
        self.assertEqual(r['replacements'],1)
        self.assertEqual([l['outcome'] for l in r['pairs'][0]['legs']],['REPLACED','REPLACED'])
        self.assertEqual(len(r['pairs'][0]['legs']),2)
    def test_original_wide_sl_is_measured_without_wallet_rejection(self):
        s=f.signal();s['parsed']['stop_loss']='2900'
        t,ops=self.prepare([s],[(0,2999.8,3000),(1,3010,3010.2)],capped=False)
        self.assertEqual(classify(ops[0]['legs']),'TP1_AND_TP2');self.assertGreater(ops[0]['risk'],100)
    def test_pending_expiry_and_no_future_fill_used_for_admission(self):
        s=f.signal(entry=2990);s['parsed']['entry_kind']='LIMIT'
        t,ops=self.prepare([s,f.signal(second=1)],[(0,2999.8,3000),(1,2999.8,3000),(3601,3000,3000.2)])
        self.assertEqual(ops[0]['reason'],'PENDING_UNFILLED')
        r=portfolio(ops,t,'hold');self.assertEqual(r['entered_pairs'],1)
        self.assertEqual(r['pairs'][0]['pending_outcome'],'REPLACED_UNFILLED')
    def test_quote_gap_and_missing_tp_have_explicit_outcomes(self):
        s=f.signal(second=10)
        t,ops=self.prepare([s],[(0,2999.8,3000),(20,3010,3010.2)])
        self.assertEqual(ops[0]['reason'],'ENTRY_QUOTE_UNAVAILABLE')
        s['parsed']['targets']=s['parsed']['targets'][:1]
        self.assertEqual(self.prepare([s],[(10,2999.8,3000)])[1][0]['reason'],'MISSING_TP1_TP2')
    def test_no_lookahead_decision_when_only_future_path_changes(self):
        signals=[f.signal(),f.signal(second=1)]
        t,a=self.prepare(signals,[(0,2999.8,3000),(1,2999.8,3000),(2,3010,3010.2)])
        u,b=self.prepare(signals,[(0,2999.8,3000),(1,2999.8,3000),(2,2980,2980.2)])
        self.assertEqual(portfolio(a,t,'hold')['decisions'],portfolio(b,u,'hold')['decisions'])

    def test_opposite_losing_rule_does_not_close_a_current_winner(self):
        t,ops=self.prepare([f.signal(),f.signal(second=1,side='SELL',entry=3002)],[(0,2999.8,3000),(1,3002,3002.2),(2,2980,2980.2)])
        self.assertEqual(portfolio(ops,t,'opposite')['replacements'],1)
        self.assertEqual(portfolio(ops,t,'opposite_if_losing')['replacements'],0)

    def test_conflicting_exit_millisecond_is_uncertain(self):
        t,ops=self.prepare([f.signal()],[(0,2999.8,3000),(1,3010,3010.2),(1,2980,2980.2)])
        self.assertTrue(ops[0]['coverage_uncertain'])

    def test_long_holding_gap_is_flagged_and_open_not_called_win(self):
        t,ops=self.prepare([f.signal()],[(0,2999.8,3000),(61,3001,3001.2)])
        self.assertTrue(ops[0]['coverage_uncertain']);self.assertEqual(classify(ops[0]['legs']),'OPEN')
        self.assertEqual(totals(ops)['closed_pairs'],0)

    def test_pair_sum_matches_existing_replay_across_seeded_paths(self):
        import numpy as np
        from trading_app.p2.shadow.day_audit import simulate
        rng=np.random.default_rng(20260925)
        for side in ('BUY','SELL'):
            for _ in range(15):
                walk=3000+np.cumsum(rng.normal(0,1.8,200));walk[0]=3000
                rows=[(i,float(v-.2 if side=='BUY' else v),float(v if side=='BUY' else v+.2)) for i,v in enumerate(walk)]
                signal=f.signal(side=side);t,ops=self.prepare([signal],rows)
                expected=simulate([signal],t,self.base.settings,self.base.facts,delay=0,stop_cap=True)
                actual=portfolio(ops,t,'hold')
                self.assertAlmostEqual(actual['realized_leg_net'],expected['realized_pnl'],places=3)

    def test_aggregate_risk_and_minimum_path_are_recorded(self):
        signals=[f.signal(second=i) for i in range(3)]
        t,ops=self.prepare(signals,[(0,2999.8,3000),(1,2999.8,3000),(2,2999.8,3000),(3,2980,2980.2)])
        r=portfolio(ops,t,'three_shared_50')
        self.assertEqual(r['entered_pairs'],2)
        self.assertEqual(r['decision_counts']['AGGREGATE_RISK_CAP'],1)
        self.assertLess(r['minimum_liquidation_pnl'],0)
