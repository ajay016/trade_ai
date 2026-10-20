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

    def test_newer_rejected_call_is_barrier_not_permission_to_use_older_parent(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN GOLD SELLS',2)
        f.emit('OPEN GOLD SELLS',3)
        f.emit('OPEN EXTRA GOLD SELLS',4)
        self.assertEqual(f.decision(4)['outcome'],'P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
        self.details(5)
        self.assertEqual(f.decision(5)['outcome'],'P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED')
        self.assertEqual(len(f.n.sends),4)

    def test_new_opposite_call_prevents_implicit_targeting_older_side(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN GOLD BUYS',2);before=self.protection()
        f.emit('OPEN EXTRA GOLD SELLS',3)
        self.assertEqual(f.decision(3)['outcome'],'P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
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
        self.assertEqual(f.decision(3)['outcome'],'P2_LINKED_ENTRY_CONTEXT_NOT_FRESH')
        self.assertEqual(len(f.n.sends),4)

    def test_lost_details_ack_does_not_retarget_or_retry_after_restart(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);f.emit('OPEN EXTRA GOLD SELLS',2)
        parent_protection={p.identifier:(p.sl,p.tp) for p in f.n.positions[:2]}
        f.behavior='lost';details=self.details(3)
        self.assertTrue(f.c.engine.read()['halted'])
        f.c=f.f.make_controller();f.c.persist([details])
        self.assertEqual(len(f.calls),1)
        self.assertEqual({k:v for k,v in self.protection().items() if k in parent_protection},parent_protection)
