from unittest import TestCase
import test_p2_day_audit as f
from trading_app.p2.shadow.day_audit import simulate

class VipStudyTests(TestCase):
    def setUp(self):
        self.fixture=f.DayAuditTests();self.fixture.setUp()
    def run_case(self,signals,rows,**kw):
        return simulate(signals,f.quotes(rows),self.fixture.settings,self.fixture.facts,delay=0,pending_entry='near',**kw)
    def test_two_pairs_cap_and_third_is_skipped(self):
        signals=[f.signal(second=i) for i in range(3)]
        result=self.run_case(signals,[(0,2999.8,3000),(1,2999.8,3000),(2,2999.8,3000),(3,3010,3010.2)],policy='all',max_pairs=2,aggregate_risk=50,stop_cap=True)
        self.assertEqual(result['peak_legs'],4)
        self.assertIn('PAIR_COUNT_CAP',[e['decision'] for e in result['events']])
    def test_aggregate_risk_blocks_second_even_when_pair_count_allows(self):
        signals=[f.signal(second=i) for i in range(2)]
        result=self.run_case(signals,[(0,2999.8,3000),(1,2999.8,3000),(3,3010,3010.2)],policy='all',max_pairs=3,aggregate_risk=30)
        self.assertEqual(result['peak_legs'],2)
        self.assertIn('AGGREGATE_RISK_CAP',[e['decision'] for e in result['events']])
    def test_cap_accepts_trade_original_policy_rejected(self):
        s=f.signal();s['parsed']['stop_loss']='2950'
        rows=[(0,2999.8,3000),(1,3010,3010.2)]
        original=self.run_case([s],rows);capped=self.run_case([s],rows,stop_cap=True)
        self.assertFalse(original['legs']);self.assertEqual(len(capped['legs']),2)
        self.assertTrue(capped['events'][0]['stop_audit']['adjusted'])
    def test_tighter_stop_can_lose_before_later_target(self):
        s=f.signal();s['parsed']['stop_loss']='2950'
        result=self.run_case([s],[(0,2999.8,3000),(1,2975,2975.2),(2,3010,3010.2)],stop_cap=True)
        self.assertEqual([l['outcome'] for l in result['legs']],['SL','SL'])
    def test_missing_tp2_has_explicit_reason(self):
        s=f.signal();s['parsed']['targets']=s['parsed']['targets'][:1]
        result=self.run_case([s],[(0,2999.8,3000)])
        self.assertEqual(result['events'][0]['decision'],'MISSING_TP1_TP2')

    def test_report_includes_all_decisions_and_escapes_untrusted_fields(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from trading_app.services.p2_vip_study import write_html
        s=f.signal();s['parsed']['side']='<script>'
        result=self.run_case([f.signal()],[(0,2999.8,3000)])
        result.update(pairs_entered=1,pairs_with_gaps=0,decision_counts={})
        for leg in result['legs']:leg['holding_gap_count']=0
        report=dict(history={'from_utc':'start','until_utc':'end'},messages=1,signals=[s],results={'trial':result},assumptions=['synthetic'])
        with TemporaryDirectory() as d:
            write_html(Path(d),report);html=(Path(d)/'index.html').read_text()
            self.assertIn('All signal decisions',html);self.assertNotIn('<script>',html)
            self.assertIn('&lt;script&gt;',html)

    def test_vip_report_invalidated_with_source(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from trading_app.p2.storage.live_report_cache import invalidate
        with TemporaryDirectory() as d:
            root=Path(d)/'data/p2';target=root/'reports/vip_study';target.mkdir(parents=True)
            for name in ('report.json','index.html','binding.json'):(target/name).write_text('private')
            invalidate(root/'raw/journal.jsonl')
            self.assertFalse(list(target.iterdir()))
