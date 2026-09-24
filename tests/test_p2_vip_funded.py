"""Funded replay chronology, account limits and policy regressions (no MT5)."""
from copy import deepcopy
from dataclasses import replace
from unittest import TestCase
import test_p2_day_audit as f
from trading_app.p2.shadow.vip_funded import replay
from trading_app.services.p2_vip_funded import prepare,render


class FundedTests(TestCase):
    def setUp(self):
        self.base=f.DayAuditTests();self.base.setUp()
    def run_case(self,signals,rows,balance=100,rule='current_hold',settings=None,**kw):
        settings=settings or self.base.settings;t=f.quotes(rows)
        paths=prepare(signals,t,settings,self.base.facts,0)
        return replay(paths,t,settings,starting_balance=balance,rule=rule,margin_ratio=.0007,**kw)
    def test_matches_existing_funded_hold_without_pending(self):
        signals=[f.signal(),f.signal(second=1),f.signal(second=3,side='SELL',entry=3010)]
        rows=[(0,2999.8,3000),(1,2999.8,3000),(2,3010,3010.2),(3,3010,3010.2),(4,2999.8,3000)]
        r=self.run_case(signals,rows)
        reference=f.simulate(signals,f.quotes(rows),self.base.settings,self.base.facts,delay=0,stop_cap=True)
        self.assertAlmostEqual(r['realized_net'],reference['realized_pnl'],places=4)
        self.assertEqual(r['entered_pairs'],2)
    def test_cap_boundary_499_vs_500(self):
        s=f.signal();s['parsed']['stop_loss']='2900'
        rows=[(0,2999.8,3000),(1,3010,3010.2)]
        self.assertEqual(self.run_case([s],rows,balance=499)['capped_pairs'],1)
        r=self.run_case([s],rows,balance=500)
        self.assertEqual(r['entered_pairs'],0)
        self.assertEqual(r['decision_counts'],{'ORIGINAL_SL_UNAFFORDABLE_MIN_LOT':1})
    def test_current_equity_not_initial_balance_selects_cap(self):
        second=f.signal(second=2,entry=3010);second['parsed']['stop_loss']='2900'
        r=self.run_case([f.signal(),second],[(0,2999.8,3000),(1,3010,3010.2),(2,3009.8,3010),(3,3020,3020.2)],balance=490)
        self.assertEqual(r['entered_pairs'],1);self.assertEqual(r['events'][1]['stop_variant'],'original')
    def test_500_falling_below_boundary_enables_cap(self):
        second=f.signal(second=2,entry=2988);second['parsed']['stop_loss']='2800'
        r=self.run_case([f.signal(),second],[(0,2999.8,3000),(1,2988,2988.2),(2,2987.8,2988),(3,2998,2998.2)],balance=500)
        self.assertEqual(r['events'][1]['stop_variant'],'cap');self.assertEqual(r['capped_pairs'],1)
    def test_original_tp1_does_not_reduce_initial_risk(self):
        s=f.signal(side='SELL',entry=4257);s['parsed']['stop_loss']='4370';s['parsed']['targets']=[[1,'4253'],[2,'4240']]
        for rule in ('original_replace_split','original_replace_tp1'):
            r=self.run_case([s],[(0,4257,4257.2),(1,4252.8,4253)],balance=500,rule=rule)
            self.assertEqual(r['entered_pairs'],0)
    def test_loss_budget_is_not_scaled_with_starting_balance(self):
        signals=[f.signal(second=i*2,entry=3000-i*12) for i in range(7)]
        rows=[]
        for i in range(7):rows.extend([(i*2,2999.8-i*12,3000-i*12),(i*2+1,2988-i*12,2988.2-i*12)])
        a=self.run_case(signals,rows,balance=100);b=self.run_case(signals,rows,balance=500)
        self.assertEqual(a['entered_pairs'],b['entered_pairs']);self.assertLess(b['entered_pairs'],7)
        self.assertTrue('REMAINING_LOSS_BUDGET' in b['decision_counts'] or 'LOSS_BUDGET_EXHAUSTED' in b['decision_counts'])
    def test_profit_does_not_reset_consumed_loss_budget(self):
        r=self.run_case([f.signal(),f.signal(second=2,entry=3010)],[(0,2999.8,3000),(1,3010,3010.2),(2,3009.8,3010),(3,3020,3020.2)],initial_loss_used=80)
        self.assertEqual(r['entered_pairs'],0);self.assertEqual(r['gross_loss_used'],80)
    def test_replacement_closes_only_losing_opposite_market(self):
        signals=[f.signal(),f.signal(second=1,side='SELL',entry=2998)]
        r=self.run_case(signals,[(0,2999.8,3000),(1,2998,2998.2),(2,2987.8,2988)],rule='cap_replace_losing')
        self.assertEqual(r['replacements'],1);self.assertEqual(r['entered_pairs'],2)
        self.assertEqual([l['outcome'] for l in r['pairs'][0]['legs']],['REPLACED','REPLACED'])
    def test_invalid_replacement_preserves_old_pair(self):
        signals=[f.signal(),f.signal(second=1,side='SELL',entry=3050)]
        r=self.run_case(signals,[(0,2999.8,3000),(1,2998,2998.2),(2,3010,3010.2)],rule='cap_replace_losing')
        self.assertEqual(r['replacements'],0);self.assertEqual(r['profitable_pairs'],1)
    def test_projected_close_costs_checked_before_replacement(self):
        settings=replace(self.base.settings,loss_limit_usd='23')
        signals=[f.signal(),f.signal(second=1,side='SELL',entry=2998)]
        r=self.run_case(signals,[(0,2999.8,3000),(1,2998,2998.2),(2,3010,3010.2)],rule='cap_replace_losing',settings=settings)
        self.assertEqual(r['replacements'],0);self.assertEqual(r['events'][1]['decision'],'REMAINING_LOSS_BUDGET')
    def test_both_allocations_tp1_exit_before_reversal(self):
        rows=[(0,2999.8,3000),(1,3005,3005.2),(2,2988,2988.2)]
        split=self.run_case([f.signal()],rows,rule='original_hold_split')
        tp1=self.run_case([f.signal()],rows,rule='original_hold_tp1')
        self.assertEqual(tp1['profitable_pairs'],1);self.assertLess(split['realized_net'],tp1['realized_net'])
        self.assertEqual([l['outcome'] for l in tp1['pairs'][0]['legs']],['TP','TP'])
    def test_margin_stress_rejects_without_changing_prices(self):
        rows=[(0,2999.8,3000),(1,3010,3010.2)]
        self.assertEqual(self.run_case([f.signal()],rows,balance=30)['entered_pairs'],1)
        r=self.run_case([f.signal()],rows,balance=30,margin_multiplier=5)
        self.assertEqual(r['decision_counts'],{'MARGIN_AND_RISK_RESERVE':1})
    def test_extra_pair_cost_is_deducted_once(self):
        rows=[(0,2999.8,3000),(1,3010,3010.2)]
        a=self.run_case([f.signal()],rows);b=self.run_case([f.signal()],rows,extra_cost_per_pair=1)
        self.assertAlmostEqual(a['realized_net']-b['realized_net'],1)
    def test_gap_loss_breach_invalidates_fundability(self):
        r=self.run_case([f.signal()],[(0,2999.8,3000),(1,2900,2900.2)])
        self.assertTrue(r['margin_or_equity_breach']);self.assertLess(r['minimum_equity'],0)
    def test_pending_not_filled_by_future_knowledge(self):
        s=f.signal(entry=2990);s['parsed']['entry_kind']='LIMIT'
        r=self.run_case([s,f.signal(second=1)],[(0,2999.8,3000),(1,2999.8,3000),(2,3010,3010.2)])
        self.assertEqual(r['pairs'][0]['pending_outcome'],'REPLACED_UNFILLED');self.assertEqual(r['entered_pairs'],1)
    def test_no_hindsight_changes_admission(self):
        signals=[f.signal(),f.signal(second=1,side='SELL',entry=2998)]
        a=self.run_case(signals,[(0,2999.8,3000),(1,2998,2998.2),(2,2980,2980.2)],rule='cap_replace_losing')
        b=self.run_case(signals,[(0,2999.8,3000),(1,2998,2998.2),(2,3010,3010.2)],rule='cap_replace_losing')
        self.assertEqual(a['events'],b['events'])
    def test_report_escapes_untrusted_values(self):
        html=render(dict(signals=0,from_utc='<script>',until_utc='end',results={},wide_example={},limits=[]))
        self.assertNotIn('<script>',html);self.assertIn('NOT actual account returns',html)

    def test_expired_signal_is_rejected_even_if_later_path_wins(self):
        signal=f.signal(second=1);signal['parsed']['expires_at']=f.iso(f.BASE)
        r=self.run_case([signal],[(1,2999.8,3000),(2,3010,3010.2)])
        self.assertEqual(r['decision_counts'],{'PROVIDER_EXPIRED':1})
    def test_opposite_limit_does_not_close_losing_market_pair(self):
        second=f.signal(second=1,side='SELL',entry=3002);second['parsed']['entry_kind']='LIMIT'
        r=self.run_case([f.signal(),second],[(0,2999.8,3000),(1,2998,2998.2),(2,3010,3010.2)],rule='cap_replace_losing')
        self.assertEqual(r['replacements'],0);self.assertEqual(r['entered_pairs'],1)
    def test_winning_pair_is_not_replaced(self):
        second=f.signal(second=1,side='SELL',entry=3002)
        r=self.run_case([f.signal(),second],[(0,2999.8,3000),(1,3002,3002.2),(2,3010,3010.2)],rule='cap_replace_losing')
        self.assertEqual(r['replacements'],0);self.assertEqual(r['decision_counts']['OPEN_PAIR'],1)
