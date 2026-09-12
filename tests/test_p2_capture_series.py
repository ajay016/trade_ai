"""Cross-run chronology on invented message/quote data, never real connections."""

from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from trading_app.p2.shadow.quote_capture import CaptureLog, materialize
from trading_app.p2.shadow.scenario import bind, draft
from trading_app.p2.shadow.synthetic import NOW, at, assumptions, message
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_capture_selftest import FakeClock, FakeQuoteSource
from trading_app.services.p2_live_report import run, bundle


class SeriesTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);(self.root/'pyproject.toml').touch()
        self.path=self.root/'data/p2/raw/journal.jsonl'
        self.j=Journal(self.path,{CHAT:PROVIDER});self.j.commit([message()])
        for target,value in [('trading_app.p2.storage.journal.utcnow',NOW),
                             ('trading_app.services.p2_live_report.load_retention_days',10)]:
            p=patch(target,return_value=value);p.start();self.addCleanup(p.stop)
        self.spec=FakeQuoteSource(FakeClock()).specification()
        self.plan=draft(PROVIDER,self.spec)
        self.plan['parameters'].update({k:v for k,v in assumptions(evidence='UNVERIFIED_SCENARIO').to_dict().items()
                                        if k not in {'valid_from','valid_until'}})
        self.ids=[];self.dirs=[]

    def capture(self,start,end,points,*,plan=True,quality='OK'):
        identifier='20260909T120000Z-'+format(len(self.ids)+1,'08x')
        directory=self.root/'data/p2/market'/identifier
        log=CaptureLog(directory)
        payload={'started_at':at(start),'specification':self.spec,'provenance':'LIVE_CAPTURE',
                 'source_clock':'utc','interval_seconds':1,'duration_seconds':end-start}
        if plan:payload['scenario_binding']=bind(self.plan,self.spec,at(start))
        log.append('START',payload)
        for second,bid in points:
            log.append('SAMPLE',{'received_at':at(second),'event_at':at(second),'quality':quality,
                                 'bid':str(bid),'ask':str(Decimal(str(bid))+1)})
        log.append('END',{'ended_at':at(end),'state':'STOPPED'})
        materialize(directory);self.ids.append(identifier);self.dirs.append(directory)

    def two(self,*,second_start=3,second_points=None,second_plan=True,quality='OK'):
        self.capture(0,2.5,[(.1,3000),(1.1,3010),(2.1,3011)])
        self.capture(second_start,second_start+2,second_points or [(second_start+.1,3013),(second_start+1.1,3020)],
                     plan=second_plan,quality=quality)

    def report(self,command='build'):
        return run(self.root,PROVIDER,command=command,run_ids=self.ids)

    def saved(self):
        return json.loads((self.root/'data/p2/reports/live_shadow/report.json').read_text())

    def test_tp1_first_capture_tp2_next_counted_once_and_rechecked(self):
        self.two()
        run(self.root,PROVIDER,run_id=self.ids[0])
        before=self.saved()['cases'][0]
        self.assertTrue(before['awaiting_more_capture'])
        self.assertEqual(before['legs'][0]['exit_reason'],'TP1')
        result=self.report();after=self.saved()['cases'][0]
        self.assertEqual(result['summary']['selected_live_signals'],1)
        self.assertEqual(result['summary']['completed_simulations'],1)
        self.assertEqual([l['exit_reason'] for l in after['legs']],['TP1','TP2'])
        self.assertEqual(after['legs'][0],before['legs'][0])
        self.assertEqual(result['capture_boundaries'][0]['unrecorded_seconds'],.5)
        self.assertTrue(self.report('check')['saved_report_verified'])
        self.report();self.assertEqual(self.saved()['cases'][0],after)

    def test_stop_at_entry_persists_and_later_tp2_does_not_resurrect_leg(self):
        self.two(second_points=[(3.1,3000),(4.1,3020)])
        self.report();case=self.saved()['cases'][0]
        self.assertEqual([l['exit_reason'] for l in case['legs']],['TP1','STOP'])
        self.assertEqual(case['legs'][1]['exit_at'],at(3.1))

    def test_large_gap_keeps_realized_tp1_but_withholds_tp2_outcome(self):
        self.two(second_start=30)
        result=self.report();case=self.saved()['cases'][0]
        self.assertEqual(case['reason'],'QUOTE_GAP')
        self.assertEqual(case['legs'][0]['exit_reason'],'TP1')
        self.assertNotIn('exit',case['legs'][1])
        self.assertIsNone(result['summary']['all_selected_gross_usd'])

    def test_signal_received_between_captures_is_not_fresh_entry(self):
        self.two();self.j.commit([message(2,seconds=2.7)])
        result=self.report()
        self.assertEqual(result['summary']['selected_live_signals'],1)
        self.assertEqual(result['selection_counts']['FIRST_RECEIPT_OUTSIDE_CAPTURE'],1)

    def test_duplicate_reversed_and_overlapping_runs_rejected(self):
        self.two()
        for ids in ([self.ids[0],self.ids[0]],list(reversed(self.ids))):
            with self.assertRaises(ValueError):run(self.root,PROVIDER,run_ids=ids)
        self.capture(2,4,[(2.2,3010)])
        with self.assertRaisesRegex(ValueError,'OVERLAP_OR_ORDER'):
            run(self.root,PROVIDER,run_ids=[self.ids[0],self.ids[2]])

    def test_changed_or_missing_settings_rejected(self):
        self.capture(0,2,[(.1,3000)])
        self.plan['parameters']['latency_seconds']='1'
        self.capture(3,5,[(3.1,3020)])
        with self.assertRaisesRegex(ValueError,'SETTINGS_CHANGED'):self.report()
        self.capture(6,8,[(6.1,3020)],plan=False)
        with self.assertRaisesRegex(ValueError,'SETTINGS_CHANGED'):
            run(self.root,PROVIDER,run_ids=[self.ids[0],self.ids[2]])

    def test_stale_member_blocks_series_outcomes(self):
        self.two(quality='STALE_QUOTE')
        result=self.report()
        self.assertEqual(result['readiness'],'CAPTURE_NOT_REPLAY_READY')
        self.assertIsNone(result['summary']['all_selected_gross_usd'])

    def test_raw_tamper_invalidates_and_privacy_removes_series(self):
        self.two();self.report()
        file=self.dirs[1]/'capture.jsonl'
        file.write_text(file.read_text().replace('3020','3999'))
        with self.assertRaisesRegex(ValueError,'INVALID_REBUILD'):self.report('check')
        self.assertFalse((self.root/'data/p2/reports/live_shadow/report.json').exists())

    def test_source_redaction_removes_series_and_preserves_unmanaged_file(self):
        self.two();self.report()
        folder=self.root/'data/p2/reports/live_shadow';(folder/'owner.txt').write_text('keep')
        j=Journal(self.path,{},maintenance=True)
        j.redact([next(iter(j.rows.values()))['key']])
        self.assertFalse((folder/'report.json').exists())
        self.assertTrue((folder/'owner.txt').exists())

    def test_identical_boundary_quote_keeps_first_receipt(self):
        self.capture(0,2,[(.1,3000),(2,3010)])
        self.capture(2,4,[(2,3010),(3,3020)])
        cap,quotes,policy=bundle(self.root,self.dirs,PROVIDER,None)
        self.assertEqual(len(quotes),3)
        self.assertEqual(quotes[1].received_at,at(2))

    def test_conflicting_boundary_quote_rejected(self):
        self.capture(0,2,[(.1,3000),(2,3010)])
        self.capture(2,4,[(2,3000),(3,3020)])
        with self.assertRaisesRegex(ValueError,'QUOTE_ORDER'):self.report()

    def test_unbound_series_is_coverage_only_and_cannot_use_override(self):
        self.capture(0,2,[(.1,3000)],plan=False)
        self.capture(3,5,[(3.1,3020)],plan=False)
        result=self.report()
        self.assertEqual(result['readiness'],'SCENARIO_REQUIRED')
        self.assertFalse(result['scenario_precommitted'])
        with self.assertRaisesRegex(ValueError,'REQUIRES_CAPTURED_SETTINGS'):
            run(self.root,PROVIDER,run_ids=self.ids,assumptions_file='data/p2/market/anything.json')

    def test_capture_count_bounded(self):
        with self.assertRaisesRegex(ValueError,'CAPTURE_LIMIT'):
            run(self.root,PROVIDER,run_ids=['latest']*25)

    def test_risk_reservation_is_not_reset_between_runs(self):
        self.plan['parameters']['max_combined_risk_usd']='30'
        self.capture(0,1.5,[(.1,3000),(1.1,3001)])
        self.capture(2,4,[(2.1,3000),(3.1,3001)])
        self.j.commit([message(2,seconds=2)])
        self.report();cases=self.saved()['cases']
        self.assertEqual(len(cases),2)
        self.assertEqual(cases[1]['reason'],'COMBINED_RISK_LIMIT')

    def test_changed_measured_facts_rejected(self):
        self.capture(0,2,[(.1,3000)])
        self.spec['volume_max']='200';self.plan['parameters']['volume_max']='200'
        self.capture(3,5,[(3.1,3020)])
        with self.assertRaisesRegex(ValueError,'BROKER_FACTS_CHANGED'):self.report()
