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

    def test_explicit_price_is_not_discarded_when_market_is_too_far(self):
        result=self.send('OPEN NEW GOLD SELLS HERE AT 3100', 1)
        self.assertEqual(result, 'P2_DEMO_ENTRY_DISTANCE')
        self.assertEqual(self.f.n.sends, [])


class LiveModePriceTargetSequences(PriceTargetSequences):
    environment='live'
