from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import test_p2_stop_study as fixtures
from trading_app.p2.shadow.entry_delay import evaluate
from trading_app.p2.shadow.entry_distance import LIMITS, compare_limits, price_limit, summarize_limits
from trading_app.p2.shadow.synthetic import quote
from trading_app.p2.storage.live_report_cache import invalidate


class EntryDistanceTests(TestCase):
    def setUp(self):
        self.f=fixtures.StopStudyTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.quality={'state':'END_REACHED','issues':{}}
        self.plan=self.f.plan

    def compare(self,quotes,row=None):
        return compare_limits(row or self.f.row,self.f.f.j,quotes,self.quality,self.plan,60)

    def test_percent_uses_zone_midpoint_and_scales_with_gold(self):
        p={'entry_low':'2998','entry_high':'3002'}
        self.assertEqual(price_limit(p,'percent','0.10'),Decimal('3'))
        self.assertEqual(price_limit({'entry_low':'4000','entry_high':'4000'},'percent','0.10'),Decimal('4'))
        self.assertEqual(price_limit(p,'flat','3'),Decimal('3'))
        with self.assertRaises(ValueError): price_limit(p,'balance','1')

    def test_wider_limit_adds_winner(self):
        results=self.compare([quote(60,3004,3005),quote(70,3010,3011),quote(80,3020,3021)])
        self.assertIn('ENTRY_DEVIATION_LIMIT',results[0]['category'])
        self.assertEqual(results[1]['category'],'TP1_TP2')
        self.assertTrue(results[1]['additional_vs_2'])

    def test_wider_limit_can_add_loser(self):
        results=self.compare([quote(60,3004,3005),quote(70,2989,2990)])
        self.assertEqual(results[1]['category'],'SL_BEFORE_TP1')
        summary=summarize_limits(results)[1]
        self.assertEqual(summary['additional_entries_vs_2'],1)
        self.assertLess(Decimal(summary['additional_completed_gross_price_units']),0)

    def test_cache_matches_brute_force_for_buy_sell_and_same_time_alternatives(self):
        for side in ('BUY','SELL'):
            row=deepcopy(self.f.row)
            if side=='SELL':
                row['signal_parse'].update(side='SELL',stop_loss='3030',targets=[[1,'2990'],[2,'2980']])
            quotes=[quote(60,3003,3004),quote(60,3005,3006),quote(70,3010,3011),
                    quote(80,2989,2990),quote(90,2979,2980),quote(100,3031,3032)]
            results=self.compare(quotes,row)
            for result,(_,kind,value) in zip(results,LIMITS):
                cap=price_limit(row['signal_parse'],kind,value)
                brute=evaluate(row,self.f.f.j,quotes,self.quality,
                    self.plan | {'max_entry_deviation_price_units':str(cap)},60)
                for field in brute:
                    self.assertEqual(result[field],brute[field],(side,kind,value,field))

    def test_identical_acceptance_masks_replay_only_once(self):
        with patch('trading_app.p2.shadow.entry_distance.evaluate',wraps=evaluate) as replay:
            self.compare([quote(60,3000,3001),quote(70,3010,3011),quote(80,3020,3021)])
        self.assertEqual(replay.call_count,1)

    def test_percent_can_be_tighter_than_flat_two(self):
        rows=self.compare([quote(60,3003,3004),quote(70,3010,3011),quote(80,3020,3021)])
        self.assertTrue(rows[3]['removed_vs_2'])
        self.assertEqual(summarize_limits(rows)[3]['removed_entries_vs_2'],1)

    def test_grid_requires_one_attempt_and_fixed_policy(self):
        with self.assertRaisesRegex(ValueError,'SINGLE_MARKET_ATTEMPT'):
            compare_limits(self.f.row,self.f.f.j,[],self.quality,self.plan | {'provider_updates':True},60)

    def test_report_privacy_invalidation(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'data/p2'; folder=root/'reports/entry_distance'; folder.mkdir(parents=True)
            for name in ('index.html','report.json','binding.json'):
                (folder/name).write_text('derived')
            invalidate(root/'raw/journal.jsonl')
            self.assertFalse(any(folder.iterdir()))

    def test_offline_cli_grid_writes_six_comparisons_and_new_page(self):
        from trading_app.services.p2_entry_delay import run
        from trading_app.p2.storage.journal import atomic_json
        from trading_app.p2.shadow.inputs import fingerprint
        root=self.f.f.root; directory=root/'experiment'
        atomic_json(directory/'plan.json',{'plan':self.plan,'digest':fingerprint(self.plan)})
        atomic_json(directory/'w000/coverage.json',{'status':'P2_STUDY_WINDOW_SAVED'})
        quotes=[quote(60,3004,3005),quote(70,3010,3011),quote(80,3020,3021)]
        with patch('trading_app.services.p2_entry_delay.Journal',return_value=self.f.f.j), \
             patch.object(self.f.f.j,'expire'), \
             patch('trading_app.services.p2_entry_delay.load_retention_days',return_value=10), \
             patch('trading_app.services.p2_entry_delay.directory_for',return_value=directory), \
             patch('trading_app.services.p2_entry_delay.load_quotes',return_value=(quotes,self.quality)):
            report=run(root,'invented',entry_grid=True,delay=60)
        self.assertEqual(len(report['results']),6)
        self.assertFalse(report['orders_enabled'])
        page=(root/'data/p2/reports/entry_distance/index.html').read_text(encoding='utf-8')
        self.assertIn('Additional entries compared with $2',page)
        self.assertIn('PCT_0.10',page)
