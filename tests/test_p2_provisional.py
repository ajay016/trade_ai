"""Full short-call / details / management sequences with fake native fills only."""
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
import json
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo_controller as fixtures
from trading_app.p2.demo.controller import seal
from trading_app.p2.demo.concurrency import configure, POLICY
from trading_app.p2.demo.provisional import read
from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.storage.journal import atomic_json


class ProvisionalTests(TestCase):
    def setUp(self):
        self.f = fixtures.ControllerTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.c = self.f.controller; self.n = self.f.f; self.b = self.n.broker; self.m = self.n.m
        self.b.management_enabled = True; self.b.management_guard = lambda: None
        self.m.TRADE_ACTION_SLTP = 6; self.m.spec.trade_tick_size = .001
        self.calls = []; self.behavior = None
        original = self.m.order_send
        def send(request):
            if 'position' not in request:
                result = original(request)
                for d in self.n.deals:
                    d.time_msc = int(self.n.clock.now().timestamp()*1000)
                return result
            self.calls.append(dict(request))
            if self.behavior == 'reject': return Bag(retcode=10016)
            if self.behavior == 'lost_unconfirmed': raise TimeoutError('No broker result available')
            index = next(i for i,p in enumerate(self.n.positions) if p.ticket == request['position'])
            if request['action'] == 6:
                self.n.positions[index].sl = request['sl']; self.n.positions[index].tp = request['tp']
            else:
                self.n.close(index, 5)
                self.n.deals[-1].comment=request['comment']
                self.n.deals[-1].time_msc = int(self.n.clock.now().timestamp()*1000)
                self.n.deals[-1].reason = 0
            if self.behavior == 'lost': raise TimeoutError('fake management acknowledgement loss')
            return Bag(retcode=10009)
        self.m.order_send = send
        policy = self.n.root/'concurrent.json'
        atomic_json(policy, seal(dict(policy=POLICY, scope='owner_demo', account_key=self.b.account_key(),
            settings_digest=self.b.settings.digest, max_groups=2, linked_entries=True,
            gross_risk_limit_usd=self.b.settings.max_combined_risk_usd), self.f.secret))
        configure(self.b, policy, self.f.secret)

    def event(self, body, mid, **kw):
        self.n.clock.sleep(.1)
        self.m.raw.time_msc = int(self.n.clock.now().timestamp()*1000)
        return replace(self.f.event(mid), text=body, **kw)

    def emit(self, body, mid, **kw):
        e = self.event(body, mid, **kw); self.c.persist([e]); return e

    def detail(self, mid=2, reply=None, sl=2998):
        return self.emit(f'NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3020\nSL: {sl}\n'
                         'Trade accordingly and only trade with money you can afford to LOSE',
                         mid, reply_to_message_id=reply)

    def decision(self, mid):
        return next(r.get('demo_decision', {}) for r in self.f.journal.rows.values()
                    if r['observation']['message_id']==mid)

    def test_open_with_triple_lotsize_uses_only_account_policy(self):
        self.emit('OPEN NEW GOLD SELLS\n\nTRIPLE LOTSIZE JUST DO IT', 1)
        self.assertEqual(len(self.n.sends),2,self.decision(1))
        self.assertTrue(all(Decimal(str(r['volume']))==Decimal(self.b.settings.lots_per_allocation)
                            for r in self.n.sends))

    def test_first_call_details_and_close_using_details_reply(self):
        self.emit('OPEN GOLD BUY', 1)
        self.assertEqual(len(self.n.sends), 2, self.decision(1))
        self.assertTrue(self.c.proof_valid())
        before = [p.identifier for p in self.n.positions]
        self.detail()
        self.assertEqual(len(self.n.sends), 2)
        self.assertEqual([p.identifier for p in self.n.positions], before)
        self.assertEqual([p.sl for p in self.n.positions], [2998,2998])
        self.assertEqual([p.tp for p in self.n.positions], [3010,3020])
        self.assertEqual(self.decision(2)['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        self.m.raw.bid=3007; self.m.raw.ask=3007.2
        self.emit('Close TP1 here',3,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),1,self.decision(3))
        self.assertEqual(self.n.positions[0].sl,self.n.positions[0].price_open)
        self.emit('Close TP2 here',4,reply_to_message_id=2)
        self.assertFalse(self.n.positions,self.decision(4))

    def test_details_recapture_when_a_position_changes_during_read(self):
        from trading_app.p2.demo import workflow_binding
        self.emit('OPEN GOLD BUY', 1)
        capture = workflow_binding.capture
        reads = []
        def changing_once(*args, **kwargs):
            reads.append(True)
            if len(reads) == 1:
                raise ValueError('P2_BINDING_SNAPSHOT_CHANGED')
            return capture(*args, **kwargs)
        with patch.object(workflow_binding, 'capture', side_effect=changing_once):
            self.detail()
        self.assertGreaterEqual(len(reads), 2)
        self.assertEqual(self.decision(2)['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual(len(self.n.sends), 2)

    def test_three_target_details_amend_existing_pair_to_first_and_third(self):
        self.emit('OPEN GOLD BUY', 1)
        tickets = [p.identifier for p in self.n.positions]
        self.emit('NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3011\nTP3: 3020\nSL: 2998\n'
                  'Trade accordingly and only trade with money you can afford to LOSE', 2, reply_to_message_id=1)
        self.assertEqual(self.decision(2)['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual([p.identifier for p in self.n.positions], tickets)
        self.assertEqual([p.tp for p in self.n.positions], [3010, 3020])

    def test_reviewed_short_call_sequence_uses_same_positions(self):
        self.emit('Anyways!!!!\nOPEN GOLD BUYS NOW', 1)
        self.assertEqual(len(self.n.sends), 2, self.decision(1))
        identities = [p.identifier for p in self.n.positions]
        self.detail()
        self.assertEqual([p.identifier for p in self.n.positions], identities)
        self.m.raw.bid=3007; self.m.raw.ask=3007.2
        self.emit('Close TP1 here', 3, reply_to_message_id=2)
        self.assertEqual(len(self.n.positions), 1)
        self.assertEqual(self.n.positions[0].sl, self.n.positions[0].price_open)
        self.emit('Close TP2 here', 4, reply_to_message_id=2)
        self.assertFalse(self.n.positions)
        self.emit('OK!\nNew scalp.\nNOW OPEN GOLD SELLS', 5)
        self.assertEqual(len(self.n.positions), 2, self.decision(5))
        self.assertTrue(all(p.type == self.m.ORDER_TYPE_SELL for p in self.n.positions))
        counts = len(self.n.sends), len(self.calls)
        self.c.persist([observation_from_row(r) for r in list(self.f.journal.rows.values())])
        self.assertEqual((len(self.n.sends), len(self.calls)), counts)

    def test_again_entry_does_not_close_existing_pair(self):
        self.emit('OPEN GOLD SELLS', 1)
        first = {p.identifier for p in self.n.positions}
        self.emit('Open again gold sells', 2)
        self.assertEqual(len(self.n.positions), 4, self.decision(2))
        self.assertTrue(first <= {p.identifier for p in self.n.positions})
        self.assertFalse(self.calls)  # "Again" is not a close or replace instruction.
        self.emit('NOW OPEN GOLD SELLS', 3)
        self.assertEqual(len(self.n.positions), 4, self.decision(3))
        self.assertEqual(len(self.n.sends), 4)  # Existing two-group policy still applies.

    def test_explicit_short_hedge_details_and_closes_retain_parent(self):
        self.emit('OPEN GOLD BUYS', 1)
        parent = {p.identifier: (p.sl, p.tp) for p in self.n.positions}
        hedge = self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open', 2,
                          reply_to_message_id=1)
        self.assertEqual(len(self.n.positions), 4, self.decision(2))
        child = next(r for r in self.c.engine.read()['signals'].values() if r.get('entry_lineage'))
        self.assertEqual(child['entry_lineage']['role'], 'HEDGE')
        self.assertEqual(child['provisional_entry']['role'], 'HEDGE')
        self.emit('NEW TRADE IDEA\nSELL GOLD @ 3000\nSL: 3004\nTP1: 2998\nTP2: 2990\n'
                  'Trade accordingly and only trade with money you can afford to LOSE', 3)
        self.assertEqual(self.decision(3)['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual(len(self.n.sends), 4)
        self.assertEqual({p.identifier: (p.sl,p.tp) for p in self.n.positions if p.identifier in parent}, parent)
        self.m.raw.bid=2997; self.m.raw.ask=2997.2
        self.emit('Close TP1 here', 4, reply_to_message_id=3)
        sells = [p for p in self.n.positions if p.type == self.m.ORDER_TYPE_SELL]
        self.assertEqual(len(sells), 1, self.decision(4))
        self.assertEqual(sells[0].sl, sells[0].price_open)
        self.emit('Close TP2 here', 5, reply_to_message_id=3)
        self.assertEqual({p.identifier for p in self.n.positions}, set(parent))
        self.c = self.f.make_controller()
        self.c.persist([hedge])
        self.assertEqual(len(self.n.sends), 4)

    def test_buy_hedge_against_sell_parent(self):
        self.emit('OPEN GOLD SELLS', 1)
        self.emit('Opening gold buys aswell for the hedge', 2, reply_to_message_id=1)
        self.assertEqual(len(self.n.positions), 4, self.decision(2))
        self.assertEqual(sum(p.type == self.m.ORDER_TYPE_BUY for p in self.n.positions), 2)
        self.c.status('CONNECTED_IDLE')
        self.assertEqual(json.loads(self.c.report_path.read_text())['provisional_hedge_policy'],
                         'EXPLICIT_HEDGE_V1')

    def test_hedge_hold_supersedes_unsent_parent_close(self):
        from trading_app.p2.demo.management_execution import read as management_read
        from trading_app.p2.demo.workflow_execution import poll_conditions
        self.emit('OPEN GOLD BUYS', 1)
        parent = {p.identifier for p in self.n.positions}
        self.emit('Close at entry', 2, reply_to_message_id=1)
        saved = next(e for e in management_read(self.b)['events'].values()
                     if e['source'].endswith(':2'))
        self.assertEqual(saved['status'], 'WAITING_PRICE')
        self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open', 3)
        self.assertEqual(len(self.n.positions), 4, self.decision(3))
        saved = next(e for e in management_read(self.b)['events'].values()
                     if e['source'].endswith(':2'))
        self.assertEqual(set(saved['target_outcomes'].values()), {'SUPERSEDED_BY_NEW_INSTRUCTION'})
        self.m.raw.bid=3005; self.m.raw.ask=3005.2
        poll_conditions(self.c)
        self.assertTrue(parent <= {p.identifier for p in self.n.positions})
        self.assertFalse(self.calls)

    def test_hedge_hold_does_not_hide_failed_close_submission(self):
        self.emit('OPEN GOLD BUYS', 1)
        self.behavior = 'reject'
        self.emit('Close gold buys', 2, reply_to_message_id=1)
        self.assertTrue(self.calls)
        self.behavior = None
        self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open', 3)
        self.assertEqual(len(self.n.sends), 2)
        self.assertEqual(self.decision(3)['outcome'], 'SESSION_NOT_ACCEPTING_ORDERS')
        self.assertTrue(self.c.engine.read()['halted'])

    def test_hedge_without_parent_never_becomes_independent(self):
        self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open', 1)
        self.assertFalse(self.n.sends)
        self.assertEqual(self.decision(1)['outcome'], 'P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')

    def test_hedge_wrong_reply_and_historical_source_do_not_enter(self):
        self.emit('OPEN GOLD BUYS', 1)
        self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open', 2, reply_to_message_id=999)
        self.assertEqual(len(self.n.sends), 2)
        self.assertEqual(self.decision(2)['outcome'], 'P2_LINKED_ENTRY_PARENT_AMBIGUOUS_OR_MISSING')
        self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open', 3,
                  reply_to_message_id=1, capture_mode=CaptureMode.BACKFILL)
        self.assertEqual(len(self.n.sends), 2)

    def test_contradictory_or_conditional_hedge_cannot_open(self):
        self.emit('OPEN GOLD BUYS', 1)
        for mid, text in enumerate((
                'Open gold sells\nWe gonna hedge\nKeep gold sells open',
                'Open gold sells\nWe gonna hedge\nIf news is bad',
                'We gonna hedge\nKeep gold buys open'), 2):
            self.emit(text, mid, reply_to_message_id=1)
            self.assertEqual(len(self.n.sends), 2, self.decision(mid))

    def test_short_hedge_lost_ack_preserves_parent_and_does_not_repeat(self):
        self.emit('OPEN GOLD BUYS', 1)
        parent = {p.identifier for p in self.n.positions}
        self.n.behaviors=['lost_ack']
        e = self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open', 2)
        self.assertEqual(len(self.n.sends), 3)
        self.assertTrue(parent <= {p.identifier for p in self.n.positions})
        self.assertTrue(self.c.engine.read()['halted'])
        self.c = self.f.make_controller()
        self.c.persist([e])
        self.assertEqual(len(self.n.sends), 3)

    def test_sell_uses_bid_and_keeps_protection_without_details(self):
        self.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(self.n.positions),2,self.decision(1))
        for p in self.n.positions:
            self.assertEqual(p.type,self.m.ORDER_TYPE_SELL)
            self.assertGreater(p.sl,p.price_open)
            self.assertLess(p.tp,p.price_open)
        record=next(iter(self.c.engine.read()['signals'].values()))
        self.assertLessEqual(Decimal(record['legs'][0]['request']['combined_risk_usd']),
                             Decimal(self.c.settings.max_combined_risk_usd)/2)

    def test_late_details_no_entry_distance_check_and_restart_no_duplicates(self):
        call=self.emit('OPEN GOLD BUYS',1)
        self.n.clock.sleep(1000)
        self.c=self.f.make_controller()
        self.emit('NEW TRADE IDEA\nBUY GOLD @ 2995\nTP1: 3010\nTP2: 3020\nSL: 2994\n'
                  'Trade accordingly and only trade with money you can afford to LOSE',2)
        self.assertEqual(len(self.calls),2,self.decision(2))
        self.c.persist([call])
        self.c.persist([next(observation_from_row(r) for r in self.f.journal.rows.values()
                             if r['observation']['message_id']==2)])
        self.assertEqual(len(self.n.sends),2)
        self.assertEqual(len(self.calls),2)

    def test_extra_group_has_parent_and_third_call_hits_limit(self):
        self.emit('OPEN GOLD BUYS',1)
        self.emit('OPEN EXTRA GOLD BUYS',2,reply_to_message_id=1)
        self.assertEqual(len(self.n.positions),4,self.decision(2))
        children=[r for r in self.c.engine.read()['signals'].values() if r.get('entry_lineage')]
        self.assertEqual(len(children),1)
        self.assertEqual(children[0]['entry_lineage']['role'],'ADDON')
        self.emit('OPEN GOLD BUY',3)
        self.assertEqual(len(self.n.positions),4)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_explicit_extra_missing_parent_opens_independent_pair(self):
        self.emit('OPEN EXTRA GOLD SELLS',1)
        self.assertEqual(len(self.n.sends),2,self.decision(1))
        record=next(iter(self.c.engine.read()['signals'].values()))
        self.assertNotIn('entry_lineage',record)
        self.assertEqual(record['provisional_entry']['entry_link']['mode'],'INDEPENDENT_EXTRA')

    def test_latest_extra_details_do_not_open_third_or_modify_parent(self):
        self.emit('OPEN GOLD BUYS',1)
        parent = {p.identifier: (p.sl, p.tp) for p in self.n.positions}
        self.emit('OPEN EXTRA GOLD BUYS',2,reply_to_message_id=1)
        self.detail(mid=3)
        self.assertEqual(len(self.n.sends),4)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.decision(3)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual({p.identifier:(p.sl,p.tp) for p in self.n.positions if p.identifier in parent},parent)
        self.detail(mid=4,reply=2)
        self.assertEqual(len(self.calls),2,self.decision(4))  # Same protection: confirm without another send.
        self.assertEqual({p.identifier:(p.sl,p.tp) for p in self.n.positions if p.identifier in parent},parent)

    def test_risk_increasing_details_keep_original_protection(self):
        self.m.order_calc_profit=lambda side,symbol,volume,start,end: (end-start)*volume*100*(1 if side==0 else -1)
        self.emit('OPEN GOLD BUYS',1)
        stops=[p.sl for p in self.n.positions]
        self.detail(sl=2900)
        self.assertFalse(self.calls)
        self.assertEqual([p.sl for p in self.n.positions],stops)
        self.assertEqual(self.decision(2)['outcome'],'P2_MANAGEMENT_AGGREGATE_RISK_LIMIT')

    def test_wider_provider_stop_allowed_within_aggregate_cap(self):
        self.m.order_calc_profit=lambda side,symbol,volume,start,end: (end-start)*volume*100*(1 if side==0 else -1)
        self.emit('OPEN GOLD BUY',1)
        self.detail(sl=2980)
        self.assertEqual(len(self.calls),2,self.decision(2))
        self.assertEqual([p.sl for p in self.n.positions],[2980,2980])
        self.assertEqual(len(self.n.sends),2)
        self.m.raw.bid=3005;self.m.raw.ask=3005.2
        self.emit('Close TP1 here and move SL to entry',3,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),1,self.decision(3))
        self.assertEqual(self.n.positions[0].sl,self.n.positions[0].price_open)

    def test_wider_stop_counts_other_open_group(self):
        self.m.order_calc_profit=lambda side,symbol,volume,start,end: (end-start)*volume*100*(1 if side==0 else -1)
        self.emit('OPEN GOLD BUY',1)
        self.emit('OPEN EXTRA GOLD BUYS',2,reply_to_message_id=1)
        self.detail(mid=3,reply=1,sl=2980)
        self.assertFalse(self.calls)
        self.assertEqual(self.decision(3)['outcome'],'P2_MANAGEMENT_AGGREGATE_RISK_LIMIT')

    def test_risk_changed_during_native_preflight_prevents_widening(self):
        self.m.order_calc_profit=lambda side,symbol,volume,start,end: (end-start)*volume*100*(1 if side==0 else -1)
        self.emit('OPEN GOLD BUY',1)
        original=self.m.order_check
        def changed(request):
            result=original(request)
            if request.get('action')==6:
                self.m.order_calc_profit=lambda *args:-1000
            return result
        with patch.object(self.m,'order_check',side_effect=changed):
            self.detail(sl=2980)
        self.assertFalse(self.calls)

    def test_equity_policy_short_call_details_and_tp1_close_sequence(self):
        from trading_app.p2.demo.equity_sizing import POLICY as SIZE_POLICY, PROVIDER_RISK
        from trading_app.p2.demo.native_broker import NativeBroker
        from trading_app.p2.demo.controller import consent
        # New private fake journals emulate a new policy after stopped/flat migration.
        settings=replace(self.f.settings,lots_per_allocation=SIZE_POLICY,max_combined_risk_usd=PROVIDER_RISK)
        self.n.m.account.equity=self.n.m.account.margin_free=self.n.m.account.balance=600
        self.b=NativeBroker(self.n.source,settings,self.n.root/'tier-native.json',
            self.n.root/'tier-engine.json',self.f.secret,clock=self.n.clock.now)
        self.b.management_enabled=True;self.b.management_guard=lambda:None
        self.n.broker=self.b;self.n.settings=settings;self.f.settings=settings
        self.f.approval=self.n.root/'tier-approval.json'
        self.f.proof=self.n.root/'tier-proof.json'
        approval=consent(self.f.approval,settings,self.f.secret,self.n.clock.now(),settings.digest)
        atomic_json(self.f.approval,seal(dict(approval,account_key=self.b.account_key()),self.f.secret))
        policy=self.n.root/'tier-concurrent.json'
        atomic_json(policy,seal(dict(policy=POLICY,scope='owner_demo',account_key=self.b.account_key(),
            settings_digest=settings.digest,max_groups=2,linked_entries=True,
            gross_risk_limit_usd=settings.max_combined_risk_usd),self.f.secret))
        configure(self.b,policy,self.f.secret)
        self.c=self.f.make_controller()
        self.m.order_calc_profit=lambda side,symbol,volume,start,end:(end-start)*volume*100*(1 if side==0 else -1)
        self.emit('OPEN GOLD BUY',1)
        self.assertEqual([p.volume for p in self.n.positions],[.03,.03],self.decision(1))
        self.assertEqual([p.sl for p in self.n.positions],[2981,2981])
        self.assertEqual([p.tp for p in self.n.positions],[3006,3011])
        self.detail(sl=2970)
        self.assertEqual([p.sl for p in self.n.positions],[2970,2970],self.decision(2))
        self.emit('OPEN EXTRA GOLD BUYS',3,reply_to_message_id=1)
        self.assertEqual(len(self.n.positions),4,self.decision(3))
        self.m.raw.bid=3005;self.m.raw.ask=3005.2
        self.emit('Close TP1 here and move SL to entry',4,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),3,self.decision(4))
        self.assertEqual(self.n.positions[0].sl,self.n.positions[0].price_open)
        self.emit('Close TP2 here',5,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),2,self.decision(5))

    def test_duplicates_and_identical_edit_only_enter_once(self):
        e=self.event('OPEN GOLD BUYS',1)
        edit=replace(e,kind=MessageEventKind.EDIT,edited_at=e.published_at)
        self.c.persist([e,edit]);self.c.persist([e,edit])
        self.assertEqual(len(self.n.sends),2,self.decision(1))

    def test_conflicting_batch_and_backfill_never_enter(self):
        e=self.event('OPEN GOLD BUYS',1)
        self.c.persist([e,replace(e,kind=MessageEventKind.EDIT,edited_at=e.published_at,text='OPEN GOLD SELLS')])
        self.emit('OPEN GOLD SELLS',2,capture_mode=CaptureMode.BACKFILL)
        self.assertFalse(self.n.sends)

    def test_stale_call_no_fill(self):
        self.emit('OPEN GOLD BUY',1,published_at=self.n.clock.now()-timedelta(minutes=10))
        self.assertFalse(self.n.sends)

    def test_lost_entry_ack_stops_second_leg_without_resend(self):
        self.n.behaviors=['lost_ack']
        e=self.emit('OPEN GOLD BUY',1)
        self.assertEqual(len(self.n.sends),1)
        self.assertTrue(self.c.engine.read()['halted'])
        self.c=self.f.make_controller();self.c.persist([e])
        self.assertEqual(len(self.n.sends),1)

    def test_lost_amend_ack_preserves_binding_and_no_resend(self):
        self.emit('OPEN GOLD BUY',1)
        self.behavior='lost_unconfirmed';self.detail()
        self.assertEqual(len(self.calls),1)
        self.assertEqual(next(iter(read(self.c)['details'].values()))['status'],'PARTIAL_OR_BLOCKED')
        self.c=self.f.make_controller();self.detail()
        self.assertEqual(len(self.calls),1)

    def test_lost_amend_ack_with_exact_readback_continues_without_resend(self):
        self.emit('OPEN GOLD BUY',1)
        self.behavior='lost';self.detail()
        self.assertEqual(len(self.calls),2)
        self.assertEqual(len({c['position'] for c in self.calls}),2)
        self.c=self.f.make_controller();self.detail()
        self.assertEqual(len(self.calls),2)

    def test_failed_broker_preview_does_not_certify_startup(self):
        with patch.object(self.b,'check_pair',return_value={'blockers':['P2_TEST_REJECT']}):
            self.emit('OPEN GOLD BUY',1)
        self.assertFalse(self.c.proof_valid())
        self.assertFalse(self.n.sends)

    def test_explicit_wrong_side_details_do_not_open_opposite_pair(self):
        self.emit('OPEN GOLD BUY',1)
        self.emit('NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2990\nTP2: 2980\nSL: 3010\n'
                  'Trade accordingly and only trade with money you can afford to LOSE',2,reply_to_message_id=1)
        self.assertEqual(len(self.n.sends),2)
        self.assertEqual(self.decision(2)['outcome'],'P2_PROVISIONAL_DETAILS_SIDE_MISMATCH')

    def test_unrelated_newer_call_blocks_implicit_detail_attachment(self):
        self.emit('OPEN GOLD BUYS',1)
        self.emit('OPEN GOLD SELLS',2)
        self.detail(mid=3)
        self.assertFalse(self.calls)
        self.assertEqual(self.decision(3)['outcome'],'P2_PROVISIONAL_DETAILS_AMBIGUOUS')

    def test_stale_details_leave_protection(self):
        self.emit('OPEN GOLD BUY',1)
        e=self.event('NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3020\nSL: 2998\n'
                     'Trade accordingly and only trade with money you can afford to LOSE',2)
        self.n.clock.sleep(11);self.c.persist([e])
        self.assertFalse(self.calls)
        self.assertEqual(self.decision(2)['outcome'],'P2_PROVISIONAL_STALE_MESSAGE')

    def test_stop_between_preview_and_send_blocks_entry(self):
        original=self.b.check_pair
        def stopped(*args,**kwargs):
            result=original(*args,**kwargs);self.c.engine.stop();return result
        with patch.object(self.b,'check_pair',side_effect=stopped):
            self.emit('OPEN GOLD BUY',1)
        self.assertFalse(self.n.sends)

    def test_second_amend_rejection_is_partial_never_duplicate_entry(self):
        self.emit('OPEN GOLD BUY',1)
        original=self.m.order_send
        def send(request):
            if len(self.calls)==1:self.behavior='reject'
            return original(request)
        with patch.object(self.m,'order_send',side_effect=send):
            self.detail()
        self.assertEqual(len(self.n.sends),2)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.n.positions[0].sl,2998)
        self.assertNotEqual(self.n.positions[1].sl,2998)
        self.assertEqual(next(iter(read(self.c)['details'].values()))['status'],'PARTIAL_OR_BLOCKED')

    def test_double_note_preserves_approved_size(self):
        self.emit('OPEN GOLD BUY\nDOUBLE LOTSIZE',1)
        self.assertEqual(len(self.n.sends),2,self.decision(1))
        self.assertTrue(all(Decimal(str(r['volume']))==Decimal(self.c.settings.lots_per_allocation)
                            for r in self.n.sends))

    def test_parent_details_extra_details_and_separate_closes(self):
        self.emit('OPEN GOLD BUY',1)
        self.detail()
        parent_ids={p.identifier for p in self.n.positions}
        self.emit('OPEN EXTRA GOLD BUYS',3,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),4,self.decision(3))
        self.detail(mid=4,reply=3)
        self.assertEqual(len(self.calls),4,self.decision(4))
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.emit('Close TP1 here',5,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),3,self.decision(5))
        self.emit('Close TP2 here',6,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),2,self.decision(6))
        self.assertTrue(all(p.identifier not in parent_ids for p in self.n.positions))
        self.emit('Close this here',7,reply_to_message_id=4)
        self.assertFalse(self.n.positions,self.decision(7))

    def test_approved_two_hundredths_geometry_respects_same_cap(self):
        from trading_app.p2.demo.provisional import envelope
        from trading_app.p2.demo.engine import candidate, plans
        self.emit('OPEN GOLD BUY',1,capture_mode=CaptureMode.BACKFILL)
        row=next(iter(self.f.journal.rows.values()))
        row=dict(row,observation=dict(row['observation'],capture_mode='LIVE_CAPTURE'))
        settings=replace(self.c.settings,lots_per_allocation='0.02')
        snapshot=self.b.snapshot()
        derived=envelope(row,snapshot,settings,2)
        requests=plans(candidate(derived,self.c.clock(),settings),snapshot,settings,self.c.clock())
        self.assertTrue(all(r['volume']=='0.02' for r in requests))
        self.assertLessEqual(Decimal(requests[0]['combined_risk_usd']),Decimal(settings.max_combined_risk_usd)/2)
