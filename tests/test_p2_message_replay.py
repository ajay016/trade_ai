"""Channel wording through the account session, with a temporary journal and fake MT5."""
import unittest
from unittest.mock import patch

import test_p2_account_messages as accounts
import test_p2_group_capacity_deleted as capacity
import test_p2_trade_group_mode as groups
from test_p2_fallback_route import PROVIDER, event
from trading_app.p2.signals.fallback import agreed_intent, route
from trading_app.p2.signals.workflow import understand


SMALL_LOSS = "Nope… weak reaction.\n\nClose gold sells with small loss.\n\nI don’t like it."
PROTECT = ("Running + 30 pips profit!\n\nTake some profits here.\n\n"
           "Move SL back to entry.\n\nRide it out risk free.")
AROUND = "Close around entry\n\nWait for my sign"
EXTRA = "Close extra gold sell here\n\n+ 100 pips profit"
SHARED = "Open extra gold sells\n\nKeep all sl at 3591 so it’s risk free"
DISCLAIMER = "Trade accordingly and only trade with money you can afford to LOSE"


class Replay(unittest.TestCase):
    def account(self):
        account = accounts.AccountMessageTests()
        account.setUp()
        self.addCleanup(account.doCleanups)
        return account

    def report(self, a):
        return a.client.acknowledge.call_args.args[1]['decision']

    def test_no_network_round_trip_for_reviewed_forms(self):
        for text in (SMALL_LOSS, PROTECT, AROUND, EXTRA, SHARED, 'Move SL back to entry\n\nRide it out risk free',
                     'Close the extra gold sell here\n+ 60 pips', 'Close extra gold sells here.\n+ 140 pips profit.',
                     'OPEN ONE MORE GOLD SELL HERE AT 3592'):
            with self.subTest(text=text):
                self.assertEqual(route(event(text), PROVIDER), 'local_parser')
                self.assertEqual(understand(event(text), PROVIDER).status, 'INTERPRETED')
                for bad in ('Do not ' + text, text + '\nOnly if price clears 3600', 'Wait until tomorrow\n' + text):
                    self.assertFalse(understand(event(bad), PROVIDER).operations, bad)

    def test_emphasis_on_new_entry_is_one_call_and_never_a_standalone_signal(self):
        text = "OPEN NEW GOLD SELLS\n\nLETS FIRE AGAIN"
        a = self.account()
        for call, note in (("OPEN NEW GOLD SELLS", "LETS FIRE AGAIN"),
                           ("OPEN NEW GOLD BUYS", "Let’s fire again!"),
                           ("OPEN EXTRA GOLD BUYS", "FIRE")):
            msg = event(call + "\n\n" + note)
            self.assertEqual(route(msg, PROVIDER), 'local_parser')
            self.assertEqual(understand(msg, PROVIDER).operations, understand(event(call), PROVIDER).operations)
        for invalid in ("LETS FIRE AGAIN", "Don't " + text, text + " IF WE DROP",
                        text + "\nWait for confirmation", "OPEN NEW GOLD SELLS IF READY\nFIRE"):
            self.assertFalse(understand(event(invalid), PROVIDER).operations, invalid)
        a.send(text, 1)
        self.assertEqual(self.report(a)['outcome'], 'PROVISIONAL_OPEN_PAIR')
        self.assertEqual(len(a.f.n.positions), 2)
        original = [p.identifier for p in a.f.n.positions]
        from trading_app.p2.demo.account_messages import process_once
        process_once(a.session, a.client)
        self.assertEqual([p.identifier for p in a.f.n.positions], original)

    def test_details_then_another_open_and_two_scoped_exits(self):
        from trading_app.p2.demo.account_messages import process_once
        a = self.account()
        a.f.m.raw.bid, a.f.m.raw.ask = 3610, 3610.2
        a.send('OPEN NEW GOLD SELLS', 1)
        a.send('NEW TRADE IDEA\n\nXAUUSD SELL 3610\n\nTP 1 3605\nTP 2 3604\nTP 3 3590'
               '\n\nSL @ 3628\n\n' + DISCLAIMER + '.', 2)
        self.assertEqual(self.report(a)['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        first = [p.identifier for p in a.f.n.positions]
        self.assertEqual(len(first), 2)
        a.f.clock.sleep(6)
        a.send('OPEN NEW GOLD SELLS\n\nLETS FIRE AGAIN', 3)
        self.assertEqual(len(a.f.n.positions), 4)
        process_once(a.session, a.client)
        self.assertEqual(len(a.f.n.positions), 4)
        a.f.m.raw.bid, a.f.m.raw.ask = 3608, 3608.2
        a.send('Close + 10 pips profit', 4, 3)
        self.assertEqual([p.identifier for p in a.f.n.positions], first)
        a.send(SMALL_LOSS, 5, 2)
        self.assertFalse(a.f.n.positions)

    def test_small_loss_reply_is_scoped_and_never_falls_back_to_survivor(self):
        a = self.account()
        a.send('OPEN GOLD SELLS', 1)
        original = list(a.f.n.positions)
        a.send('OPEN GOLD SELLS', 2)
        self.assertEqual(len(a.f.n.positions), 4)
        a.send(SMALL_LOSS, 3, 99)
        self.assertEqual(len(a.f.n.positions), 4)
        a.send(SMALL_LOSS, 4, 2)
        self.assertEqual(a.f.n.positions, original, self.report(a))
        a.send(SMALL_LOSS, 5, 2)
        self.assertEqual(a.f.n.positions, original)

    def test_take_some_preserves_legs_and_moves_stop_without_guessing_volume(self):
        a = self.account()
        a.f.m.raw.bid, a.f.m.raw.ask = 3592, 3592.2
        a.send('NEW TRADE IDEA\n\nXAUUSD BUY 3592\n\nTP 1 3597\nTP 2 3598\nTP 3 3610\n\nSL @ 3580\n\n' + DISCLAIMER, 1)
        self.assertEqual(len(a.f.n.positions), 2, self.report(a))
        original = [(p.identifier, p.volume, p.tp) for p in a.f.n.positions]
        a.f.clock.sleep(236)
        a.f.m.raw.bid, a.f.m.raw.ask = 3595, 3595.2
        a.send(PROTECT, 2)
        self.assertEqual([(p.identifier, p.volume, p.tp) for p in a.f.n.positions], original)
        self.assertTrue(all(p.sl == p.price_open for p in a.f.n.positions), self.report(a))
        self.assertIn('PARTIAL_VOLUME_UNSPECIFIED', self.report(a)['management'])
        a.send('TP 1 & 2 are both hit ✅\n\n+ 110 pips profit secured🔥🔥🔥\n\nMove your SL back to entry.', 3, 1)
        self.assertIn('ALREADY_PROTECTED', self.report(a)['management'])

    def test_conditional_close_waits_for_entry(self):
        a = self.account()
        a.send('OPEN GOLD SELLS', 1)
        a.f.m.raw.bid, a.f.m.raw.ask = 3001, 3001.2
        a.send(AROUND, 2)
        self.assertEqual(self.report(a)['outcome'], 'MANAGEMENT_WAITING_PRICE')
        self.assertEqual(len(a.f.n.positions), 2)
        a.f.m.raw.bid, a.f.m.raw.ask = 2999, 2999.2
        from trading_app.p2.demo.workflow_execution import poll_conditions
        poll_conditions(a.session.controller)
        self.assertFalse(a.f.n.positions)

    def test_all_gold_stops_protects_both_owned_groups_and_preserves_other_account(self):
        a = self.account()
        b = self.account()
        a.send('OPEN GOLD BUYS', 1)
        a.send('OPEN GOLD BUYS', 2)
        b.send('OPEN GOLD BUYS', 1)
        before = [p.sl for p in b.f.n.positions]
        a.f.m.raw.bid, a.f.m.raw.ask = 3002, 3002.2
        a.send('Move all gold sl back to entry\n\nRide it out risk free', 3)
        self.assertEqual(len(a.f.n.positions), 4)
        self.assertTrue(all(p.sl == p.price_open for p in a.f.n.positions), self.report(a))
        self.assertEqual([p.sl for p in b.f.n.positions], before)

    def test_singular_extra_cannot_close_base_or_another_extra(self):
        demo = capacity.CapacityDeletedTests()
        demo.setUp()
        self.addCleanup(demo.doCleanups)
        demo.enable()
        f = demo.f
        f.emit('OPEN GOLD SELLS', 1)
        f.emit(EXTRA, 2)
        self.assertEqual(len(f.n.positions), 2)
        f.emit('OPEN EXTRA GOLD SELLS', 3, reply_to_message_id=1)
        self.assertEqual(len(f.n.positions), 4, f.decision(3))
        f.emit('OPEN GOLD SELLS', 4)
        prior = list(f.n.positions)
        self.assertEqual(len(prior), 6, f.decision(4))
        f.emit('OPEN ONE MORE GOLD SELL HERE AT 3000', 5, reply_to_message_id=4)
        self.assertEqual(len(f.n.positions), 8, f.decision(5))
        f.emit(EXTRA, 6)
        self.assertEqual(f.n.positions, prior, f.decision(6))
        f.emit(EXTRA, 7)
        self.assertEqual(f.n.positions, prior)

    def test_shared_stop_has_to_protect_parent_and_new_legs(self):
        a = self.account()
        a.f.m.raw.bid, a.f.m.raw.ask = 3591, 3591.2
        a.send('OPEN GOLD SELLS', 1)
        a.f.m.raw.bid, a.f.m.raw.ask = 3590, 3590.2
        a.send(SHARED, 2)
        self.assertEqual(len(a.f.n.positions), 4, self.report(a))
        self.assertTrue(all(p.sl == 3591 for p in a.f.n.positions))

    def test_missing_or_unusable_shared_protection_never_opens_an_extra(self):
        a = self.account()
        a.send(SHARED, 1)
        self.assertFalse(a.f.n.positions)
        a.send('OPEN GOLD SELLS', 2)
        a.send(SHARED.replace('3591', '2999'), 3, 2)
        self.assertEqual(len(a.f.n.positions), 2, self.report(a))

    def test_no_invented_risk_or_fallback_to_previous_trade(self):
        a = self.account()
        a.send('OPEN GOLD BUYS', 1)
        before = [(p.identifier, p.sl) for p in a.f.n.positions]
        a.send('open extra gold buys\n\nLess risk only 40 pips fromm here', 2)
        self.assertEqual(self.report(a)['outcome'], 'P2_ENTRY_RISK_REDUCTION_UNSPECIFIED')
        a.send('Move sl to 2998', 3)
        self.assertEqual([(p.identifier, p.sl) for p in a.f.n.positions], before)
        self.assertIn('UNRESOLVED_SOURCE_REFERENCE', self.report(a)['management'])
        a.send('Sell trade activated ✅', 4)
        self.assertEqual(self.report(a)['outcome'], 'MANAGEMENT_CONTEXT_ONLY')
        self.assertEqual([(p.identifier, p.sl) for p in a.f.n.positions], before)

    def test_fallback_two_verified_clauses_and_expiry(self):
        from test_p2_fallback_demo import proposal
        from trading_app.p2.demo.account_messages import process_once
        text = 'Running + 25 pips profit!\nShift your stop back to entry.\nRide it out risk free.'
        _, stop, hold = text.splitlines()
        self.assertEqual(route(event(text), PROVIDER), 'candidate')
        def clause(action, evidence):
            return proposal(evidence, action=action, side='unspecified', scope='trade_group')['actions'][0]
        actions = [clause('move_sl_to_entry', stop), clause('hold', hold)]
        result = dict(outcome='proposal', actions=actions)
        self.assertIsNotNone(agreed_intent(text, result))
        for extra in ('Do not ', 'If it reaches 3010\n', 'Sell gold\n'):
            self.assertIsNone(agreed_intent(extra + text, result))
        for change in (dict(scope='all_gold'), dict(evidence='entry'), dict(side='buy'),
                       dict(condition='on breakout'), dict(action='close'), dict(allocation='tp2')):
            self.assertIsNone(agreed_intent(text, dict(result, actions=[dict(actions[0], **change), actions[1]])))
        self.assertIsNone(agreed_intent(text, dict(result, actions=actions[::-1])))
        a = self.account()
        a.send('OPEN GOLD BUYS', 1)
        a.f.m.raw.bid, a.f.m.raw.ask = 3002, 3002.2
        a.client.claim.return_value = dict(a.job(text, 2), fallback_proposal=result)
        a.f.clock.sleep(11)
        process_once(a.session, a.client)
        self.assertFalse(a.f.calls)
        a.client.claim.return_value = dict(a.job(text, 3), fallback_proposal=result)
        process_once(a.session, a.client)
        self.assertEqual(len(a.f.n.positions), 2)
        self.assertTrue(all(p.sl == p.price_open for p in a.f.n.positions), self.report(a))
        self.assertIn('HOLD_RECORDED', self.report(a)['management'])

    def test_missing_position_requires_exact_terminal_evidence(self):
        from unittest.mock import Mock
        from trading_app.p2.demo import management_execution as native
        broker = Mock()
        proof = dict(status='CLOSED', history_verified=True, client_key='first', position_id=5)
        with patch.object(native, '_prepare', side_effect=ValueError('P2_MANAGEMENT_POSITION_NOT_OPEN')):
            for change in (dict(status='UNKNOWN'), dict(history_verified=False),
                           dict(position_id=6), dict(client_key='other')):
                broker.evidence.return_value = dict(proof, **change)
                with self.assertRaisesRegex(ValueError, '^P2_MANAGEMENT_POSITION_NOT_OPEN$'):
                    native.prepare(broker, dict(client_key='first'), dict(expected_position=dict(position_id=5)), 'x', None)

    def test_protection_details_survive_tp_while_preparing(self):
        g = groups.GroupExecutionTests()
        g.setup_account('0.01')
        self.addCleanup(g.doCleanups)
        a = g.a
        a.f.m.raw.bid, a.f.m.raw.ask = 3595, 3595.2
        first, last = g.open_short_call('OPEN NEW GOLD BUYS')
        a.f.clock.sleep(15)
        a.f.m.raw.bid, a.f.m.raw.ask = 3596, 3596.2
        from trading_app.p2.demo import management_execution as native
        real = native.owned_position
        def tp_between_reads(broker, request, evidence):
            if first in a.f.n.positions and request['allocation'] == 1:
                a.f.n.close(a.f.n.positions.index(first), 1)
                a.f.n.deals[-1].reason = getattr(a.f.m, 'DEAL_REASON_TP', 5)
            return real(broker, request, evidence)
        with patch.object(native, 'owned_position', side_effect=tp_between_reads):
            a.send('NEW TRADE IDEA\n\nXAUUSD BUY 3595\n\nTP 1 3599\nTP 2 3600\nTP 3 3610\n\nSL @ 3590\n\n' + DISCLAIMER, 2)
        self.assertEqual(a.f.n.positions, [last], self.report(a))
        self.assertEqual(last.tp, 3610, self.report(a))
        self.assertIn('TP1_PROTECTION_ALREADY_CLOSED', self.report(a)['management'])
        self.assertIn('TP3_PROTECTION_CONFIRMED', self.report(a)['management'])
