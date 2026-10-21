"""Invented range exits/correction chains, fake native broker effects only."""
from dataclasses import replace
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

from test_p2_workflow import entry,event,PROVIDER
import test_p2_management_execution as fixtures
from trading_app.p2.signals.workflow import WorkflowLedger
from trading_app.p2.demo.workflow_execution import poll_conditions
from trading_app.p2.demo.management_execution import read
from trading_app.p2.demo.exit_conditions import WAITING,check_quote,bounds
from trading_app.p2.schemas import CaptureMode,MessageEventKind


class CorrectionProposalTests(TestCase):
    def setUp(self):self.w=WorkflowLedger(PROVIDER,-100123)
    def apply(self,e):return self.w.apply(e,max(e.published_at,e.edited_at or e.published_at))
    def broken(self):return replace(entry(1),text=entry(1).text.replace('2990','3090'))

    def test_exact_reply_reparses_without_changing_original_or_creating_order(self):
        original=self.broken();self.apply(original)
        r=self.apply(event(2,'I mean 2995 sl',reply_to_message_id=1))
        p=r['correction_proposal']
        self.assertEqual(p['status'],'CORRECTED_CONTRACT_REVIEW_ONLY')
        self.assertEqual(p['corrected_contract']['stop_loss'],'2995')
        self.assertEqual(p['original_published_at'],str(original.published_at))
        self.assertFalse(p['execution_eligible']);self.assertEqual(self.w.state['ideas'],{})
        self.assertIn('3090',self.w.state['rejected_contracts']['1']['text'])

    def test_correction_of_valid_initial_is_not_a_reentry(self):
        self.apply(entry(1));r=self.apply(event(2,'I mean 2995 sl',reply_to_message_id=1))
        self.assertNotIn('correction_proposal',r)

    def test_no_reply_or_wrong_channel_never_guesses_rejected_signal(self):
        self.apply(self.broken())
        for e in (event(2,'I mean 2995 sl'),event(3,'I mean 2995 sl',reply_to_message_id=1,reply_to_chat_id=-999)):
            self.assertNotIn('correction_proposal',self.apply(e))

    def test_bad_target_not_repaired_by_good_stop(self):
        broken=self.broken();self.apply(replace(broken,text=broken.text.replace('3020','2900')))
        r=self.apply(event(2,'Move SL to 2995',reply_to_message_id=1))
        self.assertEqual(r['correction_proposal']['reason'],'CORRECTION_INVALID_PRICE_GEOMETRY')

    def test_edited_source_invalidates_reference(self):
        original=self.broken();self.apply(original)
        self.apply(replace(original,kind=MessageEventKind.EDIT,text=original.text.replace('3090','3100'),
                           edited_at=event(2,'').published_at,observed_at=event(2,'').observed_at))
        self.assertNotIn('correction_proposal',self.apply(event(3,'I mean 2995 sl',reply_to_message_id=1)))

    def test_removal_scrubs_derived_contract(self):
        original=self.broken();self.apply(original)
        self.apply(event(2,'I mean 2995 sl',reply_to_message_id=1))
        self.apply(replace(original,kind=MessageEventKind.REDACT,text=None,observed_at=event(3,'').observed_at,
                           published_at=event(3,'').published_at))
        self.assertEqual(self.w.state['rejected_contracts'],{})
        self.assertFalse(any(r.get('correction_proposal') for r in self.w.state['events']))

    def test_later_edit_invalidates_existing_proposal(self):
        original=self.broken();self.apply(original)
        r=self.apply(event(2,'I mean 2995 sl',reply_to_message_id=1))
        self.apply(replace(original,kind=MessageEventKind.EDIT,text=original.text.replace('3090','3100'),
                           edited_at=event(3,'').published_at,observed_at=event(3,'').observed_at))
        self.assertEqual(r['correction_proposal']['reason'],'SOURCE_REVISION_CHANGED')
        self.assertNotIn('corrected_contract',r['correction_proposal'])

    def test_backfill_proposal_available_only_after_both_retrievals(self):
        original=replace(self.broken(),capture_mode=CaptureMode.BACKFILL,observed_at=event(20,'').observed_at)
        self.apply(original)
        correction=event(2,'I mean 2995 sl',reply_to_message_id=1,capture_mode=CaptureMode.BACKFILL,
                         observed_at=event(19,'').observed_at)
        p=self.apply(correction)['correction_proposal']
        self.assertEqual(p['available_at'],str(original.observed_at));self.assertFalse(p['execution_eligible'])


class ConditionalExitTests(TestCase):
    def setUp(self):
        from test_p2_demo import DemoTests
        self.f=fixtures.ManagementExecutionTests()
        with patch.object(DemoTests,'signal_age_seconds','300',create=True):self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.b=self.f.b;self.m=self.f.m

    def update(self,text='Close somewhere between 3004-3005',mid=3,**kw):return self.f.update(text,mid=mid,**kw)
    def quote(self,bid):
        self.f.f.f.clock.sleep(.1);self.m.raw.bid=bid;self.m.raw.ask=bid+.2
        self.m.raw.time_msc=int(self.c.clock().timestamp()*1000)
    def outcomes(self):
        return [o for e in read(self.b)['events'].values() for o in e.get('target_outcomes',{}).values()]

    def test_wait_then_close_exact_owned_pair_once(self):
        e=self.update();self.assertFalse(self.f.calls);self.assertEqual(self.outcomes(),[WAITING,WAITING])
        self.quote(3004.5);poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),2);self.assertFalse(self.f.f.f.positions)
        poll_conditions(self.c);self.c.persist([e]);self.assertEqual(len(self.f.calls),2)

    def test_immediate_in_range_close(self):
        self.quote(3004.5);self.update();self.assertEqual(len(self.f.calls),2)

    def test_price_moving_outside_during_native_preflight_does_not_send(self):
        self.quote(3004.5)
        original=self.m.order_check
        def changed(request):
            result=original(request);self.quote(3006);return result
        with patch.object(self.m,'order_check',side_effect=changed):self.update()
        self.assertFalse(self.f.calls);self.assertIn(WAITING,self.outcomes())
        self.assertFalse(self.c.engine.read()['halted'])

    def test_original_deadline_expires_without_extending(self):
        self.update();self.f.f.f.clock.sleep(301);self.quote(3004.5)
        poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertEqual(self.outcomes(),['P2_MANAGEMENT_EXPIRED']*2)

    def test_range_can_trigger_after_short_processing_window(self):
        self.update();self.f.f.f.clock.sleep(50);self.quote(3004.5)
        poll_conditions(self.c);self.assertEqual(len(self.f.calls),2)

    def test_restart_does_not_reactivate_pending_range(self):
        self.update();self.c.started_at+=timedelta(microseconds=1);self.quote(3004.5)
        poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertEqual(self.outcomes(),['CONDITIONAL_EXIT_RESTART_REVIEW_REQUIRED']*2)

    def test_changed_source_cancels_unsent_range(self):
        e=self.update()
        self.update('Close somewhere between 3001-3002',kind=MessageEventKind.EDIT,edited_at=e.published_at)
        self.quote(3004.5);poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertEqual(self.outcomes(),['CONDITIONAL_EXIT_SOURCE_CHANGED']*2)

    def test_changed_original_signal_cancels_unsent_range(self):
        self.update();self.quote(3006)
        original=self.f.f.event(2)
        self.c.persist([replace(original,kind=MessageEventKind.EDIT,
                               text=original.text.replace('2990','2980'),edited_at=self.c.clock(),observed_at=self.c.clock())])
        self.quote(3004.5);poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertEqual(self.outcomes(),['CONDITIONAL_EXIT_TRADE_SOURCE_CHANGED']*2)

    def test_later_hold_supersedes_wait_without_close(self):
        self.update();self.quote(3006);self.update('Keep gold buys open',mid=4)
        self.quote(3004.5);poll_conditions(self.c);self.assertFalse(self.f.calls)
        self.assertNotIn(WAITING,self.outcomes())
        self.assertIn('SUPERSEDED_BY_NEW_INSTRUCTION',self.outcomes())

    def test_historical_range_cannot_schedule(self):
        self.update(capture_mode=CaptureMode.BACKFILL);self.quote(3004.5);poll_conditions(self.c)
        self.assertFalse(self.f.calls)

    def test_approved_around_entry_uses_actual_entry_without_loss_tolerance(self):
        self.quote(3000)  # BUY fill is3001: do not invent a loss-taking band.
        self.update('Close around entry');self.assertFalse(self.f.calls)
        from trading_app.p2.demo.exit_conditions import ENTRY_WAITING
        self.assertEqual(self.outcomes(),[ENTRY_WAITING]*2)
        self.quote(3001);poll_conditions(self.c)
        self.assertEqual(len(self.f.calls),2)

    def test_range_validation(self):
        with self.assertRaises(ValueError):bounds(dict(action='CLOSE',price='3005',condition='EXIT_RANGE:3004'))

    def test_sell_uses_ask_not_bid(self):
        self.quote(3004.9)
        with self.assertRaisesRegex(ValueError,WAITING):check_quote(self.b,{'side':'SELL'},('3004','3005'))
        _,price=check_quote(self.b,{'side':'BUY'},('3004','3005'));self.assertEqual(str(price),'3004.9')

    def test_heartbeat_polls_after_verified_reconciliation(self):
        self.update();self.quote(3004.5);self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.calls),2)
