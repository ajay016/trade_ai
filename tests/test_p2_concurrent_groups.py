"""Actual controller/native-adapter sequences against invented multi-group fills."""
from dataclasses import replace
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo_controller as controllers
import test_p2_management_execution as fixtures
from trading_app.p2.demo.concurrency import configure, POLICY
from trading_app.p2.demo.controller import seal
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.signals.synthetic import envelope
from trading_app.p2.storage.journal import atomic_json


class ConcurrentTests(TestCase):
    def setUp(self):
        original=controllers.ControllerTests.rehearse
        def setup_policy(f):
            b=f.f.broker;path=b.path.with_name('concurrency_approval.json')
            value=dict(policy=POLICY,scope='owner_demo',account_key=b.account_key(),
                       settings_digest=f.settings.digest,max_groups=2,
                       gross_risk_limit_usd=f.settings.max_combined_risk_usd)
            atomic_json(path,seal(value,f.secret));configure(b,path,f.secret)
            original(f)
        with patch.object(controllers.ControllerTests,'rehearse',setup_policy):
            self.f=fixtures.ManagementExecutionTests();self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.b=self.c.broker
        self.policy=self.b.path.with_name('concurrency_approval.json')
        self.quote()

    def quote(self,bid=3000.8):
        self.f.f.f.clock.sleep(.1)
        self.f.m.raw.bid=bid;self.f.m.raw.ask=bid+.2
        self.f.m.raw.time_msc=int(self.c.clock().timestamp()*1000)

    def enter(self,mid=10,text=None):
        self.quote();e=self.f.f.event(mid)
        if text is not None:e=replace(e,text=envelope(text))
        self.c.persist([e]);return e

    def update(self,text,mid,reply):
        self.quote(3007)
        e=replace(self.f.f.event(mid),text=text,reply_to_message_id=reply)
        self.c.persist([e]);return e

    def test_two_independent_groups_remain_open(self):
        self.assertEqual(len(self.f.f.f.positions),2)
        self.enter()
        self.assertEqual(len(self.f.f.f.positions),4)
        self.assertEqual(len(self.c.engine.read()['signals']),2)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_reply_to_older_group_closes_only_its_tp1_and_protects_its_runner(self):
        old_ids={p.identifier for p in self.f.f.f.positions}
        self.enter();new_ids={p.identifier for p in self.f.f.f.positions}-old_ids
        self.update('Close TP1 here',11,2)
        self.assertEqual(len(self.f.f.f.positions),3)
        old=[p for p in self.f.f.f.positions if p.identifier in old_ids]
        self.assertEqual(len(old),1);self.assertEqual(old[0].sl,old[0].price_open)
        self.assertTrue(all(p.sl==2990 for p in self.f.f.f.positions if p.identifier in new_ids))

    def test_sl_and_tp_amendments_do_not_leak_between_groups(self):
        old_ids={p.identifier for p in self.f.f.f.positions};self.enter()
        self.update('Move SL to 3003',11,2)
        self.update('Move TP2 to 3030',12,10)
        for p in self.f.f.f.positions:
            self.assertEqual(p.sl,3003 if p.identifier in old_ids else 2990)
            if p.identifier in old_ids:self.assertIn(p.tp,(3010,3020))
        self.assertEqual(sum(p.tp==3030 for p in self.f.f.f.positions),1)

    def test_third_group_rejection_does_not_halt_or_cancel_existing_groups(self):
        self.enter();self.enter(11)
        self.assertEqual(len(self.f.f.f.positions),4)
        self.assertFalse(self.c.engine.read()['halted'])
        self.assertIn('P2_GROUP_COUNT_LIMIT',self.c.execution_reasons)
        self.update('Close TP2 here',12,2)
        self.assertEqual(len(self.f.f.f.positions),3)

    def test_gross_risk_not_per_group_budget_blocks_without_halt(self):
        self.f.m.order_calc_profit=lambda side,symbol,volume,start,sl:(sl-start)*100*volume*(1 if side==0 else -1)
        self.enter(text='BUY GOLD @ 3000-3002\nSL: 2980\nTP1: 3010\nTP2: 3020')
        self.assertEqual(len(self.f.f.f.positions),2)
        self.assertIn('P2_GROUP_GROSS_RISK_LIMIT',self.c.execution_reasons)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_unscoped_close_uses_latest_entry_and_preserves_older_group(self):
        older={p.identifier for p in self.f.f.f.positions}
        self.enter();before=len(self.f.calls)
        self.update('Close TP1 here',11,None)
        self.assertEqual(len(self.f.calls),before+2)  # Latest TP1 close plus its runner SL.
        self.assertEqual(len(self.f.f.f.positions),3)
        self.assertEqual({p.identifier for p in self.f.f.f.positions if p.identifier in older},older)
        self.assertTrue(all(p.sl==2990 for p in self.f.f.f.positions if p.identifier in older))

    def test_explicit_buy_basket_closes_both_buy_groups(self):
        self.enter()
        self.update('Close gold buys with - 20 pips',11,None)
        self.assertEqual(len(self.f.f.f.positions),0)
        self.assertEqual(len(self.f.calls),4)

    def test_restart_retains_targeting_and_duplicates_do_not_reopen(self):
        e=self.enter()
        self.c=self.f.f.make_controller()
        self.c.persist([e]);self.update('Close TP2 here',11,10)
        self.assertEqual(len(self.f.f.f.positions),3)
        self.assertEqual(len(self.f.f.f.sends),4)

    def test_revoked_policy_prevents_next_entry(self):
        self.policy.unlink();self.enter()
        self.assertEqual(len(self.f.f.f.sends),2)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_policy_revoked_between_allocations_stops_second_send(self):
        original=self.f.m.order_send
        def revoke(request):
            result=original(request);self.policy.unlink();return result
        with patch.object(self.f.m,'order_send',side_effect=revoke):self.enter()
        self.assertEqual(len(self.f.f.f.sends),3)
        self.assertTrue(self.c.engine.read()['halted'])

    def test_missing_policy_keeps_new_broker_single_group(self):
        self.policy.unlink();b=self.f.f.f.make_broker()
        configure(b,self.policy,self.f.f.secret)
        self.assertEqual(b.max_active_groups,1)

    def test_closed_group_releases_slot_without_disturbing_other_group(self):
        self.enter()
        self.update('Close TP1 here',11,2);self.update('Close TP2 here',12,2)
        self.assertEqual(len(self.f.f.f.positions),2)
        self.enter(13)
        self.assertEqual(len(self.f.f.f.positions),4)
        self.assertEqual(len(self.c.engine.read()['signals']),3)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_foreign_position_blocks_new_group(self):
        p=deepcopy(self.f.f.f.positions[0]);p.identifier=99999;p.ticket=99998
        self.f.f.f.positions.append(p);self.enter()
        self.assertEqual(len(self.f.f.f.sends),2)
        self.assertEqual(len(self.f.f.f.positions),3)

    def test_lost_first_ack_of_second_group_does_not_resend(self):
        self.f.f.f.behaviors=['lost_ack']
        e=self.enter()
        self.assertEqual(len(self.f.f.f.sends),3)
        self.assertTrue(self.c.engine.read()['halted'])
        self.c=self.f.f.make_controller();self.c.persist([e])
        self.assertEqual(len(self.f.f.f.sends),3)
        self.assertEqual(len(NativeGroups(self.b).store().read()['groups']),2)

    def test_opposite_independent_signal_does_not_replace_old_group(self):
        self.b.replacement_enabled=True;self.c.engine.replacement_enabled=True
        self.enter(text='SELL GOLD @ 3000-3002\nSL: 3010\nTP1: 2990\nTP2: 2980')
        self.assertEqual(len(self.f.f.f.positions),4)
        self.assertEqual(len(self.f.calls),0)
        self.assertFalse(self.c.engine.read().get('replacements'))

    def test_forged_account_policy_rejected(self):
        value=dict(policy=POLICY,scope='owner_demo',account_key='wrong',
                   settings_digest=self.b.settings.digest,max_groups=2,
                   gross_risk_limit_usd=self.b.settings.max_combined_risk_usd)
        atomic_json(self.policy,seal(value,self.f.f.secret))
        with self.assertRaisesRegex(ValueError,'APPROVAL_INVALID'):
            configure(self.b,self.policy,self.f.f.secret)


class ConcurrentPendingTests(TestCase):
    def setUp(self):
        import test_p2_pending_native as pending
        self.f=pending.PendingNativeTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.b=self.f.f.broker
        # Injected policy guard in fake-only native tests; no owner policy files.
        self.b.max_active_groups=2;self.b.concurrency_guard=lambda:None

    def test_second_pending_group_does_not_cancel_first(self):
        self.f.execute();original={o.ticket for o in self.f.pending}
        self.f.execute(self.f.next_row())
        self.assertEqual(len(self.f.pending),4)
        self.assertTrue(original<={o.ticket for o in self.f.pending})
        self.assertTrue(all(c['action']==self.f.m.TRADE_ACTION_PENDING for c in self.f.calls))

    def test_two_filled_groups_reconcile_without_replacing(self):
        self.f.execute();self.f.execute(self.f.next_row())
        for order in list(self.f.pending):self.f.fill(order)
        state=self.f.f.engine.reconcile(self.b)
        self.assertEqual(len(self.f.f.positions),4)
        self.assertTrue(all(r['state']=='OPEN_PAIR' for r in state['signals'].values()))
        self.assertEqual(NativeGroups(self.b).sync()['status'],'RECONCILED')
