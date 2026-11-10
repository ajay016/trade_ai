"""First means a source group, never TP1 or the oldest surviving ticket."""
import test_p2_price_target_sequences as fixtures
from copy import deepcopy
from unittest.mock import patch


class OrdinalTargetSequences(fixtures.PriceTargetSequences):
    def setUp(self):
        super().setUp()
        original=self.f.m.history_deals_get;times={}
        def stable_history(*args,**kwargs):
            rows=deepcopy(original(*args,**kwargs))
            # The general fixture assigns 'now' on each history read. Real deal
            # timestamps are immutable, which is essential for overlap tests.
            for deal in rows:
                times.setdefault(deal.ticket,deal.time_msc)
                deal.time_msc=times[deal.ticket]
            return rows
        p=patch.object(self.f.m,'history_deals_get',side_effect=stable_history)
        p.start();self.addCleanup(p.stop)
    def test_first_of_overlapping_buys_closes_only_original_pair(self):
        self.entry(3000,1);self.entry(3001,2)
        newer={p.identifier for p in self.f.n.positions if p.price_open>3001}
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',3)
        self.assertEqual({p.identifier for p in self.f.n.positions},newer)

    def test_first_closed_does_not_promote_second(self):
        self.entry(3000,1);self.entry(3001,2)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('Close this here',3,1)
        newer={p.identifier for p in self.f.n.positions}
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',4)
        self.assertEqual({p.identifier for p in self.f.n.positions},newer)

    def test_wrong_reply_cannot_redirect_ordinal(self):
        self.entry(3000,1);self.entry(3001,2)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',3,2)
        self.assertEqual(len(self.f.n.positions),4)

    def test_first_waits_for_actual_fill_and_new_group_cannot_join(self):
        self.entry(3000,1);self.entry(3001,2)
        self.f.m.raw.bid=3000;self.f.m.raw.ask=3000.2
        self.assertEqual(self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',3),'MANAGEMENT_WAITING_PRICE')
        self.f.clock.sleep(50);self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions),2)
        self.assertTrue(all(p.price_open>3001 for p in self.f.n.positions))

    def test_new_episode_after_verified_flat_can_have_new_first(self):
        self.entry(3000,1)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('Close this here',2,1)
        self.entry(3000,3);self.entry(3001,4)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',5)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertTrue(all(p.price_open>3001 for p in self.f.n.positions))

    def test_skipped_first_does_not_close_later_eligible_group(self):
        self.send('OPEN NEW GOLD BUYS HERE AT 3100',1)
        self.send('OPEN EXTRA GOLD BUYS',2)
        self.assertEqual(len(self.f.n.positions),2)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',3)
        self.assertEqual(len(self.f.n.positions),2)

    def test_open_details_alias_is_not_another_ordinal(self):
        self.send('OPEN GOLD BUYS',1)
        old={p.identifier for p in self.f.n.positions}
        self.send('NEW TRADE IDEA\nBUY GOLD @ 3000\nTP1: 3010\nTP2: 3020\nSL: 2998\n'
                  'Trade accordingly and only trade with money you can afford to LOSE',2,1)
        self.entry(3001,3)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',4)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertFalse(old & {p.identifier for p in self.f.n.positions})

    def test_tp1_already_closed_only_first_runner_is_selected(self):
        self.entry(3000,1);self.entry(3001,2)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('Close TP1 here',3,1)
        self.assertEqual(len(self.f.n.positions),3)
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',4)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertTrue(all(p.price_open>3001 for p in self.f.n.positions))
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',5)
        self.assertEqual(len(self.f.n.positions),2)

    def test_first_sell_does_not_mean_buy_or_tp1(self):
        self.send('OPEN GOLD SELLS',1)
        first={p.identifier for p in self.f.n.positions}
        self.send('OPEN EXTRA GOLD SELLS',2)
        self.f.m.raw.bid=2998;self.f.m.raw.ask=2998.2
        self.send('CLOSE THE FIRST GOLD SELLS AT ENTRY',3)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertFalse(first & {p.identifier for p in self.f.n.positions})

    def test_removed_source_barrier_never_promotes_a_survivor(self):
        self.entry(3000,2);self.entry(3001,3)
        chat=next(iter(self.c.journal.rows.values()))['observation']['chat_id']
        self.c.journal.redactions[f'telegram-mtproto:{chat}:1']={'reason':'TELEGRAM_DELETE_NOTICE'}
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',4)
        self.assertEqual(len(self.f.n.positions),4)

    def test_expired_first_close_does_not_halt_or_close_later(self):
        self.entry(3000,1);self.entry(3001,2)
        self.f.m.raw.bid=3000;self.f.m.raw.ask=3000.2
        self.send('CLOSE THE FIRST GOLD BUYS AROUND ENTRY',3)
        self.f.clock.sleep(301);self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.f.m.raw.bid=3004;self.f.m.raw.ask=3004.2
        self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions),4)
        self.assertIsNone(self.c.execution_error)
        self.send('Close this here',4,2)
        self.assertEqual(len(self.f.n.positions),2)


class LiveModeOrdinalTargetSequences(OrdinalTargetSequences):
    environment='live'
