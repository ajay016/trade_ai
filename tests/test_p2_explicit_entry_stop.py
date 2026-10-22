"""Provider claims versus explicit commands, with complete fake-controller sequences."""
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase

import test_p2_entry_linking as fixtures
from trading_app.p2.demo.management_execution import read
from trading_app.p2.signals.management import interpret
from trading_app.p2.signals.workflow import understand
from trading_app.p2.schemas import MessageEventKind


class ExplicitEntryStopTests(TestCase):
    def setUp(self):
        self.h = fixtures.EntryLinkingTests()
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.f = self.h.f

    def open(self, mid=1, side='SELL'):
        self.f.emit('OPEN GOLD ' + ('SELLS' if side == 'SELL' else 'BUYS'), mid)
        self.h.details(mid + 1, side=side)

    def favorable(self, side='SELL'):
        self.f.m.raw.bid = 2997 if side == 'SELL' else 3004
        self.f.m.raw.ask = self.f.m.raw.bid + .2

    def test_tp1_claim_and_explicit_stop_protect_both_open_allocations(self):
        for side in ('BUY', 'SELL'):
            with self.subTest(side=side):
                self.open(1 if side == 'BUY' else 10, side)
                self.favorable(side)
                mid = 3 if side == 'BUY' else 12
                e = self.f.emit('TP 1 hit\n+ 40 pips profit\nMove sl to entry', mid,
                                reply_to_message_id=mid - 1)
                self.assertEqual(len(self.f.n.positions), 2)
                self.assertTrue(all(p.sl == p.price_open for p in self.f.n.positions))
                for op in interpret(e, 'fxtradingvision_vip')['operations']:
                    self.assertFalse(op.get('requires_confirmed_tp1_close'))
                moves = [o for o in understand(e, 'fxtradingvision_vip').operations if o.action == 'MOVE_SL_TO_ENTRY']
                self.assertEqual([(o.allocation, o.condition) for o in moves], [('OPEN', None)])
                self.f.emit('Close this here', mid + 1, reply_to_message_id=mid - 1)
                self.assertFalse(self.f.n.positions)
                self.assertFalse(self.f.c.engine.read()['halted'])

    def test_claim_alone_does_not_close_or_move_any_stop(self):
        self.open(); before = self.h.protection(); calls = len(self.f.calls)
        self.favorable()
        self.f.emit('TP 1 hit\n+ 40 pips profit', 3, reply_to_message_id=2)
        self.assertEqual(self.h.protection(), before)
        self.assertEqual(len(self.f.calls), calls)

    def test_reply_to_older_details_amends_only_older_group(self):
        self.open(); older = [p.identifier for p in self.f.n.positions]
        self.open(4); newer = self.h.protection()
        self.favorable()
        self.f.emit('TP 1 hit\nMove sl to entry', 6, reply_to_message_id=2)
        for p in self.f.n.positions:
            self.assertEqual(p.sl, p.price_open if p.identifier in older else newer[p.identifier][0])
        self.f.emit('Close TP1 here', 7, reply_to_message_id=2)
        self.f.emit('Close TP2 here', 8, reply_to_message_id=2)
        self.assertEqual([p.identifier for p in self.f.n.positions], [k for k in newer if k not in older])
        self.assertFalse(self.f.c.engine.read()['halted'])

    def test_unscoped_instruction_only_latest_open_group(self):
        self.open(); older = self.h.protection()
        self.open(4); self.favorable()
        self.f.emit('TP 1 hit\nMove sl to entry', 6)
        for p in self.f.n.positions:
            self.assertEqual(p.sl, older[p.identifier][0] if p.identifier in older else p.price_open)

    def test_missing_reply_does_not_guess_surviving_group(self):
        self.open(); before = self.h.protection(); self.favorable()
        self.f.emit('Close at entry', 3, reply_to_message_id=999)
        self.f.emit('TP 1 hit\nMove sl to entry', 4, reply_to_message_id=999)
        self.assertEqual(self.h.protection(), before)
        for event in read(self.f.b)['events'].values():
            for op in event.get('plan', {}).get('operations', []):
                if op['reason'] == 'UNRESOLVED_SOURCE_REFERENCE':
                    self.assertEqual(op['source_reason'], 'REPLY_UNAVAILABLE')
        self.assertFalse(self.f.c.engine.read()['halted'])

    def test_rejected_new_entry_does_not_redirect_stop(self):
        self.open(); self.open(4); before = self.h.protection()
        self.f.emit('OPEN GOLD SELLS', 6)
        self.assertEqual(self.f.decision(6)['outcome'], 'P2_GROUP_COUNT_LIMIT')
        self.h.details(7); self.favorable()
        self.f.emit('TP 1 hit\nMove sl to entry', 8)
        self.assertEqual(self.h.protection(), before)
        self.assertTrue(any(op.get('source_reason') == 'LATEST_ENTRY_NOT_OPEN_OR_OWNED'
                            for e in read(self.f.b)['events'].values()
                            for op in e.get('plan', {}).get('operations', [])))

    def test_duplicate_and_restart_never_resend_old_instruction(self):
        self.open(); self.favorable()
        e = self.f.emit('TP 1 hit\nMove sl to entry', 3, reply_to_message_id=2)
        before = len(self.f.calls)
        self.f.c.persist([e]); self.f.c = self.f.f.make_controller()
        self.f.c.persist([e]); self.f.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.calls), before)
        self.f.emit('Close TP1 here', 4, reply_to_message_id=2)
        self.f.emit('Close TP2 here', 5, reply_to_message_id=2)
        self.open(6)
        self.assertEqual(len(self.f.n.positions), 2)
        self.assertFalse(self.f.c.engine.read()['halted'])

    def test_changed_reply_source_never_falls_back(self):
        self.open(); self.favorable()
        old = self.f.emit('TP 1 hit', 3, reply_to_message_id=2)
        self.f.c.persist([replace(old, text='Ignore that', kind=MessageEventKind.EDIT,
                                 edited_at=self.f.n.clock.now())])
        before = self.h.protection()
        self.f.emit('Move SL to entry', 4, reply_to_message_id=3)
        self.assertEqual(self.h.protection(), before)

    def test_rejected_compound_close_cannot_unlock_runner_stop(self):
        self.open(); self.favorable(); before = self.h.protection()
        check = self.f.m.order_check
        self.f.m.order_check = lambda r: SimpleNamespace(retcode=10016) if 'position' in r else check(r)
        self.f.emit('Close TP1 here\nMove SL to entry', 3, reply_to_message_id=2)
        self.assertEqual(self.h.protection(), before)
        self.assertTrue(any('WAITING_CONFIRMED_TP1_CLOSE' in e.get('outcomes', [])
                            for e in read(self.f.b)['events'].values()))
        self.assertFalse(self.f.c.engine.read()['halted'])
        self.f.m.order_check = check
        self.f.emit('Close TP1 here\nMove SL to entry', 4, reply_to_message_id=2)
        self.assertEqual(len(self.f.n.positions), 1)
        self.assertEqual(self.f.n.positions[0].sl, self.f.n.positions[0].price_open)
