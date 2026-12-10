"""Explicit contextual entries through the real controller and fake native broker."""
from dataclasses import replace
from unittest import TestCase

import test_p2_concurrent_groups as fixtures
from trading_app.p2.demo.concurrency import configure
from trading_app.p2.demo.controller import seal,unseal
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.storage.journal import atomic_json


class LinkedTests(TestCase):
    def setUp(self):
        self.f=fixtures.ConcurrentTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.b=self.f.b;self.c=self.f.c
        value=unseal(self.f.policy,self.f.f.f.secret);value['linked_entries']=True
        atomic_json(self.f.policy,seal(value,self.f.f.f.secret));configure(self.b,self.f.policy,self.f.f.f.secret)

    def marker(self,text='We gonna hedge',reply=2,mid=8):
        self.f.quote()
        self.c.persist([replace(self.f.f.f.event(mid),text=text,reply_to_message_id=reply)])

    def hedge(self,mid=10):
        self.f.enter(mid,text='SELL GOLD @ 3000-3002\nSL: 3010\nTP1: 2990\nTP2: 2980')

    def test_independent_entry_skips_unrelated_historical_workflow(self):
        from unittest.mock import patch
        with patch('trading_app.p2.demo.linked_entries.context', side_effect=AssertionError('unexpected replay')):
            self.hedge()
        self.assertEqual(len(self.f.f.f.f.positions), 4)

    def test_explicit_hedge_retains_parent_and_persists_lineage(self):
        self.marker();self.hedge()
        self.assertEqual(len(self.f.f.f.f.positions),4)
        groups=NativeGroups(self.b).store().read()['groups']
        child=next(g for g in groups.values() if g['contract']['role']=='HEDGE')
        self.assertIn(child['contract']['parent'],groups)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_addon_uses_complete_new_contract_and_existing_size(self):
        self.marker('Open extra positions here');self.f.enter()
        self.assertEqual(len(self.f.f.f.f.positions),4)
        child=next(g for g in NativeGroups(self.b).store().read()['groups'].values() if g['contract']['role']=='ADDON')
        self.assertTrue(child['contract']['parent'])
        self.assertTrue(all(p.volume==.01 for p in self.f.f.f.f.positions))

    def test_marker_alone_never_opens(self):
        self.marker();self.assertEqual(len(self.f.f.f.f.positions),2)

    def test_hedge_marker_keeps_opposite_side_then_full_details_enter(self):
        self.marker('We gonna hedge\nKeep gold buys open')
        self.hedge()
        self.assertEqual(len(self.f.f.f.f.positions), 4, self.c.execution_reasons)
        self.assertTrue(any(g['contract']['role']=='HEDGE'
                            for g in NativeGroups(self.b).store().read()['groups'].values()))

    def test_hedge_marker_hold_same_as_new_side_blocks(self):
        self.marker('We gonna hedge\nKeep gold sells open')
        self.hedge()
        self.assertEqual(len(self.f.f.f.f.positions), 2)
        self.assertIn('P2_LINKED_ENTRY_CONTEXT_DIRECTION', self.c.execution_reasons)

    def test_missing_parent_never_falls_back(self):
        self.marker(reply=999);self.hedge()
        self.assertEqual(len(self.f.f.f.f.positions),2)
        self.assertIn('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING',self.c.execution_reasons)

    def test_wrong_direction_does_not_become_independent(self):
        self.marker();self.f.enter()
        self.assertEqual(len(self.f.f.f.f.positions),2)

    def test_reply_to_hedge_closes_hedge_only(self):
        self.marker();self.hedge()
        self.f.update('Close TP2 here',11,10)
        self.assertEqual(len(self.f.f.f.f.positions),3)
        self.assertEqual(sum(p.type==0 for p in self.f.f.f.f.positions),2)

    def test_historical_marker_cannot_enable_hedge(self):
        self.f.quote()
        from trading_app.p2.schemas import CaptureMode
        e=replace(self.f.f.f.event(8),text='We gonna hedge',capture_mode=CaptureMode.BACKFILL)
        self.c.persist([e]);self.hedge()
        self.assertEqual(len(self.f.f.f.f.positions),2)

    def test_restart_does_not_repeat_child(self):
        self.marker();self.hedge()
        self.f.c=self.f.f.f.make_controller();self.c=self.f.c
        self.f.enter(10,text='SELL GOLD @ 3000-3002\nSL: 3010\nTP1: 2990\nTP2: 2980')
        self.assertEqual(len(self.f.f.f.f.sends),4)

    def test_two_possible_parents_require_reply(self):
        self.f.enter(7);self.marker(reply=None);self.hedge()
        self.assertEqual(len(self.f.f.f.f.sends),4)
        self.assertIn('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING',self.c.execution_reasons)

    def test_child_cannot_create_recursive_addon(self):
        self.marker();self.hedge()
        self.marker('Open extra positions here',reply=10,mid=11);self.hedge(12)
        self.assertEqual(len(self.f.f.f.f.sends),4)
        self.assertIn('P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING',self.c.execution_reasons)

    def test_lost_child_ack_never_repeats_after_restart(self):
        self.marker();self.f.f.f.f.behaviors=['lost_ack'];self.hedge()
        self.assertEqual(len(self.f.f.f.f.sends),3)
        self.assertTrue(self.c.engine.read()['halted'])
        self.f.c=self.f.f.f.make_controller();self.c=self.f.c;self.hedge(11)
        self.assertEqual(len(self.f.f.f.f.sends),3)

    def test_marker_before_restart_does_not_become_fresh(self):
        self.marker();self.f.quote()
        self.f.c=self.f.f.f.make_controller();self.c=self.f.c;self.hedge()
        self.assertEqual(len(self.f.f.f.f.sends),2)

    def test_second_child_for_same_parent_is_blocked_without_halt(self):
        self.marker('Open extra positions here');self.f.enter()
        self.f.update('Close TP1 here',11,10);self.f.update('Close TP2 here',12,10)
        self.marker('Open extra positions here',mid=13);self.f.enter(14)
        self.assertEqual(len(self.f.f.f.f.sends),4)
        self.assertFalse(self.c.engine.read()['halted'])
        self.assertIn('P2_GROUP_EXTRA_NOT_ELIGIBLE',self.c.execution_reasons)

    def test_overlapping_full_lifecycle_restart_and_slot_reuse(self):
        self.sequence_steps=[]
        def step(name,positions):
            actual=len(self.f.f.f.f.positions)
            self.sequence_steps.append(dict(step=name,expected=positions,actual=actual,passed=positions==actual))
            self.assertEqual(actual,positions)
        step('Original BUY pair',2)
        self.marker();self.hedge();step('Explicit opposite hedge retains original BUY',4)
        self.f.update('Close TP1 here',11,2);step('Older BUY TP1 closes and its runner is protected',3)
        sell=[p for p in self.f.f.f.f.positions if p.type==1]
        self.assertTrue(all(p.sl==3010 for p in sell))
        self.f.update('Move TP2 to 2970',12,10)
        self.assertEqual(sum(p.tp==2970 for p in sell),1)
        self.f.c=self.f.f.f.make_controller();self.c=self.f.c
        event=self.f.update('Close TP2 here',13,2);step('Restart then exact older BUY runner close',2)
        self.c.persist([event]);step('Duplicate has no additional effect',2)
        self.f.update('Close TP1 here',14,10);step('Hedge TP1 and crossed-entry runner close',0)
        calls = len(self.f.f.calls)
        self.f.update('Close TP2 here',15,10);step('Later TP2 close leaves the settled hedge flat',0)
        self.assertEqual(len(self.f.f.calls), calls)
        self.f.enter(16);step('New independent group reuses released capacity',2)
        self.assertFalse(self.c.engine.read()['halted'])
