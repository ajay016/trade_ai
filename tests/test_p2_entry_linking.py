"""Reviewed October 20 OPEN/EXTRA/details order plus wrong-target counterexamples."""
from dataclasses import replace
from datetime import timedelta
from unittest import TestCase

import test_p2_stop_distance as fixtures
from trading_app.p2.demo.provisional import parent, read
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.schemas import MessageEventKind


class EntryLinkingTests(TestCase):
    def setUp(self):
        fixture = fixtures.StopLifecycleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.f = fixture.f
        from trading_app.p2.storage.journal import Journal
        from trading_app.p2.signals.synthetic import CHAT
        self.f.f.journal = Journal(self.f.n.root/'vip-links.jsonl', {CHAT:'fxtradingvision_vip'})
        self.f.c = self.f.f.make_controller()

    def details(self, mid, reply=None, side='SELL', **kwargs):
        return self.f.emit(
            f'NEW TRADE IDEA\nXAUUSD {side} 3000\n'
            + ('TP 2996\nTP 2 2990\nSL @ 3018' if side=='SELL'
               else 'TP 3006\nTP 2 3010\nSL @ 2983')
            + '\nTrade accordingly and only trade with money you can afford to LOSE',
            mid, reply_to_message_id=reply, **kwargs)

    def row(self, mid):
        return next(r for r in self.f.f.journal.rows.values()
                    if r['observation']['message_id']==mid)

    def test_standalone_now_short_call_details_and_duplicate(self):
        event=self.f.emit('Open again gold sells\n\nTriple lot\n\nNow',1)
        self.assertEqual(len(self.f.n.sends),2,self.f.decision(1))
        self.details(2)
        self.assertEqual(self.f.decision(2)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.f.c.persist([event]);self.assertEqual(len(self.f.n.sends),2)

    def test_old_open_call_is_not_an_implicit_details_target(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        before=self.protection()
        f.n.clock.sleep(73*60)
        self.details(2)
        self.assertNotIn(self.row(2)['key'], read(f.c)['details'])
        self.assertEqual({k:self.protection()[k] for k in before},before)

    def test_fresh_full_signal_after_unsent_stale_short_call(self):
        f=self.f
        event=f.event('OPEN GOLD SELLS',1)
        f.n.clock.sleep(20)
        f.c.persist([event])
        self.assertEqual(f.decision(1)['outcome'],'P2_PROVISIONAL_STALE_MESSAGE')
        self.assertFalse(f.n.sends)
        full=self.details(2)
        self.assertEqual(len(f.n.sends),2,f.decision(2))
        f.c.persist([full])
        self.assertEqual(len(f.n.sends),2)

    def test_december_updates_only_manage_the_replied_pair(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        first=self.protection()
        f.emit('Open more gold sells',2)
        self.assertEqual(len(f.n.positions),4)
        f.emit('I am moving SL to 3013 to be safe from wicks.\nI don’t like how gold is moving.',
               3,reply_to_message_id=2)
        child=[p for p in f.n.positions if p.identifier not in first]
        self.assertEqual([p.sl for p in child],[3013,3013],f.decision(3))
        f.m.raw.bid=2998;f.m.raw.ask=2998.2
        f.emit('TP 1 & 2 are BOTH hit ✅\n+ 90 pips profit secured 🔥🔥🔥\nMove your SL back to entry.',
               4,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),4,f.decision(4))
        self.assertTrue(all(p.sl==p.price_open for p in child),f.decision(4))
        f.emit('Close here at entry\nWe continue tomorrow',5,reply_to_message_id=2)
        self.assertEqual(self.protection(),first,f.decision(5))

    def test_now_does_not_make_unknown_or_conditional_clauses_executable(self):
        from trading_app.p2.signals.workflow import understand
        for text in ('Now','Triple lot\nNow','Open again gold sells\nNow\nIf price drops',
                     'Do not open gold sells\nNow','Open again gold sells\nNow\nIgnore the stop loss'):
            event=self.f.event(text,99)
            self.assertNotIn(understand(event,'fxtradingvision_vip').status,('ENTRY','INTERPRETED'))

    def protection(self):
        return {p.identifier:(p.sl,p.tp) for p in self.f.n.positions}

    def test_reviewed_open_extra_details_updates_child_only_and_reply_alias_closes_it(self):
        f=self.f
        f.emit('OPEN NEW GOLD SELLS',17521)
        original=self.protection()
        f.n.clock.sleep(11)
        f.emit('OPEN EXTRA GOLD SELLSSS',17522)
        f.emit('DO IT',17523);f.emit('SHOW TOUR BALLS',17524)
        details=self.details(17525)
        self.assertEqual(len(f.n.sends),4,f.decision(17522))
        self.assertEqual(f.decision(17525)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual({k:v for k,v in self.protection().items() if k in original},original)
        self.assertEqual(read(f.c)['details'][self.row(17525)['key']]['target_message_id'],17522)
        f.c=f.f.make_controller();f.c.persist([details])
        self.assertEqual(len(f.calls),2)
        f.emit('Close this here',17526,reply_to_message_id=17525)
        self.assertEqual(self.protection(),original)

    def test_actual_older_open_group_latest_open_extra_resolves_but_capacity_still_blocks(self):
        f=self.f
        f.emit('OPEN NEW GOLD SELLS!',17508);self.details(17509)
        f.emit('OPEN NEW GOLD SELLS',17521)
        before=self.protection()
        f.emit('OPEN EXTRA GOLD SELLSSS',17522)
        self.assertEqual(parent(f.c,self.row(17522),'SELL')['parent'],
                         fingerprint(self.row(17521)['key']))
        self.assertEqual(f.decision(17522)['outcome'],'P2_GROUP_COUNT_LIMIT')
        self.details(17525)
        self.assertEqual(f.decision(17525)['outcome'],'P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED')
        self.assertEqual(self.protection(),before)
        self.assertEqual(len(f.n.sends),4)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_explicit_reply_to_older_parent_wins_over_recent_group(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        f.emit('OPEN GOLD SELLS',2)
        f.emit('OPEN EXTRA GOLD SELLS',3,reply_to_message_id=1)
        self.assertEqual(parent(f.c,self.row(3),'SELL')['parent'],fingerprint(self.row(1)['key']))
        self.details(4,reply=1)
        self.assertEqual(read(f.c)['details'][self.row(4)['key']]['target_message_id'],1)

    def test_two_unconsumed_calls_details_select_latest_not_oldest(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        first=self.protection()
        f.emit('OPEN GOLD SELLS',2);self.details(3)
        self.assertEqual(read(f.c)['details'][self.row(3)['key']]['target_message_id'],2)
        self.assertEqual({k:v for k,v in self.protection().items() if k in first},first)

    def test_details_reply_to_existing_detail_alias_targets_same_allocations(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.details(2)
        f.emit('OPEN GOLD SELLS',3)
        self.details(4,reply=2)
        self.assertEqual(read(f.c)['details'][self.row(4)['key']]['target_message_id'],1)
        self.assertEqual(len(f.n.sends),4)

    def test_unknown_reply_never_falls_back_to_latest_or_opens_new_pair(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);before=self.protection()
        self.details(2,reply=999)
        self.assertEqual(f.decision(2)['outcome'],'P2_PROVISIONAL_DETAILS_REFERENCE_UNRESOLVED')
        self.assertEqual(self.protection(),before);self.assertEqual(len(f.n.sends),2)
        f.emit('OPEN EXTRA GOLD SELLS',3,reply_to_message_id=999)
        self.assertEqual(len(f.n.sends),2)

    def test_wrong_side_and_cross_channel_reply_never_modify_positions(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);before=self.protection()
        self.details(2,reply=1,side='BUY')
        self.assertEqual(f.decision(2)['outcome'],'P2_PROVISIONAL_DETAILS_SIDE_MISMATCH')
        self.details(3,reply=1,reply_to_chat_id=123)
        self.assertEqual(f.decision(3)['outcome'],'P2_PROVISIONAL_DETAILS_CROSS_CHANNEL')
        self.assertEqual(self.protection(),before)

    def test_newer_rejected_call_does_not_bypass_capacity_or_retarget_details(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN GOLD SELLS',2)
        f.emit('OPEN GOLD SELLS',3)
        f.emit('OPEN EXTRA GOLD SELLS',4)
        self.assertEqual(f.decision(4)['outcome'],'P2_GROUP_COUNT_LIMIT')
        self.details(5)
        self.assertEqual(f.decision(5)['outcome'],'P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED')
        self.assertEqual(len(f.n.sends),4)

    def test_new_opposite_call_prevents_implicit_targeting_older_side(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN GOLD BUYS',2);before=self.protection()
        f.emit('OPEN EXTRA GOLD SELLS',3)
        self.assertEqual(f.decision(3)['outcome'],'P2_GROUP_COUNT_LIMIT')
        self.details(4)
        self.assertEqual(self.protection(),before);self.assertEqual(len(f.n.sends),4)

    def test_future_received_message_cannot_redirect_current_details(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        current=f.event('NEW TRADE IDEA\nXAUUSD SELL 3000\nTP 2996\nTP 2 2990\nSL @ 3018\n'
                        'Trade accordingly and only trade with money you can afford to LOSE',2)
        future=replace(f.event('OPEN GOLD SELLS',3),
                       observed_at=f.n.clock.now()+timedelta(seconds=20))
        # Simulates a fully persisted batch containing data unavailable at the
        # current decision's receipt. No orders are authorized by this row.
        f.f.journal.commit([future])
        f.c.seen.update(f.f.journal.rows)
        f.c.persist([current])
        self.assertEqual(read(f.c)['details'][self.row(2)['key']]['target_message_id'],1)

    def test_changed_latest_call_never_inherits_older_target(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        event=f.emit('OPEN GOLD SELLS',2)
        f.c.persist([replace(event,text='OPEN GOLD BUYS',kind=MessageEventKind.EDIT,
                            edited_at=f.n.clock.now())])
        before=self.protection();self.details(3)
        self.assertEqual(self.protection(),before)
        self.assertEqual(f.decision(3)['outcome'],'P2_LINKED_ENTRY_CONTEXT_REVISED')
        self.assertFalse(f.calls)

    def test_closed_latest_call_details_do_not_open_or_modify_older_group(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        older=self.protection()
        f.emit('OPEN GOLD SELLS',2)
        f.emit('Close this here',3,reply_to_message_id=2)
        self.details(4)
        self.assertEqual(f.decision(4)['outcome'],'PROVISIONAL_DETAILS_NO_OPEN_ALLOCATIONS')
        self.assertEqual(self.protection(),older)
        self.assertEqual(len(f.n.sends),4)

    def test_same_second_channel_order_resolves_latest_call(self):
        f=self.f
        first=f.event('OPEN GOLD SELLS',1)
        second=replace(f.event('OPEN GOLD SELLS',2),published_at=first.published_at)
        f.c.persist([first,second])
        details=self.details(3)
        self.assertEqual(read(f.c)['details'][self.row(3)['key']]['target_message_id'],2)
        f.c.persist([details])
        self.assertEqual(len(f.calls),2)

    def test_unique_older_parent_still_allows_fresh_extra(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1)
        f.n.clock.sleep(360)
        f.emit('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),4,f.decision(2))

    def test_stale_context_does_not_disambiguate_two_open_parents(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN GOLD SELLS',2)
        f.n.clock.sleep(360)
        f.emit('OPEN EXTRA GOLD SELLS',3)
        self.assertEqual(f.decision(3)['outcome'],'P2_GROUP_COUNT_LIMIT')
        self.assertEqual(len(f.n.sends),4)

    def skipped(self, mid, side='SELL'):
        # Valid provider geometry, but far outside the approved entry distance.
        body=('XAUUSD SELL 3010\nTP 3006\nTP 2 3000\nSL @ 3028' if side=='SELL'
              else 'XAUUSD BUY 2990\nTP 2996\nTP 2 3000\nSL @ 2972')
        self.f.emit('NEW TRADE IDEA\n'+body+'\nTrade accordingly and only trade with money you can afford to LOSE',mid)
        self.assertNotIn(fingerprint(self.row(mid)['key']),self.f.c.engine.read()['signals'])

    def test_extra_after_skipped_signal_details_and_all_management_target_new_group(self):
        f=self.f
        self.details(1);older=self.protection()
        self.skipped(2)
        self.assertEqual(f.decision(2)['outcome'],'P2_DEMO_ENTRY_DISTANCE')
        extra=f.emit('OPEN EXTRA GOLD SELLS.',3)
        self.assertEqual(len(f.n.sends),4,f.decision(3))
        record=f.c.engine.read()['signals'][fingerprint(self.row(3)['key'])]
        self.assertNotIn('entry_lineage',record)
        self.assertEqual(record['provisional_entry']['entry_link']['mode'],'INDEPENDENT_EXTRA')
        details=self.details(4)
        self.assertEqual(read(f.c)['details'][self.row(4)['key']]['target_message_id'],3)
        self.assertEqual(f.decision(4)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        f.emit('Move TP2 to 2985',5,reply_to_message_id=4)
        f.emit('Move SL to 3015',6,reply_to_message_id=3)
        child=[p for p in f.n.positions if p.identifier not in older]
        self.assertEqual([p.sl for p in child],[3015,3015])
        self.assertEqual([p.tp for p in child],[2996,2985])
        before=self.protection()
        f.emit('Close this here',7,reply_to_message_id=2)
        f.emit('Move SL to 3012',8,reply_to_message_id=999)
        self.assertEqual(self.protection(),before)
        f.m.raw.bid=2995;f.m.raw.ask=2995.2
        f.emit('Close TP1 here and move SL to entry',9,reply_to_message_id=4)
        child=[p for p in f.n.positions if p.identifier not in older]
        self.assertEqual(len(child),1,f.decision(9))
        self.assertEqual(child[0].sl,child[0].price_open)
        f.emit('Close TP2 here',10,reply_to_message_id=4)
        self.assertEqual(self.protection(),older)
        counts=len(f.n.sends),len(f.calls)
        f.c=f.f.make_controller();f.c.persist([extra,details])
        self.assertEqual((len(f.n.sends),len(f.calls)),counts)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_first_extra_after_skipped_buy_and_sell_opens_with_original_sizing(self):
        f=self.f
        for side,base in [('BUY',10),('SELL',20)]:
            self.skipped(base,side)
            f.emit('OPEN EXTRA GOLD '+side+'S',base+1)
            self.assertEqual(len(f.n.positions),2,f.decision(base+1))
            self.assertEqual([p.volume for p in f.n.positions],[.03,.03])
            self.assertTrue(all(abs(p.sl-p.price_open)==20 for p in f.n.positions))
            f.emit('Close this here',base+2,reply_to_message_id=base+1)
            self.assertFalse(f.n.positions)
        self.assertEqual(len(f.n.sends),4)

    def test_consecutive_extra_calls_capacity_then_close_and_next_extra(self):
        f=self.f
        self.skipped(1)
        first=f.emit('OPEN EXTRA GOLD SELLS',2)
        f.emit('OPEN EXTRA GOLD SELLS',3)
        self.assertEqual(len(f.n.positions),4)
        f.emit('OPEN EXTRA GOLD SELLS',4)
        self.assertEqual(f.decision(4)['outcome'],'P2_GROUP_COUNT_LIMIT')
        f.emit('Close this here',5,reply_to_message_id=2)
        f.emit('OPEN EXTRA GOLD SELLS',6)
        self.assertEqual(len(f.n.sends),6,f.decision(6))
        self.assertEqual(len(f.n.positions),4)
        f.c.persist([first])
        self.assertEqual(len(f.n.sends),6)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_extra_keeps_unknown_reply_and_context_only_instructions_blocked(self):
        f=self.f
        self.skipped(1)
        for mid,body,reply in [(2,'OPEN EXTRA GOLD SELLS',999),
                               (3,'WITH EXTRA POSITIONS ON GOLD SELLS',None),
                               (4,'OPEN EXTRA POSITIONS HERE',None),
                               (5,'Do not open extra gold sells',None),
                               (6,'If price drops open extra gold sells',None)]:
            f.emit(body,mid,reply_to_message_id=reply)
            self.assertFalse(f.n.sends,f.decision(mid))

    def test_extra_does_not_swallow_ownership_or_approval_failure(self):
        from unittest.mock import patch
        f=self.f
        for mid,reason in enumerate(('P2_BINDING_NOT_OWNED','P2_WORKFLOW_ADDON_NOT_ENABLED',
                                      'P2_GROUP_ACCOUNT_OR_EXPOSURE_UNVERIFIED'),1):
            with patch('trading_app.p2.demo.provisional.parent',side_effect=ValueError(reason)):
                f.emit('OPEN EXTRA GOLD SELLS',mid)
            self.assertFalse(f.n.sends)
            self.assertEqual(f.decision(mid)['outcome'],reason)

    def test_extra_lost_ack_never_retries_or_creates_second_allocation(self):
        f=self.f;self.skipped(1)
        f.n.behaviors=['lost_ack']
        extra=f.emit('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),1)
        self.assertTrue(f.c.engine.read()['halted'])
        f.c=f.f.make_controller();f.c.persist([extra])
        self.assertEqual(len(f.n.sends),1)

    def test_broker_confirmed_lost_details_ack_does_not_retarget_or_retry_after_restart(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN EXTRA GOLD SELLS',2)
        parent_protection={p.identifier:(p.sl,p.tp) for p in f.n.positions[:2]}
        f.behavior='lost';details=self.details(3)
        calls=len(f.calls)
        self.assertFalse(f.c.engine.read()['halted'])
        from trading_app.p2.demo.management_execution import read as management_read
        self.assertTrue(all(a['status']=='CONFIRMED' for a in management_read(f.b)['actions'].values()))
        f.c=f.f.make_controller();f.c.persist([details])
        self.assertEqual(len(f.calls),calls)
        self.assertEqual({k:v for k,v in self.protection().items() if k in parent_protection},parent_protection)
