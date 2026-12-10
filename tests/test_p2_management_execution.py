"""Fake native close/SLTP effects; no terminal connection or real orders."""
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo_controller as fixtures
from trading_app.p2.demo.engine import confirmed
from trading_app.p2.demo.management_execution import read,path,protect_runner,refresh,protection
from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.storage.journal import atomic_json


class ManagementExecutionTests(TestCase):
    def setUp(self):
        f=fixtures.ControllerTests();f.setUp();self.addCleanup(f.doCleanups)
        self.f=f;self.c=f.controller;self.b=f.f.broker;self.m=f.f.m
        self.m.TRADE_ACTION_SLTP=6
        self.b.management_enabled=True;self.b.management_guard=lambda:None
        self.m.spec.trade_tick_size=.001
        self.calls=[];self.behavior=None
        original=self.m.order_send
        def send(request):
            if 'position' not in request:
                result=original(request)
                for d in f.f.deals:
                    if not hasattr(d,'time_msc'):d.time_msc=int(f.f.clock.now().timestamp()*1000)
                return result
            self.calls.append(dict(request))
            if self.behavior=='reject':return Bag(retcode=10016)
            if self.behavior=='lost_unconfirmed':raise TimeoutError('No broker result available')
            index=next(i for i,p in enumerate(f.f.positions) if p.ticket==request['position'])
            if request['action']==6:
                f.f.positions[index].sl=request['sl'];f.f.positions[index].tp=request['tp']
            else:
                f.f.close(index,5)
                f.f.deals[-1].comment=request['comment']
                f.f.deals[-1].time_msc=int(f.f.clock.now().timestamp()*1000)
                f.f.deals[-1].reason=0
            if self.behavior=='lost':raise TimeoutError('injected lost management response')
            return Bag(retcode=10009)
        self.m.order_send=send
        f.rehearse();self.c.persist([f.event(2)])
        self.requests={a['request']['allocation']:a['request'] for a in self.b.read()['attempts'].values()}
        f.f.clock.sleep(1);self.m.raw.bid=3012;self.m.raw.ask=3012.2

    def update(self,text,mid=3,**kw):
        e=replace(self.f.event(mid),text=text,reply_to_message_id=2,**kw)
        self.c.persist([e]);return e

    def direct(self,op,key='x'):
        self.c.arm()
        return self.b.manage(self.requests[2],op,key,(self.f.f.clock.now()+timedelta(seconds=10)).isoformat())

    def test_early_tp1_close_then_runner_entry_stop(self):
        self.update('Close TP1 here')
        self.assertEqual(len(self.calls),2)
        self.assertEqual(len(self.f.f.positions),1)
        p=self.f.f.positions[0];self.assertEqual(p.sl,p.price_open)
        self.assertEqual(p.tp,3020)
        self.c.reconcile()
        self.assertTrue(confirmed(self.requests[2],self.b.evidence(self.requests[2])))

    def test_external_close_during_lost_reply_does_not_trigger_runner(self):
        def external_close(request):
            self.calls.append(dict(request))
            self.f.f.close(0, -5)
            self.f.f.deals[-1].reason = 4  # broker SL while the close request was outstanding
            raise TimeoutError('lost reply')
        self.m.order_send = external_close
        self.update('Close TP1 here')
        self.c.reconcile()
        protect_runner(self.c)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.f.f.positions[0].sl, 2990)
        self.assertIn('SUPERSEDED_CLOSED', [a['status'] for a in read(self.b)['actions'].values()])
        state = read(self.b)
        close = next(a for a in state['actions'].values() if a['kind'] == 'CLOSE')
        close['status'] = 'CONFIRMED'  # journal produced before close attribution was required
        atomic_json(path(self.b), state)
        protect_runner(self.c)
        self.assertEqual(len(self.calls), 1)

    def test_broker_order_identifies_close_when_comment_is_replaced(self):
        send = self.m.order_send
        def replaced_comment(request):
            result = send(request)
            if request['action'] != self.m.TRADE_ACTION_SLTP:
                deal = self.f.f.deals[-1]
                deal.comment = 'broker'
                result.order = deal.order
            return result
        self.m.order_send = replaced_comment
        self.update('Close TP1 here')
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.f.f.positions[0].sl, self.f.f.positions[0].price_open)

    def test_identical_edit_in_same_batch_does_not_suppress_original_close(self):
        original=replace(self.f.event(3),text='Close tp 1 \n\n+ 30 pips profit',reply_to_message_id=None)
        edit=replace(original,kind=MessageEventKind.EDIT,edited_at=original.published_at,
                     observed_at=original.observed_at+timedelta(microseconds=39))
        self.c.persist([original,edit])
        self.assertEqual(len(self.calls),2)  # One TP1 close, one runner stop amendment.
        self.assertEqual(len(self.f.f.positions),1)
        self.assertEqual(self.f.f.positions[0].sl,self.f.f.positions[0].price_open)
        self.c.persist([edit,original])
        self.c.reconcile();protect_runner(self.c)
        self.assertEqual(len(self.calls),2)

    def test_changed_management_text_or_link_still_blocks_original(self):
        for mid,change in enumerate([dict(text='Close TP2'),dict(reply_to_message_id=999),
                                   dict(published_at=self.f.f.clock.now()-timedelta(seconds=1)),
                                   dict(caption='Do not close')],10):
            with self.subTest(change=change):
                original=replace(self.f.event(mid),text='Close TP1',reply_to_message_id=2)
                edit=replace(original,kind=MessageEventKind.EDIT,edited_at=original.published_at,**change)
                self.c.persist([original,edit])
                self.assertEqual(self.calls,[])

    def test_identical_edit_tp2_close_after_confirmed_tp1(self):
        self.f.f.close(0,5);self.f.f.deals[-1].reason=5
        self.c.reconcile();protect_runner(self.c)
        self.assertEqual(len(self.calls),1)
        original=replace(self.f.event(3),text='Close tp 2 here\n\n+ 110 pips profit',
                         reply_to_message_id=None)
        edit=replace(original,kind=MessageEventKind.EDIT,edited_at=original.published_at,
                     observed_at=original.observed_at+timedelta(microseconds=32))
        self.c.persist([original,edit])
        self.assertEqual(len(self.calls),2)  # Existing runner protection plus one close.
        self.assertEqual(self.f.f.positions,[])
        self.c.persist([original,edit]);self.c.reconcile()
        self.assertEqual(len(self.calls),2)

    def test_management_can_close_known_position_outside_slippage_tolerance(self):
        # Reproduce yesterday's worse fill without changing its approved request.
        position=self.f.f.positions[0]
        position.price_open += .359
        for deal in self.f.f.deals:
            if deal.position_id==position.identifier and deal.entry==0:deal.price += .359
        self.update('Close TP1')
        self.assertEqual(len(self.calls),2)
        self.assertEqual(len(self.f.f.positions),1)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_first_live_edit_close_tp1_and_protect_runner_once(self):
        at=self.f.f.clock.now()
        self.f.f.clock.sleep(0.5)
        self.m.raw.time_msc=int(self.f.f.clock.now().timestamp()*1000)
        event=self.update('Close TP1',kind=MessageEventKind.EDIT,
                          published_at=at,edited_at=self.f.f.clock.now())
        self.assertEqual(len(self.calls),2)  # TP1 close, then runner SL to entry.
        self.assertEqual(len(self.f.f.positions),1)
        self.assertEqual(self.f.f.positions[0].sl,self.f.f.positions[0].price_open)
        self.c.persist([event])
        self.assertEqual(len(self.calls),2)

    def test_changed_management_edit_cannot_reexecute_prior_message(self):
        self.update('Hold this trade')
        self.update('Close TP1',kind=MessageEventKind.EDIT,edited_at=self.f.f.clock.now())
        self.assertEqual(self.calls,[])

    def test_stale_edit_management_cannot_close(self):
        old=self.f.f.clock.now()-timedelta(seconds=float(self.c.settings.max_signal_age_seconds)+1)
        self.update('Close TP1',kind=MessageEventKind.EDIT,published_at=old,edited_at=self.f.f.clock.now())
        self.assertEqual(self.calls,[])


    def test_move_sl_back_to_entry_with_identical_edit(self):
        self.m.raw.bid=3006;self.m.raw.ask=3006.2  # Both targets still above this BUY quote.
        original=replace(self.f.event(3),text='Move SL back to entry',reply_to_message_id=2)
        edit=replace(original,kind=MessageEventKind.EDIT,edited_at=original.published_at)
        self.c.persist([original,edit])
        self.assertEqual(len(self.calls),2)
        self.assertTrue(all(p.sl==p.price_open for p in self.f.f.positions))

    def test_compound_instruction_no_duplicate_auto_stop(self):
        self.update('Close TP1 here\nMove SL to entry')
        # Auto transition sees already protected state; no second native modification.
        self.assertEqual(len(self.calls),2)

    def test_duplicate_receipt_and_restart_never_reclose(self):
        e=self.update('Close TP1 here');before=len(self.calls)
        self.c.persist([e]);self.c.reconcile();protect_runner(self.c)
        self.assertEqual(len(self.calls),before)

    def test_provider_target_update_retains_stop_and_original_request(self):
        original=dict(self.requests[2]);self.update('Move TP2 to 3025')
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0]['sl'],2990)
        self.assertEqual(self.b.read()['attempts'][original['client_key']]['request'],original)
        self.c.reconcile();self.assertTrue(confirmed(original,self.b.evidence(original)))

    def test_close_runner_only(self):
        self.update('Close TP2 here')
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.f.f.positions[0].tp,3010)

    def test_native_tp1_triggers_stop_but_manual_or_sl_close_does_not(self):
        self.f.f.close(0,5);self.f.f.deals[-1].reason=5
        self.c.reconcile();protect_runner(self.c)
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.f.f.positions[0].sl,self.f.f.positions[0].price_open)

    def test_sl_close_does_not_trigger_runner_transition(self):
        self.f.f.close(0,-5);self.f.f.deals[-1].reason=4
        self.c.reconcile();protect_runner(self.c)
        self.assertEqual(self.calls,[])

    def test_claim_does_not_block_explicit_stop_before_actual_tp1_close(self):
        self.m.raw.bid=3005;self.m.raw.ask=3005.2
        self.update('TP1 hit\nMove SL to entry')
        self.assertEqual(len(self.f.f.positions),2)
        self.assertEqual(len(self.calls),2)
        self.assertTrue(all(p.sl==p.price_open for p in self.f.f.positions))

    def test_backfill_and_wrong_reply_never_send(self):
        self.update('Close TP1',capture_mode=CaptureMode.BACKFILL)
        self.c.persist([replace(self.f.event(4),text='Close TP2',reply_to_message_id=999)])
        self.assertFalse(self.calls)

    def test_disabled_policy_never_sends(self):
        self.b.management_enabled=False
        self.update('Close TP1');self.assertEqual(self.calls,[])

    def test_unlinked_close_cannot_target_older_trade_after_skipped_new_idea(self):
        self.c.persist([self.f.event(5)])
        self.f.f.clock.sleep(.1)
        self.c.persist([replace(self.f.event(6),text='Close TP1',reply_to_message_id=None)])
        self.assertEqual(self.calls,[])

    def test_unlinked_close_with_latest_unique_active_context(self):
        self.c.persist([replace(self.f.event(3),text='Close TP1',reply_to_message_id=None)])
        self.assertEqual(len(self.calls),2)

    def test_widening_stop_frozen_and_step_validation(self):
        for op in [dict(action='AMEND_SL',price='2980'),dict(action='AMEND_TP',price='3020.0005')]:
            with self.assertRaises(ValueError):self.direct(op)
        self.m.spec.trade_freeze_level=50000
        with self.assertRaisesRegex(ValueError,'FROZEN'):self.direct(dict(action='CLOSE'))
        self.assertEqual(self.calls,[])

    def test_crossed_runner_closes_after_tp1_without_repeat_close(self):
        self.m.raw.bid=3000.8;self.m.raw.ask=3001
        self.update('Close TP1');self.assertEqual(len(self.calls),2)
        self.assertFalse(self.f.f.positions)
        self.m.raw.bid=3012;self.m.raw.ask=3012.2
        protect_runner(self.c);self.assertEqual(len(self.calls),2)

    def test_lost_modify_ack_reconciles_read_only_without_resend(self):
        self.behavior='lost'
        self.assertEqual(self.direct(dict(action='AMEND_TP',price='3025')),'CONFIRMED')
        self.assertTrue(read(self.b)['actions']['x']['response_missing'])
        self.b.permit=None;refresh(self.b)
        self.assertEqual(read(self.b)['actions']['x']['status'],'CONFIRMED')
        self.assertEqual(len(self.calls),1)
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())

    def test_missing_reply_without_effect_stays_uncertain_and_never_resends(self):
        def lost(request):
            self.calls.append(request)
            raise TimeoutError('synthetic response lost before any observable effect')
        self.m.order_send=lost
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_UNCONFIRMED'):
            self.direct(dict(action='AMEND_TP',price='3025'))
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())
        self.assertEqual(len(self.calls),1)
        with self.assertRaises(ValueError):self.direct(dict(action='AMEND_TP',price='3025'))
        self.assertEqual(len(self.calls),1)

    def test_lost_close_reply_confirms_exact_history_once(self):
        self.behavior='lost'
        self.assertEqual(self.direct(dict(action='CLOSE')),'CONFIRMED')
        self.assertEqual(len(self.calls),1)
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())
        self.assertEqual(self.direct(dict(action='CLOSE')),'CONFIRMED')
        self.assertEqual(len(self.calls),1)

    def test_unconfirmed_send_halts_and_is_never_retried(self):
        self.behavior='reject'
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            with self.assertRaisesRegex(ValueError,'UNCONFIRMED'):self.direct(dict(action='CLOSE'))
        with self.assertRaises(ValueError):self.direct(dict(action='CLOSE'))
        self.assertEqual(len(self.calls),1)

    def test_multiple_amendments_use_persisted_sequence_not_hash_order(self):
        self.direct(dict(action='AMEND_TP',price='3025'),key='z')
        self.direct(dict(action='AMEND_TP',price='3030'),key='a')
        self.assertEqual(protection(self.b,self.requests[2])['tp'],'3030')
        self.c.reconcile()

    def test_existing_intent_cannot_be_reused_for_different_operation(self):
        self.direct(dict(action='AMEND_TP',price='3025'))
        with self.assertRaisesRegex(ValueError,'INTENT_MISMATCH'):
            self.direct(dict(action='CLOSE'))
        self.assertEqual(len(self.calls),1)

    def test_revoked_policy_immediately_before_send_never_submits(self):
        calls=[]
        def guard():
            calls.append(1)
            if len(calls)==3:raise ValueError('P2_MANAGEMENT_NOT_APPROVED')
        self.b.management_guard=guard
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'):
            self.direct(dict(action='CLOSE'))
        self.assertEqual(self.calls,[])
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())

    def test_signed_management_policy_separates_observation_epoch(self):
        from trading_app.p2.demo.controller import seal
        from trading_app.services.p2_demo_acceptance import observation_policy
        from trading_app.services.p2_demo_run import management_approved
        root=self.b.path.parent;secret=b'fake-test-key'
        p={k:root/(k+'.json') for k in ('approval','pending_approval','management_approval')}
        atomic_json(p['approval'],seal(dict(account_key='test'),secret))
        atomic_json(p['pending_approval'],seal(dict(policy='PENDING_V1',approved_at='old'),secret))
        self.assertFalse(management_approved(p,self.b.settings,secret))
        self.assertEqual(observation_policy(p,self.b.settings,secret)[1],'acceptance')
        value=dict(policy='CHANNEL_MANAGEMENT_V1',approved_at='new',account_key='test',
                   scope='owner_demo',settings_digest=self.b.settings.digest)
        atomic_json(p['management_approval'],seal(value,secret))
        self.assertEqual(observation_policy(p,self.b.settings,secret),(value,'acceptance_dynamic'))
        value['account_key']='different';atomic_json(p['management_approval'],seal(value,secret))
        with self.assertRaisesRegex(ValueError,'APPROVAL_INVALID'):
            management_approved(p,self.b.settings,secret)

    def test_sell_runner_uses_ask_to_close_and_entry_stop_above_market(self):
        state=self.b.read()
        for a in state['attempts'].values():
            a['request'].update(side='SELL',sl='3015',tp='2980')
        atomic_json(self.b.path,state)
        self.requests={a['request']['allocation']:a['request'] for a in state['attempts'].values()}
        for p in self.f.f.positions:p.type=1;p.sl=3015;p.tp=2980
        for d in self.f.f.deals:d.type=1
        self.m.raw.bid=2989;self.m.raw.ask=2989.2
        self.direct(dict(action='MOVE_SL_TO_ENTRY'),key='stop')
        self.assertEqual(self.calls[-1]['sl'],self.f.f.positions[1].price_open)
        self.direct(dict(action='CLOSE'),key='close')
        self.assertEqual(self.calls[-1]['type'],self.m.ORDER_TYPE_BUY)
        self.assertEqual(self.calls[-1]['price'],2989.2)
