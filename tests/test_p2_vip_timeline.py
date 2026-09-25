"""Chronological interactions, explicit update identity and private report invalidation."""
from copy import deepcopy
from datetime import datetime, UTC, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json
import numpy as np
import test_p2_day_audit as f
from trading_app.p2.shadow.vip_timeline import managed_path, chronology, updates_for
from trading_app.p2.shadow.vip_opportunities import portfolio
from trading_app.p2.shadow.tp_exit import both_at_tp1
from trading_app.services.p2_vip_funded import prepare
from trading_app.services.p2_vip_timeline import audit_claims, render, compact
from trading_app.p2.storage.journal import Journal
from trading_app.p2.storage.live_report_cache import invalidate, reconcile
from trading_app.p2.signals.synthetic import observation, CHAT
from trading_app.services.p2_vip_study import select


class TimelineTests(TestCase):
    def setUp(self):
        self.base=f.DayAuditTests();self.base.setUp()
    def case(self,rows,signals=None):
        t=f.quotes(rows);ops=prepare(signals or [f.signal()],t,self.base.settings,self.base.facts,0)['original']
        return t,ops
    def event(self,second,action='MOVE_SL_TO_ENTRY',value=None):
        return dict(status='LINKED',signal=1,source_ms=f.BASE+second*1000,operations=[(action,value)])
    def manage(self,t,op,events):
        return managed_path(op,events,t,np.ascontiguousarray(t['time_msc'],dtype=float),self.base.facts,delay=0)
    def test_explicit_entry_stop_prevents_later_tp2_count(self):
        t,ops=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,3006,3006.2),(3,3000,3000.2),(4,3010,3010.2)])
        m=self.manage(t,ops[0],[self.event(2)])
        self.assertEqual(ops[0]['legs'][1]['outcome'],'TP');self.assertEqual(m['legs'][1]['outcome'],'SL')
        self.assertEqual(m['legs'][1]['exit_ms'],f.BASE+3000)
        self.assertEqual(m['legs'][0]['exit_ms'],ops[0]['legs'][0]['exit_ms'])
    def test_server_sl_before_request_cannot_be_undone(self):
        t,ops=self.case([(0,2999.8,3000),(1,2988,2988.2),(2,3006,3006.2),(3,3010,3010.2)])
        m=self.manage(t,ops[0],[self.event(2)])
        self.assertEqual([l['pnl'] for l in m['legs']],[l['pnl'] for l in ops[0]['legs']])
    def test_claim_never_forces_a_price_hit(self):
        t,ops=self.case([(0,2999.8,3000),(1,3001,3001.2),(2,2988,2988.2)])
        e=self.event(1,'TP_CLAIM','2');m=self.manage(t,ops[0],[e])
        self.assertEqual(m['legs'],ops[0]['legs'])
        self.assertEqual(audit_claims([e],ops,0),{'NO_MATCHING_TP_IN_SIMULATED_PATH':1})
    def test_wrong_side_stop_rejected_without_changing_trade(self):
        t,ops=self.case([(0,2999.8,3000),(1,3004,3004.2),(2,3010,3010.2)])
        m=self.manage(t,ops[0],[self.event(1,'AMEND_SL','3015')])
        self.assertTrue(all(a['status']=='BROKER_GEOMETRY_REJECTED' for a in m['management_audit']))
        self.assertEqual([l['pnl'] for l in m['legs']],[l['pnl'] for l in ops[0]['legs']])
    def test_missing_management_quote_stays_unknown(self):
        t,ops=self.case([(0,2999.8,3000),(10,3002,3002.2),(11,3010,3010.2)])
        m=self.manage(t,ops[0],[self.event(1)])
        self.assertIsNone(m['legs'][1]['pnl']);self.assertEqual(m['legs'][1]['outcome'],'UNKNOWN_MANAGEMENT_QUOTE')
    def test_sell_management_uses_ask(self):
        t,ops=self.case([(0,3000,3000.2),(1,2994.8,2995),(2,2993.8,2994),(3,2999.8,3000),(4,2989.8,2990)],[f.signal(side='SELL')])
        m=self.manage(t,ops[0],[self.event(2)])
        self.assertEqual(m['legs'][1]['outcome'],'SL');self.assertAlmostEqual(m['legs'][1]['exit_price'],3000.1)
    def test_later_opposite_stops_counting_eventual_winner(self):
        t,ops=self.case([(0,2999.8,3000),(1,2998,2998.2),(2,2995,2995.2),(3,3010,3010.2)],
                        [f.signal(),f.signal(1,'SELL',2998)])
        links=chronology(ops[0],ops);self.assertTrue(links['tp2_after_later_opposite'])
        r=portfolio(ops,t,'opposite_if_losing')
        self.assertEqual([l['outcome'] for l in r['pairs'][0]['legs']],['REPLACED','REPLACED'])
    def test_tp1_only_frees_slot_for_later_signal(self):
        t,ops=self.case([(0,2999.8,3000),(1,3005,3005.2),(2,3005,3005.2),(3,3010,3010.2),(4,3015,3015.2)],
                        [f.signal(),f.signal(2,entry=3005)])
        self.assertEqual(portfolio(ops,t,'hold')['entered_pairs'],1)
        self.assertEqual(portfolio([both_at_tp1(o) for o in ops],t,'hold')['entered_pairs'],2)
    def test_management_close_does_not_double_count_later_server_exit(self):
        t,ops=self.case([(0,2999.8,3000),(1,3001,3001.2),(2,3010,3010.2)])
        m=self.manage(t,ops[0],[self.event(1,'CLOSE')]);r=portfolio([m],t,'hold')
        self.assertAlmostEqual(r['net'],1.6);self.assertEqual(r['outcomes'],{'REPLACED_OR_OTHER':1})
    def test_monthly_totals_and_cost_stress_reconcile(self):
        t,ops=self.case([(0,2999.8,3000),(1,3010,3010.2)])
        r=compact(portfolio(ops,t,'hold'))
        self.assertAlmostEqual(sum(m['net'] for m in r['signal_months'].values()),r['net'])
        self.assertAlmostEqual(r['net_extra_1_per_closed_pair'],r['net']-1)
    def test_later_replacement_cannot_repair_unknown_management(self):
        t,ops=self.case([(0,2999.8,3000),(1,2998,2998.2),(2,2987.8,2988)],
                        [f.signal(),f.signal(1,'SELL',2998)])
        ops[0]['management_audit']=[dict(status='UNKNOWN_QUOTE',allocation=2,requested_ms=f.BASE+500)]
        r=compact(portfolio(ops,t,'opposite'),ops)
        self.assertEqual(r['result_status'],'INCOMPLETE_DO_NOT_RANK')
        ops[0]['management_audit'][0]['requested_ms']=f.BASE+1500
        r=compact(portfolio(ops,t,'opposite'),ops)
        self.assertEqual(r['result_status'],'RESOLVED_CONDITIONAL')
    def source(self,missing=False):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        j=Journal(Path(temp.name)/'p2/raw/journal.jsonl',{CHAT:'fxtradingvision_vip'})
        j.commit([observation(),observation(message_id=2,text='MOVE SL TO ENTRY',reply_to_message_id=None if missing else 1,
                  published_at=datetime(2026,9,7,12,1,tzinfo=UTC))])
        start=datetime(2026,9,1,tzinfo=UTC);end=start+timedelta(days=20)
        signals,_,_=select(j.rows,start,end)
        return j,signals,start,end
    def test_native_reply_resolves_but_missing_reply_is_not_inferred(self):
        j,s,a,b=self.source();e,c=updates_for(j.rows,s,a,b);self.assertEqual(e[0]['signal'],1)
        j,s,a,b=self.source(True);e,c=updates_for(j.rows,s,a,b);self.assertEqual(e[0]['status'],'UNRESOLVED')
    def test_multiple_source_versions_require_review(self):
        j,s,a,b=self.source();rows=deepcopy(j.rows);r=deepcopy(next(r for r in rows.values() if r['observation']['message_id']==1))
        r['revision']='f'*64;rows[r['revision']]=r
        e,c=updates_for(rows,s,a,b);self.assertEqual(e[0]['reason'],'MULTIPLE_REVISIONS_REQUIRE_REVIEW')
    def test_source_removal_invalidates_private_report(self):
        with TemporaryDirectory() as tmp:
            raw=Path(tmp)/'p2/raw/journal.jsonl';directory=raw.parent.parent/'reports/vip_timeline';directory.mkdir(parents=True)
            for name in ('index.html','report.json','binding.json'):(directory/name).write_text('private')
            invalidate(raw);self.assertEqual(list(directory.iterdir()),[])
            (directory/'index.html').write_text('private');(directory/'binding.json').write_text(json.dumps({'source_fingerprint':'old'}))
            reconcile(raw,'new');self.assertEqual(list(directory.iterdir()),[])
    def test_html_payload_cannot_inject_script(self):
        html=render({'test':'</script><script>alert(1)</script>'})
        self.assertNotIn('alert(1)</script>',html);self.assertIn('\\u003c/script',html)
