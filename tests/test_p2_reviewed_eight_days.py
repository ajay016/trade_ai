"""Reviewed channel clause families, wrong-target cases and native fake sequences."""
from dataclasses import replace
from unittest import TestCase

from trading_app.p2.signals.workflow import understand
from trading_app.p2.signals.parser import parse_observation
import test_p2_entry_linking as fixtures
import test_p2_pending_sequences as pending


class ReviewedLanguageTests(TestCase):
    def setUp(self):
        self.h=fixtures.EntryLinkingTests();self.h.setUp();self.addCleanup(self.h.doCleanups)
        self.f=self.h.f

    def intent(self,text):
        return understand(self.f.event(text,99),'fxtradingvision_vip')

    def test_reviewed_open_variants_and_annotations(self):
        for text in ('OPEN AGAIN NEW GOLD SELLS','OPEN NEW GOLD ZELLS',
                     'OPEN NEE GOLD SELLS','OPEN NEW GOLD BUYSSS','OK.\nOPEN GOKD SELLS',
                     'OPEN NEW GOLD BUYS\nNOW','OPEN NEW GOLD SELLS DOUBLE LOT',
                     'OPEN EXTRA GOLD BUYS\nEXPECTING A PUSH','OPEN ALSO EXTRA GOLD SELLS',
                     'OPEN MORE SELLS','OPEN EXTRA GOLD BUYS\nDOUBLE LOTSIZE\nWE GONNA PUMP',
                     'ANYONE WITH BALLS\nOPEN EXTRA GOLD SELLS','OPEN GOLD SELLS!!! 🚀',
                     'FUCK IT OPEN GOLD SELLS AGAIN'):
            with self.subTest(text=text):
                intent=self.intent(text)
                self.assertEqual(intent.status,'INTERPRETED',intent)
                self.assertEqual(sum(o.action in ('PRECURSOR','ADD') for o in intent.operations),1)

    def test_negations_unknown_conditions_and_other_instruments_never_become_orders(self):
        for text in ('DO NOT OPEN GOLD SELLS','OPEN GOLD SELLS IF IT DROPS',
                     'OPEN GOLD SELLS\nUNLESS PRICE REVERSES','DO NOT MOVE ALL STOPLOSSES TO 3010',
                     'CLOSE AT ENTRY\nIF I SAY SO','OPEN MORE BTC SELLS','OPEN GOLD SELLS\nNOT NOW'):
            with self.subTest(text=text):self.assertEqual(self.intent(text).status,'UNSUPPORTED')

    def test_stop_scopes_and_conditional_close_semantics(self):
        for text in ('MOVE ALL STOPLOSSES TO 3010','I am moving all my gold stoplosses to 3010.\nLet’s go and hit the jackpot.',
                     'MOVE ALL YOUR GOLD STOPLOSSES TO 3010 TO BE SAFE FROM WICKS'):
            with self.subTest(text=text):
                i=self.intent(text);self.assertEqual(i.status,'INTERPRETED',i)
                self.assertEqual((i.operations[0].action,i.operations[0].scope,i.operations[0].price),('AMEND_SL','BASKET','3010'))
        for text in ('Close entry','Close around entry zones','CLOSE GOLD SELLS\nENTRY',
                     'CLOSE GOLD SELLS HERE AROUND ENTRY','Close this now at entry',
                     'Close at ent ry','Close at entry we continue tomorrow',
                     'CLOSE AT ENTRY\nNO NEED FOR RISK'):
            with self.subTest(text=text):
                i=self.intent(text);self.assertEqual(i.status,'INTERPRETED',i)
                self.assertEqual(i.operations[0].condition,'ENTRY_AT_OR_BETTER')
        self.assertEqual(self.intent('Close around 2998–2999').operations[0].condition,'EXIT_RANGE:2999')
        op=self.intent('Close around 2998-2999').operations[0]
        self.assertEqual((op.price,op.condition),('2998','EXIT_RANGE:2999'))
        ops=self.intent('KEEP GOLD BUYS OPEN\nAND SELLS').operations
        self.assertEqual([(o.action,o.side) for o in ops],[('HOLD','BUY'),('HOLD','SELL')])
        self.assertEqual(self.intent('keep the buys open still legends.').operations[0].side,'BUY')

    def test_consecutive_extra_details_and_targeted_close_sequence(self):
        f=self.f
        f.emit('OPEN AGAIN NEW GOLD SELLS',1);self.h.details(2)
        original=self.h.protection()
        f.emit('OPEN ALSO EXTRA GOLD SELLS',3);self.h.details(4,reply=3)
        self.assertEqual(len(f.n.sends),4,f.decision(3))
        f.emit('Move TP1 to 2995 instead of 2996',5,reply_to_message_id=4)
        self.assertEqual({k:v for k,v in self.h.protection().items() if k in original},original)
        f.m.raw.bid=2994;f.m.raw.ask=2994.2
        f.emit('Close TP1 here\nMove SL to entry',6,reply_to_message_id=4)
        self.assertEqual(len(f.n.positions),3,f.decision(6))
        child=[p for p in f.n.positions if p.identifier not in original][0]
        self.assertEqual(child.sl,child.price_open)
        f.emit('Close TP2 here',7,reply_to_message_id=4)
        self.assertEqual(self.h.protection(),original)
        f.emit('CLOSE GOLD SELLS HERE AROUND ENTRY',8,reply_to_message_id=999)
        self.assertEqual(self.h.protection(),original)
        f.emit('CLOSE GOLD SELLS HERE AROUND ENTRY',9,reply_to_message_id=2)
        self.assertFalse(f.n.positions,f.decision(9))
        f.emit('OPEN NEW GOLD ZELLS',10)
        self.assertEqual(f.decision(10)['outcome'],'P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED')
        f.emit('OPEN AGAIN NEW GOLD SELLS',11)
        self.assertEqual(len(f.n.positions),2,f.decision(11))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_hedge_with_additional_phrase_retains_original_then_targeted_exit(self):
        f=self.f;f.emit('OPEN GOLD BUYS',1);original=self.h.protection()
        f.emit('LETS HEDGE.\nKEEP THE GOLD BUYS OPEN.\nOPEN ADDITIONAL GOLD SELLS.',2)
        self.assertEqual(len(f.n.positions),4,f.decision(2))
        self.assertEqual({k:v for k,v in self.h.protection().items() if k in original},original)
        f.emit('CLOSE ALL GOLD SELLS',3,reply_to_message_id=2)
        self.assertEqual(self.h.protection(),original)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_basket_stop_update_and_wrong_side_reply(self):
        f=self.f;f.emit('OPEN GOLD SELLS',1);f.emit('OPEN EXTRA GOLD SELLS',2)
        f.emit('MOVE ALL STOPLOSSES TO 3015\nBE READY FOR COUNTER TRADE',3)
        self.assertEqual([p.sl for p in f.n.positions],[3015]*4,f.decision(3))
        before=self.h.protection()
        f.emit('CLOSE GOLD BUYS AROUND ENTRY',4,reply_to_message_id=1)
        self.assertEqual(self.h.protection(),before)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_reentry_size_typo_remains_owner_sized(self):
        f=self.f;self.h.details(1)
        volume={p.volume for p in f.n.positions}
        f.emit('Close this here',2,reply_to_message_id=1)
        f.emit('ENTER AGAIN\nDOUBLE LOTSZIE',3,reply_to_message_id=1)
        self.assertEqual(len(f.n.positions),2,f.decision(3))
        self.assertEqual({p.volume for p in f.n.positions},volume)

    def test_pending_remove_requires_explicit_reply(self):
        text='Remove the gold Sell Limit which we set last night.\nGold is forming higher support here.'
        event=self.f.event(text,2,reply_to_message_id=1)
        p=parse_observation(event,'fxtradingvision_vip','a'*64)
        self.assertEqual((p.status,p.action),('PARSED','CANCEL'))
        self.assertEqual(parse_observation(replace(event,reply_to_message_id=None),'fxtradingvision_vip','a'*64).status,'UNPARSED')


class ReviewedPendingTests(TestCase):
    def test_sell_remove_reply_to_buy_cannot_cancel_it(self):
        h=pending.PendingSequenceTests()
        text='Remove the gold Sell Limit which we set last night.\nGold is forming higher support here.'
        r=h.stream([(1,0,h.idea(),None),(2,1,text,1)],fill=False)
        self.assertEqual(r['decisions'][-1]['outcome'],'P2_PENDING_CANCEL_SIDE_CONFLICT')
        self.assertEqual([x['event'] for x in r['pending_events']],['PLACED','PLACED'])
        self.assertFalse(r['halted'])

    def test_reviewed_remove_then_next_open_and_wrong_reference(self):
        h=pending.PendingSequenceTests()
        # Invented prices; actual reviewed cancellation language. No broker APIs.
        idea=h.idea().replace('BUY LIMIT 3000','SELL LIMIT 3002').replace('TP 3005','TP 2995').replace('TP 2 3010','TP 2 2990').replace('SL @ 2982','SL @ 3020')
        text='Remove the gold Sell Limit which we set last night.\nGold is forming higher support here.'
        r=h.stream([(1,0,idea,None),(2,1,text,999),(3,2,text,1),(4,4,'OPEN NEW GOLD ZELLS',None)],fill=False)
        self.assertEqual([x['event'] for x in r['pending_events']],['PLACED','PLACED','CANCELED','CANCELED'])
        self.assertEqual(r['decisions'][-1]['open_positions'],2,r['decisions'])
        self.assertFalse(r['halted'])
