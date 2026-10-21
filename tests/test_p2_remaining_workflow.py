"""Saved channel wording and wrong-target regression sequences; fake orders only."""
from unittest import TestCase
from dataclasses import replace
from trading_app.p2.schemas import MessageEventKind
import test_p2_entry_linking as fixtures

class RemainingWorkflowTests(TestCase):
    def setUp(self):
        self.h=fixtures.EntryLinkingTests();self.h.setUp();self.addCleanup(self.h.doCleanups)
        self.f=self.h.f

    def test_actual_overlap_close_targets_latest_extra_only(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',16188);self.h.details(16189)
        original=[p.identifier for p in f.n.positions]
        f.emit('I am opening one more gold sell.\nFuck it.',16190)
        self.assertEqual(len(f.n.positions),4)
        f.m.raw.bid=2997;f.m.raw.ask=2997.2
        f.emit('Close tp 1 here\n+ 30 pips profit\nMove SL to breakeven',16191)
        self.assertEqual(len(f.n.positions),3,f.decision(16191))
        self.assertEqual([p.identifier for p in f.n.positions[:2]],original)
        self.assertEqual(f.n.positions[-1].sl,f.n.positions[-1].price_open)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_latest_details_alias_closes_only_latest_of_two_groups(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.h.details(2)
        original=[p.identifier for p in f.n.positions]
        f.emit('OPEN GOLD SELLS',3);self.h.details(4)
        f.emit('Close this here',5)
        self.assertEqual([p.identifier for p in f.n.positions],original)

    def test_rejected_newer_entry_never_redirects_close_to_older(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.h.details(2)
        f.emit('OPEN GOLD SELLS',3);self.h.details(4)
        before=[p.identifier for p in f.n.positions]
        f.emit('OPEN GOLD SELLS',5)
        self.assertEqual(f.decision(5)['outcome'],'P2_GROUP_COUNT_LIMIT')
        f.emit('Close this here',6)
        self.assertEqual([p.identifier for p in f.n.positions],before)

    def test_actual_unspecified_tp_claim_does_not_block_explicit_entry_stop(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',16353);self.h.details(16354)
        f.m.raw.bid=2997;f.m.raw.ask=2997.2
        f.emit('TP HIT\n+ 40 pips\nMove sl to entry',16355,reply_to_message_id=16354)
        self.assertEqual(len(f.n.positions),2)
        self.assertTrue(all(p.sl==p.price_open for p in f.n.positions),f.decision(16355))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_around_entry_waits_then_closes_without_retargeting(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.h.details(2)
        f.emit('Close around entry now',3,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),2)
        f.m.raw.bid=2999;f.m.raw.ask=2999.2
        f.n.clock.sleep(1);f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        f.c.status('CONNECTED_IDLE')
        self.assertEqual(len(f.n.positions),0)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_rejected_short_call_is_barrier_even_with_only_one_older_idea(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.h.details(2)
        before=[p.identifier for p in f.n.positions]
        f.m.raw.ask=3010
        f.emit('OPEN GOLD SELLS',3)
        self.assertEqual(len(f.n.sends),2)
        f.m.raw.ask=3001
        f.emit('Close this here',4)
        self.assertEqual([p.identifier for p in f.n.positions],before)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_closed_latest_group_never_redirects_close_to_older(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.h.details(2)
        before=[p.identifier for p in f.n.positions]
        f.emit('OPEN GOLD SELLS',3);self.h.details(4)
        f.emit('Close this here',5,reply_to_message_id=4)
        f.emit('Close this here',6)
        self.assertEqual([p.identifier for p in f.n.positions],before)

    def test_reply_to_executed_unscoped_close_retains_its_frozen_target(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.h.details(2)
        before=[p.identifier for p in f.n.positions]
        f.emit('OPEN GOLD SELLS',3);self.h.details(4)
        f.m.raw.bid=2997;f.m.raw.ask=2997.2
        f.emit('Close tp 1 here',5)
        self.assertEqual(len(f.n.positions),3)
        f.emit('Close tp 2 here',6,reply_to_message_id=5)
        self.assertEqual([p.identifier for p in f.n.positions],before,f.decision(6))

    def test_edited_management_message_cannot_restore_old_frozen_alias(self):
        f=self.f
        f.emit('OPEN GOLD SELLS',1);self.h.details(2)
        f.emit('OPEN GOLD SELLS',3);self.h.details(4)
        event=f.emit('Close tp 1 here',5)
        before=[p.identifier for p in f.n.positions]
        f.c.persist([replace(event,text='Ignore that instruction',kind=MessageEventKind.EDIT,
                            edited_at=f.n.clock.now())])
        f.emit('Close tp 2 here',6,reply_to_message_id=5)
        self.assertEqual([p.identifier for p in f.n.positions],before,f.decision(6))
