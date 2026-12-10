"""Price references must select exact owned ideas, never the latest survivor."""
from unittest import TestCase
from unittest.mock import patch
import test_p2_account_messages as fixtures


class PriceTargetSequences(TestCase):
    def setUp(self):
        p=patch('test_p2_demo.DemoTests.signal_age_seconds','300',create=True)
        p.start(); self.addCleanup(p.stop)
        self.a=fixtures.AccountMessageTests()
        self.a.environment=getattr(self,'environment','demo')
        self.a.setUp(); self.addCleanup(self.a.doCleanups)
        self.f=self.a.f; self.c=self.a.session.controller
        self.digest=self.f.b.settings.digest

    def send(self, text, mid, reply=None):
        self.a.send(text, mid, reply)
        self.assertIsNone(self.c.execution_error)
        self.assertEqual(self.digest, self.f.b.settings.digest)
        return self.a.client.acknowledge.call_args.args[1]['decision']['outcome']

    def entry(self, price, mid):
        self.f.m.raw.bid=price; self.f.m.raw.ask=price+.2
        self.send(f'NEW TRADE IDEA\nBUY GOLD @ {price}\nTP1: 3010\nTP2: 3020\nSL: 2998\n'
                  'Trade accordingly and only trade with money you can afford to LOSE', mid)

    def test_two_price_references_protect_both_pairs_then_close_only_named_entry(self):
        self.entry(3000, 1); self.entry(3001, 2)
        self.assertEqual(len(self.f.n.positions), 4)
        self.f.m.raw.bid=3004; self.f.m.raw.ask=3004.2
        self.send('KEEP THE 3000 AND 3001 RUNNING WITH SL AT ENTRY', 3)
        self.assertTrue(all(p.sl == p.price_open for p in self.f.n.positions))
        remaining={p.identifier for p in self.f.n.positions if p.price_open > 3001}
        self.send('Close now 3000 at entry', 4)
        self.assertEqual({p.identifier for p in self.f.n.positions}, remaining)

    def test_wrong_reply_cannot_override_explicit_price(self):
        self.entry(3000, 1); self.entry(3001, 2)
        self.f.m.raw.bid=3004; self.f.m.raw.ask=3004.2
        self.send('Close now 3000 at entry', 3, 2)
        self.assertEqual(len(self.f.n.positions), 4)
        self.assertEqual(self.f.calls, [])

    def test_duplicate_entry_price_is_ambiguous_even_if_only_one_pair_survives(self):
        self.entry(3000, 1); self.entry(3000, 2)
        self.f.m.raw.bid=3004; self.f.m.raw.ask=3004.2
        self.send('Close this here', 3, 1)
        self.assertEqual(len(self.f.n.positions), 2)
        calls=len(self.f.calls)
        self.send('Close now 3000 at entry', 4)
        self.assertEqual(len(self.f.n.positions), 2)
        self.assertEqual(len(self.f.calls), calls)

    def test_close_waits_for_actual_fill_or_better_not_advertised_entry(self):
        self.entry(3000, 1)
        self.assertEqual(self.send('Close now 3000 at entry', 2), 'MANAGEMENT_WAITING_PRICE')
        self.assertEqual(len(self.f.n.positions), 2)
        self.f.clock.sleep(50); self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.f.m.raw.bid=3002; self.f.m.raw.ask=3002.2
        self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions), 0)

    def test_stop_then_priced_open_updates_original_before_new_pair(self):
        self.send('OPEN GOLD BUYS', 1)
        old={p.identifier for p in self.f.n.positions}
        result=self.send('MOVE SL TO 2999\n& OPEN NEW GOLD SELLS HERE AT 3000', 2)
        self.assertEqual(result, 'PROVISIONAL_OPEN_PAIR')
        self.assertEqual(len(self.f.n.positions), 4)
        self.assertTrue(all(p.sl == 2999 for p in self.f.n.positions if p.identifier in old))
        self.assertTrue(all(p.type == 1 for p in self.f.n.positions if p.identifier not in old))
        self.send('Close this here', 3, 2)
        self.assertEqual({p.identifier for p in self.f.n.positions}, old)

    def test_rejected_stop_does_not_open_compound_entry(self):
        self.send('OPEN GOLD BUYS', 1)
        self.f.management_behavior='reject'
        result=self.send('MOVE SL TO 2999\n& OPEN NEW GOLD SELLS HERE AT 3000', 2)
        self.assertEqual(result, 'P2_PROVISIONAL_PRECEDING_SL_NOT_CONFIRMED')
        self.assertEqual(len(self.f.n.positions), 2)
        self.assertEqual(len(self.f.n.sends), 2)

    def test_stop_and_extra_sells_protects_parent_then_adds_two_orders(self):
        self.f.m.raw.bid = 3675
        self.f.m.raw.ask = 3675.2
        self.send('OPEN GOLD SELLS', 1)
        original = {p.identifier for p in self.f.n.positions}
        self.f.m.raw.bid = 3669
        self.f.m.raw.ask = 3669.2
        outcome = self.send('Move SL to 3670\n\n&\n\nOpen extra gold sells.', 2)
        self.assertEqual(outcome, 'PROVISIONAL_OPEN_PAIR')
        self.assertEqual(len(self.f.n.sends), 4)
        self.assertEqual([p.sl for p in self.f.n.positions if p.identifier in original], [3670, 3670])
        self.assertTrue(all(p.type == 1 for p in self.f.n.positions if p.identifier not in original))
        report = self.a.client.acknowledge.call_args.args[1]['decision']
        self.assertCountEqual(report['management'], ['TP1_SL_CONFIRMED', 'TP2_SL_CONFIRMED'])
        self.assertEqual([leg['state'] for leg in report['legs']], ['FILLED', 'FILLED'])
        from trading_app.p2.demo.account_messages import process_once
        process_once(self.a.session, self.a.client)
        self.assertEqual(len(self.f.n.sends), 4)
        self.assertEqual(len(self.f.calls), 2)

    def test_basket_stop_before_extra_and_close_extra_only(self):
        self.f.m.raw.bid, self.f.m.raw.ask = 3780, 3780.2
        self.send('OPEN GOLD SELLS', 1)
        parent_ids = {p.identifier for p in self.f.n.positions}
        self.f.m.raw.bid, self.f.m.raw.ask = 3774, 3774.2
        result = self.send('OPEN EXTRA GOLD SELLS FUCK IT!\n\nMOVE ALL SL TO 3775\n\nBIG DROP ONCOMING', 2)
        self.assertEqual(result, 'PROVISIONAL_OPEN_PAIR')
        self.assertEqual(len(self.f.n.positions), 4)
        self.assertTrue(all(p.sl == 3775 for p in self.f.n.positions if p.identifier in parent_ids))
        self.f.m.raw.bid, self.f.m.raw.ask = 3773, 3773.2
        self.send('Take little profit of extra trade here\n+ 240 pips profit\nMove SL back to entry', 3, reply=2)
        self.assertEqual(len(self.f.n.positions), 4)
        for position in self.f.n.positions:
            self.assertEqual(position.sl, 3775 if position.identifier in parent_ids else position.price_open)
        self.send('Close extra gold sells here with + 70 pips profit', 4)
        self.assertEqual({p.identifier for p in self.f.n.positions}, parent_ids)

    def test_partial_parent_protection_reports_each_leg_and_blocks_add(self):
        self.f.m.raw.bid, self.f.m.raw.ask = 3675, 3675.2
        self.send('OPEN GOLD SELLS', 1)
        # The fixture still has two positions. Its first TP crossed the quote,
        # so MT5 protection geometry rejects only the amendment for that leg.
        self.f.m.raw.bid, self.f.m.raw.ask = 3665, 3665.2
        outcome = self.send('Move SL to 3670\n&\nOpen extra gold sells.', 2)
        self.assertEqual(outcome, 'P2_PROVISIONAL_PRECEDING_SL_NOT_CONFIRMED')
        report = self.a.client.acknowledge.call_args.args[1]['decision']
        self.assertCountEqual(report['management'], ['TP1_SL_P2_MANAGEMENT_STOP_DISTANCE', 'TP2_SL_CONFIRMED'])
        self.assertEqual(report['legs'], [])
        self.assertEqual(len(self.f.n.sends), 2)
        before = {p.identifier for p in self.f.n.positions}
        self.send('Close!', 3, reply=2)
        self.assertEqual({p.identifier for p in self.f.n.positions}, before)

    def test_stop_and_add_declines_opposite_parent_and_rejected_protection(self):
        self.send('OPEN GOLD BUYS', 1)
        self.send('Move SL to 2999 & open extra gold sells', 2, reply=1)
        self.assertFalse(self.f.calls)
        self.assertEqual(len(self.f.n.sends), 2)
        self.f.management_behavior = 'reject'
        outcome = self.send('Move SL to 2999 and open extra gold buys', 3, reply=1)
        self.assertEqual(outcome, 'P2_PROVISIONAL_PRECEDING_SL_NOT_CONFIRMED')
        self.assertEqual(len(self.f.n.sends), 2)

    def test_priced_extra_annotation_then_details_only_change_new_pair(self):
        self.send('OPEN GOLD SELLS', 1)
        old={p.identifier:(p.sl,p.tp) for p in self.f.n.positions}
        result=self.send('I am gonna do something crazy…\n\nOpening additional gold sell positions here at 3000', 2)
        self.assertEqual(result, 'PROVISIONAL_OPEN_PAIR')
        self.assertEqual(len(self.f.n.positions), 4)
        self.send('NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2995\nTP2: 2990\nSL: 3008\n'
                  'Trade accordingly and only trade with money you can afford to LOSE', 3, 2)
        self.assertEqual({p.identifier:(p.sl,p.tp) for p in self.f.n.positions if p.identifier in old}, old)
        self.assertTrue(all(p.sl == 3008 for p in self.f.n.positions if p.identifier not in old))

    def test_replied_group_is_protected_even_if_extra_entry_exceeds_risk_limit(self):
        self.send('OPEN GOLD SELLS', 1)
        parent = {p.identifier for p in self.f.n.positions}
        self.send('OPEN GOLD SELLS', 2)
        other = {p.identifier: p.sl for p in self.f.n.positions if p.identifier not in parent}
        self.assertEqual((len(parent), len(other)), (2, 2))
        self.f.m.raw.bid, self.f.m.raw.ask = 2998, 2998.2
        outcome = self.send('Move SL to 3001\n&\nOpen extra gold sells.', 3, reply=1)
        self.assertEqual(outcome, 'P2_GROUP_GROSS_RISK_LIMIT')
        self.assertEqual([p.sl for p in self.f.n.positions if p.identifier in parent], [3001, 3001])
        self.assertEqual({p.identifier: p.sl for p in self.f.n.positions if p.identifier in other}, other)
        self.assertEqual(len(self.f.n.sends), 4)

    def test_explicit_price_is_not_discarded_when_market_is_too_far(self):
        result=self.send('OPEN NEW GOLD SELLS HERE AT 3100', 1)
        self.assertEqual(result, 'P2_DEMO_ENTRY_DISTANCE')
        self.assertEqual(self.f.n.sends, [])


class LiveModePriceTargetSequences(PriceTargetSequences):
    environment='live'
