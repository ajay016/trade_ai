"""Bounded one-attempt historical market entries; no order execution."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from test_p2_capture import settings
from test_p2_history import FakeHistory
from test_p2_signal_report import fake_chart
from trading_app.p2.shadow.historical_replay import Scenario,reconstruct
from trading_app.p2.shadow.path_report import classify
from trading_app.p2.shadow.synthetic import NOW,at,message,quote
from trading_app.p2.signals.synthetic import CHAT,PROVIDER,envelope
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_history import choose,run as history
from trading_app.services.p2_historical_replay import entry_variants,run as replay
from trading_app.services.p2_signal_report import run as report


class MarketEntryTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);(self.root/'pyproject.toml').touch()
        self.j=Journal(self.root/'data/p2/raw/journal.jsonl',{CHAT:PROVIDER})
        self.j.commit([message(body=envelope('BUY GOLD 3001\nSL 2990\nTP1 3010\nTP2 3020'))])
        parse_journal(self.j,PROVIDER);self.lc=build_lifecycle(self.j,PROVIDER)
        self.row=choose(self.j,self.lc,1)[0][0]
        self.policy=Scenario('ARCHIVE_DIAGNOSTIC','0','1','0.1',entry_policy='market-on-availability',max_entry_deviation_price_units='2')

    def result(self,qs,row=None,policy=None):
        return reconstruct(row or self.row,self.lc['events'],self.j,qs,policy or self.policy)

    def test_buy_uses_first_ask_and_adverse_slippage_without_touch(self):
        r=self.result([quote(1,3001,3002),quote(2,3020,3021)])
        self.assertEqual(r['entry'],'3002.1');self.assertEqual(r['entry_at'],at(1))
        self.assertEqual(classify(r),'BOTH_TARGETS_COMPLETED')
        self.assertFalse(r['execution_eligible'])

    def test_sell_uses_bid_and_adverse_slippage(self):
        row=deepcopy(self.row);row['signal_parse'].update(side='SELL',stop_loss='3010',targets=[[1,'2990'],[2,'2980']])
        r=self.result([quote(1,3000,3001),quote(2,2979,2980)],row)
        self.assertEqual(r['entry'],'2999.9');self.assertEqual(classify(r),'BOTH_TARGETS_COMPLETED')

    def test_slipped_fill_limit_inclusive_and_rejection_never_retries(self):
        qs=[quote(1,3001,3002),quote(2,3000,3001)]
        self.assertIsNotNone(self.result(qs,policy=replace(self.policy,max_entry_deviation_price_units='1.1'))['entry'])
        r=self.result(qs,policy=replace(self.policy,max_entry_deviation_price_units='1'))
        self.assertIsNone(r['entry']);self.assertEqual(r['reason'],'ENTRY_DEVIATION_LIMIT')
        self.assertEqual(classify(r),'ENTRY_REJECTED_BY_POLICY')
        self.assertEqual(len(r['audit']),1)

    def test_favorable_but_far_fill_is_also_rejected(self):
        r=self.result([quote(1,2995,2996),quote(2,3000,3001)])
        self.assertEqual(r['reason'],'ENTRY_DEVIATION_LIMIT')

    def test_retained_edit_plus_delay_and_expiry(self):
        row=deepcopy(self.row);row['observation']['edited_at']=at(5)
        r=self.result([quote(1,3000,3001),quote(6,3001,3002)],row)
        self.assertEqual(r['entry_at'],at(6))
        row['signal_parse']['expires_at']=at(6)
        self.assertEqual(self.result([quote(6,3001,3002)],row)['reason'],'EXPLICIT_PROVIDER_EXPIRY')

    def test_geometry_still_rejects_target_already_passed(self):
        r=self.result([quote(1,3011,3012)],policy=replace(self.policy,max_entry_deviation_price_units='20'))
        self.assertEqual(r['reason'],'INVALID_ENTRY_PROTECTION_GEOMETRY')
        self.assertIsNone(r['entry'])

    def test_stop_before_targets_remains_a_loss(self):
        r=self.result([quote(1,3001,3002),quote(2,2989,2990),quote(3,3020,3021)])
        self.assertEqual(classify(r),'SL_BEFORE_TP1')
        self.assertEqual([l['reason'] for l in r['legs']],['STOP','STOP'])

    def test_unknown_first_quote_order_preserves_alternatives(self):
        r=self.result([quote(1,3001,3002),quote(1,3004,3005),quote(2,3020,3021)])
        self.assertEqual(r['status'],'UNCERTAIN_ALTERNATIVES')
        self.assertEqual({x['status'] for x in r['alternatives']},{'CLOSED','NOT_EVALUATED'})

    def test_required_finite_nonnegative_limit_and_no_accidental_old_policy_limit(self):
        for val in (None,'-1','nan','Infinity'):
            with self.assertRaises(ValueError): replace(self.policy,max_entry_deviation_price_units=val)
        with self.assertRaisesRegex(ValueError,'NOT_APPLICABLE'): replace(self.policy,entry_policy='touch-market')
        with self.assertRaisesRegex(ValueError,'REQUIRED'):entry_variants('compare-market')
        self.assertEqual(entry_variants('compare-market',['1','1.0','2']),[('strict-zone',None),('touch-market',None),('market-on-availability','1'),('market-on-availability','2')])
        with self.assertRaisesRegex(ValueError,'GRID_LIMIT'):entry_variants('compare-market',['1']*25)

    def test_saved_comparison_and_report_reproduce_bound_market_policy(self):
        for target,value in [('trading_app.services.p2_history.load_retention_days',10),
                             ('trading_app.services.p2_history.load_settings',settings()),
                             ('trading_app.p2.storage.journal.utcnow',NOW)]:
            p=patch(target,return_value=value);p.start();self.addCleanup(p.stop)
        h=history(self.root,PROVIDER,command='collect',signals=1,before_seconds=2,after_seconds=30,source_factory=FakeHistory)
        r=replay(self.root,PROVIDER,h['run_id'],'archive','1','0.1',entry_policy='compare-market',max_entry_deviations=['1','2'])
        self.assertEqual(len(r['scenarios']),4);self.assertTrue(r['saved_replay_verified'])
        report(self.root,PROVIDER,run_id=h['run_id'],scenario_index=4,renderer=fake_chart)
        saved=json.loads((self.root/'data/p2/reports/signal_paths/report.json').read_text())
        self.assertEqual(saved['scenario']['max_entry_deviation_price_units'],'2')
        self.assertTrue(report(self.root,PROVIDER,command='check',run_id=h['run_id'])['saved_report_verified'])
