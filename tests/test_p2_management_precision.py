"""Native float tails, sequential runner management and conditional closes; fake API only."""
from unittest import TestCase
from math import nextafter, inf
import test_p2_entry_linking as fixtures


class ManagementPrecisionTests(TestCase):
    def setUp(self):
        self.h=fixtures.EntryLinkingTests();self.h.setUp();self.addCleanup(self.h.doCleanups)
        self.f=self.h.f

    def open_pair(self, mid=1, entry=4139.4890000000005, side='SELL'):
        f=self.f
        before=len(f.n.positions)
        f.m.raw.bid=round(entry,3);f.m.raw.ask=round(entry,3)+.2
        f.emit('OPEN GOLD '+('SELLS' if side=='SELL' else 'BUYS'),mid)
        self.assertEqual(len(f.n.positions),before+2,f.decision(mid))
        for p in f.n.positions[-2:]:
            p.price_open=entry
            for d in f.n.deals:
                if d.position_id==p.identifier and d.entry==0:d.price=entry
        return f.n.positions[-1].identifier

    def tp1(self,index=0):
        f=self.f;p=f.n.positions[index]
        f.m.raw.bid=p.tp-.2 if p.type==1 else p.tp
        f.m.raw.ask=f.m.raw.bid+.2
        f.n.close(index,7);f.n.deals[-1].reason=5
        f.n.deals[-1].time_msc=int(f.n.clock.now().timestamp()*1000)
        f.n.clock.sleep(1);f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        f.c.status('CONNECTED_IDLE')

    def test_float_tail_tp1_auto_entry_then_tp2_close_and_next_signal(self):
        f=self.f;self.open_pair()
        self.tp1()
        self.assertFalse(f.c.engine.read()['halted'])
        self.assertEqual(f.n.positions[0].sl,4139.489)
        f.emit('TP 1 hit\nMove sl to entry',2,reply_to_message_id=1)
        f.emit('Close tp2 here',3,reply_to_message_id=1)
        self.assertFalse(f.n.positions)
        self.open_pair(4)
        self.assertEqual(len(f.n.sends),4)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_overlapping_groups_float_tails_close_only_replied_runner(self):
        f=self.f;first=self.open_pair(1,4127.0830000000005)
        second=self.open_pair(2)
        self.tp1(2)
        f.emit('Close TP2 here',3,reply_to_message_id=2)
        self.assertEqual([p.identifier for p in f.n.positions], [first-1,first])
        self.tp1()
        self.assertEqual(f.n.positions[0].sl,4127.083)
        f.emit('Close TP2 here',4,reply_to_message_id=1)
        self.assertFalse(f.n.positions)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_buy_float_tail_entry_protection(self):
        f=self.f;self.open_pair(side='BUY',entry=nextafter(4139.689,inf))
        self.tp1()
        self.assertEqual(f.n.positions[0].sl,4139.689)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_native_stop_confirmation_float_tail_and_duplicate_after_restart(self):
        f=self.f;self.open_pair()
        original=f.m.order_send
        def send(request):
            result=original(request)
            if request['action']==6:
                for p in f.n.positions:
                    p.sl=nextafter(p.sl,inf);p.tp=nextafter(p.tp,inf)
            return result
        f.m.order_send=send;self.tp1()
        self.assertFalse(f.c.engine.read()['halted'])
        calls=len(f.calls)
        f.c=f.f.make_controller();f.c.status('CONNECTED_IDLE')
        self.assertEqual(len(f.calls),calls)
        f.emit('Close TP2 here',2,reply_to_message_id=1)
        self.assertFalse(f.n.positions)

    def test_explicit_off_grid_target_is_not_silently_rounded(self):
        f=self.f;self.open_pair();before=len(f.calls)
        f.emit('Move TP2 to 4120.0004',2,reply_to_message_id=1)
        self.assertEqual(len(f.calls),before)
        from trading_app.p2.demo.management_execution import read
        self.assertTrue(any('P2_MANAGEMENT_PRICE_STEP' in e.get('outcomes',[])
                            for e in read(f.b)['events'].values()))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_same_error_after_send_is_not_treated_as_unsent(self):
        f=self.f;self.open_pair();original=f.m.order_send
        def send(request):
            original(request)
            raise ValueError('P2_MANAGEMENT_PRICE_STEP')
        f.m.order_send=send;self.tp1()
        self.assertFalse(f.c.engine.read()['halted'])
        from trading_app.p2.demo.management_execution import read
        actions=read(f.b)['actions'].values()
        self.assertTrue(all(a['status']=='CONFIRMED' and not a.get('unsent_checks') for a in actions))
        calls=len(f.calls);f.c.status('CONNECTED_IDLE')
        self.assertEqual(len(f.calls),calls)

    def test_materially_off_grid_fill_is_unsent_and_does_not_block_explicit_close(self):
        f=self.f;self.open_pair(entry=4139.4894)
        before=len(f.calls);self.tp1()
        self.assertFalse(f.c.engine.read()['halted'])
        self.assertEqual(len(f.calls),before)
        self.assertGreater(f.c.execution_reasons['P2_MANAGEMENT_PRICE_STEP'],0)
        f.emit('Close TP2 here',3,reply_to_message_id=1)
        self.assertFalse(f.n.positions)

    def test_proven_lost_management_ack_continues_and_never_resends(self):
        f=self.f;self.open_pair();f.behavior='lost'
        self.tp1()
        self.assertFalse(f.c.engine.read()['halted'])
        sends=len(f.calls);f.c.status('CONNECTED_IDLE')
        self.assertEqual(len(f.calls),sends)

    def test_around_entry_waits_closes_then_allows_consecutive_entry(self):
        f=self.f;self.open_pair(entry=4126.326)
        f.m.raw.bid=4126.9;f.m.raw.ask=4127.1
        f.emit('Close around entry',2)
        self.assertEqual(len(f.n.positions),2)
        f.m.raw.bid=4125.9;f.m.raw.ask=4126.1
        f.n.clock.sleep(1);f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        f.c.status('CONNECTED_IDLE')
        self.assertFalse(f.n.positions)
        self.open_pair(3)
        self.assertFalse(f.c.engine.read()['halted'])
