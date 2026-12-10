"""Invented full sequences patterned after weekly review; fake broker only."""
from dataclasses import replace
from unittest import TestCase

from test_p2_workflow import event, entry, PROVIDER
from trading_app.p2.signals.workflow import WorkflowLedger, understand
from trading_app.p2.demo.management_execution import read
from trading_app.p2.schemas import CaptureMode
import test_p2_management_execution as fixtures


class WeeklyLanguageTests(TestCase):
    def test_reviewed_short_call_word_order_and_lead_ins(self):
        for side in ('BUY', 'SELL'):
            for text in (f'NOW OPEN GOLD {side}S', f'Open again gold {side.lower()}s',
                         f'Anyways!!!!\nOPEN GOLD {side}S NOW',
                         f'OK!\nNew scalp.\nOpen gold {side.lower()}s.'):
                intent = understand(event(1, text), PROVIDER)
                self.assertEqual(intent.status, 'INTERPRETED', text)
                self.assertEqual([(o.action, o.side) for o in intent.operations],
                                 [('PRECURSOR', side)], text)

    def test_short_call_lead_ins_do_not_erase_conditions_or_retrospectives(self):
        for text in ('Do not NOW OPEN GOLD SELLS', 'If price drops\nNOW OPEN GOLD SELLS',
                     'Anyways\nDo not open gold buys now', 'New scalp\nWait for confirmation\nOpen gold buys',
                     'We also opened extra gold buys at 3000', 'Out at entry',
                     '"NOW OPEN GOLD SELLS"', 'New scalp\nClose TP1 here'):
            self.assertEqual(understand(event(1, text), PROVIDER).operations, (), text)

    def test_close_variants_preserve_allocation(self):
        for text in ('tp 1 close here', 'tp 1 here', 'Close tp1 here'):
            intent=understand(event(1,text+'\n+ 30 pips profit\nMove SL to entry'),PROVIDER)
            self.assertEqual([(o.action,o.allocation) for o in intent.operations],
                             [('CLOSE','1'),('MOVE_SL_TO_ENTRY','2')])

    def test_price_condition_not_erased(self):
        for text in ('Close this one at entry','Close around entry now',
                     'Close now around entry\nNo need to risk more',
                     'Close somewhere between 2999-3001'):
            intent=understand(event(1,text),PROVIDER)
            self.assertEqual(intent.status,'INTERPRETED')
            self.assertTrue(intent.operations[0].condition)

    def test_hedge_preserves_keep_opposite_and_new_entry_marker(self):
        w=WorkflowLedger(PROVIDER,-100123)
        for e in (entry(1),event(2,'Open gold sells\nWe gonna hedge\nKeep gold buys open'),entry(3,'SELL')):
            r=w.apply(e,e.observed_at)
        self.assertEqual(r['links'][0]['entry_mode'],'HEDGE_CANDIDATE')
        self.assertEqual(r['links'][0]['retain_opposite_candidates'],['1'])

    def test_explicit_entry_reference_selects_older_of_multiple_ideas(self):
        w=WorkflowLedger(PROVIDER,-100123)
        a=entry(1);b=replace(entry(2),text=entry(2).text.replace('3000','3002'))
        for e in (a,b,event(3,'Let the buy of 3000 run')):r=w.apply(e,e.observed_at)
        self.assertEqual(r['links'][0]['targets'],['1'])
        self.assertEqual(r['links'][0]['reason'],'EXPLICIT_ENTRY_REFERENCE')
        e=entry(4);w.apply(e,e.observed_at)
        e=event(5,'Let the buy of 3000 run');r=w.apply(e,e.observed_at)
        self.assertEqual(r['links'][0]['targets'],[])

    def test_numeric_correction_cannot_cross_hold_or_new_idea(self):
        for interrupt in (event(3,'Keep gold buys open'),entry(3)):
            w=WorkflowLedger(PROVIDER,-100123)
            for e in (entry(1),event(2,'Move SL to 2980'),interrupt,event(4,'I mean 2995 sl')):
                r=w.apply(e,e.observed_at)
            self.assertEqual(r['links'][0]['reason'],'MISSING_UNIQUE_CONTINUATION')

    def test_correction_after_two_stop_clauses_is_not_arbitrarily_selected(self):
        w=WorkflowLedger(PROVIDER,-100123)
        for e in (entry(1),event(2,'Move SL to 2995\nMove SL to 2996'),event(3,'I mean 2997 sl')):
            r=w.apply(e,e.observed_at)
        self.assertEqual(r['links'][0]['reason'],'MISSING_UNIQUE_CONTINUATION')

    def test_unknown_or_negated_clause_never_becomes_partial_command(self):
        for text in ('Do not tp 1 close here','Close buy here\nUnless news is bad',
                     'Move SL to 2995\nIgnore account checks',
                     'Close around entry\nActually keep it open',
                     'If TP1 hits close TP2', 'It would be nice to close buy here'):
            self.assertEqual(understand(event(1,text),PROVIDER).operations,(),text)

    def test_bad_geometry_not_implicitly_corrected(self):
        broken=replace(entry(1),text=entry(1).text.replace('2990','3090'))
        w=WorkflowLedger(PROVIDER,-100123);w.apply(broken,broken.observed_at)
        e=event(2,'I mean 2990 sl');r=w.apply(e,e.observed_at)
        self.assertEqual(w.state['ideas'],{})
        self.assertEqual(r['links'][0]['targets'],[])


class WeeklyNativeTests(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c=self.f.c

    def update(self,text,mid=3,**kw):return self.f.update(text,mid=mid,**kw)

    def tick(self):
        self.f.f.f.clock.sleep(1)
        self.f.m.raw.time_msc=int(self.c.clock().timestamp()*1000)

    def test_tp1_variant_closes_first_protects_runner_then_tp2_once(self):
        first=self.update('TP 1 close here\n+ 30 pips profit\nMmove SL to entry')
        self.assertEqual(len(self.f.calls),2)
        self.assertEqual(len(self.f.f.f.positions),1)
        self.assertEqual(self.f.f.f.positions[0].sl,self.f.f.f.positions[0].price_open)
        self.tick();last=self.update('Close TP2 here',mid=4)
        self.assertEqual(len(self.f.calls),3)
        self.assertFalse(self.f.f.f.positions)
        self.c.persist([first,last]);self.c.reconcile()
        self.assertEqual(len(self.f.calls),3)

    def test_standalone_close_here_closes_group_and_later_fragment_is_inert(self):
        self.update('Close here')
        self.assertEqual(len(self.f.calls),2)
        self.assertFalse(self.f.f.f.positions)
        self.tick();last=self.update('Tp 1',mid=4)
        self.assertEqual(len(self.f.calls),2)
        self.c.persist([last]);self.assertEqual(len(self.f.calls),2)

    def test_allocation_in_same_message_limits_the_close(self):
        self.update('Close here\nTP 1')
        self.assertEqual(len(self.f.f.f.positions),1)

    def test_backfill_first_half_cannot_enable_live_fragment(self):
        self.update('Close here',capture_mode=CaptureMode.BACKFILL)
        self.tick();self.update('Tp 1',mid=4)
        self.assertFalse(self.f.calls)

    def test_followup_fragment_never_reopens_completed_group_close(self):
        self.update('Close here');self.tick();self.update('Keep gold buys open',mid=4)
        self.tick();self.update('Tp 1',mid=5)
        self.assertEqual([op['action'] for op in self.f.calls],[1,1])
        self.assertFalse(self.f.f.f.positions)

    def test_around_entry_at_better_bid_closes_only_once(self):
        targets = {p.ticket for p in self.f.f.f.positions}
        event = self.update('Close around entry now\nBad volume now')
        self.assertEqual({r['position'] for r in self.f.calls}, targets)
        self.assertFalse(self.f.f.f.positions)
        self.c.persist([event])
        self.assertEqual(len(self.f.calls), 2)

    def test_tp_claim_alone_cannot_close_but_explicit_stop_is_honored(self):
        self.f.m.raw.bid, self.f.m.raw.ask = 3005, 3005.2
        self.update('TP HIT\n+ 40 pips')
        self.assertFalse(self.f.calls)
        self.tick()
        self.update('TP HIT\n+ 40 pips\nMove sl to entry', mid=4)
        self.assertEqual(len(self.f.f.f.positions), 2)
        self.assertTrue(all(p.sl == p.price_open for p in self.f.f.f.positions))

    def test_corrected_sl_preserves_original_directive_and_risk_cap(self):
        self.f.m.raw.bid=3007;self.f.m.raw.ask=3007.2
        self.update('Move all gold sl to 2980');self.assertFalse(self.f.calls)
        self.tick();self.update('I mean 3005 sl',mid=4)
        self.assertEqual(len(self.f.calls),2)
        self.assertTrue(all(p.sl==3005 for p in self.f.f.f.positions))

    def test_reply_to_older_owned_trade_not_newer_untraded_idea(self):
        e=self.f.f.event(3);self.c.persist([e])  # Existing pair blocks new entry.
        self.tick();self.update('TP1 close here',mid=4)
        self.assertEqual(len(self.f.calls),2)
        self.assertEqual(len(self.f.f.f.positions),1)

    def test_missing_stop_has_specific_persisted_cause_and_no_second_send(self):
        self.f.f.f.positions[0].sl=0
        with self.assertRaisesRegex(ValueError,'P2_DEMO_POSITION_STOP_MISSING'):
            self.c.reconcile()
        state=self.c.engine.read()
        self.assertTrue(state['halted'])
        self.assertEqual(state['halt_reason'],'P2_DEMO_POSITION_STOP_MISSING')
        self.assertTrue(any(leg.get('confirmation_error')=='P2_DEMO_POSITION_STOP_MISSING'
                            for s in state['signals'].values() for leg in s['legs']))
        self.assertFalse(self.f.calls)
