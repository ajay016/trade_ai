"""Full controller/native fake sequences, count policy and deleted ownership."""
from copy import deepcopy
from dataclasses import replace
import json
from unittest import TestCase
from unittest.mock import patch
import test_p2_controller_stream as fixtures
from trading_app.p2.demo.controller import seal,unseal
from trading_app.p2.demo.group_capacity import configure_capacity,POLICY
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.schemas import MessageEventKind
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import atomic_json


class CapacityDeletedTests(TestCase):
    def setUp(self):
        self.s=fixtures.ControllerStreamTests()
        with patch('test_p2_stop_distance.POLICY','EQUITY90_SL32_V1'):self.s.setUp()
        self.addCleanup(self.s.doCleanups);self.f=self.s.f

    def enable(self):
        f=self.f;old=NativeGroups(f.b).path
        if not old.exists():atomic_json(old,NativeGroups(f.b).store().read())
        self.old_bytes=old.read_bytes()
        base=f.n.root/'distance-concurrent.json'
        value=dict(policy=POLICY,account_key=f.b.account_key(),settings_digest=f.b.settings.digest,
            concurrency_digest=fingerprint(unseal(base,f.f.secret)),scope='owner_demo',max_groups=None)
        atomic_json(base.with_name('group_capacity_approval.json'),seal(value,f.f.secret))
        configure_capacity(f.b,base,f.f.secret)
        self.assertEqual(old.read_bytes(),self.old_bytes)
        return base

    def delete(self,mid):
        e=self.f.event('',mid,kind=MessageEventKind.DELETE)
        self.f.c.persist([e])
        self.assertFalse(any(r['observation']['message_id']==mid for r in self.f.f.journal.rows.values()))

    def details(self,mid,reply):
        return self.f.emit('NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2995\nTP2: 2990\nSL: 3020\n'
            'Trade accordingly and only trade with money you can afford to LOSE',mid,reply_to_message_id=reply)

    def test_three_groups_deleted_source_details_basket_tp1_entry_tp2_duplicate(self):
        f=self.f;f.emit('OPEN NEW GOLD SELLS',1);base=self.enable();self.delete(1)
        f.emit('OPEN NEW GOLD SELLS',2);self.details(3,2)
        self.assertEqual(f.decision(3)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        f.emit('OPEN EXTRA GOLD SELLS',4)
        self.assertEqual(len(f.n.positions),6,f.decision(4))
        self.details(5,4)
        self.assertEqual(f.decision(5)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        f.emit('Move all gold stoplosses to 3019',6)
        self.assertEqual([p.sl for p in f.n.positions],[3019]*6,f.decision(6))
        self.s.price(2998,2998.2)
        f.emit('Close TP1 here and move SL to entry',7,reply_to_message_id=1)
        self.assertEqual(len(f.n.positions),5,f.decision(7))
        self.assertEqual(f.n.positions[0].sl,f.n.positions[0].price_open)
        f.emit('Close TP2 here',8,reply_to_message_id=7)
        self.assertEqual(len(f.n.positions),4,f.decision(8))
        f.emit('Close this here',9,reply_to_message_id=3)
        f.emit('Close this here',10,reply_to_message_id=5)
        self.assertFalse(f.n.positions,(f.decision(9),f.decision(10)))
        counts=len(f.n.sends),len(f.calls)
        from trading_app.p2.signals.pipeline import observation_from_row
        f.c.persist([observation_from_row(r) for r in list(f.f.journal.rows.values())])
        self.assertEqual((len(f.n.sends),len(f.calls)),counts)
        self.assertFalse(f.c.engine.read()['halted'])
        self.assertFalse(any(r['observation']['message_id']==1 for r in f.f.journal.rows.values()))

    def test_count_removed_still_blocks_funding_and_unknown_attempts(self):
        f=self.f;self.enable();digest=f.b.settings.digest
        for mid in (1,2,3):f.emit('OPEN NEW GOLD SELLS',mid)
        self.assertEqual(len(f.n.sends),6)
        f.m.account.margin_free=1
        f.emit('OPEN NEW GOLD SELLS',4)
        self.assertEqual(len(f.n.sends),6)
        self.assertNotEqual(f.decision(4)['outcome'],'P2_GROUP_COUNT_LIMIT')
        self.assertEqual(f.b.settings.digest,digest)
        self.assertFalse(f.c.engine.read()['halted'])

    def test_deleted_wrong_reply_cross_channel_and_unscoped_never_close_other(self):
        f=self.f;self.enable();f.emit('OPEN NEW GOLD SELLS',1);f.emit('OPEN NEW GOLD SELLS',2)
        self.delete(2);count=len(f.calls)
        f.emit('Close this here',3,reply_to_message_id=999)
        self.assertIsNone(f.c.execution_error,f.decision(3))
        f.emit('Close this here',4,reply_to_message_id=2,reply_to_chat_id=999)
        self.assertIsNone(f.c.execution_error,f.decision(4))
        f.emit('Close this here',5)
        self.assertIsNone(f.c.execution_error,f.decision(5))
        self.assertEqual(len(f.calls),count)
        self.assertEqual(len(f.n.positions),4)
        f.emit('Close this here',6,reply_to_message_id=2)
        self.assertEqual(len(f.n.positions),2,f.decision(6))
        f.emit('Close this here',7)
        self.assertEqual(len(f.n.positions),2,f.decision(7))

    def test_deleted_only_side_scope_and_malformed_ownership(self):
        f=self.f;self.enable();f.emit('OPEN NEW GOLD SELLS',1);self.delete(1)
        f.emit('OPEN NEW GOLD BUYS',2)
        f.emit('Close gold sells',3)
        self.assertEqual(len(f.n.positions),2,f.decision(3))
        self.assertTrue(all(p.type==0 for p in f.n.positions))
        self.delete(2)
        state=f.b.read();key=next(k for k,a in state['attempts'].items() if a['request']['side']=='BUY')
        state['attempts'][key]['request']['volume']='0.99';atomic_json(f.b.path,state)
        count=len(f.calls);f.emit('Close this here',4,reply_to_message_id=2)
        self.assertEqual(len(f.calls),count)

    def test_capacity_migration_preserves_live_groups_and_is_idempotent(self):
        f=self.f;f.emit('OPEN NEW GOLD SELLS',1)
        old=deepcopy(NativeGroups(f.b).store().read());base=self.enable()
        store=NativeGroups(f.b).store();state=store.read()
        self.assertEqual(state['groups'],old['groups']);self.assertEqual(state['snapshot'],old['snapshot'])
        self.assertIsNone(state['binding']['max_groups']);counts=len(f.n.sends),len(f.calls)
        # Simulate a fresh broker's configuration, not runtime hot reconfiguration.
        from trading_app.p2.demo.concurrency import configure
        configure(f.b,base,f.f.secret)
        self.assertEqual(NativeGroups(f.b).store().read(),state)
        self.assertEqual((len(f.n.sends),len(f.calls)),counts)
        f.b.concurrency_guard()
        p=base.with_name('group_capacity_approval.json');value=unseal(p,f.f.secret)
        atomic_json(p,seal(dict(value,account_key='wrong'),f.f.secret))
        with self.assertRaisesRegex(ValueError,'CAPACITY_APPROVAL_CHANGED'):f.b.concurrency_guard()

    def test_deleted_parent_standalone_extra_can_enter_without_inventing_parent(self):
        f=self.f;self.enable();f.emit('OPEN NEW GOLD SELLS',1);self.delete(1)
        f.emit('OPEN EXTRA GOLD SELLS',2)
        self.assertEqual(len(f.n.sends),4,f.decision(2))
        self.details(3,2)
        self.assertEqual(f.decision(3)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertFalse(f.c.engine.read()['halted'])

    def test_deleted_basket_never_manages_manual_position(self):
        from types import SimpleNamespace as Bag
        from trading_app.p2.demo.manual_exposure import POLICY as MANUAL
        f=self.f;self.enable()
        atomic_json(f.b.path.with_suffix('.manual.json'),seal(dict(policy=MANUAL,
            account_key=f.b.account_key(),settings_digest=f.b.settings.digest,scope='owner_demo'),f.b.secret))
        manual=Bag(identifier=90001,ticket=90001,magic=0,comment='',symbol='XAUUSDm',
            type=1,volume=.02,price_open=3000.,sl=3020.,tp=2990.,profit=0.,swap=0.)
        f.n.positions.append(manual);before=deepcopy(vars(manual))
        f.emit('OPEN NEW GOLD SELLS',1);self.delete(1)
        f.emit('Move all gold stoplosses to 3019',2)
        f.emit('Close gold sells',3)
        self.assertEqual(f.n.positions,[manual],f.decision(3));self.assertEqual(vars(manual),before)

    def test_deleted_source_conditional_close_survives_poll_not_restart(self):
        f=self.f;self.enable();f.emit('OPEN NEW GOLD SELLS',1);self.delete(1)
        self.s.price(3002,3002.2)
        f.emit('Close around entry',2,reply_to_message_id=1)
        self.assertEqual(len(f.n.positions),2)
        self.s.price(2999,2999.2);f.n.clock.sleep(1)
        f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        from trading_app.p2.demo.workflow_execution import poll_conditions
        poll_conditions(f.c)
        self.assertFalse(f.n.positions,f.decision(2))

    def test_supervisor_receives_four_groups_delete_details_close_then_next(self):
        f=self.f;self.enable()
        def deleted():return (f.event('',1,kind=MessageEventKind.DELETE),)
        self.s.run_stream([
            self.s.message(1,'OPEN NEW GOLD SELLS'),deleted,
            self.s.message(2,'OPEN NEW GOLD SELLS'),
            self.s.message(3,'NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2995\nTP2: 2990\nSL: 3020\n'
                'Trade accordingly and only trade with money you can afford to LOSE',2),
            self.s.message(4,'OPEN EXTRA GOLD SELLS'),
            self.s.message(5,'OPEN NEW GOLD SELLS'),
            lambda:self.s.assert_state(8,8),
            self.s.message(6,'Move all gold stoplosses to 3019'),
            self.s.message(7,'Close TP1 here and move SL to entry',1,lambda:self.s.price(2998,2998.2)),
            self.s.message(8,'Close TP2 here',1),
            self.s.message(9,'Close gold sells'),
            lambda:self.s.assert_state(8,0),
            self.s.message(10,'OPEN NEW GOLD BUYS'),
            lambda:self.s.assert_state(10,2)])

    def test_repeated_explicit_extras_same_original_are_risk_checked_not_counted(self):
        f=self.f;self.enable();f.emit('OPEN NEW GOLD SELLS',1)
        f.emit('OPEN EXTRA GOLD SELLS',2,reply_to_message_id=1)
        f.emit('OPEN EXTRA GOLD SELLS',3,reply_to_message_id=1)
        self.assertEqual(len(f.n.positions),6,f.decision(3))
        f.emit('Close this here',4,reply_to_message_id=3)
        self.assertEqual(len(f.n.positions),4,f.decision(4))
        self.assertFalse(f.c.engine.read()['halted'])

    def test_deleted_latest_cannot_redirect_later_unscoped_details_to_old_pair(self):
        f=self.f;self.enable();f.emit('OPEN NEW GOLD SELLS',1);f.emit('OPEN NEW GOLD SELLS',2)
        self.delete(2);before=[(p.identifier,p.sl,p.tp) for p in f.n.positions]
        self.details(3,None)
        self.assertEqual([(p.identifier,p.sl,p.tp) for p in f.n.positions],before)
        self.assertEqual(f.decision(3)['outcome'],'P2_LINKED_ENTRY_CONTEXT_REMOVED')
        f.emit('OPEN EXTRA GOLD SELLS',4)
        self.assertEqual(len(f.n.positions),6,f.decision(4))

    def test_staging_never_changes_running_broker_or_active_ledgers(self):
        from trading_app.p2.demo.group_capacity import stage
        f=self.f;f.emit('OPEN NEW GOLD SELLS',1)
        base=f.n.root/'concurrency_approval.json'
        atomic_json(base,seal(unseal(f.n.root/'distance-concurrent.json',f.f.secret),f.f.secret))
        key=f.n.root/'capacity-test-key';key.write_bytes(f.f.secret)
        before=base.read_bytes(),f.b.path.read_bytes(),f.c.engine.path.read_bytes()
        with patch('trading_app.services.p2_demo_run.paths',return_value={'key':key,'ledger':f.b.path}),patch(
                'trading_app.services.p2_demo_run.draft',return_value=f.c.settings):
            result=stage(f.n.root);again=stage(f.n.root)
        self.assertEqual(result,again)
        self.assertEqual(before,(base.read_bytes(),f.b.path.read_bytes(),f.c.engine.path.read_bytes()))
        self.assertFalse(getattr(f.b,'group_count_unlimited',False))
        f.b.concurrency_guard()
