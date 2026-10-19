"""Whole approved-policy sequences using invented messages and native effects."""
from unittest import TestCase
from dataclasses import replace
from trading_app.p2.demo.engine import Engine
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.demo.workflow_execution import poll_conditions
from trading_app.p2.demo.management_execution import read
import test_p2_management_execution as fixtures


class AcceptanceSequences(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c=self.f.c
        self.f.m.raw.bid=3007;self.f.m.raw.ask=3007.2

    def tick(self):
        self.f.m.raw.time_msc=int(self.c.clock().timestamp()*1000)

    def update(self,text,mid,**kwargs):
        self.tick();return self.f.update(text,mid=mid,**kwargs)

    def step(self,label,positions,calls):
        actual=dict(positions=len(self.f.f.f.positions),management_calls=len(self.f.calls))
        expected=dict(positions=positions,management_calls=calls)
        if not hasattr(self,'sequence_steps'):self.sequence_steps=[]
        self.sequence_steps.append(dict(step=label,expected=expected,actual=actual,passed=actual==expected))
        self.assertEqual(actual,expected,label)

    def quote(self,bid,seconds=.1):
        self.f.f.f.clock.sleep(seconds);self.f.m.raw.bid=bid;self.f.m.raw.ask=bid+.2;self.tick()

    def test_entry_sl_tp_amend_early_close_restart_and_entry_exit(self):
        self.step('Initial pair has two owned allocations',2,0)
        self.update('Move SL to 3003',3)
        self.assertTrue(all(p.sl==3003 for p in self.f.f.f.positions))
        self.step('Explicit tighter SL applied to both',2,2)
        self.update('Move TP2 to 3030',4)
        self.assertEqual(sorted(p.tp for p in self.f.f.f.positions),[3010,3030])
        self.step('Only runner target amended',2,3)
        self.update('Close TP1 here',5)
        self.assertEqual(self.f.f.f.positions[0].sl,3003)  # Better stop must not move backwards.
        self.step('TP1 closed; better runner stop retained',1,4)
        restarted=self.f.f.make_controller()
        self.quote(3007)
        e=replace(self.f.f.event(6),text='Close at entry',reply_to_message_id=2)
        restarted.persist([e])
        self.step('Restart retains ownership; favorable actual-entry condition closes runner',0,5)
        restarted.persist([e]);restarted.reconcile()
        self.step('Duplicate and reconciliation do not repeat close',0,5)
        self.assertEqual(NativeGroups(restarted.broker).sync()['risk'],'0')

    def test_range_hold_entry_expiry_then_new_explicit_closes(self):
        self.quote(3000.8);self.update('Close somewhere between 3004-3005',3)
        self.step('Range trigger waits',2,0)
        self.update('Keep gold buys open',4);self.quote(3004.5);poll_conditions(self.c)
        self.step('HOLD cancels the earlier unsent range',2,0)
        self.quote(3000.8);self.update('Close at entry',5)
        self.quote(3001.2,seconds=11);poll_conditions(self.c)
        self.assertIn('P2_MANAGEMENT_EXPIRED',[o for e in read(self.c.broker)['events'].values() for o in e.get('outcomes',[])])
        self.step('Entry trigger expires without extending its lifetime',2,0)
        self.quote(3007);self.update('Close TP1 here',6)
        self.step('Fresh explicit TP1 close and runner protection still work',1,2)
        self.update('Close TP2 here',7);self.c.reconcile()
        self.step('Fresh explicit TP2 close settles pair',0,3)
        self.assertEqual(NativeGroups(self.c.broker).sync()['risk'],'0')

    def test_corrected_entry_then_amend_restart_and_management(self):
        # Retire only the invented fixture pair before the new corrected sequence.
        self.f.f.f.close(0,1);self.f.f.f.close(0,1);self.c.reconcile();self.quote(3000.8)
        original=replace(self.f.f.event(10),text=self.f.f.event(10).text.replace('2990','3090'))
        self.c.persist([original]);self.step('Invalid original sends no orders',0,0)
        self.quote(3000.8)
        correction=replace(self.f.f.event(11),text='I mean 2995 sl',reply_to_message_id=10)
        self.c.persist([correction]);self.step('Fresh exact correction opens protected pair',2,0)
        self.assertEqual(len(self.f.f.f.sends),4)
        self.quote(3007)
        self.c.persist([replace(self.f.f.event(12),text='Move TP2 to 3030',reply_to_message_id=11)])
        self.step('Correction reply chain identifies runner amendment',2,1)
        restarted=self.f.f.make_controller()
        first=replace(self.f.f.event(13),text='Close TP1 here',reply_to_message_id=10)
        restarted.persist([first]);self.step('Restart links original signal to early TP1 close and runner protection',1,3)
        final=replace(self.f.f.event(14),text='Close TP2 here',reply_to_message_id=11)
        restarted.persist([final]);self.step('Correction reference closes only remaining runner',0,4)
        restarted.persist([first,final,correction]);restarted.reconcile()
        self.step('Duplicates neither reopen nor reclose',0,4)
        self.assertEqual(len(self.f.f.f.sends),4)

    def test_early_tp1_restart_tp2_and_duplicate_receipt(self):
        self.assertEqual(len(self.f.f.f.sends),2)
        self.update('Close tp 1 here\n+ 30 pips profit\nMove SL to entry',3)
        self.assertEqual(len(self.f.calls),2)
        remaining=self.f.f.f.positions[0]
        self.assertEqual(remaining.sl,remaining.price_open)
        self.assertGreater(float(NativeGroups(self.c.broker).sync()['risk']),0)
        # Recreate execution objects against the same durable journals. No new
        # source event is injected and no old action is implicitly replayed.
        broker=self.f.f.f.make_broker();broker.management_enabled=True;broker.management_guard=lambda:None
        self.c.broker=broker;self.c.engine=Engine(self.c.engine.path,self.c.settings,self.c.clock)
        self.c.reconcile();self.tick()
        event=self.update('Close tp 2 here\n+ 60 pips profit',4)
        self.assertEqual(len(self.f.calls),3)
        self.assertFalse(self.f.f.f.positions)
        self.c.persist([event]);self.c.reconcile()
        self.assertEqual(len(self.f.calls),3)
        self.assertEqual(NativeGroups(broker).sync()['risk'],'0')

    def test_wrong_reply_then_linked_close_and_numeric_runner_stop(self):
        self.update('Close TP1 here',3,reply_to_chat_id=-100999999)
        self.assertFalse(self.f.calls)
        self.update('Close TP1 here',4)
        self.assertEqual(len(self.f.calls),2)
        self.update('Move gold buy stoplosses to 3005',5)
        self.assertEqual(self.f.f.f.positions[0].sl,3005)
        self.update('Close TP2 here',6)
        self.assertFalse(self.f.f.f.positions)
        self.assertEqual(len(self.f.calls),4)
        self.assertEqual(NativeGroups(self.c.broker).sync()['risk'],'0')

    def test_conditional_context_does_not_replace_explicit_close(self):
        self.update("If it didn't hit for you\nHold till 3015",3)
        self.update('And close there tp 1',4)
        self.assertEqual(len(self.f.calls),0)
        self.assertEqual(len(self.f.f.f.positions),2)
        self.update('Close this here',5)
        self.assertEqual(len(self.f.calls),2)
        self.assertFalse(self.f.f.f.positions)
        self.assertEqual(NativeGroups(self.c.broker).sync()['risk'],'0')
