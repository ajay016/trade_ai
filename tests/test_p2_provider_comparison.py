"""Equal-policy provider replay and source-safe reporting, invented signals only."""
from copy import deepcopy
from datetime import datetime, UTC, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.services.p2_provider_comparison import cohort,replay,render
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.storage.live_report_cache import invalidate
import test_p2_day_audit as fixtures


class ComparisonTests(TestCase):
    def setUp(self):
        self.fixture=fixtures.DayAuditTests();self.fixture.setUp()
        self.start=datetime.fromtimestamp(fixtures.BASE/1000,UTC)

    def test_same_signal_has_same_result_for_both_providers(self):
        signals=[]
        for provider in ('fxtradingvision','fxtradingvision_vip'):
            s=fixtures.signal();s.update(live_parser_supported=True,edited_snapshot=False)
            s['parsed']['provider_id']=provider;signals.append(s)
        ticks=fixtures.quotes([(0,2999.8,3000),(10,2999.8,3000),(11,3005.2,3005.4),(12,3010,3010.2)])
        summaries,details=replay(signals,ticks,self.fixture.settings,self.fixture.facts)
        self.assertEqual(summaries['fxtradingvision'],summaries['fxtradingvision_vip'])
        self.assertEqual(len(details),2)

    def test_uniform_delay_ignores_one_providers_known_receipt(self):
        signals=[]
        for provider in ('fxtradingvision','fxtradingvision_vip'):
            s=fixtures.signal();s.update(live_parser_supported=True,edited_snapshot=False,
                live_received_at=fixtures.iso(fixtures.BASE) if provider=='fxtradingvision' else None)
            s['parsed']['provider_id']=provider;signals.append(s)
        ticks=fixtures.quotes([(0,2999.8,3000),(10,3020,3020.2),(11,3021,3021.2)])
        summaries,_=replay(signals,ticks,self.fixture.settings,self.fixture.facts)
        self.assertEqual(summaries['fxtradingvision']['entered_pairs'],0)
        self.assertEqual(summaries['fxtradingvision'],summaries['fxtradingvision_vip'])

    def test_stop_before_targets_is_loss_not_late_target_win(self):
        s=fixtures.signal();s.update(live_parser_supported=True,edited_snapshot=False)
        s['parsed']['provider_id']='fxtradingvision_vip'
        ticks=fixtures.quotes([(10,2999.8,3000),(11,2988,2988.2),(12,3020,3020.2)])
        summaries,details=replay([s],ticks,self.fixture.settings,self.fixture.facts)
        self.assertEqual(summaries['fxtradingvision_vip']['closed_sl_legs'],2)
        self.assertLess(summaries['fxtradingvision_vip']['realized_pnl'],0)
        self.assertEqual(summaries['fxtradingvision']['signals'],0)

    def test_holding_gap_is_flagged_and_open_leg_is_not_a_win(self):
        s=fixtures.signal();s.update(live_parser_supported=True,edited_snapshot=False)
        s['parsed']['provider_id']='fxtradingvision_vip'
        ticks=fixtures.quotes([(10,2999.8,3000),(1000,3005,3005.2)])
        summaries,details=replay([s],ticks,self.fixture.settings,self.fixture.facts)
        r=summaries['fxtradingvision_vip']
        self.assertEqual(r['pairs_with_holding_quote_gaps'],1)
        self.assertEqual(r['open_legs'],1)
        self.assertEqual(r['closed_tp_legs'],1)
        self.assertEqual(details[0]['portfolio_legs'][0]['largest_holding_gap_seconds'],990)

    def source_fixture(self):
        import test_p2_demo as demo
        f=demo.DemoTests();f.setUp();self.addCleanup(f.doCleanups)
        row=deepcopy(f.row)
        return row,f.now

    def test_report_suffix_normalization_does_not_change_live_parser_or_source(self):
        row,now=self.source_fixture()
        row['observation']['text']+='\nUSE DOUBLE LOTSIZE'
        original=deepcopy(row)
        signals,_=cohort({'r':row},now-timedelta(hours=1),now+timedelta(hours=1))
        self.assertEqual(len(signals),1)
        self.assertFalse(signals[0]['live_parser_supported'])
        self.assertEqual(row,original)
        parsed=parse_observation(observation_from_row(row),row['provider_id'],row['revision'])
        self.assertEqual(parsed.status,'UNPARSED')

    def test_cohort_window_and_original_live_revision_selection(self):
        row,now=self.source_fixture()
        later=deepcopy(row);later['revision']='later';later['observation']['kind']='EDIT'
        later['observation']['capture_mode']='HISTORICAL_BACKFILL'
        later['observation']['observed_at']=(now+timedelta(hours=1)).isoformat()
        before=deepcopy(row);before['key']='outside';before['observation']['published_at']=(now-timedelta(days=1)).isoformat()
        sig,_=cohort({'later':later,'first':row,'outside':before},now-timedelta(hours=1),now+timedelta(hours=1))
        self.assertEqual(len(sig),1)
        self.assertEqual(sig[0]['source_revision'],row['revision'])

    def test_source_mutation_invalidates_detached_comparison(self):
        with TemporaryDirectory() as folder:
            root=Path(folder);raw=root/'data/p2/raw/journal.jsonl';raw.parent.mkdir(parents=True)
            report=root/'data/p2/reports/provider_comparison';report.mkdir(parents=True)
            for name in ('index.html','report.json','binding.json','index.html.tmp'):
                (report/name).write_text('private derived content')
            invalidate(raw)
            self.assertEqual(list(report.iterdir()),[])

    def test_html_has_cost_gap_and_independent_result_limits(self):
        report={'signal_window_start':self.start.isoformat(),'signal_window_end':self.start.isoformat(),
            'coverage':{'end':self.start.isoformat()},'providers':{},'signals':[],
            'max_tick_gap_seconds':123,'limits':['<script>unsafe</script>']}
        html=render(report)
        self.assertNotIn('<script>',html)
        self.assertIn('&lt;script&gt;',html)
        self.assertIn('Largest quote gap: 123',html)
        self.assertIn('not actual account profit',html)
        self.assertIn('do not sum',html)
