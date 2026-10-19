"""Invented SL-correction sequences through fake native entry and management."""
from dataclasses import replace
from datetime import timedelta
from unittest import TestCase

import test_p2_management_execution as fixtures
from trading_app.p2.demo.corrected_entries import derive, verify_saved
from trading_app.p2.demo.workflow_execution import context
from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.shadow.inputs import fingerprint


class CorrectedEntryTests(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.b=self.f.b;self.m=self.f.m;self.native=self.f.f.f
        # Settle the fixture's old pair; corrected entries still face real exposure checks.
        self.native.close(0,1);self.native.close(0,1);self.c.reconcile()
        self.base=len(self.native.sends);self.tick()

    def tick(self,seconds=.1,bid=3000.8):
        self.native.clock.sleep(seconds);self.m.raw.bid=bid;self.m.raw.ask=bid+.2
        self.m.raw.time_msc=int(self.c.clock().timestamp()*1000)

    def original(self,**changes):
        event=self.f.f.event(10)
        return replace(event,text=event.text.replace('2990','3090'),**changes)

    def correction(self,mid=11,**changes):
        return replace(self.f.f.event(mid),text='I mean 2995 sl',reply_to_message_id=10,**changes)

    def setup_original(self,**changes):
        e=self.original(**changes);self.c.persist([e]);self.tick();return e

    def sends(self):return self.native.sends[self.base:]
    def row(self,mid):return next(r for r in self.c.journal.rows.values() if r['observation']['message_id']==mid)
    def outcome(self,mid=11):return self.row(mid)['demo_decision']['outcome']
    def record(self):return self.c.engine.read()['signals'][fingerprint(self.row(10)['key'])]

    def test_exact_reply_opens_two_with_original_identity_and_timestamps(self):
        original=self.setup_original();self.c.persist([self.correction()])
        self.assertEqual(len(self.sends()),2)
        self.assertEqual([r['sl'] for r in self.sends()],[2995,2995])
        self.assertEqual([r['volume'] for r in self.sends()],[.01,.01])
        self.assertEqual(self.outcome(),'CORRECTED_ENTRY_OPEN_PAIR')
        record=self.record();self.assertEqual(record['entry_correction']['original_revision'],self.row(10)['revision'])
        derived=verify_saved(self.c,record)
        self.assertEqual(derived['observation'],self.row(10)['observation'])
        self.assertIn('3090',derived['observation']['text'])
        self.assertEqual(self.row(10)['signal_parse']['reason'],'INVALID_PRICE_GEOMETRY')
        self.assertEqual(record['legs'][0]['request']['signal_key'],fingerprint(self.row(10)['key']))
        self.assertEqual(derived['observation']['published_at'],original.published_at.isoformat())

    def test_duplicate_and_second_correction_never_open_another_pair(self):
        self.setup_original();e=self.correction();self.c.persist([e]);self.c.persist([e])
        self.tick();self.c.persist([self.correction(mid=12)])
        self.assertEqual(len(self.sends()),2)
        self.assertEqual(self.record()['entry_correction']['correction_revision'],self.row(11)['revision'])

    def test_cannot_reopen_after_pair_settled(self):
        self.setup_original();self.c.persist([self.correction()])
        self.native.close(0,1);self.native.close(0,1);self.c.reconcile()
        self.tick();self.c.persist([self.correction(mid=12)])
        self.assertEqual(len(self.sends()),2)

    def test_stale_original_receipt_is_not_reset_by_correction(self):
        self.setup_original();self.tick(11);self.c.persist([self.correction()])
        self.assertFalse(self.sends());self.assertEqual(self.outcome(),'P2_CORRECTION_STALE_SOURCE')

    def test_original_source_age_remains_bounded(self):
        self.setup_original(published_at=self.c.clock()-timedelta(seconds=float(self.c.settings.max_signal_age_seconds)+1))
        self.c.persist([self.correction()]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_CORRECTION_STALE_SOURCE')

    def test_backfilled_original_never_enters(self):
        self.setup_original(capture_mode=CaptureMode.BACKFILL)
        self.c.persist([self.correction()]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_CORRECTION_FRESH_SOURCES_REQUIRED')

    def test_historical_correction_never_enters(self):
        self.setup_original();self.c.persist([self.correction(capture_mode=CaptureMode.BACKFILL)])
        self.assertFalse(self.sends())

    def test_pre_session_original_never_enters(self):
        self.setup_original();self.c.started_at=self.c.clock()
        self.c.persist([self.correction()]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_CORRECTION_FRESH_SOURCES_REQUIRED')

    def test_changed_source_in_same_batch_blocks(self):
        original=self.setup_original();correction=self.correction()
        edit=replace(original,text=original.text.replace('3090','3100'),kind=MessageEventKind.EDIT,
                     edited_at=self.c.clock(),observed_at=self.c.clock())
        self.c.persist([correction,edit]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_CORRECTION_SOURCE_CHANGED')

    def test_unlinked_or_cross_channel_never_enters(self):
        self.setup_original()
        for mid,kw in ((11,dict(reply_to_message_id=None)),(12,dict(reply_to_chat_id=-999))):
            e=self.correction(mid=mid);self.c.persist([replace(e,**kw)])
        self.assertFalse(self.sends())

    def test_invalid_target_is_not_repaired(self):
        original=self.original();self.c.persist([replace(original,text=original.text.replace('3020','2900'))]);self.tick()
        self.c.persist([self.correction()]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_CORRECTION_CONTRACT_INVALID')

    def test_risk_check_unchanged(self):
        self.setup_original();self.c.persist([replace(self.correction(),text='I mean 2900 sl')])
        self.assertFalse(self.sends());self.assertEqual(self.outcome(),'P2_DEMO_COMBINED_RISK_LIMIT')

    def test_entry_distance_check_unchanged(self):
        self.setup_original();self.tick(bid=3006)
        self.c.persist([self.correction()]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_DEMO_ENTRY_DISTANCE')

    def test_exposure_limit_unchanged(self):
        self.c.persist([self.f.f.event(9)]);base=len(self.native.sends)
        self.setup_original();self.c.persist([self.correction()])
        self.assertEqual(len(self.native.sends),base)

    def test_hedge_marker_not_bypassed_by_invalid_contract(self):
        self.c.persist([replace(self.f.f.event(9),text='We gonna hedge')]);self.tick()
        self.setup_original();self.c.persist([self.correction()]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_WORKFLOW_HEDGE_NOT_ENABLED')

    def test_no_shadow_proof_means_no_orders(self):
        self.c.proof_path.unlink();self.c=self.f.f.make_controller()
        self.setup_original();self.c.persist([self.correction()])
        self.assertFalse(self.sends());self.assertFalse(self.c.proof_valid())

    def test_early_close_then_runner_protection_and_tp2_close(self):
        self.setup_original();self.c.persist([self.correction()]);self.tick(bid=3005)
        for mid,body,reply in ((12,'Close TP1 here',10),(13,'Close TP2 here',11)):
            self.c.persist([replace(self.f.f.event(mid),text=body,reply_to_message_id=reply)])
            if mid==12:
                self.assertEqual(len(self.native.positions),1)
                self.assertEqual(self.native.positions[0].sl,self.native.positions[0].price_open)
            self.tick(bid=3005)
        self.assertFalse(self.native.positions)
        self.assertEqual(len(self.f.calls),3)  # TP1 close, runner SL, TP2 close.

    def test_persisted_correction_restores_context_after_controller_recreation(self):
        self.setup_original();self.c.persist([self.correction()]);self.tick(bid=3005)
        restarted=self.f.f.make_controller()
        e=replace(self.f.f.event(12),text='Close TP1 here',reply_to_message_id=10)
        restarted.persist([e]);self.assertEqual(len(self.native.positions),1)

    def test_missing_correction_source_cannot_bind_to_another_trade(self):
        self.setup_original();self.c.persist([self.correction()]);self.tick()
        correction=self.row(11);self.c.journal.rows.pop(correction['revision'])
        with self.assertRaisesRegex(ValueError,'SOURCE_UNAVAILABLE'):verify_saved(self.c,self.record())

    def test_context_before_correction_does_not_see_future_owned_idea(self):
        original=self.setup_original();self.c.persist([self.correction()])
        w,_=context(self.c,self.row(10));self.assertNotIn('10',w.state['ideas'])

    def test_later_explicit_sl_amendment_manages_existing_pair(self):
        self.setup_original();self.c.persist([self.correction()]);self.tick(bid=3005)
        self.c.persist([replace(self.f.f.event(12),text='Move SL to 2998',reply_to_message_id=10)])
        self.assertEqual(len(self.sends()),2)
        self.assertEqual([p.sl for p in self.native.positions],[2998,2998])

    def test_newer_skipped_corrected_idea_does_not_close_older_pair(self):
        self.c.persist([self.f.f.event(9)]);self.tick()
        self.setup_original();self.c.persist([self.correction()]);self.tick(bid=3005)
        self.c.persist([replace(self.f.f.event(12),text='Close TP1 here',reply_to_message_id=None)])
        self.assertEqual(len(self.native.positions),2);self.assertFalse(self.f.calls)

    def test_uncertain_first_send_persists_lineage_and_never_resends(self):
        self.setup_original();self.native.behaviors=['lost_ack']
        e=self.correction();self.c.persist([e])
        self.assertEqual(len(self.sends()),1)
        self.assertIn('entry_correction',self.record());self.assertTrue(self.c.engine.read()['halted'])
        self.c.persist([e]);self.tick();self.c.persist([self.correction(mid=12)])
        self.assertEqual(len(self.sends()),1)

    def test_original_received_during_outage_is_not_revived(self):
        original=self.setup_original()
        # Model the persisted decision produced by the actual outage recorder path.
        self.row(10)['demo_decision']['outcome']='P2_DEMO_ACCOUNT_INFO_UNAVAILABLE'
        self.c.persist([self.correction()]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_CORRECTION_ORIGINAL_NOT_REJECTED_THIS_SESSION')

    def test_changed_correction_in_committed_batch_blocks_original(self):
        self.setup_original();e=self.correction()
        edit=replace(e,text='I mean 2998 sl',kind=MessageEventKind.EDIT,edited_at=self.c.clock())
        self.c.persist([e,edit]);self.assertFalse(self.sends())
        self.assertEqual(self.outcome(),'P2_CORRECTION_SOURCE_CHANGED')

    def test_explicit_broker_rejection_does_not_claim_filled_pair(self):
        self.setup_original();self.native.behaviors=['reject'];self.c.persist([self.correction()])
        self.assertEqual(len(self.sends()),1);self.assertFalse(self.native.positions)
        self.assertNotEqual(self.outcome(),'CORRECTED_ENTRY_OPEN_PAIR')
