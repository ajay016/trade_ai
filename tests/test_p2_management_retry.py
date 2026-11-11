"""Rejected SLTP recovery with fake broker only; never sends real orders."""
from datetime import timedelta
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch

import test_p2_management_execution as fixtures
from trading_app.p2.demo.management_execution import read, protect_runner, refresh
from trading_app.p2.demo.workflow_execution import poll_conditions


class ManagementRetryTests(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.b,self.c,self.m=self.f.b,self.f.c,self.f.m
        self.clock=self.f.f.f.clock
        self.send=self.m.order_send
        self.sent=[]
        self.rejects=0
        self.code=10011
        self.on_reject=None
        def send(request):
            if request.get('action')==6:
                self.sent.append(dict(request))
                if self.rejects:
                    self.rejects-=1
                    if self.on_reject:self.on_reject()
                    return Bag(retcode=self.code)
            return self.send(request)
        self.m.order_send=send
        def sleep(seconds):
            self.clock.sleep(seconds)
            self.m.raw.time_msc=int(self.clock.now().timestamp()*1000)
        self.sleep=sleep
        self.addCleanup(patch.stopall)
        patch('trading_app.p2.demo.native_broker.time.sleep',side_effect=sleep).start()

    def test_grant_denial_before_close_waits_and_only_sends_once(self):
        for final_check in (False, True):
            with self.subTest(final_check=final_check):
                allocation=1 if final_check else 2
                req=self.f.requests[allocation]
                op=dict(action='CLOSE',allocation=allocation)
                key='grant-'+str(allocation)
                deadline=(self.clock.now()+timedelta(seconds=10)).isoformat()
                self.c.arm()
                original=self.b.authorized
                def denied(*, management=False):
                    state=read(self.b)['actions'].get(key,{})
                    if not final_check or state.get('status')=='ATTEMPTED':
                        raise ValueError('PRODUCT_GRANT_UNAVAILABLE')
                    return original(management=management)
                before=len(self.f.calls)
                with patch.object(self.b,'authorized',side_effect=denied):
                    self.assertEqual(self.b.manage(req,op,key,deadline),'P2_MANAGEMENT_WAITING_GRANT')
                self.assertEqual(len(self.f.calls),before)
                self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())
                self.c.arm()
                self.assertEqual(self.b.manage(req,op,key,deadline),'CONFIRMED')
                self.assertEqual(len(self.f.calls),before+1)

    def test_error_then_success_rechecks_and_sends_same_targets_once_more(self):
        self.rejects=1
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'CONFIRMED')
        self.assertEqual(len(self.sent),2)
        self.assertEqual(self.sent[0],self.sent[1])
        action=read(self.b)['actions']['x']
        self.assertEqual(action['send_count'],2)
        self.assertEqual(action['rejections'][0]['retcode'],10011)
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())
        self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(len(self.sent),2)

    def test_repeated_rejection_defers_runner_without_stopping_then_recovers(self):
        self.rejects=10
        self.f.f.f.close(0,5);self.f.f.f.deals[-1].reason=5
        self.c.reconcile();protect_runner(self.c)
        self.assertEqual(len(self.sent),3)
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())
        self.assertEqual(next(iter(read(self.b)['actions'].values()))['status'],'RETRY_PENDING')
        protect_runner(self.c)
        self.assertEqual(len(self.sent),3)  # Cooldown does not block receive loop.
        self.sleep(5);self.rejects=0
        protect_runner(self.c)
        self.assertEqual(len(self.sent),4)
        self.assertEqual(next(iter(read(self.b)['actions'].values()))['status'],'CONFIRMED')

    def test_error_response_but_effect_present_does_not_resend(self):
        def send(request):
            self.sent.append(dict(request));self.send(request)
            return Bag(retcode=10011)
        self.m.order_send=send
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'CONFIRMED')
        self.assertEqual(len(self.sent),1)

    def test_timeout_retcode_is_not_retry_permission(self):
        self.rejects=10;self.code=10012
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_UNCONFIRMED'):
            self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(len(self.sent),1)
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())

    def test_position_changed_after_rejection_never_resends(self):
        self.rejects=1
        self.on_reject=lambda:setattr(self.f.f.f.positions[1],'sl',2991)
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_UNCONFIRMED'):
            self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(len(self.sent),1)

    def test_expired_channel_retry_is_not_revived_by_refresh(self):
        self.rejects=30
        self.f.update('Move TP2 to 3025')
        self.assertFalse(self.c.engine.read()['halted'])
        self.sleep(11);poll_conditions(self.c);refresh(self.b)
        events=read(self.b)['events'].values()
        self.assertTrue(any('P2_MANAGEMENT_EXPIRED' in e.get('outcomes',[]) for e in events))
        count=len(self.sent);poll_conditions(self.c)
        self.assertEqual(len(self.sent),count)

    def test_newer_amendment_supersedes_old_deferred_stop(self):
        self.rejects=3
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'RETRY_PENDING')
        self.rejects=0
        self.f.direct(dict(action='AMEND_SL',allocation=2,price='3005'),'new')
        self.sleep(5)
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'SUPERSEDED_UPDATE')
        self.assertEqual(self.f.f.f.positions[1].sl,3005)
        self.assertEqual(len(self.sent),4)

    def test_channel_amendment_recovers_on_heartbeat_before_original_expiry(self):
        self.rejects=3
        self.f.update('Move TP2 to 3025')
        self.assertEqual(len(self.sent),3)
        self.sleep(4)
        poll_conditions(self.c)
        self.assertEqual(len(self.sent),4)
        self.assertEqual(self.f.f.f.positions[1].tp,3025)
        self.assertTrue(any(e['status']=='PROCESSED' for e in read(self.b)['events'].values()))

    def test_lost_ack_is_reconciled_but_never_resent(self):
        self.f.behavior='lost'
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'CONFIRMED')
        refresh(self.b)
        self.assertEqual(read(self.b)['actions']['x']['status'],'CONFIRMED')
        self.assertEqual(len(self.sent),1)

    def test_late_effect_during_cooldown_is_confirmed_without_resending(self):
        self.rejects=3
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'RETRY_PENDING')
        p=self.f.f.f.positions[1];p.sl=p.price_open
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'CONFIRMED')
        self.assertEqual(len(self.sent),3)

    def test_closed_position_during_confirmation_is_not_modified_again(self):
        self.rejects=1
        self.on_reject=lambda:self.f.f.f.close(1,5)
        self.assertEqual(self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2)),'SUPERSEDED_CLOSED')
        self.assertEqual(len(self.sent),1)

    def test_retry_rechecks_stop_distance_before_another_send(self):
        self.rejects=1
        def move_price():
            self.m.raw.bid=2999;self.m.raw.ask=2999.2
        self.on_reject=move_price
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_STOP_DISTANCE'):
            self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(len(self.sent),1)
        self.assertFalse(self.b.engine_path.with_suffix('.stop').exists())

    def test_locked_retcode_is_not_retry_permission(self):
        self.rejects=10;self.code=10028
        with self.assertRaisesRegex(ValueError,'P2_MANAGEMENT_UNCONFIRMED'):
            self.f.direct(dict(action='MOVE_SL_TO_ENTRY',allocation=2))
        self.assertEqual(len(self.sent),1)
