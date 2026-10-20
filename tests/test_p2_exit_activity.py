from copy import deepcopy
from datetime import UTC,datetime,timedelta
import json
from pathlib import Path
from unittest import TestCase

import numpy as np

from trading_app.p2 import exit_activity as m, prospective_market as market
from trading_app.p2.market_outcomes import TICK_DTYPE


class ActivityTests(TestCase):
    def pages(self):
        start=datetime(2026,10,4,tzinfo=UTC)
        pages=[dict(start=(start+timedelta(minutes=i*5)).isoformat(),
                    end=(start+timedelta(minutes=(i+1)*5)).isoformat(),
                    tick_rows=0 if 6<=i<26 else 5) for i in range(40)]
        return dict(start=pages[0]['start'],end=pages[-1]['end']),pages

    def test_splits_by_active_pages_not_calendar_or_tick_density(self):
        plan,pages=self.pages();bounds=m.partition(plan,pages)
        active=[p for p in pages if p['tick_rows']]
        self.assertEqual(bounds[1],m.epoch(active[12]['start']))
        self.assertEqual(bounds[2],m.epoch(active[16]['start']))
        for p in pages:
            if p['tick_rows']:p['tick_rows']*=10000
        self.assertEqual(bounds,m.partition(plan,pages))
        self.assertEqual(bounds[0],m.epoch(plan['start']))
        self.assertEqual(bounds[-1],m.epoch(plan['end']))

    def test_incomplete_gappy_reordered_and_invalid_counts_rejected(self):
        plan,pages=self.pages()
        for changed in (pages[:-1],pages[1:],list(reversed(pages))):
            with self.assertRaises(ValueError):m.partition(plan,changed)
        for value in (-1,True,1.5):
            changed=deepcopy(pages);changed[0]['tick_rows']=value
            with self.assertRaisesRegex(ValueError,'PAGE_SEQUENCE'):m.partition(plan,changed)

    def test_empty_and_timezone_missing_rejected(self):
        plan,pages=self.pages()
        for p in pages:p['tick_rows']=0
        with self.assertRaisesRegex(ValueError,'INSUFFICIENT'):m.partition(plan,pages)
        with self.assertRaisesRegex(ValueError,'TIMEZONE'):m.epoch('2026-10-04T00:00:00')

    def test_existing_audit_keeps_purge_and_profit_blindness(self):
        from test_p2_exit_capacity import CapacityTests
        f=CapacityTests();f.setUp()
        for hour in (2,141,145,180,205):f.episode(hour)
        start=m.epoch(f.plan['start']);bounds=[start,start+142*3600,start+200*3600,m.epoch(f.plan['end'])]
        result=m.exit_capacity.audit(f.plan,f.report,f.e,f.d,f.y,f.protocol,boundaries=bounds)
        for y in f.y:y['close_minus_hold_atr']=-9999
        other=m.exit_capacity.audit(f.plan,f.report,f.e,f.d,f.y,f.protocol,boundaries=bounds)
        self.assertEqual(result['stages'],other['stages'])
        self.assertEqual(result['split_episode_counts'],{'train':1,'PURGED':1,'validation':2,'evaluation':1})
        with self.assertRaisesRegex(ValueError,'BOUNDARIES'):
            m.exit_capacity.audit(f.plan,f.report,f.e,f.d,f.y,f.protocol,boundaries=[start,start,start,start])

    def ticks(self,rows):
        return np.array(rows,dtype=TICK_DTYPE)

    def test_diagnosis_distinguishes_gap_conflict_invalid_and_regression(self):
        examples=[
            ([(1000,3000,3001),(7001,3000,3001)],'GAP_OVER_5S'),
            ([(1000,3000,3001),(2000,3000,3001),(2000,3001,3002)],'CONFLICTING_SAME_MILLISECOND'),
            ([(1000,3000,3001),(2000,3002,3001)],'INVALID_QUOTE'),
            ([(2000,3000,3001),(1000,3000,3001)],'TIMESTAMP_REGRESSION'),
            ([(1000,3000,3001),(6000,3000,3001)],'NO_PREFIX_DEFECT'),
            ([(4000,3000,3001)],'NO_ENTRY_QUOTE')]
        for rows,reason in examples:
            with self.subTest(reason=reason):
                ticks=self.ticks(rows);before=ticks.copy()
                self.assertEqual(m.first_defect(ticks,0)['reason'],reason)
                np.testing.assert_array_equal(before,ticks)
        self.assertEqual(m.first_defect(self.ticks([]),0)['reason'],'NO_TICK_COVERAGE')

    def test_first_unsafe_only_and_exact_five_seconds_is_not_gap(self):
        ticks=self.ticks([(1000,3000,3001),(6000,3000,3001),(12000,3000,3001),
                          (13000,3001,3000)])
        r=m.first_defect(ticks,0)
        self.assertEqual(r['reason'],'GAP_OVER_5S')
        self.assertEqual(r['seconds_after_entry'],11)
        self.assertEqual(r['gap_seconds'],6)

    def test_readonly_build_freezes_and_detects_source_or_protocol_change(self):
        from test_p2_prospective_dataset import DatasetTests
        f=DatasetTests();f.setUp();self.addCleanup(f.doCleanups)
        # Complete a small invented registration before collection; never alter
        # a real snapshot or replace its outcomes to make the test pass.
        path=f.root/market.OUTPUT/'plan.json';plan=json.loads(path.read_bytes())
        plan['end']=(f.start+timedelta(minutes=135)).isoformat()
        path.write_text(json.dumps(plan));manifest=f.root/market.OUTPUT/'manifest.json'
        value=json.loads(manifest.read_bytes());value['plan_sha256']=market.digest(path.read_bytes())
        manifest.write_text(json.dumps(value))
        f.ready();original=f.build()
        (f.root/m.PROTOCOL).write_bytes(Path(m.PROTOCOL).read_bytes())
        source=f.root/m.prospective_dataset.OUTPUT/'snapshots'/original['snapshot']
        before={p:p.read_bytes() for p in source.iterdir() if p.is_file()}
        r=m.build(f.root)
        self.assertEqual(r['status'],'NOT_READY')
        self.assertEqual(r['training_fits'],0);self.assertEqual(r['orders_sent'],0)
        self.assertFalse(r['untouched_evaluation'])
        self.assertEqual(r['binding'],m.build(f.root)['binding'])
        for p,raw in before.items():self.assertEqual(p.read_bytes(),raw)
        protocol=json.loads((f.root/m.PROTOCOL).read_bytes());protocol['question']='changed registration'
        (f.root/m.PROTOCOL).write_text(json.dumps(protocol))
        with self.assertRaisesRegex(ValueError,'FROZEN_BINDING_CHANGED'):m.build(f.root)
        (f.root/m.PROTOCOL).write_bytes(Path(m.PROTOCOL).read_bytes())
        (source/'outcomes.jsonl').write_text('{}\n')
        with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):m.build(f.root)

    def test_html_escapes_report_fields(self):
        html=m.render(dict(status='<script>x</script>',stages=[],censor_diagnosis={}))
        self.assertNotIn('<script>',html);self.assertIn('&lt;script&gt;',html)
