"""Full close-before-entry lifecycle through the real controller, fake MT5 only."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
import test_p2_concurrent_groups as fixtures


class DependencyTests(TestCase):
    def setUp(self):
        self.f=fixtures.ConcurrentTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.b=self.f.b;self.native=self.f.f.f.f

    def close(self, text='Close gold buys then opening gold sells now', reply=2):
        return self.f.update(text,8,reply)

    def entry(self, mid=10):
        return self.f.enter(mid,text='SELL GOLD @ 3000-3002\nSL: 3010\nTP1: 2990\nTP2: 2980')

    def test_close_confirmed_before_new_entry(self):
        original=self.native.m.order_send;trace=[]
        def send(request):
            trace.append(('CLOSE' if 'position' in request else 'ENTRY',len(self.native.positions)))
            return original(request)
        self.native.m.order_send=send
        self.close();self.assertEqual(self.native.positions,[])
        e=self.entry();self.assertEqual(len(self.native.positions),2)
        self.assertEqual([x[0] for x in trace],['CLOSE','CLOSE','ENTRY','ENTRY'])
        self.assertEqual(trace[2][1],0)
        self.c.persist([e]);self.assertEqual(len(trace),4)

    def test_rejected_close_blocks_new_entry_without_halting(self):
        with patch.object(self.b,'manage',return_value='P2_MANAGEMENT_PREFLIGHT_REJECTED'):
            self.close()
        e=self.entry();self.assertEqual(len(self.native.sends),2)
        self.assertIn('P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED',self.c.execution_reasons)
        self.assertFalse(self.c.engine.read()['halted'])
        self.c.persist([e]);self.assertEqual(len(self.native.sends),2)

    def test_failed_replacement_does_not_poison_later_independent_entry(self):
        with patch.object(self.b,'manage',return_value='P2_MANAGEMENT_PREFLIGHT_REJECTED'):
            self.close()
        self.entry();self.assertEqual(len(self.native.sends),2)
        self.entry(11);self.assertEqual(len(self.native.sends),4)

    def test_partial_close_does_not_allow_replacement(self):
        original=self.native.m.order_send;closed=0
        def send(request):
            nonlocal closed
            if 'position' in request:
                closed+=1
                if closed==2:
                    from types import SimpleNamespace
                    return SimpleNamespace(retcode=10016)
            return original(request)
        self.native.m.order_send=send
        self.close();self.entry()
        self.assertEqual(len(self.native.sends),2)
        self.assertEqual(len(self.native.positions),1)

    def test_lost_close_response_never_opens_or_resends(self):
        self.f.f.behavior='lost_unconfirmed';self.close();self.entry()
        self.assertEqual(len(self.native.sends),2)
        self.assertTrue(self.c.engine.read()['halted'])

    def test_lost_close_ack_with_verified_history_allows_next_entry(self):
        self.f.f.behavior='lost';self.close();self.entry()
        self.assertEqual(len(self.native.sends),4)
        self.assertEqual(len(self.f.f.calls),2)  # Each old allocation closed once.
        self.assertFalse(self.c.engine.read()['halted'])

    def test_unresolved_reference_blocks_replacement(self):
        self.close(reply=999);self.entry()
        self.assertEqual(len(self.native.sends),2)

    def test_entry_dependency_skips_replay_when_no_recent_close_exists(self):
        from trading_app.p2.demo.entry_dependencies import check
        row = next(iter(self.c.journal.rows.values()))
        with patch('trading_app.p2.demo.entry_dependencies.context', side_effect=AssertionError):
            check(self.c, row)

    def test_plain_new_signal_still_overlaps(self):
        self.entry();self.assertEqual(len(self.native.positions),4)

    def test_already_closed_allocation_does_not_block_next_signal(self):
        self.native.close(0,1);self.native.close(0,1)
        self.close();self.entry()
        self.assertEqual(len(self.native.sends),4)

    def test_tp1_partial_exit_does_not_imply_close_all(self):
        self.f.update('Close TP1 here',8,2);self.entry()
        self.assertEqual(len(self.native.positions),3)

    def test_restart_never_replays_old_close_or_entry(self):
        close=self.close();entry=self.entry()
        self.c=self.f.f.f.make_controller()
        self.c.persist([close,entry])
        self.assertEqual(len(self.native.sends),4)

    def compound(self, prefix='Close gold buys then'):
        envelope=fixtures.envelope
        self.f.quote()
        e=replace(self.f.f.f.event(10),text=prefix+'\n'+envelope(
            'SELL GOLD @ 3000-3002\nSL: 3010\nTP1: 2990\nTP2: 2980'),reply_to_message_id=2)
        self.c.persist([e]);return e

    def test_same_message_close_then_complete_entry(self):
        e=self.compound()
        self.assertEqual(len(self.native.positions),2)
        self.assertTrue(all(p.type==1 for p in self.native.positions))
        self.assertEqual(len(self.native.sends),4)
        self.c.persist([e]);self.assertEqual(len(self.native.sends),4)

    def test_same_message_failed_close_never_opens(self):
        with patch.object(self.b,'manage',return_value='P2_MANAGEMENT_PREFLIGHT_REJECTED'):
            self.compound()
        self.assertEqual(len(self.native.sends),2)

    def test_compound_without_management_permission_never_opens(self):
        self.b.management_enabled=False;self.compound()
        self.assertEqual(len(self.native.sends),2)

    def test_negated_close_prefix_cannot_leave_entry_executable(self):
        self.compound('Do not close gold buys then')
        self.assertEqual(len(self.native.sends),2)
        self.assertEqual(len(self.native.positions),2)

    def test_backfilled_close_does_not_create_live_dependency(self):
        from trading_app.p2.schemas import CaptureMode
        e=replace(self.f.f.f.event(8),text='Close gold buys',reply_to_message_id=2,capture_mode=CaptureMode.BACKFILL)
        self.c.persist([e]);self.entry()
        self.assertEqual(len(self.native.positions),4)

    def test_identical_edit_keeps_confirmed_close_valid(self):
        from trading_app.p2.schemas import MessageEventKind
        e=self.close()
        self.c.persist([replace(e,kind=MessageEventKind.EDIT,edited_at=e.published_at)])
        self.entry();self.assertEqual(len(self.native.sends),4)
