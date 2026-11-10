"""Native-shaped pending lifecycle faults. Synthetic account and messages only."""
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch

import test_p2_native_broker as fixtures
from trading_app.p2.demo.engine import Engine
from trading_app.p2.demo.pending import native_limit_request
from trading_app.p2.storage.journal import atomic_json


class PendingNativeTests(TestCase):
    def setUp(self):
        self.f=fixtures.NativeBrokerTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        f=self.f; self.m=f.m; self.pending=[]; self.history=[]; self.calls=[]; self.mode=None
        constants=dict(TRADE_ACTION_PENDING=5,TRADE_ACTION_REMOVE=8,ORDER_TYPE_BUY_LIMIT=2,
            ORDER_TYPE_SELL_LIMIT=3,ORDER_FILLING_RETURN=2,ORDER_TIME_SPECIFIED=2,
            ORDER_STATE_PLACED=1,ORDER_STATE_PARTIAL=3,ORDER_STATE_FILLED=4,
            ORDER_STATE_CANCELED=2,ORDER_STATE_REJECTED=5,ORDER_STATE_EXPIRED=6)
        for k,v in constants.items(): setattr(self.m,k,v)
        self.m.spec.order_mode=127; self.m.spec.expiration_mode=15; self.m.spec.trade_freeze_level=0
        self.m.orders_get=lambda:tuple(self.pending)
        self.m.history_orders_get=lambda *a,**kw:tuple(o for o in self.history if 'ticket' not in kw or o.ticket==kw['ticket'])
        self.m.order_send=self.send
        f.broker.pending_enabled=True
        f.engine=Engine(f.engine.path,f.settings,f.clock.now,pending_enabled=True)
        self.row=deepcopy(f.row)
        self.row['signal_parse'].update(entry_kind='LIMIT',entry_low='3000',entry_high='3000')

    def send(self,request):
        self.calls.append(request)
        if request['action']==self.m.TRADE_ACTION_REMOVE:
            o=next(o for o in self.pending if o.ticket==request['order'])
            if self.mode=='cancel_ack_lost_unconfirmed':raise TimeoutError('synthetic before cancellation')
            if self.mode in ('race','race_lost_ack'):
                self.fill(o)
                if self.mode=='race_lost_ack':raise TimeoutError('synthetic fill raced cancellation')
                return Bag(retcode=10009,order=o.ticket)
            self.pending.remove(o); o.state=self.m.ORDER_STATE_CANCELED; self.history.append(o)
            if self.mode=='cancel_ack_lost': raise TimeoutError('synthetic')
            return Bag(retcode=10009,order=o.ticket)
        if self.mode=='second_reject' and self.pending: return Bag(retcode=10006,order=0)
        o=Bag(ticket=100+len(self.calls),symbol=request['symbol'],type=request['type'],magic=request['magic'],
            type_time=request['type_time'],time_expiration=request['expiration'],volume_initial=request['volume'],
            volume_current=request['volume'],price_open=request['price'],sl=request['sl'],tp=request['tp'],
            position_id=0,state=self.m.ORDER_STATE_PLACED)
        self.pending.append(o)
        if self.mode=='lost_ack': raise TimeoutError('synthetic')
        return Bag(retcode=10008,order=o.ticket)

    def fill(self,o,volume=None):
        volume=o.volume_initial if volume is None else volume
        self.pending.remove(o); o.state=self.m.ORDER_STATE_FILLED; o.position_id=o.ticket
        o.volume_current=0; self.history.append(o)
        self.f.positions.append(Bag(identifier=o.ticket,ticket=o.ticket+1000,type=o.type-2,
            symbol=o.symbol,volume=volume,price_open=o.price_open,sl=o.sl,tp=o.tp,profit=0,swap=0))
        self.f.deals.append(Bag(ticket=o.ticket+2000,order=o.ticket,position_id=o.ticket,entry=0,
            type=o.type-2,symbol=o.symbol,magic=o.magic,volume=volume,price=o.price_open,
            profit=0,commission=0,swap=0,fee=0))

    def execute(self,row=None):
        return self.f.engine.execute(row or self.row,self.f.broker,self.f.settings.digest)

    def next_row(self,**fields):
        row=deepcopy(self.row); row['key']='next'; row['signal_parse']['source_key']='next'
        row['signal_parse'].update(fields)
        return row

    def test_two_pending_orders_expiry_and_duplicate_restart(self):
        result=self.execute(); self.assertEqual(result['state'],'PENDING_PAIR')
        self.assertEqual(len(self.calls),2)
        self.assertTrue(all(r['action']==5 and r['type_filling']==2 for r in self.calls))
        self.assertTrue(all(r['expiration']==int((self.f.clock.now()+timedelta(hours=1)).timestamp()) for r in self.calls))
        restarted=self.f.make_broker(); restarted.pending_enabled=True
        state=self.f.engine.reconcile(restarted)
        self.assertFalse(state['halted']); self.execute(); self.assertEqual(len(self.calls),2)
        self.assertEqual(len(restarted.snapshot()['pending_orders']),2)

    def test_disabled_pending_never_sends(self):
        self.f.engine.pending_enabled=False
        with self.assertRaisesRegex(ValueError,'FRESH_INITIAL'): self.execute()
        self.assertFalse(self.calls)

    def test_approved_server_clock_applies_to_send_and_evidence_without_extending_utc_lifetime(self):
        self.f.broker.source.source_clock='icmarkets-server'
        from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
        from trading_app.p2.shadow.inputs import timestamp
        offset=icmarkets_us_dst_history_offset(self.f.clock.now()).total_seconds()
        self.m.raw.time_msc+=int(offset*1000)
        self.m.raw.time+=int(offset)
        started=self.f.clock.now()
        result=self.execute()
        self.assertEqual(result['state'],'PENDING_PAIR')
        request=result['legs'][0]['request'];expiry=timestamp(request['expires_at'])
        self.assertEqual(self.calls[0]['expiration'],int((expiry+icmarkets_us_dst_history_offset(expiry)).timestamp()))
        self.assertEqual(int(expiry.timestamp()),int((started+timedelta(hours=1)).timestamp()))
        self.assertFalse(self.f.engine.reconcile(self.f.broker)['halted'])

    def test_definite_invalid_expiration_does_not_halt_or_repeat(self):
        self.m.order_send=lambda r: (self.calls.append(r) or Bag(retcode=10022,order=0,deal=0))
        result=self.execute();self.assertEqual(result['state'],'SETTLED')
        self.assertEqual(result['legs'][0]['status'],'REJECTED')
        self.assertFalse(self.f.engine.reconcile(self.f.broker)['halted'])
        self.execute();self.assertEqual(len(self.calls),1)

    def test_invalid_expiration_with_returned_ticket_stays_uncertain(self):
        self.m.order_send=lambda r: Bag(retcode=10022,order=777,deal=0)
        with self.assertRaisesRegex(ValueError,'FILL_UNCONFIRMED'):self.execute()
        self.assertTrue(self.f.engine.read()['halted'])

    def test_second_expiry_rejection_preserves_first_pending_and_allows_cancel(self):
        original=self.send
        def second_reject(request):
            if request['action']==self.m.TRADE_ACTION_PENDING and self.pending:
                self.calls.append(request);return Bag(retcode=10022,order=0,deal=0)
            return original(request)
        self.m.order_send=second_reject
        self.assertEqual(self.execute()['state'],'OPEN_PARTIAL')
        self.assertEqual(len(self.pending),1)
        self.assertFalse(self.f.engine.reconcile(self.f.broker)['halted'])
        self.assertEqual(self.f.engine.cancel_pending(self.row['key'],self.f.broker,self.f.settings.digest),'SETTLED')
        self.assertEqual(len(self.pending),0)
        self.assertFalse(self.f.engine.read()['halted'])

    def test_sell_near_endpoint_and_no_two_dollar_market_distance_gate(self):
        self.row['signal_parse'].update(side='SELL',entry_low='3010',entry_high='3011',stop_loss='3020',targets=[[1,'3005'],[2,'3004']])
        self.execute(); self.assertTrue(all(r['price']==3010 and r['type']==3 for r in self.calls))

    def test_no_marketable_limit_or_wrong_tick(self):
        for value in ('3002','3000.0001'):
            self.row['signal_parse'].update(entry_low=value,entry_high=value)
            with self.assertRaisesRegex(ValueError,'LIMIT_NOT_RESTING'): self.execute()
        self.assertFalse(self.calls)

    def test_provider_expiry_shortens_owner_lifetime(self):
        expiry=self.f.clock.now()+timedelta(minutes=5)
        self.row['signal_parse']['expires_at']=expiry.isoformat()
        self.execute(); self.assertEqual(self.calls[0]['expiration'],int(expiry.timestamp()))

    def test_unsupported_expiry_and_rejected_check_no_native_send(self):
        self.m.spec.expiration_mode=1
        with self.assertRaisesRegex(ValueError,'EXPIRY_UNSUPPORTED'): self.execute()
        self.assertFalse(self.calls)

    def test_margin_and_risk_check_pair_before_send(self):
        self.m.account.margin_free=10
        with self.assertRaisesRegex(ValueError,'BROKER_CHECK_REJECTED'): self.execute()
        self.assertFalse(self.calls)

    def test_filled_leg_plus_pending_survive_reconcile_without_new_exposure(self):
        self.execute(); self.fill(self.pending[0]); self.f.broker.reconcile()
        state=self.f.engine.reconcile(self.f.broker)
        self.assertFalse(state['halted'])
        self.assertEqual(next(iter(state['signals'].values()))['state'],'OPEN_PAIR')
        with self.assertRaisesRegex(ValueError,'RECONCILIATION_REQUIRED'): self.execute(self.next_row())
        self.assertEqual(len(self.calls),2)

    def test_both_fills_then_closes_use_deals_and_preserve_stop(self):
        self.execute()
        for o in list(self.pending): self.fill(o)
        self.f.broker.reconcile(); self.f.close(0,9); self.f.close(0,19)
        state=self.f.engine.reconcile(self.f.broker)
        self.assertEqual(next(iter(state['signals'].values()))['state'],'SETTLED')
        self.assertFalse(state['halted'])

    def test_filled_history_cleared_fields_use_exact_deals_and_live_protection(self):
        self.execute()
        for o in list(self.pending):
            self.fill(o)
            o.magic=0;o.sl=0.;o.tp=0.;o.type_time=0;o.time_expiration=0
        self.f.broker.reconcile()
        state=self.f.engine.reconcile(self.f.broker)
        self.assertFalse(state['halted'])
        self.assertEqual(next(iter(state['signals'].values()))['state'],'OPEN_PAIR')
        self.f.close(0,4);self.f.close(0,14)
        self.f.broker.reconcile()
        state=self.f.engine.reconcile(self.f.broker)
        self.assertFalse(state['halted'])
        self.assertEqual(next(iter(state['signals'].values()))['state'],'SETTLED')
        self.assertEqual(len(self.calls),2)  # Reconciliation never resubmits.

    def test_cleared_filled_history_does_not_bypass_deal_ownership(self):
        self.execute();o=self.pending[0];self.fill(o)
        o.magic=0;o.sl=0.;o.tp=0.;o.type_time=0;o.time_expiration=0
        self.f.deals[-1].magic=0
        r=next(a['request'] for a in self.f.broker.read()['attempts'].values()
               if a['order_ticket']==o.ticket)
        self.assertEqual(self.f.broker.evidence(r)['status'],'UNKNOWN')

    def test_cleared_history_does_not_accept_missing_live_stop(self):
        self.execute();o=self.pending[0];self.fill(o)
        o.magic=0;o.sl=0.;o.tp=0.;o.type_time=0;o.time_expiration=0
        self.f.positions[0].sl=0
        state=self.f.engine.reconcile(self.f.broker)
        self.assertTrue(state['halted'])

    def test_filled_history_header_alone_never_proves_a_fill(self):
        self.execute();o=self.pending[0];self.fill(o)
        o.magic=0;o.sl=0.;o.tp=0.;o.type_time=0;o.time_expiration=0
        self.f.deals.clear()
        r=next(a['request'] for a in self.f.broker.read()['attempts'].values()
               if a['order_ticket']==o.ticket)
        self.assertEqual(self.f.broker.evidence(r)['status'],'UNKNOWN')

    def test_filled_header_rejects_changed_contract_and_partial_volume(self):
        from trading_app.p2.demo.pending import verify_filled_limit_order
        self.execute();o=self.pending[0];self.fill(o)
        r=next(a['request'] for a in self.f.broker.read()['attempts'].values()
               if a['order_ticket']==o.ticket)
        for field,value in [('magic',999),('sl',2980),('tp',3050),('price_open',2999),
                            ('volume_initial',.02),('volume_current',.005),('type',3),
                            ('symbol','OTHER'),('time_expiration',o.time_expiration+60)]:
            with self.subTest(field=field):
                changed=deepcopy(o);setattr(changed,field,value)
                self.assertFalse(verify_filled_limit_order(self.m,changed,r))

    def test_broker_expiry_settles_without_closing_positions_or_sending(self):
        self.execute()
        for o in list(self.pending):
            self.pending.remove(o); o.state=self.m.ORDER_STATE_EXPIRED; self.history.append(o)
        state=self.f.engine.reconcile(self.f.broker)
        self.assertEqual(next(iter(state['signals'].values()))['state'],'SETTLED')
        self.assertEqual(len(self.calls),2)

    def test_absence_or_wrong_native_contract_is_unknown_not_canceled(self):
        self.execute(); request=next(iter(self.f.broker.read()['attempts'].values()))['request']
        self.pending[0].sl+=1
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
        self.pending.clear()
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')

    def test_expiry_with_any_opening_deal_is_not_no_fill(self):
        self.execute(); o=self.pending[0]; self.fill(o); o.state=self.m.ORDER_STATE_EXPIRED
        o.position_id=0; o.volume_current=o.volume_initial
        request=next(iter(self.f.broker.read()['attempts'].values()))['request']
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')

    def test_partial_volume_halts_no_missing_volume_resubmit(self):
        self.execute(); self.fill(self.pending[0],.005)
        with self.assertRaisesRegex(ValueError,'RECONCILIATION_REQUIRED'): self.f.engine.reconcile(self.f.broker)
        self.assertEqual(len(self.calls),2)

    def test_lost_placement_ack_never_resends(self):
        self.mode='lost_ack'
        with self.assertRaises(TimeoutError): self.execute()
        with self.assertRaisesRegex(ValueError,'HALTED'): self.execute()
        self.assertEqual(len(self.calls),1)

    def test_second_rejection_leaves_first_protected_and_halts(self):
        self.mode='second_reject'
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            with self.assertRaisesRegex(ValueError,'UNCONFIRMED'): self.execute()
        self.assertEqual(len(self.pending),1); self.assertEqual(self.pending[0].sl,2990)
        self.assertTrue(self.f.engine.read()['halted'])

    def test_rejected_new_signal_cannot_cancel_pending(self):
        self.execute()
        with self.assertRaises(ValueError): self.execute(self.next_row(stop_loss='2000'))
        self.assertEqual(len(self.calls),2); self.assertEqual(len(self.pending),2)

    def test_eligible_replacement_cancels_then_submits_exactly_one_pair(self):
        self.execute(); self.execute(self.next_row())
        self.assertEqual([r['action'] for r in self.calls],[5,5,8,8,5,5])
        self.assertEqual(len(self.pending),2)

    def test_linked_cancel_and_unrelated_cancel(self):
        self.execute()
        self.assertEqual(self.f.engine.cancel_pending('other',self.f.broker,self.f.settings.digest),'P2_DEMO_NO_UNFILLED_LINKED_PAIR')
        self.assertEqual(self.f.engine.cancel_pending(self.row['key'],self.f.broker,self.f.settings.digest),'SETTLED')
        self.assertEqual(len(self.calls),4)

    def test_fill_wins_cancel_race_no_replacement_or_position_close(self):
        self.execute(); self.mode='race'
        with self.assertRaisesRegex(ValueError,'PENDING_ACTIVATED'): self.execute(self.next_row())
        self.assertEqual(len(self.calls),3); self.assertEqual(len(self.f.positions),1)
        self.assertEqual(self.f.positions[0].sl,2990)

    def test_unconfirmed_cancel_halts_and_restart_never_resends(self):
        self.execute(); self.mode='cancel_ack_lost_unconfirmed'
        with self.assertRaisesRegex(ValueError,'CANCEL_UNCONFIRMED'): self.execute(self.next_row())
        self.assertEqual(len(self.calls),3)
        self.assertTrue(self.f.engine.read()['halted'])
        with self.assertRaisesRegex(ValueError,'HALTED'): self.execute(self.next_row())

    def test_lost_cancel_response_with_verified_history_continues_without_resend(self):
        self.execute();self.mode='cancel_ack_lost'
        self.f.engine.cancel_pending(self.row['key'],self.f.broker,self.f.settings.digest)
        self.assertFalse(self.pending);self.assertFalse(self.f.engine.read()['halted'])
        self.assertEqual(len(self.calls),4)
        self.f.engine.cancel_pending(self.row['key'],self.f.broker,self.f.settings.digest)
        self.assertEqual(len(self.calls),4)
        self.assertTrue(all(a.get('cancel_response_lost') for a in self.f.broker.read()['attempts'].values()))

    def test_lost_cancel_response_with_verified_racing_fill_preserves_position(self):
        self.execute();self.mode='race_lost_ack'
        self.f.engine.cancel_pending(self.row['key'],self.f.broker,self.f.settings.digest)
        self.assertFalse(self.f.engine.read()['halted'])
        self.assertEqual(len(self.pending),1);self.assertEqual(len(self.f.positions),1)
        self.assertEqual(len(self.calls),3)
        self.assertEqual(next(iter(self.f.engine.read()['signals'].values()))['state'],'OPEN_PAIR')

    def test_expired_new_signal_does_not_cancel(self):
        self.execute()
        with self.assertRaisesRegex(ValueError,'EXPIRED'): self.execute(self.next_row(expires_at=self.f.clock.now().isoformat()))
        self.assertEqual(len(self.calls),2)

    def test_stop_blocks_cancel_native_side_effect(self):
        self.execute(); self.f.engine.stop()
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'):
            self.f.engine.cancel_pending(self.row['key'],self.f.broker,self.f.settings.digest)
        self.assertEqual(len(self.calls),2)

    def test_controller_rehearsal_pending_execution_linked_cancel_and_status(self):
        from trading_app.p2.demo.controller import DemoController,consent
        from trading_app.p2.storage.journal import Journal
        from trading_app.p2.signals.synthetic import CHAT,PROVIDER
        from trading_app.p2.shadow.synthetic import message
        from trading_app.p2.telegram_gateway.fake_recorder import FakeRecorderSource
        import json
        f=self.f; journal=Journal(f.root/'messages.jsonl',{CHAT:PROVIDER})
        approval=f.root/'approval.json'
        consent(approval,f.settings,f.broker.secret,f.clock.now(),f.settings.digest)
        c=DemoController(FakeRecorderSource(),journal,f.root/'status.json',10,broker=f.broker,
            settings=f.settings,report_path=f.root/'controller.json',clock=f.clock.now,
            approval_path=approval,proof_path=f.root/'proof.json',secret=f.broker.secret,expires_at=None)
        def event(mid,body=None,reply=None):
            return message(mid=mid,body=body,reply=reply,published_at=f.clock.now(),observed_at=f.clock.now())
        # A first LIMIT signal now validates and places both pending legs
        # in the same cycle; no sacrificial market-order setup receipt.
        text=event(2).text.replace('BUY','BUY LIMIT').replace('3000-3002','3000')
        c.persist([event(2,body=text)])
        self.assertTrue(c.proof_valid())
        self.assertEqual(len(self.calls),2)
        c.last_roundtrip=f.clock.now().isoformat(); c.last_reconciled=None; c.status('CONNECTED_IDLE')
        status=json.loads(c.report_path.read_text())
        self.assertEqual(status['pending_order_count'],2)
        self.assertEqual(status['pending_policy'],'PENDING_V1')
        c.persist([event(3,body='CANCEL',reply=2)])
        self.assertEqual(len(self.calls),4)
        self.assertFalse(self.pending)
        self.assertFalse(c.execution_error)

    def test_read_only_capability_probe_never_sends_or_touches_execution(self):
        from trading_app.services.p2_pending_check import inspect
        result=inspect(self.f.source,self.f.settings)
        self.assertEqual(result['status'],'P2_PENDING_CHECK_PASSED')
        self.assertEqual(result['orders_sent'],0); self.assertFalse(self.calls)
        self.assertFalse(self.f.engine.path.exists())

    def test_late_fill_history_ticket_failure_uses_resting_lifetime(self):
        self.execute(); self.fill(self.pending[0]); self.f.broker.reconcile()
        request=next(iter(self.f.broker.read()['attempts'].values()))['request']
        original=self.m.history_deals_get; windows=[]
        def history(*args,**kw):
            if 'ticket' in kw: return None
            if args: windows.append(args)
            return original(*args,**kw)
        self.m.history_deals_get=history
        state=self.f.broker.read()
        for a in state['attempts'].values(): a['position_id']=None
        atomic_json(self.f.broker.path,state)
        self.assertEqual(self.f.broker.evidence(request)['status'],'FILLED')
        self.assertGreaterEqual((windows[0][1]-windows[0][0]).total_seconds(),3600)

    def test_server_partial_pending_is_unknown_and_no_auto_resize(self):
        self.execute(); self.pending[0].volume_current=.005; self.pending[0].state=3
        request=next(iter(self.f.broker.read()['attempts'].values()))['request']
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
        self.assertEqual(len(self.calls),2)

    def test_pending_approval_addendum_must_be_signed_and_bound(self):
        from trading_app.services.p2_demo_run import pending_approved
        from trading_app.p2.demo.controller import seal
        p={'pending_approval':self.f.root/'pending_approval.json'}
        self.assertFalse(pending_approved(p,self.f.settings,self.f.broker.secret))
        data={'policy':'PENDING_V1','settings_digest':self.f.settings.digest,'scope':'owner_demo',
              'expiry_seconds':3600,'entry_endpoint':'near'}
        atomic_json(p['pending_approval'],seal(data,self.f.broker.secret))
        self.assertTrue(pending_approved(p,self.f.settings,self.f.broker.secret))
        data['expiry_seconds']=7200
        atomic_json(p['pending_approval'],seal(data,self.f.broker.secret))
        with self.assertRaisesRegex(ValueError,'APPROVAL_INVALID'):
            pending_approved(p,self.f.settings,self.f.broker.secret)

    def test_freeze_band_blocks_cancel_without_remove(self):
        self.execute(); self.m.spec.trade_freeze_level=100000
        with self.assertRaisesRegex(ValueError,'PENDING_FROZEN'): self.execute(self.next_row())
        self.assertEqual(len(self.calls),2)

    def test_after_cancel_new_quote_is_revalidated_before_replacement(self):
        self.execute(); original=self.m.order_send
        def send(request):
            result=original(request)
            if request['action']==8 and not self.pending:
                self.m.raw.bid=2999.0; self.m.raw.ask=2999.2
            return result
        self.m.order_send=send
        with self.assertRaisesRegex(ValueError,'LIMIT_NOT_RESTING'): self.execute(self.next_row())
        self.assertEqual(len(self.calls),4)

    def test_partial_pending_recovery_after_broker_expiry_preserves_attempt(self):
        from trading_app.p2.demo.controller import consent,bind_consent
        from trading_app.p2.demo.run_control import recover_halt
        approval=self.f.root/'approval.json'
        consent(approval,self.f.settings,self.f.broker.secret,self.f.clock.now(),self.f.settings.digest)
        bind_consent(approval,self.f.settings,self.f.broker.secret,self.f.broker)
        self.execute()
        state=self.f.engine.read(); record=next(iter(state['signals'].values()))
        second=record['legs'].pop()['request']['client_key']
        native=self.f.broker.read(); del native['attempts'][second]
        atomic_json(self.f.broker.path,native)
        self.pending.pop(); state['halted']=True; record['state']='REQUIRES_REVIEW'
        atomic_json(self.f.engine.path,state)
        o=self.pending.pop(); o.state=6; self.history.append(o)
        result=recover_halt(self.f.broker,self.f.settings,approval,self.f.broker.secret,
                            self.f.root/'recovery.json',self.f.clock.now)
        self.assertEqual(result['recovered_partial_pairs'],1)
        record=next(iter(self.f.engine.read()['signals'].values()))
        self.assertEqual(record['completion'],'PARTIAL_PENDING_RETIRED')
        self.assertEqual(len(self.f.broker.read()['attempts']),1)
        self.assertFalse(self.f.engine.reconcile(self.f.broker)['halted'])
        self.assertEqual(len(self.calls),2)

    def test_second_leg_does_not_double_reserve_first_leg_margin(self):
        self.m.account.margin_free=45
        original=self.m.order_send
        def send(request):
            result=original(request)
            self.m.account.margin_free-=10
            return result
        self.m.order_send=send
        self.assertEqual(self.execute()['state'],'PENDING_PAIR')
        self.assertEqual(len(self.calls),2)

    def rounded_expiry_row(self):
        row=deepcopy(self.row)
        row['signal_parse']['expires_at']=(self.f.clock.now()+timedelta(minutes=5)).replace(second=58,microsecond=0).isoformat()
        return row

    def test_broker_minute_floor_confirms_live_pair_without_duplicate_send(self):
        original=self.m.order_send
        def send(request):
            result=original(request)
            self.pending[-1].time_expiration=request['expiration']//60*60
            return result
        self.m.order_send=send
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            result=self.execute(self.rounded_expiry_row())
        self.assertEqual(result['state'],'PENDING_PAIR')
        self.assertEqual(len(self.calls),2)
        self.f.broker.reconcile()
        self.assertFalse(self.f.engine.reconcile(self.f.broker)['halted'])
        self.assertEqual(len(self.calls),2)

    def test_minute_floor_expired_history_recovers_without_resubmission(self):
        from trading_app.p2.demo.controller import consent,bind_consent
        from trading_app.p2.demo.run_control import recover_halt
        approval=self.f.root/'approval.json'
        consent(approval,self.f.settings,self.f.broker.secret,self.f.clock.now(),self.f.settings.digest)
        bind_consent(approval,self.f.settings,self.f.broker.secret,self.f.broker)
        self.execute(self.rounded_expiry_row())
        state=self.f.engine.read(); record=next(iter(state['signals'].values()))
        second=record['legs'].pop()['request']['client_key']
        native=self.f.broker.read(); del native['attempts'][second]
        first=next(iter(native['attempts'].values())); first['status']='UNKNOWN'
        atomic_json(self.f.broker.path,native)
        self.pending.pop(); state['halted']=True; record['state']='REQUIRES_REVIEW'
        atomic_json(self.f.engine.path,state)
        atomic_json(self.f.engine.path.with_suffix('.stop'),{'stopped':True})
        o=self.pending.pop(); o.state=self.m.ORDER_STATE_EXPIRED
        o.time_expiration=o.time_expiration//60*60; self.history.append(o)
        result=recover_halt(self.f.broker,self.f.settings,approval,self.f.broker.secret,
                            self.f.root/'recovery.json',self.f.clock.now)
        self.assertEqual(result['status'],'P2_DEMO_RESTART_CHECK_PASSED')
        self.assertEqual(result['orders_sent_this_command'],0)
        self.assertEqual(result['recovered_partial_pairs'],1)
        self.assertEqual(next(iter(self.f.broker.read()['attempts'].values()))['status'],'EXPIRED')
        self.assertFalse(self.f.engine.path.with_suffix('.stop').exists())
        self.assertEqual(len(self.calls),2)

    def test_expiry_normalization_rejects_extensions_and_arbitrary_changes(self):
        self.execute(self.rounded_expiry_row())
        request=next(iter(self.f.broker.read()['attempts'].values()))['request']
        o=self.pending[0]; original=o.time_expiration
        for invalid in (original+1,original+2,original-1,original//60*60-60,0):
            with self.subTest(expiration=invalid):
                o.time_expiration=invalid
                self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
        self.assertEqual(len(self.calls),2)

    def test_minute_floor_does_not_relax_other_order_fields(self):
        self.execute(self.rounded_expiry_row())
        request=next(iter(self.f.broker.read()['attempts'].values()))['request']
        o=self.pending[0]; o.time_expiration=o.time_expiration//60*60
        for field in ('sl','tp','price_open','volume_initial','magic','type','type_time','ticket'):
            with self.subTest(field=field):
                original=getattr(o,field); setattr(o,field,original+1)
                self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
                setattr(o,field,original)
        self.assertEqual(len(self.calls),2)
