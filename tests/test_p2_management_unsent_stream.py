"""Actual controller receive loop, detail linking and native adapter; fake MT5 only."""
from unittest import TestCase
from unittest.mock import patch

import test_p2_controller_stream as fixtures
from trading_app.p2.demo.management_execution import path,read as management
from trading_app.p2.demo.provisional import read as details
from trading_app.p2.storage.journal import atomic_json


class UnsentStreamTests(TestCase):
    def setUp(self):
        self.s=fixtures.ControllerStreamTests();self.s.setUp()
        self.addCleanup(self.s.doCleanups)
        self.f=self.s.f
        self.injections={}

    def inject(self,allocation,seconds,repeat=1,stage='intent',action_kind='AMEND_PROTECTION'):
        f=self.f
        def advance():
            f.n.clock.sleep(seconds)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        original_check=f.m.order_check
        def check(request):
            value=original_check(request)
            if stage=='preflight' and request.get('action')==6 and not self.injections:
                self.injections['preflight']=1;advance()
            return value
        def write(file,value):
            atomic_json(file,value)
            if stage!='intent' or file!=path(f.b):return
            for key,action in value.get('actions',{}).items():
                op=action['operation']
                if (action['status']=='ATTEMPTED' and op['action']==action_kind
                        and op['allocation'] in allocation and self.injections.get(key,0)<repeat):
                    self.injections[key]=self.injections.get(key,0)+1;advance()
        return patch('trading_app.p2.demo.native_broker.atomic_json',side_effect=write),patch.object(f.m,'order_check',side_effect=check)

    def sequence(self,expected,side='BUY'):
        s,f=self.s,self.f
        detail=('BUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2981' if side=='BUY'
                else 'SELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018')
        def inspect_details():
            batch=next(iter(details(f.c)['details'].values()))
            self.assertEqual(set(batch['preparation_ms']), {
                'guard_and_reconcile', 'resolve_allocations', 'checked_snapshot', 'build_operations'})
            self.assertTrue(all(value >= 0 for value in batch['preparation_ms'].values()))
            self.assertTrue(all(batch['preview_ms'][item['key']] >= 0 for item in batch['operations']))
            self.assertLessEqual(batch['preparation_started_at'], batch['at'])
            self.assertEqual([batch['outcomes'][op['key']] for op in sorted(
                batch['operations'],key=lambda op:op['operation']['allocation'])],expected)
            self.assertEqual(batch['status'],'UPDATED' if expected==['CONFIRMED','CONFIRMED'] else 'PARTIAL_OR_BLOCKED')
            self.assertFalse(f.b.engine_path.with_suffix('.stop').exists())
            self.assertFalse(any(a['status']=='ATTEMPTED' for a in management(f.b)['actions'].values()))
            s.assert_state(2,2)
        # Details must keep their alias even if neither amendment could send.
        # An overlapping EXTRA and all subsequent commands still target only
        # their own pair, followed by a third independent OPEN.
        s.run_stream([
            s.message(1,f'OPEN GOLD {side}S'),
            s.message(2,'NEW TRADE IDEA\n'+detail+'\n'
                        'Trade accordingly and only trade with money you can afford to LOSE',1),
            inspect_details,
            s.message(3,f'OPEN EXTRA GOLD {side}S',2),lambda:s.assert_state(4,4),
            s.message(4,'Move TP2 to '+('3030' if side=='BUY' else '2970'),2),
            s.message(5,'Move SL to '+('3003' if side=='BUY' else '2997'),3,
                      lambda:s.price(3007,3007.2) if side=='BUY' else s.price(2993,2993.2)),
            s.message(6,'Close TP1 here and move SL to entry',2),lambda:s.assert_state(4,3),
            s.message(7,'Close TP2 here',2),lambda:s.assert_state(4,2),
            s.message(8,'Close this here',3),lambda:s.assert_state(4,0),
            s.message(9,'OPEN GOLD SELLS'),lambda:s.assert_state(6,2),
            s.message(10,'Close this here',9),lambda:s.assert_state(6,0)])
        self.assertEqual(len(f.n.sends),6)

    def amendment_stream(self,text,expected):
        s,f=self.s,self.f
        def inspect():
            event=next(e for e in management(f.b)['events'].values() if 'target_outcomes' in e)
            self.assertEqual(list(event['target_outcomes'].values()),[expected])
            s.assert_state(2,2)
            self.assertFalse(f.b.engine_path.with_suffix('.stop').exists())
        s.run_stream([
            s.message(1,'OPEN GOLD BUYS'),
            s.message(2,text,1),inspect,
            s.message(3,'OPEN EXTRA GOLD BUYS',1),lambda:s.assert_state(4,4),
            s.message(4,'Close this here',1),lambda:s.assert_state(4,2),
            s.message(5,'Close this here',3),lambda:s.assert_state(4,0),
            s.message(6,'OPEN GOLD SELLS'),lambda:s.assert_state(6,2)])

    def test_channel_tp_amendment_expiry_does_not_pause_following_entries(self):
        p,q=self.inject({2},11,action_kind='AMEND_TP')
        with p,q:self.amendment_stream('Move TP2 to 3030','NOT_SENT_EXPIRED')

    def test_channel_tp_amendment_staleness_refreshes_before_following_entries(self):
        p,q=self.inject({2},float(self.f.b.settings.max_quote_age_seconds)+.1,action_kind='AMEND_TP')
        with p,q:self.amendment_stream('Move TP2 to 3030','CONFIRMED')

    def test_expired_first_update_records_both_allocations_and_next_signals_work(self):
        p,q=self.inject({1},11)
        with p,q:self.sequence(['P2_MANAGEMENT_EXPIRED']*2)
        first=next(a for a in management(self.f.b)['actions'].values()
                   if a['operation']['action']=='AMEND_PROTECTION')
        self.assertEqual(first['status'],'NOT_SENT_EXPIRED')
        self.assertEqual(first['send_count'],0)

    def test_first_confirmed_second_expired_preserves_partial_success(self):
        p,q=self.inject({2},11)
        with p,q:self.sequence(['CONFIRMED','P2_MANAGEMENT_EXPIRED'])
        from trading_app.p2.demo.account_messages import recorded_decision
        report=recorded_decision(self.f.c,self.s.saved[2])
        self.assertEqual(set(report['management']),{'TP1_PROTECTION_CONFIRMED','TP2_PROTECTION_P2_MANAGEMENT_EXPIRED'})

    def test_product_details_confirm_each_allocation_without_duplicate_previews(self):
        from trading_app.p2.demo.account_messages import recorded_decision
        f=self.f
        f.emit('OPEN GOLD BUYS',1)
        with patch.object(f.b,'protection_preflight_at_send',True,create=True),patch.object(
                f.c,'preview_management',side_effect=AssertionError('redundant preview')):
            event=f.emit('NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2981\nTrade accordingly and only trade with money you can afford to LOSE',2,reply_to_message_id=1)
        report=recorded_decision(f.c,event)
        self.assertEqual(set(report['management']),{'TP1_PROTECTION_CONFIRMED','TP2_PROTECTION_CONFIRMED'},report)
        batch=next(iter(details(f.c)['details'].values()))
        self.assertEqual(batch['preview_ms'],{})

    def test_both_allocations_refresh_stale_quotes_and_send_once_each(self):
        p,q=self.inject({1,2},float(self.f.b.settings.max_quote_age_seconds)+.1)
        with p,q:self.sequence(['CONFIRMED','CONFIRMED'])
        actions=[a for a in management(self.f.b)['actions'].values() if a['operation']['action']=='AMEND_PROTECTION']
        self.assertEqual(len(actions),2)
        self.assertTrue(all(a['send_count']==1 and len(a['unsent_checks'])==1 for a in actions))

    def test_stale_first_exhausts_retries_second_still_updates(self):
        p,q=self.inject({1},float(self.f.b.settings.max_quote_age_seconds)+.1,repeat=3)
        with p,q:self.sequence(['P2_MANAGEMENT_QUOTE_STALE','CONFIRMED'])

    def test_expiry_during_batch_dry_run_never_creates_send_intents(self):
        p,q=self.inject({1,2},11,stage='preflight')
        with p,q:self.sequence(['P2_MANAGEMENT_EXPIRED']*2)
        self.assertFalse(any(a['operation']['action']=='AMEND_PROTECTION' for a in management(self.f.b)['actions'].values()))

    def test_sell_both_allocations_refresh_then_later_management_targets_correctly(self):
        p,q=self.inject({1,2},float(self.f.b.settings.max_quote_age_seconds)+.1)
        with p,q:self.sequence(['CONFIRMED','CONFIRMED'],side='SELL')

    def test_sell_first_confirmed_second_expired_allows_following_signals(self):
        p,q=self.inject({2},11)
        with p,q:self.sequence(['CONFIRMED','P2_MANAGEMENT_EXPIRED'],side='SELL')

    def test_raw_stale_preview_retries_both_targets_then_full_sell_sequence(self):
        original=self.f.c.preview_management
        seen={}
        def preview(request,operation,key,deadline):
            seen[key]=seen.get(key,0)+1
            if seen[key]==1:raise ValueError('P2_DEMO_STALE_QUOTE')
            return original(request,operation,key,deadline)
        with patch.object(self.f.c,'preview_management',side_effect=preview):
            self.sequence(['CONFIRMED','CONFIRMED'],side='SELL')
        batch=next(iter(details(self.f.c)['details'].values()))
        self.assertEqual(len(batch['quote_rejections']),2)
        self.assertTrue(all(not r['native_send_attempted'] for r in batch['quote_rejections']))
        actions=[a for a in management(self.f.b)['actions'].values()
                 if a['operation']['action']=='AMEND_PROTECTION']
        self.assertEqual(len(actions),2)
        self.assertTrue(all(a['send_count']==1 for a in actions))

    def test_raw_stale_preview_expires_without_send_and_next_signals_work(self):
        def preview(*args):
            self.f.n.clock.sleep(1)
            self.f.m.raw.time_msc=int(self.f.n.clock.now().timestamp()*1000)
            raise ValueError('P2_DEMO_STALE_QUOTE')
        with patch.object(self.f.c,'preview_management',side_effect=preview):
            self.sequence(['P2_MANAGEMENT_EXPIRED']*2,side='SELL')
        self.assertFalse(any(a['operation']['action']=='AMEND_PROTECTION'
                             for a in management(self.f.b)['actions'].values()))
