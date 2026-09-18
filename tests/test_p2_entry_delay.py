from unittest import TestCase
import test_p2_stop_study as fixtures
from trading_app.p2.shadow.entry_delay import evaluate, summarize
from trading_app.p2.shadow.synthetic import quote


class DelayTests(TestCase):
    def setUp(self):
        self.f=fixtures.StopStudyTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.plan=self.f.plan
        self.quality={'state':'END_REACHED','issues':{}}

    def test_minute_late_can_still_reach_both_targets(self):
        result=evaluate(self.f.row,self.f.f.j,[quote(1,3000,3001),quote(60,3000,3001),
            quote(70,3010,3011),quote(80,3020,3021)],self.quality,self.plan,60)
        self.assertEqual(result['category'],'TP1_TP2')
        self.assertFalse(any(result['prior_barriers'].values()))

    def test_delay_can_miss_entry_instead_of_becoming_a_loss(self):
        result=evaluate(self.f.row,self.f.f.j,[quote(1,3000,3001),quote(60,3010,3011)],self.quality,self.plan,60)
        self.assertIn('ENTRY_DEVIATION_LIMIT',result['category'])
        self.assertFalse(result['closed_usable'])

    def test_prior_stop_is_reported_even_if_reentry_path_wins(self):
        result=evaluate(self.f.row,self.f.f.j,[quote(1,2980,2981),quote(60,3000,3001),
            quote(70,3010,3011),quote(80,3020,3021)],self.quality,self.plan,60)
        self.assertTrue(result['prior_barriers']['SL'])
        self.assertEqual(result['category'],'TP1_TP2')

    def test_gap_does_not_become_win(self):
        result=evaluate(self.f.row,self.f.f.j,[quote(60,3000,3001),quote(200,3020,3021)],self.quality,self.plan,60)
        self.assertEqual(result['category'],'DATA_UNRESOLVED')

    def test_unknown_delay_rejected_and_all_declared_delays_reported(self):
        with self.assertRaisesRegex(ValueError,'NOT_DECLARED'):
            evaluate(self.f.row,self.f.f.j,[],self.quality,self.plan,90)
        self.assertEqual(len(summarize([])),6)

    def test_delay_report_participates_in_privacy_invalidation(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from trading_app.p2.storage.live_report_cache import invalidate
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'data/p2'
            directory=root/'reports/entry_delay'; directory.mkdir(parents=True)
            for name in ('index.html','report.json','binding.json'):
                (directory/name).write_text('private derived result')
            invalidate(root/'raw/journal.jsonl')
            self.assertFalse(any(directory.iterdir()))

    def test_common_target_outcomes_do_not_invent_exact_fill_pnl(self):
        result=summarize([{'delay_seconds':30,'category':'TP1_TP2','closed_usable':False,
            'gross_price_units':None,'prior_barriers':{'SL':False,'TP1':False,'TP2':False}}])[2]
        self.assertEqual(result['common_exit_paths_with_ambiguous_prices'],1)
        self.assertEqual(result['closed_usable'],0)
