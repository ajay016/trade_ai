"""Entry-relative exits on invented message sequences and fake native positions."""
from dataclasses import replace
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

import test_p2_management_execution as fixtures
from test_p2_workflow import event, PROVIDER
from trading_app.p2.demo.exit_conditions import ENTRY_WAITING,check_entry_quote
from trading_app.p2.demo.management_execution import read
from trading_app.p2.demo.workflow_execution import poll_conditions
from trading_app.p2.schemas import CaptureMode,MessageEventKind
from trading_app.p2.signals.synthetic import envelope,SELL
from trading_app.p2.signals.workflow import understand


class EntryExitTests(TestCase):
    def setUp(self):
        from test_p2_demo import DemoTests
        self.f=fixtures.ManagementExecutionTests()
        # Match the approved publication window before any fixture approvals or
        # ledger bindings are constructed. Runtime settings are never migrated.
        with patch.object(DemoTests,'signal_age_seconds','300',create=True):self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.b=self.f.b;self.m=self.f.m;self.native=self.f.f.f
        self.quote(3000.8)

    def quote(self,bid):
        self.native.clock.sleep(.1);self.m.raw.bid=bid;self.m.raw.ask=bid+.2
        self.m.raw.time_msc=int(self.c.clock().timestamp()*1000)

    def update(self,text='Close this one at entry',mid=3,**kw):return self.f.update(text,mid=mid,**kw)
    def outcomes(self):return [o for e in read(self.b)['events'].values() for o in e.get('target_outcomes',{}).values()]

    def test_actual_fill_not_advertised_entry_and_favorable_crossing(self):
        # Provider entry starts at3000 but the actual fills are3001.
        e=self.update();self.assertFalse(self.f.calls)
        self.assertEqual(self.outcomes(),[ENTRY_WAITING]*2)
        self.quote(3001.2);poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),2);self.assertFalse(self.native.positions)
        poll_conditions(self.c);self.c.persist([e]);self.assertEqual(len(self.f.calls),2)

    def test_exact_fill_price_is_inclusive(self):
        self.quote(3001);self.update();self.assertEqual(len(self.f.calls),2)

    def test_close_here_around_entry_waits_then_closes_each_open_leg_once(self):
        event = replace(self.f.f.event(3), text='Close here around entry', reply_to_message_id=None)
        self.c.persist([event])
        self.assertEqual(self.outcomes(), [ENTRY_WAITING] * 2)
        self.assertFalse(self.f.calls)
        self.quote(3001)
        poll_conditions(self.c)
        self.c.persist([event])
        self.assertFalse(self.native.positions)
        self.assertEqual(len(self.f.calls), 2)

    def test_already_favorable_price_closes_immediately(self):
        self.quote(3005);self.update();self.assertEqual(len(self.f.calls),2)

    def test_sell_waits_for_ask_not_bid(self):
        self.native.close(0,1);self.native.close(0,1);self.c.reconcile()
        self.c.persist([replace(self.f.f.event(8),text=envelope(SELL.replace(' SELL LIMIT',' SELL')))])
        entry=self.native.positions[0].price_open
        self.quote(entry-.1)  # bid favorable; ask still above the SELL fill.
        self.c.persist([replace(self.f.f.event(9),text='Close sell at entry',reply_to_message_id=8)])
        self.assertFalse(self.f.calls);self.assertEqual(self.outcomes(),[ENTRY_WAITING]*2)
        self.quote(entry-.3);poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),2);self.assertFalse(self.native.positions)

    def test_each_allocation_uses_its_own_fill(self):
        p=self.native.positions[1];p.price_open=3001.1
        for d in self.native.deals:
            if d.position_id==p.identifier and d.entry==0:d.price=3001.1
        self.quote(3001.05);self.update()
        self.assertEqual(len(self.native.positions),1)
        self.assertIn(ENTRY_WAITING,self.outcomes())
        self.quote(3001.3);poll_conditions(self.c);self.assertFalse(self.native.positions)

    def test_price_falling_back_during_preflight_does_not_send(self):
        self.quote(3001.2);original=self.m.order_check
        def changed(request):
            result=original(request);self.quote(3000.8);return result
        with patch.object(self.m,'order_check',side_effect=changed):self.update()
        self.assertFalse(self.f.calls);self.assertEqual(self.outcomes(),[ENTRY_WAITING]*2)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_original_deadline_not_extended(self):
        e=self.update();self.native.clock.sleep(250)
        self.c.persist([e])  # A duplicate cannot reset the publication deadline.
        self.native.clock.sleep(50);self.quote(3001.2);poll_conditions(self.c)
        self.assertFalse(self.f.calls);self.assertEqual(self.outcomes(),['P2_MANAGEMENT_EXPIRED']*2)

    def test_entry_return_after_fifty_seconds_closes_once(self):
        self.update('Close around entry');self.native.clock.sleep(50)
        self.quote(3001.2);poll_conditions(self.c);poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),2);self.assertFalse(self.native.positions)
        self.assertEqual(self.outcomes(),['CONFIRMED']*2)

    def test_just_before_publication_deadline_can_close(self):
        e=self.update();self.native.clock.sleep(299)
        self.quote(3001.2);poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),2)
        self.assertLess((self.c.clock()-e.published_at).total_seconds(),300)

    def test_exact_publication_deadline_expires(self):
        e=self.update()
        self.native.clock.sleep(300-(self.c.clock()-e.published_at).total_seconds()-.1)
        self.quote(3001.2);poll_conditions(self.c)
        self.assertEqual(self.c.clock(),e.published_at+timedelta(seconds=300))
        self.assertFalse(self.f.calls);self.assertEqual(self.outcomes(),['P2_MANAGEMENT_EXPIRED']*2)

    def test_delayed_receipt_does_not_get_another_five_minutes(self):
        # Publish after the owned entry, but deliver much later. A message
        # predating the entry must not be bound to that future trade at all.
        self.native.clock.sleep(251);self.quote(3000.8)
        self.update(published_at=self.c.clock()-timedelta(seconds=250))
        self.assertEqual(self.outcomes(),[ENTRY_WAITING]*2)
        self.native.clock.sleep(51);self.quote(3001.2);poll_conditions(self.c)
        self.assertFalse(self.f.calls);self.assertEqual(self.outcomes(),['P2_MANAGEMENT_EXPIRED']*2)

    def test_initial_processing_still_requires_ten_seconds(self):
        self.update(published_at=self.c.clock()-timedelta(seconds=11),
                    observed_at=self.c.clock()-timedelta(seconds=11))
        self.quote(3001.2);poll_conditions(self.c)
        self.assertFalse(self.f.calls);self.assertNotIn(ENTRY_WAITING,self.outcomes())

    def test_legacy_saved_plan_keeps_short_deadline(self):
        from trading_app.p2.demo.management_execution import path
        from trading_app.p2.storage.journal import atomic_json
        self.update();state=read(self.b)
        for e in state['events'].values():
            for item in e['plan']['operations']:item.pop('deadline',None)
        atomic_json(path(self.b),state)
        self.native.clock.sleep(11);self.quote(3001.2);poll_conditions(self.c)
        self.assertFalse(self.f.calls);self.assertEqual(self.outcomes(),['P2_MANAGEMENT_EXPIRED']*2)

    def test_restart_cancels_pending_entry_exit(self):
        self.update();self.c.started_at+=timedelta(microseconds=1)
        self.quote(3001.2);poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertEqual(self.outcomes(),['CONDITIONAL_EXIT_RESTART_REVIEW_REQUIRED']*2)

    def test_changed_message_cancels_wait(self):
        e=self.update();self.update('Close around entry',kind=MessageEventKind.EDIT,edited_at=e.published_at)
        self.quote(3001.2);poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertEqual(self.outcomes(),['CONDITIONAL_EXIT_SOURCE_CHANGED']*2)

    def test_later_hold_supersedes_wait(self):
        self.update();self.update('Keep gold buys open',mid=4)
        self.quote(3001.2);poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertNotIn(ENTRY_WAITING,self.outcomes())

    def test_backfill_never_schedules_entry_exit(self):
        self.update(capture_mode=CaptureMode.BACKFILL);self.quote(3001.2);poll_conditions(self.c)
        self.assertFalse(self.f.calls)

    def test_healthy_status_cycle_polls_entry_exit(self):
        self.update();self.quote(3001.2);self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.calls),2)

    def test_stop_request_does_not_poll_entry_exit(self):
        self.update();self.quote(3001.2)
        with patch.object(self.c,'stopping',return_value=True):self.c.status('CONNECTED_IDLE')
        self.assertFalse(self.f.calls)

    def test_unknown_or_ambiguous_condition_never_becomes_market_close(self):
        self.quote(3005)
        for mid,text in enumerate(('Close around entry between 3001',
                                   'Do not close at entry','Close at entry unless it pumps'),3):
            self.update(text,mid=mid)
        self.assertFalse(self.f.calls)

    def test_at_and_around_share_owner_approved_entry_trigger(self):
        for text in ('Close at entry','Close this one at entry','Close also at entry',
                     'It missed tp by 2 pips lol\nClose at entry'):
            self.assertEqual(understand(event(1,text),PROVIDER).operations[0].condition,'ENTRY_AT_OR_BETTER')
        self.assertEqual(understand(event(1,'Close around entry'),PROVIDER).operations[0].condition,'ENTRY_AT_OR_BETTER')

    def test_stale_trigger_quote_is_rejected(self):
        self.native.clock.sleep(10)
        with self.assertRaises(ValueError):check_entry_quote(self.b,{'side':'BUY'},'3001')
        self.assertFalse(self.f.calls)

    def test_lost_close_reply_does_not_duplicate_or_continue_blindly(self):
        self.update();self.quote(3001.2);self.f.behavior='lost_unconfirmed'
        with self.assertRaises(Exception):poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),1)
        self.f.behavior=None;self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.calls),1)

    def test_frozen_fill_reference_cannot_change_during_wait(self):
        self.update();p=self.native.positions[0];p.price_open=3001.1
        for d in self.native.deals:
            if d.position_id==p.identifier and d.entry==0:d.price=3001.1
        self.quote(3001.3);poll_conditions(self.c)
        self.assertIn('P2_MANAGEMENT_FROZEN_TARGET_CHANGED',self.outcomes())
        self.assertEqual(len(self.native.positions),1)
        self.assertEqual(self.native.positions[0].identifier,p.identifier)
        self.assertEqual(len(self.f.calls),1)  # Only the unchanged second allocation closed.
