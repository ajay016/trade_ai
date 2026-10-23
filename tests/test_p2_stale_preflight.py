"""Quote ages during real controller checks; all external adapters are fake."""
from contextlib import contextmanager
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_p2_quote_retry as fixtures
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.demo.quote_guard import DecisionRejected, retry_unsent_check


class StalePreflightTests(TestCase):
    def setUp(self):
        self.fixture=fixtures.QuoteRetryTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.s=self.fixture.stream;self.f=self.fixture.f
        self.f.c.engine.retry_sleep=self.f.n.clock.sleep

    def age(self):
        # A current broker tick exists, but the previously captured snapshot is old.
        self.f.n.clock.sleep(2.6)
        self.f.m.raw.time_msc=int(self.f.n.clock.now().timestamp()*1000)

    @contextmanager
    def stale_preview(self):
        project=NativeGroups.project;seen=set()
        def slow(groups,snapshot,key):
            result=project(groups,snapshot,key)
            if key not in seen:
                seen.add(key);self.age()
            return result
        with patch.object(NativeGroups,'project',slow):yield seen

    def test_full_open_extra_details_sl_tp_closes_and_consecutive_entry(self):
        s,f=self.s,self.f;older={};digest=f.c.settings.digest
        def remember():older.update({p.identifier:(p.sl,p.tp) for p in f.n.positions})
        def untouched():
            self.assertEqual({p.identifier:(p.sl,p.tp) for p in f.n.positions
                              if p.identifier in older},older)
        with self.stale_preview() as retried:
            s.run_stream([
                s.message(1,'OPEN GOLD SELLS'),self.fixture.details(2,1),remember,
                s.message(3,'OPEN EXTRA GOLD SELLS.'),self.fixture.details(4,3),
                lambda:s.assert_state(4,4),untouched,
                s.message(5,'Move TP2 to 2985',4),
                s.message(6,'Move SL to 3015',4),untouched,
                s.message(7,'Close TP1 here and move SL to entry',4,
                          lambda:s.price(2995,2995.2)),
                lambda:s.assert_state(4,3),untouched,
                s.message(8,'Close TP2 here',4),lambda:s.assert_state(4,2),untouched,
                s.message(9,'Close this here',2),lambda:s.assert_state(4,0),
                s.message(10,'OPEN GOLD BUYS'),lambda:s.assert_state(6,2)])
        self.assertEqual(len(retried),3)
        for mid in (1,3,10):
            audit=f.decision(mid)['diagnostics']['preflight_quote_rejections']
            self.assertEqual(len(audit),1)
            self.assertEqual(audit[0]['stage'],'PROVISIONAL_PREVIEW')
            self.assertFalse(audit[0]['native_send_attempted'])
        self.assertEqual(f.c.settings.digest,digest)
        counts=len(f.n.sends),len(f.calls)
        f.c.persist(list(s.saved.values()))
        self.assertEqual((len(f.n.sends),len(f.calls)),counts)

    def test_extra_after_skipped_signal_and_stale_parent_lookup(self):
        f=self.f
        footer='\nTrade accordingly and only trade with money you can afford to LOSE'
        f.emit('NEW TRADE IDEA\nXAUUSD SELL 3000\nTP 2996\nTP 2 2990\nSL @ 3018'+footer,1)
        f.emit('NEW TRADE IDEA\nXAUUSD SELL 3010\nTP 3006\nTP 2 3000\nSL @ 3028'+footer,2)
        self.assertEqual(f.decision(2)['outcome'],'P2_DEMO_ENTRY_DISTANCE')
        from trading_app.p2.demo.provisional import entry_lineage
        def slow(*args):
            result=entry_lineage(*args);self.age();return result
        with patch('trading_app.p2.demo.provisional.entry_lineage',side_effect=slow):
            f.emit('OPEN EXTRA GOLD SELLS',3)
        self.assertEqual(len(f.n.sends),4,f.decision(3))
        self.assertEqual(f.decision(3)['outcome'],'PROVISIONAL_OPEN_PAIR')

    def test_initial_snapshot_stale_then_fresh_for_buy(self):
        f=self.f;snapshot=f.b.snapshot;calls=[]
        def read(**kw):
            if kw.get('require_fresh_quote',True) and not calls:
                calls.append(True)
                raise DecisionRejected('P2_DEMO_STALE_QUOTE',{'quote_age_seconds':2.5})
            return snapshot(**kw)
        with patch.object(f.b,'snapshot',side_effect=read):f.emit('OPEN GOLD BUYS',1)
        self.assertEqual(len(f.n.sends),2,f.decision(1))
        self.assertEqual(f.decision(1)['diagnostics']['preflight_quote_rejections'][0]['stage'],
                         'PROVISIONAL_SNAPSHOT')

    def test_engine_initial_preview_refreshes_before_any_send_intent(self):
        f=self.f;project=NativeGroups.project;count=[]
        def slow(groups,snapshot,key):
            result=project(groups,snapshot,key);count.append(key)
            if len(count)==2:self.age()  # Provisional preview was already successful.
            return result
        with patch.object(NativeGroups,'project',slow):f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),2,f.decision(1))
        self.assertEqual(f.decision(1)['diagnostics']['preflight_quote_rejections'][0]['stage'],
                         'ENGINE_PREVIEW')

    def test_provisional_native_check_can_age_quote_after_planning(self):
        f=self.f;check=f.b.check_pair;seen=[]
        def slow(*args,**kwargs):
            result=check(*args,**kwargs)
            if not seen:seen.append(True);self.age()
            return result
        with patch.object(f.b,'check_pair',side_effect=slow):f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),2,f.decision(1))
        self.assertEqual(f.decision(1)['diagnostics']['preflight_quote_rejections'][0]['stage'],
                         'PROVISIONAL_PREVIEW')

    def test_engine_group_preview_can_age_quote_after_planning(self):
        f=self.f;preview=NativeGroups.preview;seen=[]
        def slow(groups,*args,**kwargs):
            result=preview(groups,*args,**kwargs)
            if not seen:seen.append(True);self.age()
            return result
        with patch.object(NativeGroups,'preview',slow):f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),2,f.decision(1))
        self.assertEqual(f.decision(1)['diagnostics']['preflight_quote_rejections'][0]['stage'],
                         'ENGINE_PREVIEW')

    def allocation_stale(self, allocation):
        f=self.f;snapshot=f.b.snapshot;fired=[];first=[]
        def read(**kw):
            records=list(f.c.engine.read()['signals'].values())
            if (kw.get('require_fresh_quote',True) and records
                    and len(records[-1]['legs'])==allocation-1 and not fired
                    and (allocation==1 or records[-1]['legs'][0]['status']=='FILLED')):
                fired.append(True)
                if allocation==2:first.append(deepcopy(records[-1]['legs'][0]))
                raise DecisionRejected('P2_DEMO_STALE_QUOTE',{'quote_age_seconds':2.5})
            return snapshot(**kw)
        with patch.object(f.b,'snapshot',side_effect=read):f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),2,f.decision(1))
        record=next(iter(f.c.engine.read()['signals'].values()))
        self.assertEqual(record['quote_rejections'][0]['allocation'],allocation)
        if first:self.assertEqual(record['legs'][0],first[0])
        self.assertEqual(len(f.b.read()['attempts']),2)

    def test_first_allocation_stale_before_submit_is_retried(self):self.allocation_stale(1)
    def test_second_allocation_stale_does_not_repeat_first_fill(self):self.allocation_stale(2)

    def test_second_allocation_stays_stale_keep_first_close_then_next_signal(self):
        f=self.f;snapshot=f.b.snapshot
        def read(**kw):
            records=list(f.c.engine.read()['signals'].values())
            if (kw.get('require_fresh_quote',True) and records
                    and len(records[-1]['legs'])==1 and records[-1]['legs'][0]['status']=='FILLED'):
                f.n.clock.sleep(1)
                raise DecisionRejected('P2_DEMO_STALE_QUOTE',{'quote_age_seconds':4})
            return snapshot(**kw)
        with patch.object(f.b,'snapshot',side_effect=read):f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),1)
        self.assertFalse(f.c.engine.read()['halted'])
        record=next(iter(f.c.engine.read()['signals'].values()))
        self.assertEqual(record['unsent_allocations'],[2])
        self.assertEqual(record['retry_rejection'],'P2_DEMO_STALE_SIGNAL')
        f.emit('Close this here',2,reply_to_message_id=1)
        self.assertFalse(f.n.positions,f.decision(2))
        f.emit('OPEN GOLD SELLS',3)
        self.assertEqual(len(f.n.sends),3,f.decision(3))

    def test_continuously_stale_expires_without_send_then_next_signal_runs(self):
        f=self.f;snapshot=f.b.snapshot
        def read(**kw):
            if kw.get('require_fresh_quote',True):
                f.n.clock.sleep(1)
                raise DecisionRejected('P2_DEMO_STALE_QUOTE',{'quote_age_seconds':4})
            return snapshot(**kw)
        with patch.object(f.b,'snapshot',side_effect=read):f.emit('OPEN GOLD SELLS',1)
        self.assertFalse(f.n.sends)
        self.assertEqual(f.decision(1)['outcome'],'P2_PROVISIONAL_STALE_MESSAGE')
        self.assertFalse(f.c.engine.read()['halted'])
        f.emit('OPEN GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),2,f.decision(2))

    def test_refreshed_quote_cannot_bypass_entry_distance(self):
        f=self.f
        def move(seconds):
            f.n.clock.sleep(seconds);f.m.raw.bid-=3;f.m.raw.ask-=3
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        f.c.engine.retry_sleep=move
        with self.stale_preview():f.emit('OPEN GOLD SELLS',1)
        self.assertFalse(f.n.sends)
        self.assertEqual(f.decision(1)['outcome'],'P2_DEMO_ENTRY_DISTANCE')
        self.assertFalse(f.c.engine.read()['halted'])

    def test_refreshed_quote_rechecks_spread_and_available_margin(self):
        f=self.f
        for mid,mode in enumerate(('spread','margin'),1):
            with self.subTest(mode=mode):
                def change(seconds):
                    f.n.clock.sleep(seconds)
                    if mode=='spread':f.m.raw.ask=f.m.raw.bid+float(f.c.settings.max_spread)+1
                    else:f.m.account.margin_free=0
                    f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
                f.c.engine.retry_sleep=change
                with self.stale_preview():f.emit('OPEN GOLD SELLS',mid)
                self.assertFalse(f.n.sends)
                self.assertIn('SPREAD' if mode=='spread' else 'MARGIN',f.decision(mid)['outcome'])
                self.assertFalse(f.c.engine.read()['halted'])
                f.m.raw.ask=f.m.raw.bid+.2;f.m.account.margin_free=600

    def test_stop_request_during_quote_wait_blocks_send(self):
        from trading_app.p2.storage.journal import atomic_json
        f=self.f
        f.c.engine.retry_sleep=lambda _:atomic_json(f.c.stop_path,{'requested_at':'test'})
        with self.stale_preview():f.emit('OPEN GOLD SELLS',1)
        self.assertFalse(f.n.sends)
        self.assertEqual(f.decision(1)['outcome'],'P2_DEMO_STOP_REQUESTED')

    def test_lost_ack_after_quote_refresh_is_not_retried(self):
        f=self.f;f.n.behaviors=['lost_ack']
        with self.stale_preview():event=f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.sends),1)
        self.assertTrue(f.c.engine.read()['halted'])
        f.c=f.f.make_controller();f.c.persist([event])
        self.assertEqual(len(f.n.sends),1)

    def test_generic_stale_exception_after_submit_is_not_no_send_proof(self):
        f=self.f
        with patch.object(f.b,'submit',side_effect=ValueError('P2_DEMO_STALE_QUOTE')) as submit:
            f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(submit.call_count,1)
        self.assertTrue(f.c.engine.read()['halted'])

    def test_stalled_clock_has_hard_bound_and_other_errors_never_retry(self):
        calls=[];f=self.f
        def stale():
            calls.append(True);raise ValueError('P2_DEMO_STALE_QUOTE')
        with self.assertRaisesRegex(ValueError,'QUOTE_RETRY_EXHAUSTED'):
            retry_unsent_check(stale,lambda:None,lambda _:None,f.n.clock.now,[],'TEST')
        self.assertEqual(len(calls),100)
        with patch.object(f.b,'snapshot',side_effect=ValueError('P2_DEMO_ACCOUNT_CHANGED')) as read:
            # Direct helper check isolates the read-only retry boundary.
            with self.assertRaisesRegex(ValueError,'ACCOUNT_CHANGED'):
                retry_unsent_check(read,lambda:None,lambda _:None,f.n.clock.now,[],'TEST')
        self.assertEqual(read.call_count,1)
