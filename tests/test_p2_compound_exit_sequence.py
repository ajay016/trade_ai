"""Full receipt/controller tests for immediate SL plus conditional entry-band exit."""
import test_p2_price_target_sequences as fixtures
from trading_app.p2.demo.management_execution import read
from trading_app.p2.demo.exit_conditions import check_entry_quote


class CompoundExitSequence(fixtures.PriceTargetSequences):
    def instruction(self,low=2999,high=3001):
        return (f'Keep your gold sell stoplosses at 3003\n'
                f'If it comes close to entry {low}-{high}\nClose around entry')

    def quote(self,bid,ask):
        self.f.m.raw.bid=bid;self.f.m.raw.ask=ask
        self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)

    def test_both_sell_pairs_protected_then_close_at_actual_entry_and_inside_band(self):
        self.send('OPEN GOLD SELLS',1);self.send('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(self.f.n.positions),4)
        self.send(self.instruction(),3)
        self.assertTrue(all(p.sl==3003 for p in self.f.n.positions))
        self.assertEqual(len(self.f.n.positions),4) # In band but worse than actual fill.
        self.f.clock.sleep(50);self.quote(2998,2998.2)
        self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions),4) # Better price, outside band.
        self.quote(2999.5,2999.7);self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions),0)
        self.assertIsNone(self.c.execution_error)
        self.assertEqual(self.digest,self.f.b.settings.digest)

    def test_reply_to_wrong_side_changes_nothing(self):
        self.send('OPEN GOLD BUYS',1);self.send('OPEN GOLD SELLS',2)
        before={p.identifier:(p.sl,p.tp) for p in self.f.n.positions}
        self.send(self.instruction(),3,1)
        self.assertEqual({p.identifier:(p.sl,p.tp) for p in self.f.n.positions},before)

    def test_existing_close_dependency_blocks_later_entry_without_retargeting(self):
        self.send('OPEN GOLD SELLS',1);self.send(self.instruction(),2)
        self.assertEqual(self.send('OPEN EXTRA GOLD SELLS',3),'P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
        self.assertEqual(len(self.f.n.positions),2)
        self.f.clock.sleep(20);self.quote(2999.5,2999.7);self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions),0)

    def test_expiry_does_not_pause_or_close_later(self):
        self.send('OPEN GOLD SELLS',1);self.send(self.instruction(),2)
        self.f.clock.sleep(301);self.quote(2999.5,2999.7);self.c.status('CONNECTED_IDLE')
        self.assertEqual(len(self.f.n.positions),2);self.assertIsNone(self.c.execution_error)
        states=[o for e in read(self.f.b)['events'].values() for o in e.get('target_outcomes',{}).values()]
        self.assertIn('P2_MANAGEMENT_EXPIRED',states)
        self.send('OPEN EXTRA GOLD SELLS',3)
        self.assertEqual(len(self.f.n.positions),4)

    def test_bad_range_or_extra_negation_prevents_partial_sl_action(self):
        self.send('OPEN GOLD SELLS',1)
        before={p.identifier:p.sl for p in self.f.n.positions}
        self.send(self.instruction(3001,2999),2)
        self.send(self.instruction()+'\nDo not close yet',3)
        self.assertEqual({p.identifier:p.sl for p in self.f.n.positions},before)

    def test_entry_band_enforced_against_the_same_quote(self):
        self.send('OPEN GOLD SELLS',1)
        request=next(iter(self.f.b.read()['attempts'].values()))['request']
        self.quote(2998,2998.2)
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_WAITING_EXIT_RANGE'):
            check_entry_quote(self.f.b,request,'3000',('2999','3001'))
        self.quote(2999.5,2999.7)
        _,quote=check_entry_quote(self.f.b,request,'3000',('2999','3001'))
        self.assertEqual(str(quote),'2999.7')

    def test_reviewed_entry_typo_still_requires_confirmed_tp1_close(self):
        self.send('OPEN GOLD BUYS',1);self.quote(3004,3004.2)
        self.send('Close tp 1 here\n+ 20 pips profit\nMove sl to entey',2,1)
        self.assertEqual(len(self.f.n.positions),1)
        self.assertEqual(self.f.n.positions[0].sl,self.f.n.positions[0].price_open)


class LiveModeCompoundExitSequence(CompoundExitSequence):
    environment='live'
