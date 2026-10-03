from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from trading_app.p2.shadow.vip_opportunities import portfolio
from trading_app.services.p2_controlled_scenarios import assess, build, render, POLICIES
from test_p2_vip_opportunities import OpportunityTests
import test_p2_day_audit as f


class ControlledTests(TestCase):
    def setUp(self):
        self.fixture=OpportunityTests();self.fixture.setUp()

    def replay(self, side, price, policy, budget=50):
        ticks,ops=self.fixture.prepare([f.signal(),f.signal(second=1,side=side,entry=price)],
            [(0,2999.8,3000),(1,price,price+.2),(2,3001,3001.2)])
        return portfolio(ops,ticks,policy,aggregate_risk=budget,margin_ratio=.001)

    def test_hedge_requires_losing_opposite(self):
        r=self.replay('SELL',2998,'one_hedge')
        self.assertEqual(r['extra_entries'],1)
        self.assertEqual(r['peak_simultaneous_pairs'],2)
        self.assertEqual(r['replacements'],0)
        self.assertEqual(self.replay('SELL',3002,'one_hedge')['extra_entries'],0)
        self.assertEqual(self.replay('BUY',2998,'one_hedge')['extra_entries'],0)

    def test_addon_requires_winning_same_side(self):
        self.assertEqual(self.replay('BUY',3002,'one_addon')['extra_entries'],1)
        self.assertEqual(self.replay('BUY',2998,'one_addon')['extra_entries'],0)
        self.assertEqual(self.replay('SELL',3002,'one_addon')['extra_entries'],0)

    def test_opposite_exposure_does_not_net_risk_or_margin(self):
        r=self.replay('SELL',2998,'one_hedge',25)
        self.assertEqual(r['extra_entries'],0)
        self.assertEqual(r['decision_counts']['AGGREGATE_RISK_CAP'],1)
        r=self.replay('SELL',2998,'one_hedge')
        self.assertGreater(r['peak_reserved_risk'],25)
        self.assertGreater(r['peak_margin_estimate'],11)

    def test_extra_cannot_be_repeated_until_flat(self):
        ticks,ops=self.fixture.prepare([f.signal(),f.signal(second=1,entry=3002),f.signal(second=3,entry=3003)],
            [(0,2999.8,3000),(1,3002,3002.2),(2,3003,3003.2),(3,3003,3003.2),(4,3004,3004.2)])
        # The extra pair exits while the original remains: no second add-on.
        for leg in ops[1]['legs']:
            leg.update(exit_ms=ops[1]['arrival_ms']+1000,exit_price=3003,outcome='TP',pnl=1)
        r=portfolio(ops,ticks,'one_addon',aggregate_risk=50)
        self.assertEqual(r['extra_entries'],1)
        self.assertEqual(r['decisions'][-1]['decision'],'EXTRA_ALREADY_USED_UNTIL_FLAT')

    def test_future_path_does_not_change_admission(self):
        signals=[f.signal(),f.signal(second=1,side='SELL',entry=2998)]
        decisions=[]
        for price in (3015,2980):
            ticks,ops=self.fixture.prepare(signals,[(0,2999.8,3000),(1,2998,2998.2),(2,price,price+.2)])
            decisions.append(portfolio(ops,ticks,'one_hedge',aggregate_risk=50)['decisions'])
        self.assertEqual(*decisions)

    def test_extra_allowance_resets_after_both_pairs_close(self):
        signals=[f.signal(),f.signal(second=1,entry=3002),f.signal(second=3),f.signal(second=4,entry=3002)]
        ticks,ops=self.fixture.prepare(signals,[(0,2999.8,3000),(1,3002,3002.2),(2,3020,3020.2),
            (3,2999.8,3000),(4,3002,3002.2),(5,3020,3020.2)])
        r=portfolio(ops,ticks,'one_addon',aggregate_risk=50)
        self.assertEqual(r['extra_entries'],2)
        self.assertEqual(r['entered_pairs'],4)
        self.assertEqual(r['peak_simultaneous_pairs'],2)

    def test_pending_overlap_cannot_be_used_as_extra(self):
        signals=[f.signal(),f.signal(second=1,side='SELL',entry=3000)]
        signals[1]['parsed']['entry_kind']='LIMIT'
        ticks,ops=self.fixture.prepare(signals,[(0,2999.8,3000),(1,2998,2998.2),(2,3001,3001.2)])
        r=portfolio(ops,ticks,'one_hedge',aggregate_risk=50)
        self.assertEqual(r['decision_counts'].get('OVERLAP_REQUIRES_MARKET'),1)
        self.assertEqual(r['extra_entries'],0)

    def test_controlled_rules_require_explicit_budget(self):
        ticks,ops=self.fixture.prepare([f.signal()],[(0,2999.8,3000)])
        with self.assertRaises(ValueError):portfolio(ops,ticks,'one_hedge')
        with self.assertRaises(ValueError):portfolio(ops,ticks,'one_addon',aggregate_risk=float('nan'))

    def test_higher_profit_with_higher_drawdown_is_not_promoted(self):
        base=dict(realized_leg_net=10,max_drawdown=5,entered_pairs=2,later_30_days={'net':5},unresolved_pairs=0,uncertain_pairs=0)
        runs={p:deepcopy(base) for p in POLICIES}
        runs['one_hedge'].update(realized_leg_net=100,max_drawdown=20,later_30_days={'net':50})
        self.assertFalse(assess({'10':runs})['one_hedge']['candidate'])

    def test_missing_source_invalidates_old_report(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);(root/'.secrets/p2').mkdir(parents=True)
            out=root/'data/p2/reports/controlled_scenarios';out.mkdir(parents=True)
            (out/'index.html').write_text('old success')
            with self.assertRaises(FileNotFoundError):build(root)
            self.assertIn('unavailable',(out/'index.html').read_text())

    def test_empty_or_incomplete_comparison_cannot_pass(self):
        self.assertFalse(any(c['candidate'] for c in assess({}).values()))

    def test_report_escapes_untrusted_text(self):
        report=dict(signals=0,messages=0,from_utc='<script>alert(1)</script>',until_utc='',results={},candidate_checks={},limits=[])
        html=render(report)
        self.assertNotIn('<script>',html)
        self.assertIn('&lt;script&gt;',html)
