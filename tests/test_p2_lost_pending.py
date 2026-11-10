"""Lost pending placement proof, including fill/expiry races and no resends."""
from copy import deepcopy
from unittest import TestCase
import test_p2_pending_native as fixtures
from trading_app.p2.storage.journal import atomic_json


class LostPendingTests(TestCase):
    def setUp(self):
        self.p=fixtures.PendingNativeTests();self.p.setUp();self.addCleanup(self.p.doCleanups)
        self.f=self.p.f;self.m=self.p.m;self.race=None
        original=self.m.order_send
        def send(request):
            try:return original(request)
            finally:
                if request['action']==self.m.TRADE_ACTION_PENDING and self.p.pending:
                    o=self.p.pending[-1];o.comment=request['comment']
                    o.time_setup_msc=int(self.f.clock.now().timestamp()*1000)
                    if getattr(self.f.source,'source_clock','utc')=='icmarkets-server':
                        from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
                        o.time_setup_msc+=int(icmarkets_us_dst_history_offset(self.f.clock.now()).total_seconds()*1000)
                    if self.race=='fill':self.p.fill(o)
                    elif self.race in ('cancel','expire'):
                        self.p.pending.remove(o);self.p.history.append(o)
                        o.state=self.m.ORDER_STATE_CANCELED if self.race=='cancel' else self.m.ORDER_STATE_EXPIRED
        self.m.order_send=send

    def test_both_lost_replies_restore_original_pair_once(self):
        self.p.mode='lost_ack'
        self.assertEqual(self.p.execute()['state'],'PENDING_PAIR')
        tickets=[o.ticket for o in self.p.pending]
        for _ in range(3):
            self.f.broker.reconcile();self.f.engine.reconcile(self.f.broker);self.p.execute()
        self.assertEqual(len(self.p.calls),2)
        self.assertEqual([o.ticket for o in self.p.pending],tickets)
        self.assertTrue(all(a['response_recovered'] for a in self.f.broker.read()['attempts'].values()))

    def test_empty_response_then_fills_not_resubmitted(self):
        send=self.m.order_send
        def empty(request):send(request);return None
        self.m.order_send=empty
        self.assertEqual(self.p.execute()['state'],'PENDING_PAIR')
        for order in list(self.p.pending):self.p.fill(order)
        self.f.broker.reconcile();self.f.engine.reconcile(self.f.broker)
        self.assertEqual(len(self.p.calls),2)
        self.assertTrue(all(a['status']=='FILLED' for a in self.f.broker.read()['attempts'].values()))

    def lose(self):
        original=self.m.history_orders_get;self.m.history_orders_get=lambda *a,**k:None
        self.p.mode='lost_ack'
        with self.assertRaises(TimeoutError):self.p.execute()
        self.m.history_orders_get=original
        return next(iter(self.f.broker.read()['attempts'].values()))['request']

    def test_delayed_history_recovers_pending_ticket_after_restart(self):
        request=self.lose();broker=self.f.make_broker();broker.pending_enabled=True
        broker.reconcile();broker.reconcile()
        self.assertEqual(broker.read()['attempts'][request['client_key']]['order_ticket'],self.p.pending[0].ticket)
        self.assertEqual(len(self.p.calls),1)

    def test_fill_before_delayed_recovery_proves_position(self):
        request=self.lose();self.p.fill(self.p.pending[0])
        self.f.broker.reconcile()
        self.assertEqual(self.f.broker.evidence(request)['status'],'FILLED')
        self.assertEqual(len(self.p.calls),1)

    def test_cancel_or_expire_before_delayed_recovery(self):
        request=self.lose();o=self.p.pending.pop();self.p.history.append(o)
        for status,expected in ((self.m.ORDER_STATE_CANCELED,'CANCELED'),(self.m.ORDER_STATE_EXPIRED,'EXPIRED')):
            o.state=status
            proof=self.f.broker.evidence(request)
            self.assertEqual(proof['status'],expected);self.assertTrue(proof['history_verified'])
        self.f.broker.reconcile()
        self.assertIsNotNone(self.f.broker.read()['attempts'][request['client_key']]['order_ticket'])
        self.assertEqual(len(self.p.calls),1)

    def test_wrong_contract_collision_partial_and_missing_history_never_adopt(self):
        request=self.lose();good=deepcopy(self.p.pending[0])
        changes={'symbol':'OTHER','magic':0,'type':3,'price_open':2999,'sl':0,'tp':0,
                 'volume_initial':.02,'volume_current':.005,'time_expiration':good.time_expiration+60,
                 'time_setup_msc':good.time_setup_msc-600000,'state':self.m.ORDER_STATE_PARTIAL}
        for field,value in changes.items():
            self.p.pending[0]=deepcopy(good);setattr(self.p.pending[0],field,value)
            with self.subTest(field=field):self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
        self.p.pending[0]=good;self.p.history.append(deepcopy(good))
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
        self.p.history.clear();self.m.history_orders_get=lambda *a,**k:None
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
        self.assertEqual(len(self.p.calls),1)

    def test_journal_comment_collision_and_missing_contract_block(self):
        request=self.lose();state=self.f.broker.read();original=deepcopy(state)
        state['attempts'][request['client_key'][:24]+'collision']=deepcopy(next(iter(state['attempts'].values())))
        atomic_json(self.f.broker.path,state)
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')
        del original['attempts'][request['client_key']]['pending_send_contract'];atomic_json(self.f.broker.path,original)
        self.assertEqual(self.f.broker.evidence(request)['status'],'UNKNOWN')

    def test_lost_reply_with_immediate_fill(self):
        self.p.mode='lost_ack';self.race='fill'
        result=self.p.execute()
        self.assertEqual(result['state'],'OPEN_PARTIAL')
        self.assertEqual(result['unsent_allocations'],[2])
        self.assertFalse(self.f.engine.read()['halted'])
        self.f.broker.reconcile();self.f.engine.reconcile(self.f.broker)
        self.assertFalse(self.f.engine.read()['halted'])
        self.assertEqual(len(self.p.calls),1)

    def test_broker_clock_pending_correlation(self):
        self.f.source.source_clock='icmarkets-server'
        from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
        offset=icmarkets_us_dst_history_offset(self.f.clock.now()).total_seconds()
        self.m.raw.time_msc+=int(offset*1000);self.m.raw.time+=int(offset)
        self.p.mode='lost_ack'
        self.assertEqual(self.p.execute()['state'],'PENDING_PAIR')
        self.assertEqual(len(self.p.calls),2)

    def test_cancel_before_reply_stops_unsent_second_leg_without_halt(self):
        self.p.mode='lost_ack';self.race='cancel'
        result=self.p.execute()
        self.assertEqual(result['state'],'SETTLED');self.assertEqual(result['unsent_allocations'],[2])
        self.f.broker.reconcile();self.f.engine.reconcile(self.f.broker)
        self.assertFalse(self.f.engine.read()['halted']);self.assertEqual(len(self.p.calls),1)

    def test_expiry_before_reply_stops_unsent_second_leg_without_halt(self):
        self.p.mode='lost_ack';self.race='expire'
        result=self.p.execute()
        self.assertEqual(result['state'],'SETTLED');self.assertEqual(result['unsent_allocations'],[2])
        self.f.broker.reconcile();self.f.engine.reconcile(self.f.broker)
        self.assertFalse(self.f.engine.read()['halted']);self.assertEqual(len(self.p.calls),1)

    def test_second_expired_before_lost_reply_remaining_order_can_be_cancelled(self):
        send=self.m.order_send;self.p.mode='lost_ack'
        def expire_second(request):
            try:return send(request)
            finally:
                if request['action']==5 and len(self.p.calls)==2:
                    o=self.p.pending.pop();o.state=self.m.ORDER_STATE_EXPIRED;self.p.history.append(o)
        self.m.order_send=expire_second
        self.p.execute();self.f.broker.reconcile();self.f.engine.reconcile(self.f.broker)
        self.assertFalse(self.f.engine.read()['halted']);self.assertEqual(len(self.p.calls),2)
        self.f.engine.cancel_pending(self.p.row['key'],self.f.broker,self.f.settings.digest)
        self.assertFalse(self.p.pending);self.assertFalse(self.f.engine.read()['halted'])
