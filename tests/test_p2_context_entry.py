"""Contextual re-entry through the actual controller; broker and channel are fake."""
from unittest import TestCase
from unittest.mock import patch
import test_p2_quote_retry as fixtures


class ContextEntryTests(TestCase):
    def setUp(self):
        self.h=fixtures.QuoteRetryTests()
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.s,self.f=self.h.stream,self.h.f

    def test_unsent_full_signal_then_enter_again_close_and_next_signal(self):
        s,f=self.s,self.f
        def expire(request):
            f.n.clock.sleep(11)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        with self.h.race(failures=1,delta=0,after=expire):
            s.run_stream([self.h.details(1,None),lambda:s.assert_state(0,0),
                s.message(2,'ENTER AGAIN'),lambda:s.assert_state(2,2),
                s.message(3,'Move SL to 3017',2),s.message(4,'Move TP2 to 2989',2),
                s.message(5,'Close TP1 here',2,lambda:s.price(2998,2998.2)),lambda:s.assert_state(2,1),
                s.message(6,'Close TP2 here',2),lambda:s.assert_state(2,0),
                s.message(7,'OPEN GOLD BUYS',before=lambda:s.price(3000.8,3001)),self.h.details(8,7,'BUY'),lambda:s.assert_state(4,2)])
        self.assertEqual(f.decision(2)['outcome'],'CONTEXT_ENTRY_OPEN_PAIR')
        before=len(f.n.sends),len(f.calls)
        f.c.persist(list(s.saved.values()))
        self.assertEqual((len(f.n.sends),len(f.calls)),before)

    def test_reentry_while_original_open_targets_new_group_only(self):
        s,f=self.s,self.f
        s.run_stream([self.h.details(1,None),s.message(2,'ENTER AGAIN'),lambda:s.assert_state(4,4),
            s.message(3,'Move SL to 3017',2),s.message(4,'Close this here',2),
            lambda:s.assert_state(4,2),s.message(5,'Close this here',1),lambda:s.assert_state(4,0)])
        self.assertEqual(f.decision(2)['outcome'],'CONTEXT_ENTRY_OPEN_PAIR')

    def removed_contract(self, mid):
        from trading_app.p2.schemas import MessageEventKind
        return lambda: (self.f.event('', mid, kind=MessageEventKind.DELETE),)

    def reentry_from_unfilled_contract(self):
        s = self.s
        s.price(2995, 2995.2)
        return [self.h.details(1, None), lambda: s.assert_state(0, 0),
                s.message(2, 'ENTER AGAIN', before=lambda: s.price(2999.5, 2999.7)),
                lambda: s.assert_state(2, 2)]

    def test_deleted_contract_of_settled_reentry_does_not_block_new_buy_details_and_close(self):
        s, f = self.s, self.f
        s.run_stream([
            *self.reentry_from_unfilled_contract(), s.message(3, 'Close this here', 2),
            lambda: s.assert_state(2, 0), self.removed_contract(1),
            s.message(5, 'Open gold buys', before=lambda: s.price(3000.8, 3001)),
            self.h.details(6, None, 'BUY'),
            s.message(7, 'Close + 10 pips profit', 6, lambda: s.price(3002, 3002.2)),
        ])
        self.assertEqual(f.decision(5)['outcome'], 'PROVISIONAL_OPEN_PAIR')
        self.assertEqual(f.decision(6)['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        s.assert_state(4, 0)
        before = len(f.calls)
        f.c.persist([s.saved[7]])
        self.assertEqual(len(f.calls), before)
        s.assert_state(4, 0)

    def test_deleted_contract_of_open_reentry_cannot_retarget_an_unrelated_close(self):
        s, f = self.s, self.f
        s.run_stream([
            *self.reentry_from_unfilled_contract(), self.removed_contract(1),
            s.message(4, 'Open gold buys', before=lambda: s.price(3000.8, 3001)),
            self.h.details(5, None, 'BUY'),
            s.message(6, 'Close + 10 pips profit', 5, lambda: s.price(3002, 3002.2)),
        ])
        self.assertEqual(f.decision(4)['outcome'], 'PROVISIONAL_OPEN_PAIR')
        self.assertEqual(f.decision(5)['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        s.assert_state(4, 2)
        self.assertTrue(all(pos.type == 1 for pos in f.n.positions))

    def test_missing_parent_keeps_entry_proof_strict_and_needs_exact_owned_scope(self):
        from copy import deepcopy
        from trading_app.p2.demo.context_entry import missing_historical_contract, verify
        s, f = self.s, self.f

        def check_proof():
            rec = next(r for r in f.c.engine.read()['signals'].values() if r.get('context_entry'))
            row = f.c.journal.rows[rec['revision']]
            self.assertTrue(missing_historical_contract(f.c, rec, row['key']))
            with self.assertRaisesRegex(ValueError, 'SOURCE_MISSING_OR_CHANGED'):
                verify(f.c, rec)
            self.assertFalse(f.c.proof_valid())
            corrupted = deepcopy(rec)
            corrupted['context_entry']['contract_digest'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'SOURCE_MISSING_OR_CHANGED'):
                missing_historical_contract(f.c, corrupted, row['key'])
            with self.assertRaisesRegex(ValueError, 'SOURCE_MISSING_OR_CHANGED'):
                missing_historical_contract(f.c, rec, row['key'] + '0')

        s.run_stream([
            *self.reentry_from_unfilled_contract(), self.removed_contract(1), check_proof,
            s.message(3, 'Close this here'), s.message(4, 'Close this here', 1),
            s.message(5, 'ENTER AGAIN', 1), lambda: s.assert_state(2, 2),
            s.message(6, 'Close this here', 2), lambda: s.assert_state(2, 0),
        ])
        self.assertEqual(f.decision(5)['outcome'], 'P2_REENTRY_SOURCE_MISSING_OR_CHANGED')

    def test_missing_contract_does_not_guess(self):
        s,f=self.s,self.f
        s.run_stream([s.message(1,'ENTER AGAIN'),s.message(2,'OPEN GOLD SELLS'),
                      s.message(3,'ENTER AGAIN'),lambda:s.assert_state(2,2)])
        self.assertEqual(f.decision(1)['outcome'],'P2_REENTRY_SOURCE_MISSING_OR_CHANGED')
        self.assertEqual(f.decision(3)['outcome'],'P2_REENTRY_COMPLETE_CONTRACT_REQUIRED')

    def test_unknown_reply_does_not_fall_back_to_latest(self):
        s,f=self.s,self.f
        s.run_stream([self.h.details(1,None),s.message(2,'ENTER AGAIN',999),lambda:s.assert_state(2,2)])
        self.assertEqual(f.decision(2)['outcome'],'P2_REENTRY_SOURCE_MISSING_OR_CHANGED')

    def test_old_contract_does_not_supply_new_entry(self):
        s,f=self.s,self.f
        def later():
            f.n.clock.sleep(301)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        s.run_stream([self.h.details(1,None),s.message(2,'ENTER AGAIN',before=later),lambda:s.assert_state(2,2)])
        self.assertEqual(f.decision(2)['outcome'],'P2_REENTRY_CONTEXT_NOT_FRESH')

    def test_lost_ack_never_reenters(self):
        s,f=self.s,self.f
        f.n.behaviors=['lost_ack']
        s.run_stream([self.h.details(1,None),s.message(2,'ENTER AGAIN')],complete=False)
        s.assert_state(1,1,healthy=False)
        self.assertEqual(len(f.b.read()['attempts']),1)

    def test_context_source_changed_before_reentry_is_blocked(self):
        from dataclasses import replace
        from trading_app.p2.schemas import MessageEventKind
        s,f=self.s,self.f
        def edited():
            event=replace(s.saved[1],kind=MessageEventKind.EDIT,text='OPEN GOLD BUYS',
                          edited_at=f.n.clock.now(),observed_at=f.n.clock.now())
            return (event,)
        s.run_stream([self.h.details(1,None),edited,s.message(2,'ENTER AGAIN'),lambda:s.assert_state(2,2)])
        self.assertNotEqual(f.decision(2)['outcome'],'CONTEXT_ENTRY_OPEN_PAIR')

    def test_future_and_cross_channel_reply_sources_are_rejected(self):
        from copy import deepcopy
        from trading_app.p2.demo.context_entry import derive
        s,f=self.s,self.f
        s.run_stream([self.h.details(1,None),s.message(2,'ENTER AGAIN',999)])
        row=next(r for r in f.c.journal.rows.values() if r['observation']['message_id']==2)
        other=deepcopy(row);other['observation']['reply_to_message_id']=1
        other['observation']['reply_to_chat_id']=12345
        with self.assertRaisesRegex(ValueError,'CROSS_CHANNEL'):derive(f.c,other)
        other['observation']['reply_to_chat_id']=None
        source=next(r for r in f.c.journal.rows.values() if r['observation']['message_id']==1)
        other['observation']['message_id']=0
        other['observation']['published_at']=source['observation']['published_at']
        with self.assertRaisesRegex(ValueError,'CONTEXT_NOT_FRESH'):derive(f.c,other)

    def test_first_eligible_reentry_validates_same_receipt(self):
        s,f=self.s,self.f
        f.c.proof_path.unlink(missing_ok=True)
        s.price(2995,2995.2)
        s.run_stream([self.h.details(1,None),lambda:s.assert_state(0,0),
            s.message(2,'ENTER AGAIN',before=lambda:s.price(2999.5,2999.7)),lambda:s.assert_state(2,2)])
        self.assertEqual(f.decision(2)['outcome'],'CONTEXT_ENTRY_OPEN_PAIR')
        self.assertTrue(f.c.proof_valid())
