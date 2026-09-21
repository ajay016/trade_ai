"""Offline portfolio chronology and privacy regressions; no broker connection."""
from datetime import datetime, UTC
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
from trading_app.p2.shadow.day_audit import simulate, pending_paths, iso
from trading_app.p2.storage.live_report_cache import invalidate, reconcile
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo import proposed

BASE=int(datetime(2026,9,21,tzinfo=UTC).timestamp()*1000)


def signal(second=0,side='BUY',entry=3000):
    direction=1 if side=='BUY' else -1
    return {'published_at':iso(BASE+second*1000),'available_at':iso(BASE+second*1000),
        'live_received_at':None,'margin_per_leg':2,
        'parsed':{'side':side,'entry_kind':'PROVIDER_PRICE','entry_low':str(entry),
                  'entry_high':str(entry),'stop_loss':str(entry-direction*10),
                  'targets':[[1,str(entry+direction*5)],[2,str(entry+direction*10)]]}}


def quotes(rows):
    return np.array([(BASE+s*1000,b,a) for s,b,a in rows],
                    dtype=[('time_msc','i8'),('bid','f8'),('ask','f8')])


class DayAuditTests(TestCase):
    def setUp(self):
        self.settings=proposed('Exness-Test','XAUUSDm')
        self.facts=dict(broker='Exness',server='Exness-Test',symbol='XAUUSDm',currency='USD',
            demo=True,hedging=True,connected=True,trade_allowed=True,volume_min='0.01',
            volume_max='100',volume_step='0.01',stops_distance='0.1',tick_size='0.01',contract_size='100')

    def run_case(self,signals,rows,**kw):
        return simulate(signals,quotes(rows),self.settings,self.facts,delay=0,**kw)

    def test_buy_two_targets_before_later_stop(self):
        r=self.run_case([signal()],[(0,2999.8,3000),(1,3005,3005.2),(2,3010,3010.2),(3,2980,2980.2)],slip=.1)
        self.assertEqual([l['outcome'] for l in r['legs']],['TP','TP'])
        self.assertAlmostEqual(r['realized_pnl'],14.6)

    def test_stop_before_later_targets_and_gap_slippage(self):
        r=self.run_case([signal()],[(0,2999.8,3000),(1,2988,2988.2),(2,3010,3010.2)],slip=.1)
        self.assertEqual([l['outcome'] for l in r['legs']],['SL','SL'])
        self.assertAlmostEqual(r['realized_pnl'],-24.4)

    def test_sell_uses_ask_not_bid_for_target(self):
        r=self.run_case([signal(side='SELL')],[(0,3000,3000.2),(1,2994.9,2995.1),(2,3010,3010.2)],slip=0)
        self.assertEqual([l['outcome'] for l in r['legs']],['SL','SL'])

    def test_original_stop_remains_after_tp1_and_entry_revisit(self):
        r=self.run_case([signal()],[(0,2999.8,3000),(1,3005,3005.2),(2,2999,2999.2),(3,3010,3010.2)],slip=0)
        self.assertEqual([l['outcome'] for l in r['legs']],['TP','TP'])

    def test_overlap_hold_and_opposite_only_do_not_replace_same_direction(self):
        rows=[(0,2999.8,3000),(1,2998,2998.2),(2,2980,2980.2)]
        for policy in ('hold','opposite'):
            r=self.run_case([signal(),signal(1,entry=2998)],rows,policy=policy)
            self.assertEqual(r['events'][1]['decision'],'OPEN_PAIR')
            self.assertEqual(len(r['legs']),2)

    def test_replacement_realizes_old_pair_before_opening_new(self):
        r=self.run_case([signal(),signal(1,entry=2998)],[(0,2999.8,3000),(1,2998,2998.2),(2,3008,3008.2)],policy='replace',slip=0)
        self.assertEqual([l['outcome'] for l in r['legs']],['REPLACED','REPLACED','TP','TP'])
        self.assertAlmostEqual(r['realized_pnl'],10.6)

    def test_rejected_replacement_keeps_old_pair(self):
        r=self.run_case([signal(),signal(1,entry=3010)],[(0,2999.8,3000),(1,2998,2998.2),(2,3010,3010.2)],policy='replace')
        self.assertEqual(r['events'][1]['decision'],'P2_DEMO_ENTRY_DISTANCE')
        self.assertEqual(len(r['legs']),2)

    def test_pending_signal_is_not_market_entry(self):
        s=signal();s['parsed']['entry_kind']='LIMIT'
        r=self.run_case([s],[(0,2999.8,3000)])
        self.assertEqual(r['events'][0]['decision'],'UNSUPPORTED_PENDING_ENTRY')
        self.assertEqual(r['legs'],[])

    def test_pending_touch_requires_entry_before_target_and_retains_range_endpoints(self):
        s=signal(side='SELL');s['parsed'].update(entry_kind='LIMIT',entry_high='3001')
        q=quotes([(0,2994,2994.2),(1,3000,3000.2),(2,2994.8,2995),(3,3001,3001.2),(4,2990,2990.2)])
        paths=pending_paths([s],q,delay=0)
        self.assertEqual([p['entry_touch_at'] for p in paths],[iso(BASE+1000),iso(BASE+3000)])
        self.assertEqual(paths[0]['first_touches']['TP1'],iso(BASE+2000))
        self.assertEqual(paths[1]['first_touches']['TP1'],iso(BASE+4000))
        self.assertIsNone(paths[0]['first_touches']['SL'])

    def test_receipt_overrides_delay_and_never_uses_future_quote(self):
        s=signal();s['live_received_at']=iso(BASE+1000)
        r=simulate([s],quotes([(0,2999.8,3000),(2,3005,3005.2)]),self.settings,self.facts,delay=60,slip=0)
        self.assertEqual(r['legs'][0]['entry'],3000)
        self.assertEqual(r['legs'][0]['entry_at'],iso(BASE+1000))
        self.assertEqual(r['legs'][0]['quote_at'],iso(BASE))

    def test_processing_is_sorted_by_availability_not_publication(self):
        late=signal();late['available_at']=iso(BASE+2000)
        early=signal(1)
        r=self.run_case([late,early],[(0,2999.8,3000),(1,2999.8,3000),(2,2999.8,3000)])
        self.assertEqual([e['signal'] for e in r['events']],[2,1])
        self.assertEqual(r['events'][1]['decision'],'OPEN_PAIR')

    def test_stale_quote_rehearsal_and_margin(self):
        r=self.run_case([signal(4)],[(0,2999.8,3000),(5,2999.8,3000)])
        self.assertEqual(r['events'][0]['decision'],'QUOTE_GAP')
        r=self.run_case([signal(),signal(1)],[(0,2999.8,3000),(1,2999.8,3000)],rehearsal=True)
        self.assertEqual([e['decision'] for e in r['events']],['REHEARSAL','ENTER'])
        s=signal();s['margin_per_leg']=100
        r=self.run_case([s],[(0,2999.8,3000)])
        self.assertEqual(r['events'][0]['decision'],'P2_DEMO_COMBINED_MARGIN_LIMIT')

    def test_negative_equity_is_flagged_not_a_viable_account_replay(self):
        r=self.run_case([signal()],[(0,2999.8,3000),(1,2900,2900.2)])
        self.assertTrue(r['capital_exhausted'])
        self.assertFalse(r['broker_stopout_simulated'])

    def test_saved_report_privacy_invalidation(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);raw=root/'data/p2/raw/journal.jsonl';folder=root/'data/p2/reports/day_audit'
            folder.mkdir(parents=True)
            for method in ('reconcile','invalidate'):
                (folder/'binding.json').write_text(json.dumps({'source_fingerprint':'old'}))
                (folder/'index.html').write_text('chart');(folder/'report.json').write_text('derived')
                reconcile(raw,'old');self.assertTrue((folder/'index.html').exists())
                reconcile(raw,'new') if method=='reconcile' else invalidate(raw)
                self.assertEqual(list(folder.iterdir()),[])

    def test_snapshot_ignores_incomplete_transaction_and_redacted_or_blocked_rows(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'journal.jsonl'
            rows=[{'revision':str(n),'key':str(n),'provider_id':provider} for n,provider in enumerate(['ok','blocked','ok'])]
            tx={'rows':rows,'redact':['2'],'blocked':['blocked']}
            path.write_text(json.dumps(tx)+'\n{"rows":')
            actual,_=snapshot(path)
            self.assertEqual(list(actual),['0'])
