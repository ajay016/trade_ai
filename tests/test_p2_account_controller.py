"""Full product coordinator sequences with injected broker effects only."""
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch
import uuid

import test_p2_account_adapter as fixtures
from trading_app.p2.demo.account_adapter import AccountFeatures,identity_fingerprint
from trading_app.p2.demo.account_controller import AccountController
from trading_app.p2.schemas import CaptureMode
from trading_app.p2.shadow.synthetic import message
from trading_app.p2.signals.synthetic import CHAT,PROVIDER
from trading_app.p2.storage.journal import Journal
from trading_app.p2.telegram_gateway.fake_recorder import FakeRecorderSource


class AccountControllerTests(TestCase):
    def setUp(self):
        self.f=fixtures.AccountAdapterTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        if getattr(self,'environment','demo')=='live':
            from trading_app.p2.demo.product_source import ProductMT5Source
            self.f.source.module.account_info().trade_mode=2
            self.f.source=ProductMT5Source(self.f.source.settings,module=self.f.source.module,
                clock=self.f.clock.now,environment='live')
            self.f.binding=replace(self.f.binding,environment='live')
        self.n=self.f.f;self.clock=self.f.clock;self.m=self.n.m
        self.f.settings=replace(self.f.settings,features=AccountFeatures(
            management_enabled=True,linked_entries_enabled=True,max_active_groups=3))
        self.f.binding=replace(self.f.binding,account_id=str(uuid.uuid4()))
        self.b=self.f.make();self.root=self.b.workspace
        self.journal=Journal(self.root/'messages.jsonl',{CHAT:PROVIDER})
        self.calls=[];self.management_behavior=None
        original=self.m.order_send
        self.m.TRADE_ACTION_SLTP=6;self.m.spec.trade_tick_size=.001
        def send(request):
            if 'position' not in request:
                result=original(request)
                for d in self.n.deals:d.time_msc=int(self.clock.now().timestamp()*1000)
                return result
            self.calls.append(dict(request))
            if self.management_behavior=='reject':return Bag(retcode=10016)
            index=next(i for i,p in enumerate(self.n.positions) if p.ticket==request['position'])
            if request['action']==6:
                self.n.positions[index].sl=request['sl'];self.n.positions[index].tp=request['tp']
            else:
                self.n.close(index,5)
                self.n.deals[-1].comment=request['comment']
                self.n.deals[-1].time_msc=int(self.clock.now().timestamp()*1000)
                self.n.deals[-1].reason=0
            if self.management_behavior=='lost':raise TimeoutError('synthetic acknowledgement loss')
            return Bag(retcode=10009)
        self.m.order_send=send
        self.c=self.make()

    def make(self,**changes):
        options=dict(broker=self.b,settings=self.f.settings,report_path=self.root/'controller.json',
            proof_path=self.root/'proof.json',stop_path=self.root/'worker.stop',clock=self.clock.now,
            expires_at=(self.clock.now()+timedelta(hours=1)).isoformat())
        options.update(changes)
        return AccountController(FakeRecorderSource(),self.journal,self.root/'recorder.json',10,**options)

    def event(self,text,mid,**kw):
        self.clock.sleep(.1);self.m.raw.time_msc=int(self.clock.now().timestamp()*1000)
        return message(mid=mid,body=text,observed_at=self.clock.now(),published_at=self.clock.now(),**kw)

    def emit(self,text,mid,**kw):
        event=self.event(text,mid,**kw);self.c.persist([event]);return event

    def detail(self,mid,reply):
        return self.emit('NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3020\nSL: 2998\n'
            'Trade accordingly and only trade with money you can afford to LOSE',mid,reply_to_message_id=reply)

    def decision(self,mid):
        return next(r.get('demo_decision',{}) for r in self.journal.rows.values() if r['observation']['message_id']==mid)

    def test_recovery_does_not_execute_queued_open_extra_or_stop_update(self):
        self.emit('OPEN GOLD BUYS',901)
        before=[(p.ticket,p.volume,p.sl,p.tp) for p in self.n.positions]
        backlog=[self.event('OPEN GOLD BUYS',902),self.event('OPEN EXTRA GOLD BUYS',903),
                 self.event('Move all gold stoplosses to 2900',904)]
        sends=len(self.n.sends);management=len(self.calls)
        self.clock.sleep(10);self.c=self.make()
        self.c.persist(backlog)
        self.assertEqual(len(self.n.sends),sends)
        self.assertEqual(len(self.calls),management)
        self.assertEqual([(p.ticket,p.volume,p.sl,p.tp) for p in self.n.positions],before)
        for mid in (902,903,904):
            self.assertTrue(self.decision(mid),mid)
        self.emit('OPEN EXTRA GOLD BUYS',905)
        self.assertEqual(len(self.n.sends),sends+2,self.decision(905))

    def test_first_open_details_tp1_break_even_tp2_and_next_signal(self):
        self.emit('OPEN GOLD BUYS',1)
        self.assertEqual(len(self.n.sends),2,self.decision(1))
        self.assertTrue(self.c.proof_valid());self.assertIsNone(self.b.permit)
        self.detail(2,1)
        self.assertEqual([p.sl for p in self.n.positions],[2998,2998],self.decision(2))
        self.assertCountEqual([p.tp for p in self.n.positions],[3010,3020])
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.emit('Close TP1 here and move SL to entry',3,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),1,self.decision(3))
        self.assertEqual(self.n.positions[0].tp,3020)
        self.assertEqual(self.n.positions[0].sl,self.n.positions[0].price_open)
        self.emit('Close TP2 here',4,reply_to_message_id=2)
        self.assertEqual(self.n.positions,[],self.decision(4))
        self.emit('OPEN NEW GOLD SELLS',5)
        self.assertEqual(len(self.n.positions),2,self.decision(5))
        self.assertIsNone(self.c.execution_error)
        self.assertEqual({op for op,_ in self.f.calls},{'entry','management'})

    def test_extra_later_details_and_reply_close_only_target_child(self):
        self.emit('OPEN GOLD BUYS',10)
        parent={p.identifier:(p.sl,p.tp) for p in self.n.positions}
        self.emit('OPEN EXTRA GOLD BUYS',11,reply_to_message_id=10)
        self.assertEqual(len(self.n.positions),4,self.decision(11))
        self.detail(12,11)
        self.assertEqual(self.decision(12)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual({p.identifier:(p.sl,p.tp) for p in self.n.positions if p.identifier in parent},parent)
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.emit('Close TP1 here',13,reply_to_message_id=12)
        self.emit('Close TP2 here',14,reply_to_message_id=12)
        self.assertEqual({p.identifier for p in self.n.positions},set(parent),self.decision(14))
        self.assertIsNone(self.c.execution_error)

    def test_stale_detail_preview_retries_with_fresh_product_grant_and_no_duplicate(self):
        from trading_app.p2.demo import management_execution
        original=management_execution.prepare
        failed=set()
        def prepare(broker,request,operation,key,deadline,**kwargs):
            if operation['action']=='AMEND_PROTECTION' and key not in failed:
                failed.add(key)
                raise ValueError('P2_DEMO_STALE_QUOTE')
            return original(broker,request,operation,key,deadline,**kwargs)
        with patch.object(management_execution,'prepare',side_effect=prepare):
            self.test_extra_later_details_and_reply_close_only_target_child()
        amendments=[a for a in management_execution.read(self.b)['actions'].values()
                    if a['operation']['action']=='AMEND_PROTECTION']
        self.assertEqual(len(amendments),2)
        self.assertTrue(all(a['send_count']==1 for a in amendments))
        self.assertIsNone(self.b.permit)

    def test_detail_native_margin_rejection_is_not_retried_or_bypassed(self):
        self.emit('OPEN GOLD BUYS',1)
        before=[(p.identifier,p.sl,p.tp) for p in self.n.positions]
        with patch('trading_app.p2.demo.amendment_risk.check',side_effect=ValueError(
                'P2_MANAGEMENT_AGGREGATE_MARGIN_LIMIT')) as preview:
            self.detail(2,1)
        self.assertEqual(preview.call_count,1)
        self.assertEqual(self.calls,[])
        self.assertEqual(before,[(p.identifier,p.sl,p.tp) for p in self.n.positions])
        self.assertEqual(self.decision(2)['outcome'],'P2_MANAGEMENT_AGGREGATE_MARGIN_LIMIT')
        self.emit('OPEN EXTRA GOLD BUYS',3,reply_to_message_id=2)
        self.assertEqual(len(self.n.positions),4,self.decision(3))
        self.assertIsNone(self.c.execution_error)

    def test_restart_and_duplicate_receipt_do_not_repeat_entry_or_management(self):
        opened=self.emit('OPEN GOLD BUY',20);details=self.detail(21,20)
        counts=len(self.n.sends),len(self.calls)
        self.b=self.f.make();self.c=self.make()
        self.c.persist([opened,details])
        self.assertEqual((len(self.n.sends),len(self.calls)),counts)
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.emit('Close TP1 here',22,reply_to_message_id=21)
        self.assertEqual(len(self.n.positions),1,self.decision(22))

    def test_backfill_and_old_receipt_never_become_live_orders(self):
        self.emit('OPEN GOLD BUY',30,capture_mode=CaptureMode.BACKFILL)
        event=self.event('OPEN GOLD BUY',31)
        self.c.persist([replace(event,observed_at=event.observed_at-timedelta(minutes=1))])
        self.assertEqual(self.n.sends,[])

    def test_foreign_reply_does_not_manage_current_account_positions(self):
        self.emit('OPEN GOLD BUY',40)
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.emit('Close TP1 here',41,reply_to_message_id=999999)
        self.assertEqual(len(self.n.positions),2)
        self.assertEqual(self.calls,[])

    def test_revoked_product_grant_prevents_send_even_after_inline_proof(self):
        with patch.object(self.b,'authorize_product',side_effect=ValueError('NATIVE_APPROVAL_REQUIRED')):
            self.emit('OPEN GOLD BUY',50)
        self.assertEqual(self.n.sends,[])
        self.assertIsNone(self.b.permit)

    def test_denied_second_grant_withholds_both_orders(self):
        self.f.deny_second=True
        self.emit('OPEN GOLD BUY',60)
        self.assertEqual(len(self.n.sends),0,self.decision(60))
        self.assertIsNone(self.b.permit)

    def test_unknown_ack_is_not_replayed_after_restart(self):
        self.n.behaviors=['lost_ack']
        event=self.emit('OPEN GOLD BUY',70)
        self.assertEqual(len(self.n.sends),2)
        self.b=self.f.make();self.c=self.make();self.c.persist([event])
        self.emit('OPEN NEW GOLD BUY',71)
        self.assertEqual(len(self.n.sends),2)

    def test_private_paths_and_settings_are_required(self):
        for option,value in [('proof_path',self.n.root/'outside.json'),('report_path',self.b.path),
                             ('stop_path',self.root/'proof.json')]:
            with self.subTest(option=option),self.assertRaisesRegex(ValueError,'PATH_'):
                self.make(**{option:value})
        with self.assertRaisesRegex(ValueError,'BINDING_INVALID'):
            self.make(settings=replace(self.f.settings,max_spread='9'))

    def test_icmarkets_full_controller_path_uses_its_own_symbol(self):
        self.f.source.settings=replace(self.f.source.settings,broker_name='ICMarkets',
            broker_server='ICMarkets-Demo',broker_symbol='XAUUSD')
        self.m.account.server='ICMarkets-Demo'
        self.f.settings=replace(self.f.settings,broker_name='ICMarkets',
            expected_server='ICMarkets-Demo',broker_symbol='XAUUSD')
        self.f.binding=replace(self.f.binding,account_id=str(uuid.uuid4()),
            identity_fingerprint=identity_fingerprint(self.f.settings,123456,self.f.secret))
        self.b=self.f.make();self.root=self.b.workspace
        self.journal=Journal(self.root/'messages.jsonl',{CHAT:PROVIDER});self.c=self.make()
        self.test_first_open_details_tp1_break_even_tp2_and_next_signal()
        self.assertTrue(all(r['symbol']=='XAUUSD' for r in self.n.sends+self.calls))

    def test_opposite_hedge_and_close_preserve_parent(self):
        self.emit('OPEN GOLD BUYS',90)
        parent={p.identifier for p in self.n.positions}
        self.emit('Open gold sells\nWe gonna hedge\nKeep gold buys open',91,reply_to_message_id=90)
        self.assertEqual(len(self.n.positions),4,self.decision(91))
        self.m.raw.bid=2998;self.m.raw.ask=2998.2
        self.emit('Close TP1 here',92,reply_to_message_id=91)
        self.emit('Close TP2 here',93,reply_to_message_id=91)
        self.assertEqual({p.identifier for p in self.n.positions},parent,self.decision(93))

    def test_three_consecutive_groups_and_expired_management_keep_account_running(self):
        # This fixture needs price-dependent loss, unlike the adapter fixture's
        # constant conservative quote. Keep the configured monetary cap intact.
        self.m.order_calc_profit=lambda side,symbol,volume,start,end:(end-start)*volume*100*(1 if side==0 else -1)
        for mid in (100,102,104):
            self.emit('OPEN NEW GOLD BUY',mid)
            self.detail(mid+1,mid)
        self.assertEqual(len(self.n.positions),6,self.decision(104))
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        late=self.event('Move SL to entry',106,reply_to_message_id=102)
        late=replace(late,observed_at=late.observed_at-timedelta(seconds=20),
                     published_at=late.published_at-timedelta(seconds=20))
        before=len(self.calls)
        self.c.persist([late])
        self.assertEqual(len(self.calls),before)
        self.assertFalse(any(p.sl==p.price_open for p in self.n.positions))
        self.assertIsNone(self.c.execution_error)
        self.emit('Move SL to entry',107,reply_to_message_id=102)
        self.assertEqual(len(self.calls)-before,2,self.decision(107))
        self.assertEqual(sum(p.sl==p.price_open for p in self.n.positions),2)

    def test_management_rejection_then_next_signal_does_not_lose_other_groups(self):
        self.emit('OPEN GOLD BUY',110)
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.management_behavior='reject'
        self.emit('Move SL to entry',111,reply_to_message_id=110)
        self.assertIsNone(self.c.execution_error,self.decision(111))
        self.management_behavior=None
        self.emit('OPEN NEW GOLD SELLS',112)
        self.assertEqual(len(self.n.positions),4,self.decision(112))

    def test_stop_and_expired_session_prevent_order_without_other_account_effects(self):
        (self.root/'worker.stop').touch()
        self.emit('OPEN GOLD BUY',80)
        self.assertEqual(self.n.sends,[])
        self.assertFalse((self.f.root/'worker.stop').exists())
        (self.root/'worker.stop').unlink()
        self.c=self.make(expires_at=self.clock.now().isoformat())
        self.emit('OPEN GOLD BUY',81)
        self.assertEqual(self.n.sends,[])


    def test_three_group_repeated_extra_then_details_close_and_next_signal(self):
        # Synthetic account uses the approved policy family rather than the
        # older $50 fixture; production settings/files are never read or changed.
        self.m.account.balance=self.m.account.equity=self.m.account.margin_free=624
        self.f.settings=replace(self.f.settings,lots_per_allocation='EQUITY_TIERS_V1',
            max_combined_risk_usd='EQUITY90_SL32_V1',features=replace(
                self.f.settings.features,stop_cap_enabled=True,multiple_linked_children=True))
        self.f.binding=replace(self.f.binding,account_id=str(uuid.uuid4()))
        self.b=self.f.make();self.root=self.b.workspace
        self.journal=Journal(self.root/'messages.jsonl',{CHAT:PROVIDER});self.c=self.make()
        self.emit('OPEN GOLD BUYS',101)
        self.emit('OPEN EXTRA GOLD BUYS',102,reply_to_message_id=101)
        self.emit('OPEN EXTRA GOLD BUYS',103,reply_to_message_id=101)
        self.assertEqual(len(self.n.positions),6,self.decision(103))
        self.emit('OPEN NEW GOLD BUYS',104)
        self.assertEqual(len(self.n.positions),6,self.decision(104))
        self.assertIsNone(self.c.execution_error)

        self.detail(105,103)
        self.m.raw.bid=3007;self.m.raw.ask=3007.2
        self.emit('Close TP1 here and move SL to entry',106,reply_to_message_id=105)
        self.assertEqual(len(self.n.positions),5,self.decision(106))
        self.assertEqual(self.n.positions[-1].sl,self.n.positions[-1].price_open)
        self.emit('Close TP2 here',107,reply_to_message_id=105)
        self.assertEqual(len(self.n.positions),4,self.decision(107))
        self.emit('OPEN NEW GOLD SELLS',108)
        self.assertEqual(len(self.n.positions),6,self.decision(108))
        self.assertIsNone(self.c.execution_error)

    def test_direction_and_management_failure_matrix_across_restart(self):
        for side in ('BUY','SELL'):
            for failure in (None,'reject','lost','stale'):
                with self.subTest(side=side,failure=failure):
                    f=AccountControllerTests();f.setUp()
                    try:
                        f.emit('OPEN GOLD '+side,201)
                        parent={p.identifier:(p.sl,p.tp) for p in f.n.positions}
                        self.assertEqual(len(parent),2)
                        extra=f.emit('OPEN EXTRA GOLD '+side,202,reply_to_message_id=201)
                        self.assertEqual(len(f.n.positions),4,f.decision(202))
                        f.b=f.f.make();f.c=f.make()
                        sends=len(f.n.sends)
                        f.c.persist([extra])
                        self.assertEqual(len(f.n.sends),sends,'Restart replay duplicated an entry')
                        levels=('3010','3020','2998') if side=='BUY' else ('2990','2980','3003')
                        f.emit(f'NEW TRADE IDEA\n{side} GOLD @ 2999\nTP1: {levels[0]}\nTP2: {levels[1]}\nSL: {levels[2]}\n'
                               'Trade accordingly and only trade with money you can afford to LOSE',203,reply_to_message_id=202)
                        self.assertEqual({p.identifier:(p.sl,p.tp) for p in f.n.positions if p.identifier in parent},parent)
                        f.m.raw.bid=3007 if side=='BUY' else 2992
                        f.m.raw.ask=f.m.raw.bid+.2
                        f.management_behavior=failure if failure in ('reject','lost') else None
                        update=f.event('Move SL to entry',204,reply_to_message_id=203)
                        if failure=='stale':f.m.raw.time_msc-=60000
                        f.c.persist([update])
                        self.assertIsNone(f.c.execution_error,f.decision(204))
                        f.management_behavior=None
                        f.emit('Move SL to entry',205,reply_to_message_id=203)
                        self.assertTrue(all(p.sl==p.price_open for p in f.n.positions if p.identifier not in parent),f.decision(205))
                        f.emit('Close TP1 here',206,reply_to_message_id=999999)
                        self.assertEqual(len(f.n.positions),4)
                        f.emit('Close TP1 here',207,reply_to_message_id=203)
                        self.assertEqual(len(f.n.positions),3,f.decision(207))
                        f.emit('Close TP2 here',208,reply_to_message_id=203)
                        self.assertEqual({p.identifier for p in f.n.positions},set(parent),f.decision(208))
                        f.emit('OPEN NEW GOLD '+side,209)
                        self.assertEqual(len(f.n.positions),4,f.decision(209))
                        self.assertIsNone(f.c.execution_error)
                    finally:f.doCleanups()
