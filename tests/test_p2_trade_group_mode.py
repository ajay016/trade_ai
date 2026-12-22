from dataclasses import replace
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo
import test_p2_account_messages as fixtures
from trading_app.p2.demo.group_sizing import volumes
from trading_app.p2.demo.management_execution import protect_runner


class GroupLayoutTests(TestCase):
    def test_volume_budget_and_remainder_order(self):
        for base,expected in [('0.01',{1:'0.01',3:'0.01'}), ('0.02',{1:'0.02',2:'0.01',3:'0.01'}),
                              ('0.04',{1:'0.03',2:'0.03',3:'0.02'}), ('0.05',{1:'0.04',2:'0.03',3:'0.03'})]:
            split = volumes(Decimal(base), 3, '0.01', '0.01')
            self.assertEqual(split, {k:Decimal(v) for k,v in expected.items()})
            self.assertEqual(sum(split.values()), 2 * Decimal(base))


class GroupExecutionTests(TestCase):
    def setup_account(self, lot, environment='demo'):
        proposed = test_p2_demo.proposed
        def config(*args):
            return replace(proposed(*args), lots_per_allocation=lot, max_combined_risk_usd='150')
        with patch.object(test_p2_demo, 'proposed', side_effect=config):
            self.a = fixtures.AccountMessageTests()
            self.a.environment = environment
            self.a.setUp()
        self.addCleanup(self.a.doCleanups)
        self.broker = self.a.f.b
        self.broker.trades_per_group = 3
        self.controller = self.a.session.controller
        self.a.f.m.account.margin_free = 1500
        self.a.f.m.order_calc_profit = lambda side,symbol,volume,start,stop: -abs(stop-start)*100*volume

    def open_short_call(self, text):
        self.a.send(text, 1)
        return sorted(self.a.f.n.positions, key=lambda p:p.tp, reverse='SELL' in text)

    def test_three_buys_details_and_protect_both_runners(self):
        self.setup_account('0.05')
        positions = self.open_short_call('OPEN GOLD BUYS')
        self.assertEqual([p.volume for p in positions], [0.04,0.03,0.03], self.controller.last_message_decision)
        self.assertEqual([p.tp-p.price_open for p in positions], [2.5,3.5,20])
        self.broker.trades_per_group = 2
        self.a.send('NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2998\nTrade accordingly and only trade with money you can afford to LOSE', 2, 1)
        self.assertEqual([p.tp for p in positions], [3010,3010,3020], self.controller.last_message_decision)
        self.a.f.m.raw.bid, self.a.f.m.raw.ask = 3007,3007.2
        self.a.f.n.close(self.a.f.n.positions.index(positions[0]), 1)
        self.a.f.n.deals[-1].reason = getattr(self.a.f.m, 'DEAL_REASON_TP', 5)
        protect_runner(self.controller)
        self.assertEqual([p.sl for p in positions[1:]], [p.price_open for p in positions[1:]])
        self.controller.reconcile()

    def test_sells_at_minimum_only_trade_first_and_last_target(self):
        self.setup_account('0.01', 'live')
        positions = self.open_short_call('OPEN GOLD SELLS')
        self.assertEqual([p.volume for p in positions], [0.01,0.01], self.controller.last_message_decision)
        self.assertEqual([round(p.price_open-p.tp,2) for p in positions], [2.5,20])
        self.controller.reconcile()

    def test_unthreaded_close_here_around_entry_after_three_target_details(self):
        self.setup_account('0.05')
        positions = self.open_short_call('OPEN NEW GOLD BUYS\n\nHIGH LOT')
        self.assertEqual(len(positions), 3)
        self.a.send('NEW TRADE IDEA\nXAUUSD BUY 3001\nTP 1 3005\nTP 2 3006\nTP 3 3031\nSL @ 2998\n'
                    'Trade accordingly and only trade with money you can afford to LOSE.', 2)
        self.a.f.m.raw.bid, self.a.f.m.raw.ask = 3002, 3002.2
        self.a.send('Close here around entry', 3)
        self.assertEqual(self.a.f.n.positions, [], self.controller.last_message_decision)

    def test_three_leg_close_reply_after_older_reentry_parent_removed(self):
        from trading_app.p2.schemas import MessageEventKind
        self.setup_account('0.02')
        a = self.a
        # An older short call must never become the replacement price contract.
        a.send('OPEN GOLD SELLS', 1)
        a.send('Close this here', 2, 1)
        self.assertFalse(a.f.n.positions)
        a.f.clock.sleep(216)
        a.f.m.raw.bid, a.f.m.raw.ask = 2995, 2995.2
        a.send('NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018\n'
               'Trade accordingly and only trade with money you can afford to LOSE', 3)
        self.assertFalse(a.f.n.positions)
        a.f.m.raw.bid, a.f.m.raw.ask = 2999.5, 2999.7
        a.send('ENTER AGAIN', 4)
        self.assertEqual(len(a.f.n.positions), 2, self.controller.last_message_decision)
        a.send('Close this here', 5, 4)
        self.assertFalse(a.f.n.positions)
        self.controller.persist([a.f.event('', 3, kind=MessageEventKind.DELETE)])
        a.f.m.raw.bid, a.f.m.raw.ask = 3000.8, 3001
        a.send('Open gold buys', 6)
        self.assertEqual(len(a.f.n.positions), 3, self.controller.last_message_decision)
        a.f.clock.sleep(52)
        a.send('NEW TRADE IDEA\nXAUUSD BUY 3001\nTP 1 3006\nTP 2 3007\nTP 3 3019\nSL @ 2996\n'
               'Trade accordingly and only trade with money you can afford to LOSE.', 7)
        self.assertEqual(self.controller.last_message_decision['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual(sorted(p.tp for p in a.f.n.positions), [3006, 3007, 3019])
        a.f.clock.sleep(1221)
        a.f.m.raw.bid, a.f.m.raw.ask = 3002, 3002.2
        a.send('Close + 10 pips profit', 8, 7)
        self.assertEqual(a.f.n.positions, [], self.controller.last_message_decision)

    def test_break_even_reply_after_unusable_sell_targets(self):
        self.setup_account('0.05')
        positions = self.open_short_call('OPEN NEW GOLD SELLS HERE')
        self.assertEqual(len(positions), 3)
        protections = [(p.sl, p.tp) for p in positions]
        details = ('NEW TRADE IDEA\nXAUUSD SELL 3017\nTP 1 3013\nTP 2 3012\nTP 3 2980\n'
                   'SL @ 3033\nTrade accordingly and only trade with money you can afford to LOSE.')
        self.a.send(details, 2)
        self.assertEqual(self.controller.last_message_decision['outcome'], 'P2_PROVISIONAL_DETAILS_TARGETS_INVALID')
        self.assertEqual([(p.sl, p.tp) for p in positions], protections)
        self.a.f.m.raw.bid, self.a.f.m.raw.ask = 2999, 2999.2
        self.a.send('Move your SL back to entry.', 3, 2)
        self.assertTrue(all(p.sl == p.price_open for p in positions), self.controller.last_message_decision)
        self.assertEqual(len(self.a.f.n.sends), 3)

    def test_two_target_signal_in_three_trade_mode(self):
        self.setup_account('0.05')
        self.a.send('NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2998\nTrade accordingly and only trade with money you can afford to LOSE', 1)
        self.assertEqual(sorted(p.volume for p in self.a.f.n.positions), [0.05,0.05], self.controller.last_message_decision)

    def test_fresh_contract_after_proven_three_leg_timeout(self):
        self.assert_fresh_contract_after_timeout('OPEN GOLD BUYS', 'PAIR_AUTHORIZATION_OR_ENTRY_WINDOW_EXPIRED')

    def test_fresh_contract_after_standalone_extra_timed_out(self):
        self.assert_fresh_contract_after_timeout('OPEN EXTRA GOLD BUYS', 'P2_DEMO_STALE_SIGNAL')

    def assert_fresh_contract_after_timeout(self, precursor, code):
        from trading_app.p2.demo.quote_guard import NoSendQuoteMove
        self.setup_account('0.05')
        refusal = NoSendQuoteMove({'reason':code})
        with patch.object(self.broker, 'submit_entry_pair', side_effect=refusal):
            self.a.send(precursor, 1)
        self.assertFalse(self.a.f.n.sends)
        if 'EXTRA' in precursor:
            self.a.send('HIGH LOT', 2)
        self.a.f.m.raw.bid, self.a.f.m.raw.ask = 3766.8, 3767
        message = 'NEW TRADE IDEA\nXAUUSD BUY 3767\nTP 1 3771\nTP 2 3772\nTP 3 3800\nSL @ 3760\nTrade accordingly and only trade with money you can afford to LOSE.'
        self.a.send(message, 3)
        self.assertEqual(sorted(p.tp for p in self.a.f.n.positions), [3771,3772,3800], self.controller.last_message_decision)
        self.a.send(message, 3)
        self.assertEqual(len(self.a.f.n.sends), 3)

    def test_timeout_of_linked_extra_does_not_turn_details_into_new_group(self):
        from trading_app.p2.demo.quote_guard import NoSendQuoteMove
        self.setup_account('0.05')
        self.a.send('OPEN GOLD BUYS', 1)
        before = [(p.ticket, p.tp, p.sl) for p in self.a.f.n.positions]
        self.assertEqual(len(before), 3)
        with patch.object(self.broker, 'submit_entry_pair',
                          side_effect=NoSendQuoteMove({'reason':'P2_DEMO_STALE_SIGNAL'})):
            self.a.send('OPEN EXTRA GOLD BUYS', 2, 1)
        self.a.send('NEW TRADE IDEA\nXAUUSD BUY 3001\nTP1: 3010\nTP2: 3011\nTP3: 3030\nSL: 2998\nTrade accordingly and only trade with money you can afford to LOSE.', 3)
        self.assertEqual([(p.ticket, p.tp, p.sl) for p in self.a.f.n.positions], before)
        self.assertEqual(len(self.a.f.n.sends), 3)

    def test_explicit_tp3_then_two_price_alias_on_later_close(self):
        self.setup_account('0.05')
        positions = self.open_short_call('OPEN GOLD BUYS')
        self.a.send('Move TP3 to 3040', 2, 1)
        self.assertEqual(positions[-1].tp, 3040, self.controller.last_message_decision)
        before = [(p.sl,p.tp) for p in positions]
        self.a.send('NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: ???\nTP2: 3020\nSL: 2998', 3, 1)
        self.assertEqual([(p.sl,p.tp) for p in positions], before)
        self.assertIsNone(self.controller.execution_error)
        self.a.send('NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2998\nTrade accordingly and only trade with money you can afford to LOSE', 4, 1)
        self.a.send('Close TP2 here', 5, 4)
        self.assertEqual({p.ticket for p in self.a.f.n.positions}, {p.ticket for p in positions[:2]})

    def test_three_target_full_signal_dispatches_without_waiting_for_a_fill(self):
        from threading import Barrier
        self.setup_account('0.05')
        boundary = Barrier(3, timeout=2)
        native_send = self.a.f.m.order_send
        def synchronized_send(request):
            boundary.wait()
            return native_send(request)
        text = 'NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3011\nTP3: 3030\nSL: 2998\nTrade accordingly and only trade with money you can afford to LOSE'
        with patch.object(self.a.f.m, 'order_send', side_effect=synchronized_send):
            self.a.send(text, 1)
        positions = sorted(self.a.f.n.positions, key=lambda p:p.tp)
        self.assertEqual([(p.tp,p.volume) for p in positions], [(3010,0.04),(3011,0.03),(3030,0.03)],
                         self.controller.last_message_decision)
        self.a.send(text, 1)
        self.assertEqual(len(self.a.f.n.sends), 3)
