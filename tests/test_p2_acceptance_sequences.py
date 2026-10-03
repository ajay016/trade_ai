"""Whole approved-policy sequences using invented messages and native effects."""
from unittest import TestCase
from trading_app.p2.demo.engine import Engine
from trading_app.p2.demo.native_groups import NativeGroups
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
