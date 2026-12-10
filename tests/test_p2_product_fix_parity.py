"""Historic fixes exercised through the product receipt/session/native adapter."""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace

import test_p2_account_messages as fixtures
from trading_app.p2.demo.account_messages import process_once
from trading_app.p2.demo.management_execution import path as management_path
from trading_app.p2.storage.journal import atomic_json


class ProductFixParityTests(TestCase):
    def setUp(self):
        # Match the reviewed VIP provider and its existing five-minute signal
        # window; the older low-level fixtures intentionally default to 10s.
        for target,value in [('test_p2_account_messages.PROVIDER','fxtradingvision_vip'),
                             ('test_p2_account_controller.PROVIDER','fxtradingvision_vip'),
                             ('test_p2_demo.DemoTests.signal_age_seconds','300')]:
            setting=patch(target,value,create=True);setting.start();self.addCleanup(setting.stop)
        self.a=fixtures.AccountMessageTests();self.a.setUp();self.addCleanup(self.a.doCleanups)
        self.f=self.a.f;self.c=self.a.session.controller
        self.digest=self.f.b.settings.digest

    def send(self,text,mid,reply=None):
        self.a.send(text,mid,reply)
        self.assertEqual(self.f.b.settings.digest,self.digest)

    def details(self,mid,reply):
        self.send('NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3020\nSL: 2998\n'
                  'Trade accordingly and only trade with money you can afford to LOSE',mid,reply)

    def test_proven_unsent_quote_retry_then_extra_details_close_and_next(self):
        original=self.f.b.check;failures=[];active=[False];submit=self.f.b.submit_entry_pair
        def entering(request):
            active[0]=True
            try:return submit(request)
            finally:active[0]=False
        def check(request, **kwargs):
            if active[0] and not failures:
                failures.append(1);raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
            return original(request, **kwargs)
        self.c.engine.retry_sleep=lambda _:None
        with patch.object(self.f.b,'submit_entry_pair',side_effect=entering),patch.object(self.f.b,'check',side_effect=check):
            self.send('OPEN GOLD BUYS',1)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertEqual(failures,[1]);parent={p.identifier for p in self.f.n.positions}
        self.send('OPEN EXTRA GOLD BUYS',2,1);self.details(3,2)
        self.assertEqual(len(self.f.n.positions),4)
        self.send('Close this here',4,3)
        self.assertEqual({p.identifier for p in self.f.n.positions},parent)
        self.send('Close this here',5,1);self.send('OPEN NEW GOLD SELLS',6)
        self.assertEqual(len(self.f.n.positions),2);self.assertIsNone(self.c.execution_error)

    def test_complete_signal_after_expired_unsent_pair(self):
        from trading_app.p2.shadow.inputs import timestamp
        collect = self.f.b._entry_snapshot
        def slow_history(request):
            snapshot = collect(request)
            self.f.clock.sleep((timestamp(request['valid_until'])-self.f.clock.now()).total_seconds()+0.01)
            self.f.m.raw.time_msc = int(self.f.clock.now().timestamp()*1000)
            return snapshot
        with patch.object(self.f.b, '_entry_snapshot', side_effect=slow_history):
            self.send('OPEN GOLD BUYS', 101)
        self.assertEqual(self.c.last_message_decision['outcome'], 'PROVISIONAL_P2_DEMO_STALE_SIGNAL')
        self.assertFalse(self.f.n.sends)
        self.f.m.raw.bid, self.f.m.raw.ask = 2999.3, 2999.5
        self.details(102, None)
        self.assertEqual(len(self.f.n.positions), 2, self.c.last_message_decision)
        self.details(102, None)
        self.assertEqual(len(self.f.n.sends), 2)

    def test_extra_after_skipped_entry_is_independent_and_later_details_bind(self):
        original_ask=self.f.m.raw.ask
        self.f.m.raw.ask=3010
        self.send('OPEN GOLD BUYS',10)
        self.assertEqual(self.f.n.positions,[])
        self.f.m.raw.ask=original_ask
        self.send('OPEN EXTRA GOLD BUYS',11)
        self.assertEqual(len(self.f.n.positions),2,self.a.client.acknowledge.call_args.args[1])
        self.details(12,11)
        self.assertEqual([p.sl for p in self.f.n.positions],[2998,2998])
        self.send('Close this here',13,10)
        self.assertEqual(len(self.f.n.positions),2)
        self.send('Close this here',14,12)
        self.assertFalse(self.f.n.positions);self.assertIsNone(self.c.execution_error)

    def test_expired_unsent_details_both_allocations_do_not_pause_next_signal(self):
        self.send('OPEN GOLD BUYS',20);before=deepcopy(self.f.calls);injected=[]
        def write(file,value):
            atomic_json(file,value)
            if file==management_path(self.f.b) and not injected and any(
                row['status']=='ATTEMPTED' for row in value.get('actions',{}).values()):
                injected.append(True);self.f.clock.sleep(11)
                self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        with patch('trading_app.p2.demo.native_broker.atomic_json',side_effect=write):self.details(21,20)
        self.assertEqual(injected,[True]);self.assertEqual(self.f.calls,before)
        self.assertIsNone(self.c.execution_error)
        self.send('OPEN EXTRA GOLD BUYS',22,20)
        self.assertEqual(len(self.f.n.positions),4)
        self.send('Close this here',23,21);self.send('Close this here',24,22)
        self.assertFalse(self.f.n.positions)

    def test_deleted_source_keeps_execution_target_without_retaining_message(self):
        self.send('OPEN GOLD BUYS',30)
        parent={p.identifier for p in self.f.n.positions}
        job=self.a.job('',30);job['payload']['kind']='delete'
        job['digest']=hashlib.sha256(json.dumps(job['payload'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        self.a.client.claim.return_value=job;process_once(self.a.session,self.a.client)
        self.assertFalse(any(r['observation']['message_id']==30 for r in self.c.journal.rows.values()))
        self.send('OPEN NEW GOLD BUYS',31)
        self.send('Close this here',32,30)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertFalse(parent & {p.identifier for p in self.f.n.positions})
        self.assertIsNone(self.c.execution_error)

    def test_float_tail_break_even_then_tp2_and_consecutive_entry(self):
        self.send('OPEN GOLD BUYS',40)
        for p in self.f.n.positions:p.price_open=3000.2000000000003
        self.f.m.raw.bid=3007;self.f.m.raw.ask=3007.2
        self.send('Close TP1 here and move SL to entry',41,40)
        self.assertEqual(len(self.f.n.positions),1)
        self.assertAlmostEqual(self.f.n.positions[0].sl,3000.2)
        self.send('Close TP2 here',42,40);self.send('OPEN NEW GOLD SELLS',43)
        self.assertEqual(len(self.f.n.positions),2);self.assertIsNone(self.c.execution_error)

    def test_manual_position_reserves_risk_but_is_never_managed(self):
        manual=SimpleNamespace(identifier=90001,ticket=90001,magic=0,comment='',symbol='XAUUSDm',
            type=0,volume=.01,price_open=3000.,sl=2999.,tp=3020.,profit=0.,swap=0.)
        self.f.m.order_calc_profit=lambda side,symbol,volume,start,end:(end-start)*volume*100*(1 if side==0 else -1)
        self.f.n.positions.append(manual);before=deepcopy(vars(manual))
        self.send('OPEN GOLD BUYS',50)
        self.assertEqual(len(self.f.n.positions),3,self.a.client.acknowledge.call_args.args[1])
        facts=self.f.b.snapshot()
        self.assertEqual(facts['manual_exposure']['position_ids'],[90001])
        self.assertGreater(float(facts['manual_exposure']['risk']),0)
        self.send('Close this here',51,50)
        self.assertEqual(self.f.n.positions,[manual]);self.assertEqual(vars(manual),before)
        manual.sl=0
        self.send('OPEN NEW GOLD BUYS',52)
        self.assertEqual(self.f.n.positions,[manual])
        self.assertIsNone(self.c.execution_error)

    def test_conditional_close_waits_beyond_ten_seconds_then_closes_at_entry(self):
        self.send('OPEN GOLD BUYS',60)
        self.f.m.raw.bid=2999;self.f.m.raw.ask=2999.2
        self.send('Close around entry',61,60)
        self.assertEqual(len(self.f.n.positions),2)
        self.f.clock.sleep(50)
        self.f.m.raw.bid=3007;self.f.m.raw.ask=3007.2
        self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.c.status('CONNECTED_IDLE')
        self.assertFalse(self.f.n.positions)
        self.send('OPEN NEW GOLD SELLS',62)
        self.assertEqual(len(self.f.n.positions),2);self.assertIsNone(self.c.execution_error)

    def test_details_reply_to_rejected_extra_never_amends_parent(self):
        self.send('OPEN GOLD BUYS',70)
        original_ask=self.f.m.raw.ask;self.f.m.raw.ask=3010
        self.send('OPEN EXTRA GOLD BUYS',71,70)
        self.f.m.raw.ask=original_ask
        before=deepcopy([(p.identifier,p.sl,p.tp) for p in self.f.n.positions])
        self.details(72,71)
        self.assertEqual([(p.identifier,p.sl,p.tp) for p in self.f.n.positions],before)
        self.send('Close this here',73,72)
        self.assertEqual(len(self.f.n.positions),2)
        self.send('Close this here',74,70)
        self.assertFalse(self.f.n.positions)

    def test_unknown_close_does_not_block_next_entry_after_verified_full_closure(self):
        self.send('OPEN GOLD BUYS',80)
        self.send('Close this here',81,999)
        self.send('Close this here',82,80)
        self.assertFalse(self.f.n.positions)
        self.send('OPEN NEW GOLD SELLS',83)
        self.assertEqual(len(self.f.n.positions),2,self.a.client.acknowledge.call_args.args[1])
        self.assertIsNone(self.c.execution_error)
