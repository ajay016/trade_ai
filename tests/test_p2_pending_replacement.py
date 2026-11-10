"""Whole product receipt -> controller -> native pending replacement sequences."""
from unittest.mock import patch
import test_p2_product_pending_sequences as fixtures


class PendingReplacementTests(fixtures.ProductPendingSequences):
    def idea(self):
        return super().idea().replace('2982', '2998')

    def replacement(self, price='2999'):
        return 'Change buy limit to this\n' + self.idea().replace('LIMIT 3000', 'LIMIT ' + price)

    def outcome(self):
        return self.a.client.acknowledge.call_args.args[1]['decision']['outcome']

    def test_replace_both_then_fill_manage_and_consecutive_entry(self):
        self.send(self.idea(), 1)
        old = {o.ticket for o in self.pending.pending}
        self.send(self.replacement(), 2)
        self.assertEqual(self.outcome(), 'PENDING_REPLACEMENT_PENDING_PAIR')
        self.assertEqual(len(self.pending.pending), 2)
        self.assertFalse(old & {o.ticket for o in self.pending.pending})
        self.assertEqual({o.price_open for o in self.pending.pending}, {2999})
        self.f.m.raw.bid = 2998.7; self.f.m.raw.ask = 2998.9
        self.pending.tick(); self.c.status('CONNECTED_IDLE')
        self.f.m.raw.bid = 3002; self.f.m.raw.ask = 3002.2
        self.send('OPEN NEW GOLD SELLS', 3)
        self.send('Close TP1 here and move SL to entry', 4, 2)
        self.assertEqual(len(self.f.n.positions), 3, self.outcome())
        buy = [p for p in self.f.n.positions if p.type == 0]
        self.assertEqual(len(buy), 1)
        self.assertEqual(buy[0].sl, buy[0].price_open)
        self.send('Close TP2 here', 5, 2)
        self.assertEqual(len(self.f.n.positions), 2)

    def test_wrong_reply_and_ambiguous_pairs_leave_all_orders_unchanged(self):
        self.send(self.idea(), 1)
        self.send(self.idea(), 2)
        before = [vars(o).copy() for o in self.pending.pending]
        self.send(self.replacement(), 3, 999)
        self.assertIn('TARGET_AMBIGUOUS_OR_MISSING', self.outcome())
        self.send(self.replacement(), 4)
        self.assertIn('TARGET_AMBIGUOUS_OR_MISSING', self.outcome())
        self.assertEqual(before, [vars(o) for o in self.pending.pending])
        self.send(self.replacement(), 5, 1)
        self.assertEqual(self.outcome(), 'PENDING_REPLACEMENT_PENDING_PAIR')
        self.assertEqual(len(self.pending.pending), 4)
        self.assertEqual([vars(o) for o in self.pending.pending[:2]], before[2:])

    def test_invalid_new_geometry_does_not_cancel_old_pair(self):
        self.send(self.idea(), 1)
        tickets = [o.ticket for o in self.pending.pending]
        self.send(self.replacement('3004'), 2, 1)
        self.assertIn('LIMIT_NOT_RESTING', self.outcome())
        self.assertEqual(tickets, [o.ticket for o in self.pending.pending])

    def test_lost_cancel_ack_and_duplicate_delivery_send_only_one_replacement(self):
        from trading_app.p2.demo.account_messages import process_once
        self.send(self.idea(), 1)
        original = self.f.m.order_send
        def lost(request):
            result = original(request)
            if request['action'] == 8:
                raise TimeoutError('lost cancel reply')
            return result
        with patch.object(self.f.m, 'order_send', side_effect=lost):
            self.send(self.replacement(), 2, 1)
        self.assertEqual(self.outcome(), 'PENDING_REPLACEMENT_PENDING_PAIR')
        process_once(self.a.session, self.a.client)
        self.assertEqual(len(self.f.n.sends), 4)
        self.assertEqual(len(self.pending.pending), 2)

    def test_fill_during_second_cancel_never_places_replacement_or_closes_fill(self):
        self.send(self.idea(), 1)
        original = self.f.m.order_send
        calls = []
        def race(request):
            if request['action'] == 8:
                calls.append(request)
                if len(calls) == 2:
                    self.f.m.raw.bid = 2999.7; self.f.m.raw.ask = 2999.9
                    self.pending.tick()
                    raise TimeoutError('fill won cancellation race')
            return original(request)
        with patch.object(self.f.m, 'order_send', side_effect=race):
            self.send(self.replacement(), 2, 1)
        self.assertIn('PENDING_ACTIVATED', self.outcome())
        self.assertEqual(len(self.f.n.sends), 2)
        self.assertEqual(len(self.f.n.positions), 1)
        self.c.status('CONNECTED_IDLE')
        self.assertIsNone(self.c.execution_error)

    def test_unconfirmed_cancel_stops_replacement_without_resending(self):
        self.send(self.idea(), 1)
        original=self.f.m.order_send
        removes=[]
        def unknown(request):
            if request['action']==8:
                removes.append(request['order'])
                raise TimeoutError('no conclusive reply or history')
            return original(request)
        with patch.object(self.f.m,'order_send',side_effect=unknown):
            self.a.send(self.replacement(), 2, 1)
        self.assertEqual(len(removes), 1)
        self.assertEqual(len(self.f.n.sends), 2)
        self.assertEqual(len(self.pending.pending), 2)
        self.assertTrue(self.c.engine.read()['halted'])

    def test_freshness_and_disabled_pending_do_not_cancel(self):
        from trading_app.p2.demo.account_messages import process_once
        self.send(self.idea(), 1)
        tickets=[o.ticket for o in self.pending.pending]
        job=self.a.job(self.replacement(), 2, 1, capture='HISTORICAL_BACKFILL')
        self.a.client.claim.return_value=job
        process_once(self.a.session,self.a.client)
        self.assertEqual(tickets,[o.ticket for o in self.pending.pending])
        with patch.object(self.c.engine,'pending_enabled',False):
            self.send(self.replacement(), 3, 1)
        self.assertEqual(tickets,[o.ticket for o in self.pending.pending])

    def test_at_capacity_replacement_does_not_need_fourth_group(self):
        # A lower broker-calculated exposure permits three test groups under
        # exactly the same policy. No settings or limits are changed.
        with patch.object(self.f.m,'order_calc_profit',return_value=-1):
            for mid in (1,2,3):self.send(self.idea(),mid)
            self.assertEqual(len(self.pending.pending),6)
            other=[vars(o).copy() for o in self.pending.pending[2:]]
            self.send(self.replacement(),4,1)
            self.assertEqual(self.outcome(),'PENDING_REPLACEMENT_PENDING_PAIR')
            self.assertEqual(len(self.pending.pending),6)
            self.assertEqual(other,[vars(o) for o in self.pending.pending[:4]])

    def test_unrelated_open_pair_is_not_modified_by_replacement(self):
        self.send('OPEN GOLD SELLS',1)
        positions=[vars(p).copy() for p in self.f.n.positions]
        self.send(self.idea(),2)
        self.send(self.replacement(),3,2)
        self.assertEqual(self.outcome(),'PENDING_REPLACEMENT_PENDING_PAIR')
        self.assertEqual(positions,[vars(p) for p in self.f.n.positions])

    def test_reply_side_conflict_and_malformed_replacement_never_cancel(self):
        self.send(self.idea(),1)
        before=[vars(o).copy() for o in self.pending.pending]
        self.send(self.replacement().replace('Change buy','Change sell'),2,1)
        self.assertEqual(before,[vars(o) for o in self.pending.pending])
        self.send('Do not '+self.replacement(),3,1)
        self.assertEqual(before,[vars(o) for o in self.pending.pending])

    def test_replacement_session_restart_preserves_exact_pending_tickets(self):
        from trading_app.p2.demo.account_session import AccountSession
        self.send(self.idea(),1)
        self.send(self.replacement(),2,1)
        tickets=[o.ticket for o in self.pending.pending]
        self.a.session.__exit__(None,None,None)
        self.f.b=self.f.f.make();self.c=self.f.make()
        self.a.session=AccountSession(self.f.f.binding,self.f.f.root,lambda _:self.c)
        self.a.session.__enter__();self.addCleanup(self.a.session.__exit__,None,None,None)
        self.assertEqual(tickets,[o.ticket for o in self.pending.pending])
        self.assertEqual(len(self.f.n.sends),4)
        self.send('CANCEL',3,2)
        self.assertFalse(self.pending.pending)


class LiveModePendingReplacementTests(PendingReplacementTests):
    """Same code and injected API, live-mode identity only; no real orders."""
    environment='live'
