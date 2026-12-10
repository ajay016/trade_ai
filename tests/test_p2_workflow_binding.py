"""Broker-shaped fake evidence only; no MT5 connection or real sends."""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

import test_p2_demo_controller as fixtures
from trading_app.p2.demo.workflow_binding import capture, bind, freeze
from trading_app.p2.signals.workflow import WorkflowLedger
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.schemas import CaptureMode, MessageEventKind


class BindingTests(TestCase):
    def setUp(self):
        self.f=fixtures.ControllerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c=self.f.controller;self.native=self.f.f
        self.f.rehearse();self.entry=self.f.event(2);self.c.persist([self.entry])
        for deal in self.native.deals:
            deal.time_msc=int(self.c.clock().timestamp()*1000)
        self.w=WorkflowLedger(PROVIDER,CHAT);self.w.apply(self.entry,self.entry.observed_at)
        self.native.clock.sleep(1)
        self.path=self.f.root/'workflow_binding.json'
        self.sent=len(self.native.sends)

    def event(self,text='Close TP1',mid=3,reply=2,**kw):
        event=replace(self.f.event(mid),text=text,reply_to_message_id=reply,**kw)
        return self.w.apply(event,event.observed_at)

    def snapshot(self):return capture(self.c,self.w)

    def test_empty_execution_ledger_distinguished_from_wrong_account(self):
        empty=dict(self.c.engine.read(),account_key=None,signals={})
        with patch.object(self.c.engine,'read',return_value=empty):
            with self.assertRaisesRegex(ValueError,'ACCOUNT_MISMATCH'):
                self.snapshot()  # Native attempts still exist.
            native=dict(self.native.broker.read(),attempts={})
            with patch.object(self.native.broker,'read',return_value=native):
                with self.assertRaisesRegex(ValueError,'NO_OWNED_ENTRY'):
                    self.snapshot()
                empty['account_key']='foreign'
                with self.assertRaisesRegex(ValueError,'ACCOUNT_MISMATCH'):
                    self.snapshot()
    def bind(self,r,s=None):return bind(self.w,r,s or self.snapshot(),self.c.settings,self.c.clock())

    def terminal_without_source(self, verified):
        # Add an old settled LIMIT independently of the currently open pair.
        # It has no retained Telegram source, as with the observed September orders.
        engine=self.c.engine.read();attempts=self.native.broker.read()['attempts']
        old=deepcopy(next(iter(engine['signals'].values())))
        old['state']='SETTLED';old['legs']=old['legs'][:1]
        request=old['legs'][0]['request']
        request.update(client_key='expired-client',signal_key='expired-source',entry_kind='LIMIT')
        engine['signals']['expired-source']=old
        attempts['expired-client']=dict(request=request,status='EXPIRED',
            evidence=dict(status='EXPIRED',history_verified=verified,client_key='expired-client'))
        return engine,attempts

    def test_expired_limit_without_source_does_not_block_new_context(self):
        engine,attempts=self.terminal_without_source(True)
        native=dict(self.native.broker.read(),attempts=attempts)
        with patch.object(self.c.engine,'read',return_value=engine), patch.object(
                self.native.broker,'read',return_value=native):
            self.assertEqual(len(self.snapshot()['allocations']),2)

    def test_unverified_expiry_without_source_still_blocks(self):
        engine,attempts=self.terminal_without_source(False)
        native=dict(self.native.broker.read(),attempts=attempts)
        original=self.native.broker.evidence
        def evidence(request, **kwargs):
            if request['client_key']=='expired-client':
                return attempts['expired-client']['evidence']
            return original(request, **kwargs)
        with patch.object(self.c.engine,'read',return_value=engine), patch.object(
                self.native.broker,'read',return_value=native), patch.object(
                self.native.broker,'evidence',side_effect=evidence):
            with self.assertRaisesRegex(ValueError,'SOURCE_UNAVAILABLE'):
                self.snapshot()

    def test_terminal_limit_proof_requires_identity_and_history(self):
        from trading_app.p2.demo.workflow_binding import finished
        request=dict(client_key='old',entry_kind='LIMIT')
        for status in ('EXPIRED','CANCELED','CLOSED'):
            proof=dict(status=status,history_verified=True,client_key='old')
            self.assertTrue(finished(request,proof))
            self.assertFalse(finished(request,dict(proof,client_key='wrong')))
            self.assertFalse(finished(request,dict(proof,history_verified=False)))
        self.assertFalse(finished(dict(client_key='old'),
                         dict(status='EXPIRED',history_verified=True,client_key='old')))

    def tearDown(self):
        self.assertEqual(len(self.native.sends),self.sent)  # Binding must never send.

    def test_exact_tp1_ownership_and_real_fill(self):
        r=self.bind(self.event());op=r['operations'][0]
        self.assertEqual(op['reason'],'BOUND_FOR_PREFLIGHT')
        self.assertEqual([x['allocation'] for x in op['targets']],[1])
        self.assertEqual(op['targets'][0]['entry'],str(self.native.positions[0].price_open))
        self.assertFalse(r['execution_eligible'])

    def test_partial_quantity_never_closes_and_break_even_requires_proven_extra_reply(self):
        record = self.event('Take little profit of extra trade here\n+ 240 pips profit\nMove SL back to entry')
        snapshot = self.snapshot()
        first, second = self.bind(record, snapshot)['operations']
        self.assertFalse(first['targets'])
        self.assertFalse(second['targets'])
        for a in snapshot['allocations']:
            a['extra_group'] = True
        first, second = self.bind(record, snapshot)['operations']
        self.assertFalse(first['targets'])
        self.assertEqual(len(second['targets']), 2)
        self.assertEqual(second['operation']['action'], 'MOVE_SL_TO_ENTRY')

    def test_whole_trade_freezes_two_allocations(self):
        r=self.bind(self.event('Close this here'))
        self.assertEqual(len(r['operations'][0]['targets']),2)
        self.assertEqual(len(set(r['operations'][0]['action_keys'])),2)

    def test_group_protection_has_bounded_time_after_fresh_acceptance(self):
        from trading_app.p2.shadow.inputs import timestamp
        record = self.event('Move SL to 2997')
        self.native.clock.sleep(8)
        settings = replace(self.c.settings, max_signal_age_seconds='15')
        snapshot = self.snapshot()
        snapshot['settings_digest'] = settings.digest
        plan = bind(self.w, record, snapshot, settings, self.c.clock())
        item, = plan['operations']
        self.assertEqual(len(item['targets']), 2)
        self.assertEqual(timestamp(item['deadline']), timestamp(record['source_at']) + timedelta(seconds=15))
        self.assertGreater(timestamp(item['deadline']), timestamp(plan['deadline']))
        self.native.clock.sleep(3)
        snapshot = self.snapshot()
        snapshot['settings_digest'] = settings.digest
        self.assertFalse(bind(self.w, record, snapshot, settings, self.c.clock())['operations'])

    def test_conditional_close_does_not_extend_amendment_in_same_message(self):
        from trading_app.p2.shadow.inputs import timestamp
        record=self.event('Close TP1\nMove SL to entry')
        # Exercise the binder's mixed-operation contract independently of which
        # compound phrasings the language interpreter currently supports.
        record['links'][0]['operation']['condition']='ENTRY_AT_OR_BETTER'
        settings=replace(self.c.settings,max_signal_age_seconds='300')
        snapshot=self.snapshot();snapshot['settings_digest']=settings.digest
        result=bind(self.w,record,snapshot,settings,self.c.clock())
        self.assertEqual(len(result['operations']),2)
        close,amend=result['operations']
        self.assertEqual(close['operation']['action'],'CLOSE')
        self.assertEqual(timestamp(close['deadline']),timestamp(record['source_at'])+timedelta(seconds=300))
        self.assertEqual(amend['deadline'],result['deadline'])
        self.assertEqual(timestamp(amend['deadline']),timestamp(record['received_at'])+timedelta(seconds=10))

    def test_manual_position_not_in_basket(self):
        p=deepcopy(self.native.positions[0]);p.identifier+=100;p.ticket+=100
        self.native.positions.append(p)
        r=self.bind(self.event('Move all gold stoplosses to 2995',reply=None))
        ids=[x['position_id'] for x in r['operations'][0]['targets']]
        self.assertNotIn(p.identifier,ids);self.assertEqual(len(ids),2)

    def test_closed_tp1_does_not_target_runner(self):
        self.native.close(0,5)
        r=self.bind(self.event())
        self.assertEqual(r['operations'][0]['reason'],'NO_OWNED_OPEN_ALLOCATION')

    def test_partial_volume_fails_ownership(self):
        self.native.positions[0].volume=.005
        r=self.bind(self.event())
        self.assertEqual(r['operations'][0]['reason'],'OWNERSHIP_OR_FILL_UNRESOLVED')

    def test_two_sides_stay_separate(self):
        r=self.event('Move SL of gold sells back to entry\nMove gold buy stoplosses to 2995',reply=None)
        out=self.bind(r)['operations']
        self.assertEqual(out[0]['targets'],[])
        self.assertEqual(len(out[1]['targets']),2)

    def test_explicit_wrong_reply_never_falls_back(self):
        r=self.bind(self.event(reply=999))
        self.assertEqual(r['operations'][0]['reason'],'UNRESOLVED_SOURCE_REFERENCE')

    def test_new_skipped_idea_does_not_make_old_only_position_unambiguous(self):
        e=self.f.event(4);self.w.apply(e,e.observed_at)
        self.native.clock.sleep(1)
        r=self.bind(self.event(mid=5,reply=None))
        self.assertEqual(r['operations'][0]['reason'],'UNRESOLVED_SOURCE_REFERENCE')

    def test_history_and_future_edit_never_bound(self):
        for mid,kw in [(3,dict(capture_mode=CaptureMode.BACKFILL)),
                      (4,dict(edited_at=self.c.clock()+timedelta(seconds=1)))]:
            r=self.bind(self.event(mid=mid,**kw))
            self.assertEqual(r['status'],'NOT_FRESH_LIVE_MESSAGE');self.assertFalse(r['operations'])

    def test_first_new_already_edited_can_bind_exact_target(self):
        r=self.bind(self.event(edited_at=self.c.clock()))
        self.assertEqual(r['operations'][0]['reason'],'BOUND_FOR_PREFLIGHT')
        self.assertEqual([x['allocation'] for x in r['operations'][0]['targets']],[1])

    def test_expired_message_and_stale_snapshot(self):
        r=self.event();s=self.snapshot();self.native.clock.sleep(11)
        with self.assertRaisesRegex(ValueError,'STALE_SNAPSHOT'):self.bind(r,s)
        self.assertEqual(self.bind(r)['status'],'MESSAGE_EXPIRED_OR_FUTURE')

    def test_snapshot_change_during_evidence_read_rejected(self):
        original=self.c.broker.evidence
        def evidence(request, **kwargs):
            e=original(request, **kwargs);self.native.positions[0].tp+=1;return e
        with patch.object(self.c.broker,'evidence',side_effect=evidence):
            with self.assertRaisesRegex(ValueError,'SNAPSHOT_CHANGED|POSITION_CHANGED'):self.snapshot()

    def test_unknown_exposure_blocks(self):
        with patch.object(self.native.m,'positions_get',return_value=None):
            with self.assertRaisesRegex(ValueError,'EXPOSURE_UNKNOWN'):self.snapshot()

    def test_duplicate_ownership_and_wrong_account_store_block(self):
        r=self.event();s=self.snapshot();s['allocations'].append(deepcopy(s['allocations'][0]))
        with self.assertRaisesRegex(ValueError,'DUPLICATE_OWNERSHIP'):self.bind(r,s)
        s=self.snapshot();freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())
        s['account_key']='different'
        with self.assertRaisesRegex(ValueError,'STORE_MISMATCH'):freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())

    def test_restart_reuses_frozen_members_not_new_snapshot(self):
        r=self.event('Close this here');s=self.snapshot()
        first=freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())
        s['allocations']=[];self.native.clock.sleep(30)
        second=freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())
        self.assertEqual(first,second)  # Old deadline remains; executor must recheck.
        self.assertEqual(len(second['operations'][0]['targets']),2)

    def test_changed_instruction_cannot_replace_saved_decision(self):
        r=self.event();s=self.snapshot();freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())
        changed=deepcopy(r);changed['intent']['reason']='altered'
        with self.assertRaisesRegex(ValueError,'INSTRUCTION_CHANGED'):
            freeze(self.path,self.w,changed,s,self.c.settings,self.c.clock())

    def test_duplicate_delivery_keeps_original_targets(self):
        r=self.event();s=self.snapshot();first=freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())
        published=self.c.clock();self.native.clock.sleep(1)
        duplicate=self.event(published_at=published)
        self.assertEqual(duplicate['resolution'],'DUPLICATE_CONTENT')
        self.assertEqual(freeze(self.path,self.w,duplicate,self.snapshot(),self.c.settings,self.c.clock()),first)

    def test_removed_source_invalidates_frozen_targets(self):
        r=self.event();s=self.snapshot();freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())
        removed=replace(self.entry,kind=MessageEventKind.REDACT,text=None,observed_at=self.c.clock())
        self.w.apply(removed,self.c.clock())
        with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):
            freeze(self.path,self.w,r,s,self.c.settings,self.c.clock())

    def test_unknown_fill_time_does_not_invent_receipt(self):
        for deal in self.native.deals:del deal.time_msc
        with self.assertRaisesRegex(ValueError,'FILL_TIME_UNKNOWN'):self.snapshot()

    def test_position_opened_after_receipt_cannot_join(self):
        r=self.event();s=self.snapshot();s['allocations'][0]['opened_at']=(self.c.clock()+timedelta(seconds=1)).isoformat()
        self.assertEqual(self.bind(r,s)['operations'][0]['reason'],'POSITION_OPENED_AFTER_INSTRUCTION')

    def test_compound_runner_keeps_tp1_confirmation_dependency(self):
        ops=self.bind(self.event('Close TP1\nMove SL to entry'))['operations']
        self.assertEqual(ops[1]['operation']['condition'],'CONFIRMED_TP1_CLOSE')
        self.assertEqual([x['allocation'] for x in ops[1]['targets']],[2])

    def test_correction_not_treated_as_immediate_stop_send(self):
        self.event('Move SL to 2980');self.native.clock.sleep(1)
        r=self.bind(self.event('I mean 2995* lol',mid=4,reply=None))
        self.assertEqual(r['operations'][0]['reason'],'CONTEXT_OR_DEPENDENCY_ONLY')
