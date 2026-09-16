from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import test_p2_historical_replay as fixtures
from trading_app.p2.shadow.historical_replay import reconstruct
from trading_app.p2.shadow.stop_study import select_rows, frozen_plan, collect_window, load_quotes, compare, summarize
from trading_app.p2.shadow.synthetic import message, quote
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import PROVIDER
from trading_app.p2.shadow.inputs import timestamp
from unittest.mock import patch


class StopStudyTests(TestCase):
    def setUp(self):
        self.f=fixtures.HistoricalReplayTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.f.j.commit([message()]); parse_journal(self.f.j,PROVIDER)
        self.row=next(iter(self.f.j.rows.values()))
        self.at=timestamp(self.row['observation']['published_at'])
        self.start=(self.at-timedelta(days=1)).isoformat(); self.end=(self.at+timedelta(days=1)).isoformat()
        self.plan=frozen_plan(self.f.j,PROVIDER,self.start,self.end)
        self.plan.update(latency_seconds='0',slippage_price_units='0')

    def test_original_stop_survives_retrace_to_later_tp2(self):
        quotes=[quote(1,3000,3001),quote(2,3010,3011),quote(3,3005,3006),quote(4,3001,3002),quote(5,3020,3021)]
        result=compare(self.row,self.f.j,quotes,{'sampled_path_usable':True},self.plan)
        self.assertEqual(result['category'],'MOVED_STOP_MISSED_LATER_TP2')
        self.assertEqual(result['policies']['keep-original']['legs'][1]['seconds_after_publication'],5)
        self.assertEqual(result['policies']['move-after-tp1']['legs'][1]['reason'],'STOP')

    def test_moved_stop_can_reduce_original_stop_loss(self):
        quotes=[quote(1,3000,3001),quote(2,3010,3011),quote(3,3005,3006),quote(4,3001,3002),quote(5,2980,2981)]
        result=compare(self.row,self.f.j,quotes,{'sampled_path_usable':True},self.plan)
        self.assertEqual(result['category'],'TP1_THEN_ORIGINAL_STOP')
        self.assertGreater(float(result['policies']['move-after-tp1']['equal_weight_gross_price_units']),
                           float(result['policies']['keep-original']['equal_weight_gross_price_units']))

    def test_original_sl_before_tp1_and_gap_exclusion(self):
        quotes=[quote(1,3000,3001),quote(2,2980,2981)]
        result=compare(self.row,self.f.j,quotes,{'sampled_path_usable':True},self.plan)
        self.assertEqual(result['category'],'ORIGINAL_SL_BEFORE_TP1')
        result=compare(self.row,self.f.j,quotes,{'sampled_path_usable':False},self.plan)
        self.assertEqual(summarize([result],2)['paired_complete_usable'],0)
        self.assertEqual(summarize([result],2)['pending'],1)

    def test_selection_is_chronological_capped_and_validated(self):
        other=deepcopy(self.row); other['key']='second'; other['revision']='second'
        other['observation']['published_at']=(self.at+timedelta(hours=1)).isoformat()
        self.f.j.rows={'second':other,'first':self.row}
        rows,total=select_rows(self.f.j,PROVIDER,self.start,self.end,1)
        self.assertEqual(rows,[self.row]); self.assertEqual(total,2)
        with self.assertRaisesRegex(ValueError,'BOUNDS'):
            select_rows(self.f.j,PROVIDER,self.start,self.end,501)

    def test_policy_validation_and_default_compatibility(self):
        self.assertEqual(self.f.policy.stop_policy,'move-after-tp1')
        with self.assertRaisesRegex(ValueError,'STOP_POLICY'):
            replace(self.f.policy,stop_policy='invented')

    def test_saved_pages_resume_and_detect_missing_span(self):
        from types import SimpleNamespace
        source=SimpleNamespace(settings=SimpleNamespace(broker_symbol='XAUUSDm'))
        start=self.at; end=start+timedelta(minutes=1)
        def row(at):
            return {'event_at':at.isoformat(),'bid':'3000','ask':'3001','raw_time_msc':int(at.timestamp()*1000),'flags':6}
        page={'broker':'Exness','symbol':'XAUUSD','broker_symbol':'XAUUSDm','source_clock':'utc',
              'provenance':'HISTORICAL_BACKFILL','requested_from':start.isoformat(),
              'requested_count':20000,'received_at':(end+timedelta(days=1)).isoformat(),
              'rows':[row(start),row(start+timedelta(seconds=30)),row(end)]}
        with TemporaryDirectory() as tmp, patch('trading_app.p2.shadow.stop_study.read_batch',return_value=page) as fetch:
            directory=Path(tmp)
            coverage=collect_window(source,directory,start,end)
            collect_window(source,directory,start,end)
            self.assertEqual(fetch.call_count,1)
            quotes,details=load_quotes(directory,start,end,coverage)
            self.assertEqual(len(quotes),2); self.assertTrue(details['sampled_path_usable'])
            _,details=load_quotes(directory,start,end,coverage | {'state':'SOURCE_EXHAUSTED'})
            self.assertFalse(details['sampled_path_usable'])

    def test_detailed_results_expire_with_journal(self):
        from trading_app.p2.shadow.stop_study_report import render
        from trading_app.p2.signals.lifecycle import build_lifecycle
        lifecycle=build_lifecycle(self.f.j,PROVIDER)
        lifecycle['stop_study']={'records':[{'private_derived_price':'3000'}]}
        self.f.j.save_lifecycle(lifecycle)
        path=render(self.f.root,{'source_fingerprint':self.f.j.source_fingerprint()},[])
        self.assertTrue(path.exists())
        self.f.j.redact([self.row['key']])
        self.assertIsNone(self.f.j.lifecycle)
        self.assertNotIn('private_derived_price',self.f.path.read_text())
        self.assertFalse(path.exists())

    def test_cli_freeze_and_source_change_guard(self):
        import json
        from trading_app.services.p2_stop_study import run, directory_for
        from trading_app.p2.storage.journal import atomic_json, Journal
        (self.f.root/'.env').write_text('P2_RETENTION_DAYS=365\n')
        atomic_json(self.f.root/'data/p2/reports/exness_check.json',
                    {'status':'P2_EXNESS_CHECK_OK','broker':'Exness','server':'Exness-Test',
                     'specification':{'broker_symbol':'XAUUSDm'}})
        frozen=run(self.f.root,'freeze',start=self.start,end=self.end,provider=PROVIDER)
        self.assertEqual(frozen['selected'],1)
        directory=directory_for(self.f.root,frozen['run_id'])
        before=(directory/'plan.json').read_bytes()
        result=run(self.f.root,'report',run_id=frozen['run_id'])
        self.assertEqual(result['pending'],1)
        self.assertEqual(before,(directory/'plan.json').read_bytes())
        journal=Journal(self.f.path,{},maintenance=True)
        journal.redact([self.row['key']])
        with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):
            run(self.f.root,'report',run_id=frozen['run_id'])

    def test_late_gap_after_both_exits_does_not_erase_completed_paths(self):
        quotes=[quote(1,3000,3001),quote(2,3010,3011),quote(3,3020,3021),quote(500,3020,3021)]
        result=compare(self.row,self.f.j,quotes,{'sampled_path_usable':False,'state':'END_REACHED','issues':{}},self.plan)
        self.assertTrue(result['coverage']['sampled_path_usable'])
        self.assertFalse(result['coverage']['full_window_usable'])
        self.assertEqual(result['category'],'BOTH_POLICIES_TP1_TP2')

    def test_overlap_pagination_deduplicates_without_dropping_boundary_tick(self):
        from types import SimpleNamespace
        source=SimpleNamespace(settings=SimpleNamespace(broker_symbol='XAUUSDm'))
        start=self.at; end=start+timedelta(seconds=2)
        def page(offset):
            return {'broker':'Exness','symbol':'XAUUSD','broker_symbol':'XAUUSDm','source_clock':'utc',
                'provenance':'HISTORICAL_BACKFILL','requested_from':(start+timedelta(seconds=offset)).isoformat(),
                'requested_count':2,'received_at':(end+timedelta(days=1)).isoformat(),
                'rows':[{'event_at':(start+timedelta(seconds=i)).isoformat(),'bid':'3000','ask':'3001',
                         'raw_time_msc':0,'flags':6} for i in (offset,offset+1)]}
        with TemporaryDirectory() as tmp, patch('trading_app.p2.shadow.stop_study.read_batch',side_effect=[page(0),page(1)]) as fetch:
            directory=Path(tmp)
            coverage=collect_window(source,directory,start,end)
            quotes,details=load_quotes(directory,start,end,coverage)
            self.assertEqual(coverage['pages'],2); self.assertEqual(len(quotes),2)
            self.assertEqual(fetch.call_args_list[1].args[1],start+timedelta(seconds=1))
            self.assertTrue(details['sampled_path_usable'])

    def test_full_same_second_page_stops_without_skipping_unknown_ticks(self):
        from types import SimpleNamespace
        source=SimpleNamespace(settings=SimpleNamespace(broker_symbol='XAUUSDm'))
        tick={'event_at':self.at.isoformat(),'bid':'3000','ask':'3001','raw_time_msc':0,'flags':6}
        page={'broker':'Exness','symbol':'XAUUSD','broker_symbol':'XAUUSDm','source_clock':'utc',
              'provenance':'HISTORICAL_BACKFILL','requested_from':self.at.isoformat(),
              'requested_count':2,'received_at':(self.at+timedelta(days=1)).isoformat(),'rows':[tick,tick]}
        with TemporaryDirectory() as tmp, patch('trading_app.p2.shadow.stop_study.read_batch',return_value=page) as fetch:
            result=collect_window(source,Path(tmp),self.at,self.at+timedelta(minutes=1))
            self.assertEqual(result['state'],'SATURATED_SECOND'); self.assertEqual(fetch.call_count,1)
