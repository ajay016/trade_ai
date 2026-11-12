"""Conditional sizing through the existing deterministic engine; fake brokers only."""
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.demo.channel_sizing import decision, requested, closed_positions, observe
from trading_app.p2.demo.equity_sizing import freeze_entry, validate
from trading_app.p2.demo.engine import candidate, plans
from trading_app.p2.demo.provisional import envelope
import test_p2_equity_sizing as equity
import test_p2_equity_stop as lifecycle
import test_p2_account_modes as modes


class SizingTests(TestCase):
    def setUp(self):
        self.fixture=equity.EquitySizingTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        f=self.fixture
        self.snapshot=dict(f.snapshot, account_key='one',channel_lot_increases=True,
                           channel_loss_evidence={'open_positions':[{'position_id':'7','adverse_units':'5'}]})

    def test_thresholds_and_explicit_instruction_required(self):
        for requested_size in (1,2,3):
            for equity_value in ('2199.99','2200','2200.01'):
                for adverse in ('4.999','5','50'):
                    result=freeze_entry(dict(self.snapshot,equity_usd=equity_value,
                        channel_loss_evidence={'open_positions':[{'adverse_units':adverse}]}),requested_size)
                    multiplier=(3 if requested_size==3 and Decimal(equity_value)>2200 else 2) if requested_size>1 and Decimal(adverse)>=5 else 1
                    self.assertEqual(Decimal(result['lots_per_allocation']),Decimal('.08')*multiplier)

    def test_off_missing_evidence_and_custom_account_tiers(self):
        for overrides,normal in (([],'.03'),([['600','.05']],'.05')):
            snap=dict(self.snapshot,lot_overrides=overrides)
            self.assertEqual(Decimal(freeze_entry(snap,2)['lots_per_allocation']),Decimal(normal)*2)
            for changed in ({'channel_lot_increases':False},{'channel_loss_evidence':{}}):
                self.assertEqual(Decimal(freeze_entry(snap|changed,3)['lots_per_allocation']),Decimal(normal))

    def test_last_three_closed_loss_only(self):
        for flags,expected in (([False,False,True],2),([False,False,False,True],1),([],1)):
            self.assertEqual(decision(2,'600',{'closed_positions':[{'sl_loss':f} for f in flags]})[0],expected)

    def test_frozen_binding_scope_and_tamper(self):
        binding=freeze_entry(self.snapshot,3)
        self.assertEqual(validate(binding,channel_enabled=True,account_key='one'),Decimal('.06'))
        for kw in ({},{'channel_enabled':True,'account_key':'other'}):
            with self.assertRaises(ValueError):validate(binding,**kw)
        bad=deepcopy(binding);bad['channel_size']['multiplier']=3
        with self.assertRaises(ValueError):validate(bad,channel_enabled=True,account_key='one')
        signal=dict(self.fixture.signal,equity_sizing=binding)
        result=plans(signal,self.snapshot|{'equity_usd':'3000','channel_loss_evidence':{}},self.fixture.settings,self.fixture.f.now)
        self.assertEqual([p['volume'] for p in result],['0.06']*2)

    def test_open_extra_buy_sell_and_limit_requests(self):
        f=self.fixture
        for direction in ('BUYS','SELLS'):
            for stem in ('OPEN GOLD','OPEN EXTRA GOLD','OPEN NEW GOLD'):
                for size in ('DOUBLE LOTSIZE','TRIPLE LOTSIZE','TRIPLE LOTSIZE JUST DO IT'):
                    row=deepcopy(f.f.row);row['observation']['text']=f'{stem} {direction}\n{size}'
                    row['signal_parse']={}
                    self.assertEqual(requested(row),3 if size.startswith('TRIPLE') else 2)
                    entry=envelope(row,self.snapshot,f.settings,3)
                    pair=plans(candidate(entry,f.f.now,f.settings),self.snapshot,f.settings,f.f.now)
                    self.assertEqual([p['volume'] for p in pair],['0.06']*2)
        pair=plans(dict(f.signal,entry_kind='LIMIT',entry_low='2999',entry_high='2999',channel_size_request=2),self.snapshot,f.settings,f.f.now)
        self.assertEqual([p['volume'] for p in pair],['0.06']*2)

    def test_unknown_conditional_negated_and_conflicting_size_never_boost(self):
        for text in ('OPEN GOLD BUYS\nDO NOT DOUBLE LOTSIZE','OPEN GOLD BUYS IF PRICE DROPS\nDOUBLE LOTSIZE',
                     'OPEN GOLD BUYS\nHIGH LOT','OPEN GOLD BUYS\nDOUBLE LOTSIZE\nTRIPLE LOTSIZE'):
            row=deepcopy(self.fixture.f.row);row['signal_parse']={};row['observation']['text']=text
            self.assertEqual(requested(row),1,text)

    def test_broker_volume_limit_remains(self):
        with self.assertRaisesRegex(ValueError,'VOLUME_INVALID'):
            plans(dict(self.fixture.signal,channel_size_request=3),self.snapshot|{'volume_max':'.05'},self.fixture.settings,self.fixture.f.now)


def deal(pid,entry,volume,when,profit=0,reason=0):
    return Bag(position_id=pid,entry=entry,volume=volume,time_msc=when,ticket=when,type=0,
               profit=profit,commission=-.1,swap=0,fee=0,reason=reason)


class EvidenceTests(TestCase):
    def test_full_positions_not_partial_exits_or_cashflows(self):
        rows=[deal(1,0,.03,1),deal(1,1,.01,2,-1,4),deal(1,1,.02,3,-2,4),
              deal(2,0,.02,4),deal(2,1,.01,5,-1,4),
              deal(3,0,.02,6),deal(3,1,.02,7,3,4),
              deal(4,0,.02,8),deal(4,1,.02,9,-3,0)]
        m=Bag(history_deals_get=lambda **kw:[r for r in rows if r.position_id==kw['position']])
        result=closed_positions(m,rows,{2})
        self.assertEqual([p['position_id'] for p in result],['4','3','1'])
        self.assertEqual([p['sl_loss'] for p in result],[False,False,True])
        self.assertEqual(result[-1]['net_usd'],'-3.3')
        with self.assertRaises(ValueError):closed_positions(m,rows,set())

    def test_incomplete_history_cannot_authorize_size(self):
        rows=[deal(1,1,.02,1,-20,4)]
        with self.assertRaises(ValueError):closed_positions(Bag(history_deals_get=lambda **kw:rows),rows,set())
        with self.assertRaises(ValueError):closed_positions(Bag(),None,set())

    def test_observe_manual_buy_sell_stale_quote_and_closed_history(self):
        now=datetime(2026,11,12,12,tzinfo=UTC)
        positions=[Bag(identifier=1,type=0,price_open=4100,symbol='gold'),Bag(identifier=2,type=1,price_open=4090,symbol='gold')]
        tick=Bag(bid=4095,ask=4095.2,time_msc=int(now.timestamp()*1000))
        m=Bag(positions_get=lambda:positions,symbol_info_tick=lambda _:tick,
              account_info=lambda:Bag(balance=600),history_deals_get=lambda *a,**kw:())
        broker=Bag(source=Bag(module=m),clock=lambda:now,settings=Bag(max_quote_age_seconds='3'),
                   _exposure_version=lambda rows:[p.identifier for p in rows])
        facts=observe(broker)
        self.assertEqual([p['adverse_units'] for p in facts['open_positions']],['5','5.2'])
        tick.time_msc-=4000
        self.assertEqual(observe(broker)['open_positions'],[])
        m.history_deals_get=lambda *a,**kw:None
        del broker._channel_history_cache
        self.assertEqual(observe(broker)['status'],'HISTORY_UNAVAILABLE')


class ProductModeTests(TestCase):
    def test_pending_pair_keeps_multiplied_volume_through_fill_and_replay(self):
        import test_p2_pending_native as pending
        from trading_app.p2.demo.equity_sizing import POLICY, PROVIDER_RISK
        from trading_app.p2.demo.native_broker import NativeBroker
        from trading_app.p2.demo.engine import Engine
        fixture=pending.PendingNativeTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        f=fixture.f
        f.settings=replace(f.settings,lots_per_allocation=POLICY,max_combined_risk_usd=PROVIDER_RISK)
        f.m.account.equity=f.m.account.balance=f.m.account.margin_free=600
        f.m.order_calc_profit=lambda side,symbol,volume,start,end:(end-start)*volume*100*(1 if side==0 else -1)
        f.broker=NativeBroker(f.source,f.settings,f.root/'sized-pending-native.json',f.root/'sized-pending-engine.json',
                             b'invented-private-key-for-tests-only',clock=f.clock.now,pending_enabled=True)
        f.broker.channel_lot_increases=True
        original=f.broker.snapshot
        f.broker.snapshot=lambda **kw:dict(original(**kw),channel_lot_increases=True,
            channel_loss_evidence={'closed_positions':[{'sl_loss':True}]})
        f.engine=Engine(f.broker.engine_path,f.settings,f.clock.now,pending_enabled=True);f.arm()
        fixture.row['signal_parse']['provider_size_instruction']='DOUBLE_LOTSIZE_OWNER_SIZE_UNCHANGED'
        self.assertEqual(fixture.execute()['state'],'PENDING_PAIR')
        self.assertEqual([p.volume_initial for p in fixture.pending],[.06,.06])
        for pending_order in tuple(fixture.pending):fixture.fill(pending_order)
        self.assertFalse(f.engine.reconcile(f.broker)['halted'])
        fixture.execute()
        self.assertEqual([p.volume for p in f.positions],[.06,.06])
        self.assertEqual(len(fixture.calls),2)

    def test_demo_and_real_modes_use_same_opt_in_guard_and_native_sizes(self):
        from uuid import uuid4
        from trading_app.p2.demo.equity_sizing import POLICY, PROVIDER_RISK
        for environment in ('demo','live'):
            fixture=modes.AccountModeTests()
            f=fixture.fixture(environment);self.addCleanup(fixture.doCleanups)
            f.settings=replace(f.settings,lots_per_allocation=POLICY,max_combined_risk_usd=PROVIDER_RISK)
            f.binding=replace(f.binding,account_id=str(uuid4()))
            m=f.source.module
            m.account.equity=m.account.balance=m.account.margin_free=2300
            m.order_calc_profit=lambda side,symbol,volume,start,end:(end-start)*volume*100*(1 if side==0 else -1)
            f.broker=f.make();f.broker.channel_lot_increases=True
            f.f.row['signal_parse']['provider_size_instruction']='TRIPLE_LOTSIZE_OWNER_SIZE_UNCHANGED'
            with patch('trading_app.p2.demo.channel_sizing.observe',return_value={'closed_positions':[{'sl_loss':True}]}):
                self.assertEqual(f.execute()['state'],'OPEN_PAIR')
                self.assertEqual([r['volume'] for r in f.f.sends],[.24,.24])
                self.assertEqual(f.execute()['state'],'OPEN_PAIR')
                self.assertEqual(len(f.f.sends),2)


class ControllerTests(TestCase):
    def setUp(self):
        fixture=lifecycle.LifecycleTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        self.f=fixture.f
        f=self.f;original=f.b.snapshot
        f.b.channel_lot_increases=True
        self.enabled=True
        self.loss=True
        def snapshot(**kw):
            return dict(original(**kw),channel_lot_increases=self.enabled,
                        channel_loss_evidence={'open_positions':[{'adverse_units':'5'}]} if self.loss else {})
        f.b.snapshot=snapshot

    def test_full_open_extra_details_targeted_closes_and_no_duplicate_replay(self):
        f=self.f
        first=f.emit('OPEN GOLD BUYS\nDOUBLE LOTSIZE',1)
        self.assertEqual([r['volume'] for r in f.n.sends],[.06,.06],f.decision(1))
        f.c.persist([first]);self.assertEqual(len(f.n.sends),2)
        f.detail(2,reply=1)
        self.assertEqual(len(f.n.sends),2)
        f.emit('OPEN EXTRA GOLD BUYS\nTRIPLE LOTSIZE',3)
        self.assertEqual([r['volume'] for r in f.n.sends],[.06,.06,.04,.04],f.decision(3))
        f.detail(4,reply=3)
        f.m.raw.bid=3007;f.m.raw.ask=3007.2
        f.emit('Close TP1 here and move SL to entry',5,reply_to_message_id=4)
        self.assertEqual(len(f.n.positions),3,f.decision(5))
        self.assertEqual(f.n.positions[-1].sl,f.n.positions[-1].price_open)
        f.emit('Close TP2 here',6,reply_to_message_id=4)
        self.assertEqual(len(f.n.positions),2)
        f.emit('Close all gold buys',7)
        self.assertFalse(f.n.positions,f.decision(7))

    def test_standalone_size_does_not_trade_and_disabled_keeps_normal_lots(self):
        f=self.f;f.emit('DOUBLE LOTSIZE',1);self.assertEqual(f.n.sends,[])
        self.enabled=False
        f.emit('OPEN GOLD BUYS\nTRIPLE LOTSIZE',2)
        self.assertEqual([r['volume'] for r in f.n.sends],[.03,.03])

    def test_loss_disappears_between_allocations_stays_frozen(self):
        f=self.f;original=f.m.order_send
        def send(request):
            answer=original(request);self.loss=False;return answer
        f.m.order_send=send
        f.emit('OPEN GOLD BUYS\nDOUBLE LOTSIZE',1)
        self.assertEqual([r['volume'] for r in f.n.sends],[.06,.06],f.decision(1))

    def test_insufficient_margin_sends_nothing(self):
        f=self.f;f.m.account.margin_free=1
        f.emit('OPEN GOLD BUYS\nDOUBLE LOTSIZE',1)
        self.assertEqual(f.n.sends,[])

    def test_reentry_does_not_inherit_prior_multiplier(self):
        f=self.f
        f.emit('NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3010\nTP2: 3020\nSL: 2990\n'
               'Trade accordingly and only trade with money you can afford to LOSE\nDOUBLE LOTSIZE',1)
        self.assertEqual([r['volume'] for r in f.n.sends],[.06,.06],f.decision(1))
        f.emit('ENTER AGAIN',2)
        self.assertEqual([r['volume'] for r in f.n.sends],[.06,.06,.02,.02],f.decision(2))

    def test_unknown_send_recovery_does_not_duplicate_or_multiply_twice(self):
        f=self.f;f.n.behaviors=['lost_ack']
        f.emit('OPEN GOLD BUYS\nDOUBLE LOTSIZE',1)
        self.assertEqual([r['volume'] for r in f.n.sends],[.06],f.decision(1))
        f.c.status('CONNECTED_IDLE')
        self.assertEqual([r['volume'] for r in f.n.sends],[.06])

    def test_native_pair_accepts_this_accounts_custom_tier(self):
        f=self.f;original=f.b.snapshot
        f.b.lot_overrides=[['600','.04']]
        f.b.snapshot=lambda **kw:dict(original(**kw),lot_overrides=f.b.lot_overrides)
        f.emit('OPEN GOLD BUYS\nDOUBLE LOTSIZE',1)
        self.assertEqual([r['volume'] for r in f.n.sends],[.08,.08],f.decision(1))
