from unittest.mock import patch
from unittest import TestCase

import test_p2_provisional as provisional
import test_p2_product_pending_sequences as pending
from trading_app.p2.signals.workflow import understand
from trading_app.p2.demo.account_messages import recorded_decision


class DecemberManagementTests(TestCase):
    def setUp(self):
        self.f = provisional.ProvisionalTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def test_unthreaded_close_and_countertrade(self):
        f = self.f
        f.emit('OPEN GOLD SELLS', 1)
        previous = {p.identifier for p in f.n.positions}
        self.assertEqual(len(previous), 2)
        f.emit('CLOSE WITH LOSS\nOPEN GOLD BUYS\nDOUBLE LOT', 2)
        self.assertEqual(len(f.n.sends), 4, f.decision(2))
        self.assertEqual(len(f.n.positions), 2)
        self.assertTrue(previous.isdisjoint(p.identifier for p in f.n.positions))
        self.assertTrue(all(p.type == f.m.ORDER_TYPE_BUY for p in f.n.positions))
        e = f.emit("CLOSE NOW\nDON’T WANNA RISK", 3)
        self.assertFalse(f.n.positions, f.decision(3))
        detail = recorded_decision(f.c, e)['management']
        self.assertIn('GROUP_2_TP1_CLOSE_CONFIRMED', detail)
        self.assertIn('GROUP_2_TP2_CLOSE_CONFIRMED', detail)

    def test_december_extra_calls_use_the_normal_linked_group(self):
        f = self.f
        f.emit('OPEN NEW GOLD SELLS HERE', 1)
        f.emit('OPE. EXTRA GOLD SELLS', 2)
        self.assertEqual(len(f.n.positions), 4, f.decision(2))

    def test_colloquial_extra_sell(self):
        f = self.f
        f.emit('OPEN GOLD SELLS', 1)
        f.emit('IF YOU HAVE BALLS\n\nOPEN MORE GOLD SELLS', 2)
        self.assertEqual(len(f.n.positions), 4, f.decision(2))

    def test_december_basket_stop_before_extra_sell(self):
        f = self.f
        f.m.raw.bid, f.m.raw.ask = 3808, 3808.2
        f.emit('OPEN GOLD SELLS', 1)
        parent = list(f.n.positions)
        f.m.raw.bid, f.m.raw.ask = 3805, 3805.2
        f.emit('MOVE ALL GOLD SL TO 3806\n\nONE LAST TIME\n\n& OPEN EXTRA GOLD SELLS HERE:', 2)
        self.assertEqual([p.sl for p in parent], [3806, 3806])
        self.assertEqual(len(f.n.positions), 4, f.decision(2))

    def test_short_basket_form_and_negative_controls(self):
        provider = 'fxtradingvision_vip'
        body = 'Move all sl to 3788\n\n& OPEN EXTRA SELLS'
        intent = understand(self.f.event(body, 1), provider)
        self.assertEqual([(o.action, o.scope, o.price, o.side) for o in intent.operations],
                         [('AMEND_SL', 'BASKET', '3788', None), ('ADD', 'NONE', None, 'SELL')])
        for text in (body + '\nif resistance holds', 'Do not ' + body,
                     'If you have balls\nDo not open more gold sells', 'OPE. EXTRA GOLD SELLS IF IT BREAKS'):
            self.assertFalse(understand(self.f.event(text, 2), provider).operations, text)

    def test_unconfirmed_close_blocks_countertrade(self):
        f = self.f
        f.emit('OPEN GOLD SELLS', 1)
        f.behavior = 'reject'
        f.emit('CLOSE WITH LOSS\nOPEN GOLD BUYS\nDOUBLE LOT', 2)
        self.assertEqual(len(f.n.sends), 2)
        self.assertTrue(all(p.type == f.m.ORDER_TYPE_SELL for p in f.n.positions))

    def test_countertrade_after_verified_prior_closure(self):
        f = self.f
        f.emit('OPEN GOLD SELLS', 1)
        f.emit('Close now', 2, reply_to_message_id=1)
        self.assertFalse(f.n.positions)
        f.emit('CLOSE WITH LOSS\nOPEN GOLD BUYS\nDOUBLE LOT', 3)
        self.assertEqual(len(f.n.positions), 2, f.decision(3))
        self.assertTrue(all(p.type == f.m.ORDER_TYPE_BUY for p in f.n.positions))

    def test_stop_reports_and_qualifiers(self):
        f = self.f
        f.emit('OPEN GOLD BUYS', 1)
        f.emit('Move SL to 2996 to be safe from any spread wicks.', 2)
        self.assertEqual([p.sl for p in f.n.positions], [2996, 2996])
        f.emit('Move SL to 2997 as we opened a counter trade.\nBe ready for the jackpot! ☕️\nRemember yesterday… let’s do the same baby.', 3)
        self.assertEqual([p.sl for p in f.n.positions], [2997, 2997])
        f.m.raw.bid, f.m.raw.ask = 3004, 3004.2
        f.emit('TP 1 ISHIT hit ✅\n+ 40 pips profit secured 🔥🔥🔥\nMove your SL back to entry.', 4)
        self.assertEqual(len(f.n.positions), 2)
        self.assertTrue(all(p.sl == p.price_open for p in f.n.positions))
        for clause in ("Don't close now\nDon’t wanna risk", 'Close with loss if it falls\nOpen gold buys'):
            self.assertEqual(understand(f.event(clause, 5), 'fxtradingvision_vip').status, 'UNSUPPORTED')

    def test_unique_unthreaded_limit_cancel(self):
        f = pending.ProductPendingSequences()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.send(f.idea(), 1)
        f.send('Close sell limit', 2)
        self.assertEqual(len(f.pending.pending), 2)
        f.send('Close buy limit', 3, 999)
        self.assertEqual(len(f.pending.pending), 2)
        f.send('Close buy limit', 4)
        self.assertFalse(f.pending.pending, f.f.decision(4))

    def test_partial_limit_fill_keeps_position_and_cancels_rest(self):
        f = pending.ProductPendingSequences()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.send(f.idea(), 1)
        other = f.pending.pending.pop()
        f.f.m.raw.bid, f.f.m.raw.ask = 2999.7, 2999.9
        f.pending.tick()
        f.pending.pending.append(other)
        f.f.m.raw.bid, f.f.m.raw.ask = 3001, 3001.2
        f.send('Close buy limit', 2)
        self.assertFalse(f.pending.pending, f.f.decision(2))
        self.assertEqual(len(f.f.n.positions), 1)

    def test_unthreaded_limit_cancel_refuses_two_eligible_groups(self):
        from copy import deepcopy
        from trading_app.p2.demo.pending_replacement import cancel_target
        from trading_app.p2.shadow.inputs import fingerprint
        f = pending.ProductPendingSequences()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.send(f.idea(), 1)
        source = next(iter(f.c.journal.rows.values()))
        second = deepcopy(source)
        second.update(key=source['key'].rsplit(':', 1)[0]+':2', revision='b'*64)
        second['observation']['message_id'] = 2
        state = f.c.engine.read()
        state['signals'][fingerprint(second['key'])] = deepcopy(state['signals'][fingerprint(source['key'])])
        cancel = deepcopy(source)
        cancel['observation']['message_id'] = 3
        with patch.dict(f.c.journal.rows, {second['revision']:second}), patch.object(f.c.engine, 'read', return_value=state):
            with self.assertRaisesRegex(ValueError, 'TARGET_AMBIGUOUS'):
                cancel_target(f.c, cancel, {'side':'BUY'})
            self.assertEqual(cancel_target(f.c, cancel, {'side':'BUY', 'reply_target_key':second['key']}), second['key'])

    def test_only_known_unsent_stop_retries_on_heartbeat(self):
        from trading_app.p2.demo.management_execution import ManagementPreflightRejected, read
        from trading_app.p2.demo.workflow_execution import poll_conditions
        f = self.f
        f.emit('OPEN GOLD BUYS', 1)
        manage = f.b.manage
        def stale_second(request, operation, key, deadline):
            if request['allocation'] == 2:
                raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE')
            return manage(request, operation, key, deadline)
        with patch.object(f.b, 'manage', side_effect=stale_second):
            f.emit('Move SL to 2997 to be safe from any spread wicks.', 2)
        saved, = read(f.b)['events'].values()
        self.assertCountEqual(saved['target_outcomes'].values(), ['CONFIRMED', 'P2_MANAGEMENT_WAITING_QUOTE'])
        poll_conditions(f.c)
        self.assertEqual([p.sl for p in f.n.positions], [2997, 2997])
        self.assertEqual(len(f.calls), 2)
